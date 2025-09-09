"""
API 8 - 安全配置错误(Security Misconfiguration) 扫描脚本

功能：
- 从TXT文件读取目标（每行一个目标，支持URL或 host:port），自动补全http://
- 可选：使用 attacker/123456 登录获取 token 并在扫描时携带 Authorization
- 检测方向：
  1) 安全响应头缺失（CSP/HSTS/X-Frame-Options/X-Content-Type-Options/Referrer-Policy/Permissions-Policy）
  2) CORS 误配置（ACAO: * 且允许凭证，或来源回显过度宽松）
  3) 不安全HTTP方法（TRACE启用、PUT/DELETE等对外开放）
  4) 目录列目录（Index of/Directory listing）
  5) 详细错误信息泄露（Whitelabel Error Page/stack trace）
- 并发扫描指定目录列表；控制台输出与可选JSON报告

用法：
  python3 api8_security_misconfiguration_scan.py [targets.txt] [--auth] [--user attacker] [--password 123456] [--threads 16] [--timeout 6] [--json]

注意：仅用于授权测试，请勿用于未授权环境。
"""

import sys
import os
import re
import json
import time
import concurrent.futures
from typing import List, Dict, Any, Tuple, Optional

import requests


DEFAULT_CONFIG = {
    "THREADS": 16,
    "TIMEOUT": 6.0,
    "JSON_OUTPUT": False,
    "AUTH_ENABLED": True,
    "AUTH_USERNAME": "attacker",
    "AUTH_PASSWORD": "123456",
}


DIR_LISTING_CANDIDATES = [
    "/", "/static/", "/public/", "/uploads/", "/files/", "/download/", "/logs/", "/backup/", "/resources/", "/WEB-INF/"
]


def normalize_target(line: str) -> Optional[str]:
    raw = line.strip()
    if not raw or raw.startswith('#'):
        return None
    if raw.startswith('http://') or raw.startswith('https://'):
        return raw.rstrip('/')
    # 可能是 host:port 或 host
    if re.match(r"^[\w\.-]+:\d+$", raw):
        return f"http://{raw}"
    if re.match(r"^[\w\.-]+$", raw):
        return f"http://{raw}"
    return None


def load_targets(file_path: str) -> List[str]:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"找不到目标文件: {file_path}")
    targets: List[str] = []
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            t = normalize_target(line)
            if t:
                targets.append(t)
    # 去重保持顺序
    seen = set()
    uniq: List[str] = []
    for t in targets:
        if t not in seen:
            uniq.append(t)
            seen.add(t)
    return uniq


def get_text_preview(r: requests.Response, max_len: int = 2000) -> str:
    try:
        return (r.text or "")[:max_len]
    except Exception:
        return ""


def login_and_get_auth_header(session: requests.Session, base_url: str, username: str, password: str, timeout: float) -> Optional[str]:
    url = f"{base_url}/sso/login"
    try:
        r = session.post(url, data={"username": username, "password": password}, timeout=timeout, headers={"Content-Type": "application/x-www-form-urlencoded"})
        if r.status_code != 200:
            return None
        try:
            j = r.json()
        except Exception:
            return None
        if j.get('code') == 200 and j.get('data'):
            token = j['data'].get('token')
            token_head = j['data'].get('tokenHead', 'Bearer ')
            if token:
                return f"{token_head}{token}"
        return None
    except Exception:
        return None


def check_security_headers(headers: Dict[str, str], is_https: bool) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    # 关键安全头
    required = [
        ("Content-Security-Policy", "CSP 内容安全策略", "中危"),
        ("X-Content-Type-Options", "阻止MIME嗅探", "中危"),
        ("X-Frame-Options", "防点击劫持", "中危"),
        ("Referrer-Policy", "引用策略", "低危"),
        ("Permissions-Policy", "权限策略", "低危"),
    ]
    for name, desc, sev in required:
        if not headers.get(name):
            findings.append({"type": "缺失安全响应头", "header": name, "description": desc, "severity": sev})
    if is_https and not headers.get('Strict-Transport-Security'):
        findings.append({"type": "缺失HSTS", "header": "Strict-Transport-Security", "description": "HTTPS未强制HSTS", "severity": "中危"})
    return findings


def check_cors_misconfig(headers: Dict[str, str]) -> Optional[Dict[str, Any]]:
    acao = (headers.get('Access-Control-Allow-Origin') or '').strip()
    acc = (headers.get('Access-Control-Allow-Credentials') or '').strip().lower()
    if acao == '*':
        if acc == 'true':
            return {"type": "CORS误配置", "description": "ACAO:* 与 凭证允许同开", "severity": "高危"}
        return {"type": "CORS过度放开", "description": "ACAO:*", "severity": "中危"}
    return None


def request_with_method(session: requests.Session, method: str, url: str, timeout: float) -> Optional[requests.Response]:
    try:
        return session.request(method=method.upper(), url=url, timeout=timeout, allow_redirects=False)
    except Exception:
        return None


def detect_directory_listing(session: requests.Session, base_url: str, path: str, timeout: float) -> Optional[Dict[str, Any]]:
    url = f"{base_url}{path}"
    try:
        r = session.get(url, timeout=timeout)
    except Exception:
        return None
    if r.status_code != 200:
        return None
    body = get_text_preview(r, 2000).lower()
    patterns = ["index of /", "directory listing", "parent directory"]
    if any(p in body for p in patterns):
        return {"type": "目录列目录", "path": path, "status": r.status_code, "severity": "中危"}
    return None


def detect_verbose_error(session: requests.Session, base_url: str, timeout: float) -> Optional[Dict[str, Any]]:
    url = f"{base_url}/this_path_should_not_exist_404_{int(time.time())}"
    try:
        r = session.get(url, timeout=timeout)
    except Exception:
        return None
    body = get_text_preview(r, 2000)
    low = body.lower()
    keywords = [
        "whitelabel error page", "exception", "stack", "trace", "org.springframework", "at ", "caused by"
    ]
    if r.status_code >= 500 and any(k in low for k in keywords):
        return {"type": "详细错误泄露", "status": r.status_code, "severity": "中危", "snippet": body[:160]}
    # 有些框架以200返回错误页
    if any(k in low for k in keywords):
        return {"type": "详细错误泄露(弱)", "status": r.status_code, "severity": "低危", "snippet": body[:160]}
    return None


def scan_single_target(base_url: str, timeout: float, threads: int, auth_header: Optional[str]) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []

    session = requests.Session()
    session.headers.update({'User-Agent': 'Mozilla/5.0', 'Accept': '*/*'})
    if auth_header:
        session.headers['Authorization'] = auth_header

    # 1) 根请求，收集响应头用于安全头/CORS检查
    try:
        r_root = session.get(base_url, timeout=timeout)
        headers = {k: v for k, v in r_root.headers.items()}
        is_https = base_url.lower().startswith('https://')
        # 安全头
        findings.extend(check_security_headers(headers, is_https))
        # CORS
        cors_issue = check_cors_misconfig(headers)
        if cors_issue:
            findings.append(cors_issue)
    except Exception as e:
        print(f"[-] {base_url} 根请求失败: {e}")
        headers = {}

    # 2) OPTIONS/TRACE 方法检查
    r_opt = request_with_method(session, 'OPTIONS', base_url, timeout)
    if r_opt is not None:
        allow = (r_opt.headers.get('Allow') or r_opt.headers.get('Access-Control-Allow-Methods') or '')
        if any(m in allow.upper() for m in ["PUT", "DELETE"]):
            findings.append({"type": "HTTP方法过度开放", "methods": allow, "severity": "中危"})
        # CORS 再次检查
        cors_issue = check_cors_misconfig(r_opt.headers)
        if cors_issue:
            findings.append(cors_issue)

    r_trace = request_with_method(session, 'TRACE', base_url, timeout)
    if r_trace is not None and r_trace.status_code < 400:
        findings.append({"type": "TRACE 方法启用", "status": r_trace.status_code, "severity": "高危"})

    # 3) 目录列目录（并发检测多个候选路径）
    with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as executor:
        futures = [executor.submit(detect_directory_listing, session, base_url, p, timeout) for p in DIR_LISTING_CANDIDATES]
        for fut in concurrent.futures.as_completed(futures):
            res = fut.result()
            if res:
                findings.append(res)

    # 4) 详细错误信息泄露
    verbose = detect_verbose_error(session, base_url, timeout)
    if verbose:
        findings.append(verbose)

    # 输出
    for f in findings:
        sev = f.get('severity', '信息')
        ftype = f.get('type')
        extra = f.get('path') or f.get('methods') or f.get('status') or ''
        print(f"[+] {base_url} 发现 {sev} 配置问题: {ftype} {extra}")

    return {"target": base_url, "findings": findings}


def main():
    args = sys.argv[1:]
    targets_file = "targets.txt"
    threads = DEFAULT_CONFIG["THREADS"]
    timeout = DEFAULT_CONFIG["TIMEOUT"]
    json_output = DEFAULT_CONFIG["JSON_OUTPUT"]
    auth_enabled = DEFAULT_CONFIG["AUTH_ENABLED"]
    auth_user = DEFAULT_CONFIG["AUTH_USERNAME"]
    auth_pass = DEFAULT_CONFIG["AUTH_PASSWORD"]

    i = 0
    while i < len(args):
        a = args[i]
        if a == "--threads" and i + 1 < len(args):
            try:
                threads = max(1, min(128, int(args[i + 1])))
            except Exception:
                pass
            i += 2
        elif a == "--timeout" and i + 1 < len(args):
            try:
                timeout = float(args[i + 1])
            except Exception:
                pass
            i += 2
        elif a == "--json":
            json_output = True
            i += 1
        elif a == "--auth":
            auth_enabled = True
            i += 1
        elif a == "--user" and i + 1 < len(args):
            auth_user = args[i + 1]
            i += 2
        elif a in ("--pass", "--password") and i + 1 < len(args):
            auth_pass = args[i + 1]
            i += 2
        elif a.startswith('-'):
            i += 1
        else:
            targets_file = a
            i += 1

    try:
        targets = load_targets(targets_file)
    except Exception as e:
        print(f"[-] 加载目标失败: {e}")
        sys.exit(1)

    if not targets:
        print("[-] 目标列表为空。请在TXT文件中提供至少一个目标。")
        sys.exit(1)

    print(f"目标数量: {len(targets)}  并发: {threads}  超时: {timeout}s  JSON输出: {json_output}")
    start_ts = time.time()

    all_results: List[Dict[str, Any]] = []

    for idx, t in enumerate(targets, start=1):
        print(f"\n[*] 扫描({idx}/{len(targets)}): {t}")
        auth_header: Optional[str] = None
        if auth_enabled:
            tmp_session = requests.Session()
            tmp_session.headers.update({'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            auth_header = login_and_get_auth_header(tmp_session, t, auth_user, auth_pass, timeout)
            if auth_header:
                print(f"[+] 登录成功，已获取token用于扫描: {auth_user}")
            else:
                print(f"[*] 登录失败或不可用，继续以未认证方式扫描: {auth_user}")
        try:
            res = scan_single_target(t, timeout, threads, auth_header)
            all_results.append(res)
            if not res.get('findings'):
                print(f"[*] {t} 暂未发现明显安全配置问题")
        except KeyboardInterrupt:
            print("\n用户中断"); break
        except Exception as e:
            print(f"[-] 扫描 {t} 发生异常: {e}")

    duration = time.time() - start_ts
    total_findings = sum(len(r.get('findings') or []) for r in all_results)
    print(f"\n完成。共发现疑似安全配置问题 {total_findings} 项，用时 {duration:.2f}s")

    if json_output:
        report = {
            "scan_info": {
                "time": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime()),
                "targets_count": len(targets),
                "threads": threads,
                "timeout": timeout,
            },
            "results": all_results,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()



