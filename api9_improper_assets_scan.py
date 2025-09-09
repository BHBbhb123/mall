#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API 9 - 存量资产管理不当(Improper Assets Management) 扫描脚本

功能：
- 从TXT文件读取目标（每行一个目标，支持URL或 host:port），自动补全http://
- 针对常见泄露端点进行探测（Swagger/OpenAPI、Actuator、.git、.env、application.yml 等）
- 并发扫描、超时控制、简要指纹识别
- 控制台输出与可选JSON报告

用法：
  python3 api9_improper_assets_scan.py [targets.txt] [--threads 16] [--timeout 6] [--json]

示例targets.txt：
  http://8.155.35.211:8090
  8.155.35.211:8085
  http://demo.example.com

注意：仅用于授权测试，请勿用于未授权环境。
"""

import sys
import os
import json
import time
import re
import concurrent.futures
from typing import List, Dict, Any, Tuple, Optional

import requests


DEFAULT_CONFIG = {
    "THREADS": 16,
    "TIMEOUT": 6.0,
    "JSON_OUTPUT": False,
    "AUTH_ENABLED": False,
    "AUTH_USERNAME": "attacker",
    "AUTH_PASSWORD": "123456",
}

# 常见敏感端点与简单指纹规则（path, 描述, 风险级别, 关键字/识别器）
SENSITIVE_ENDPOINTS = [
    ("/swagger-ui.html", "Swagger UI 页面", "中危", ["Swagger UI", "swagger-ui"]),
    ("/swagger-ui/", "Swagger UI 目录", "中危", ["Swagger UI", "swagger-ui"]),
    ("/swagger-resources", "Swagger 资源列表", "中危", ["swagger"]),
    ("/v2/api-docs", "Swagger v2 JSON", "中危", ["swagger", "paths", "definitions"]),
    ("/v3/api-docs", "OpenAPI v3 JSON", "中危", ["openapi", "paths", "components"]),
    ("/api-docs", "OpenAPI 文档", "中危", ["openapi", "swagger"]),
    ("/doc.html", "Springfox 文档页", "中危", ["Swagger Bootstrap UI", "Knife4j"]),

    ("/actuator", "Spring Actuator 索引", "中危", ["_links", "actuator"]),
    ("/actuator/health", "Actuator 健康检查", "低危", ["status", "UP", "DOWN"]),
    ("/actuator/env", "Actuator 环境变量", "高危", ["propertySources", "SPRING_", "JAVA_HOME", "PASSWORD"]),
    ("/actuator/metrics", "Actuator 指标", "中危", ["names"]),
    ("/actuator/mappings", "Actuator 映射", "中危", ["contexts", "mappings"]),
    ("/actuator/beans", "Actuator Beans", "中危", ["beans"]),
    ("/actuator/heapdump", "Actuator 堆转储", "高危", []),

    ("/.git/HEAD", "Git 仓库泄露(HEAD)", "高危", ["ref: refs/heads/"]),
    ("/.git/config", "Git 仓库泄露(config)", "高危", ["[core]", "repo", "url = "]),
    ("/.svn/entries", "SVN 元数据泄露", "高危", ["dir" , "svn" ]),
    ("/.DS_Store", "Mac 目录元数据", "中危", []),

    ("/.env", "环境变量文件", "高危", ["PASSWORD=", "SECRET", "SPRING_", "DB_", "AWS_"]),
    ("/application.yml", "Spring 配置文件", "高危", ["spring:", "datasource:", "password:"]),
    ("/application-dev.yml", "开发配置文件", "高危", ["spring:", "dev", "password:"]),
    ("/application-prod.yml", "生产配置文件", "高危", ["spring:", "prod", "password:"]),
    ("/WEB-INF/web.xml", "Java Web 部署描述", "中危", ["<web-app" ]),

    ("/druid/index.html", "Druid 监控", "中危", ["Druid Stat Index", "Druid" ]),
    ("/h2-console", "H2 数据库控制台", "高危", ["H2 Console" ]),
    ("/console", "通用控制台入口", "中危", ["Console" ]),

    ("/health", "健康检查(自定义)", "低危", ["UP", "DOWN", "status"]),
    ("/info", "应用信息(自定义/Actuator)", "低危", ["build", "version"]),
    ("/metrics", "指标(自定义/Actuator)", "中危", ["names", "metrics"]),

    ("/backup.zip", "备份压缩包", "高危", []),
    ("/db.sqlite", "数据库文件", "高危", []),
    ("/db.sqlite3", "数据库文件", "高危", []),

    ("/test", "测试端点", "中危", ["test", "ok", "success"]),
    ("/debug", "调试端点", "中危", ["debug"]),
    ("/internal", "内部端点", "中危", ["internal"]),
    ("/old", "遗留端点", "中危", ["old"]),
    ("/staging", "测试/预发布端点", "中危", ["staging"]),

    # Mall 项目可能存在的网关测试路由（如有）
    ("/gateway/test/backend/8080", "网关测试后端转发(示例)", "中危", []),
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


def brief_fingerprint(text: str, max_len: int = 160) -> str:
    t = text.strip().replace('\n', ' ')[:max_len]
    return t


def detect_keywords(body_text: str, keywords: List[str]) -> bool:
    if not keywords:
        return True
    low = body_text.lower()
    for kw in keywords:
        if kw.lower() in low:
            return True
    return False


def is_protected_response(status: int, body_text: str, content_type: str) -> bool:
    # 直接的HTTP鉴权失败
    if status in (401, 403):
        return True
    low = (body_text or "").lower()
    ctype = (content_type or "").lower()
    # 应用层用200返回未登录(code=401)等情况
    if 'application/json' in ctype:
        if re.search(r'"code"\s*:\s*401', body_text or ''):
            return True
        keywords = [
            'authentication is required',
            'unauthorized',
            'access is denied',
            '未登录',
            '暂未登录',
            'token已经过期',
            'token已过期',
        ]
        for k in keywords:
            if k in low:
                return True
    return False


def probe_endpoint(session: requests.Session, base_url: str, path: str, timeout: float) -> Tuple[str, Dict[str, Any]]:
    url = f"{base_url}{path}"
    try:
        r = session.get(url, timeout=timeout, allow_redirects=True, stream=False)
        info: Dict[str, Any] = {
            "ok": False,
            "http_status": r.status_code,
            "content_type": r.headers.get('Content-Type', ''),
            "content_length": int(r.headers.get('Content-Length', '0') or 0),
            "url": url,
        }
        body_text = ""
        try:
            # 只读取小段响应用于指纹
            body_text = r.text[:2000]
        except Exception:
            body_text = ""
        info["body_preview"] = brief_fingerprint(body_text)
        info["ok"] = (r.status_code < 400)
        return path, info
    except Exception as e:
        return path, {"ok": False, "error": str(e), "url": url}


def evaluate_hit(path: str, info: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    # 根据路径定义的指纹关键词判定是否有效命中
    rule = next((x for x in SENSITIVE_ENDPOINTS if x[0] == path), None)
    if not rule:
        return None
    _, desc, severity, keywords = rule
    if not info.get('ok'):
        return None
    status = info.get('http_status', 0)
    body = info.get('body_preview') or ""
    ctype = (info.get('content_type') or '').lower()

    is_match = False
    if keywords:
        is_match = detect_keywords(body, keywords) or detect_keywords(ctype, keywords)
    else:
        # 无关键词时，针对明显文件或二进制响应按状态码判定
        is_match = status == 200 or (status in (301, 302, 401, 403) and True)

    if not is_match:
        return None

    return {
        "path": path,
        "description": desc,
        "severity": severity,
        "status": status,
        "content_type": info.get('content_type'),
        "content_length": info.get('content_length'),
        "url": info.get('url'),
        "fingerprint": info.get('body_preview'),
    }


def login_and_get_auth_header(session: requests.Session, base_url: str, username: str, password: str, timeout: float) -> Optional[str]:
    # Mall 登录接口通常为 base_url + /sso/login （当 base_url 已含 /app 时，合并后为 /app/sso/login）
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


def scan_single_target(base_url: str, timeout: float, threads: int, auth_header: Optional[str]) -> Dict[str, Any]:
    session = requests.Session()
    session.headers.update({'User-Agent': 'Mozilla/5.0', 'Accept': '*/*'})
    if auth_header:
        session.headers['Authorization'] = auth_header

    hits: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=threads) as executor:
        futures = [executor.submit(probe_endpoint, session, base_url, path, timeout) for path, _, _, _ in SENSITIVE_ENDPOINTS]
        for fut in concurrent.futures.as_completed(futures):
            path, info = fut.result()
            # 鉴别受保护响应，避免误报
            if is_protected_response(info.get('http_status', 0), info.get('body_preview') or '', info.get('content_type') or ''):
                print(f"[*] {base_url} 受保护资源: {path} (HTTP {info.get('http_status')})")
                continue
            hit = evaluate_hit(path, info)
            if hit:
                hits.append(hit)
                sev = hit.get('severity')
                print(f"[+] {base_url} 发现 {sev} 资产: {hit.get('description')} -> {path} (HTTP {hit.get('status')})")

    return {
        "target": base_url,
        "found": sorted(hits, key=lambda x: (x.get('severity', ''), x.get('path', '')))
    }


def main():
    # 解析参数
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

    results: List[Dict[str, Any]] = []

    # 针对不同目标串行，但目标内并发；如需全局并发可再扩展
    for idx, t in enumerate(targets, start=1):
        print(f"\n[*] 扫描({idx}/{len(targets)}): {t}")
        auth_header: Optional[str] = None
        if auth_enabled:
            # 为每个 target 独立登录，便于处理不同的路径前缀
            tmp_session = requests.Session()
            tmp_session.headers.update({'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            auth_header = login_and_get_auth_header(tmp_session, t, auth_user, auth_pass, timeout)
            if auth_header:
                print(f"[+] 登录成功，已获取token用于扫描: {auth_user}")
            else:
                print(f"[*] 登录失败或不可用，继续以未认证方式扫描: {auth_user}")
        try:
            res = scan_single_target(t, timeout, threads, auth_header)
            results.append(res)
            if not res.get('found'):
                print(f"[*] {t} 未发现明显的存量资产暴露")
        except KeyboardInterrupt:
            print("\n用户中断"); break
        except Exception as e:
            print(f"[-] 扫描 {t} 发生异常: {e}")

    duration = time.time() - start_ts

    # 汇总
    total_hits = sum(len(r.get('found') or []) for r in results)
    print(f"\n完成。共发现疑似暴露资产 {total_hits} 项，用时 {duration:.2f}s")

    if json_output:
        report = {
            "scan_info": {
                "time": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime()),
                "targets_count": len(targets),
                "threads": threads,
                "timeout": timeout,
            },
            "results": results,
        }
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
