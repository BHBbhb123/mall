#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Mall商城用户注册脚本
用于注册测试用户，包含重试机制和错误处理
"""

import requests
import json
import sys
import time
import random
from datetime import datetime

class UserRegistrar:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'application/json'
        })

    def log(self, message, level="INFO"):
        """日志输出"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        prefix = {
            "INFO": "[+]",
            "ERROR": "[-]", 
            "SUCCESS": "[✓]",
            "WARN": "[*]"
        }
        print(f"{prefix.get(level, '[+]')} {timestamp} {message}")

    def get_auth_code(self, telephone, max_retries=3):
        """获取验证码，带重试机制"""
        for attempt in range(max_retries):
            try:
                url = f"{self.base_url}/app/sso/getAuthCode"
                params = {"telephone": telephone}
                
                self.log(f"获取验证码 (尝试 {attempt + 1}/{max_retries}): {telephone}")
                response = self.session.get(url, params=params, timeout=15)
                
                if response.status_code == 200:
                    result = response.json()
                    if result.get('code') == 200:
                        auth_code = result.get('data')
                        if auth_code:
                            self.log(f"获取验证码成功: {auth_code}", "SUCCESS")
                            return auth_code
                        else:
                            self.log("验证码响应中没有数据", "ERROR")
                    else:
                        self.log(f"获取验证码失败: {result.get('message', '未知错误')}", "ERROR")
                else:
                    self.log(f"获取验证码请求失败: HTTP {response.status_code}", "ERROR")
                
                # 如果不是最后一次尝试，等待后重试
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 2
                    self.log(f"等待 {wait_time} 秒后重试...", "WARN")
                    time.sleep(wait_time)
                    
            except requests.exceptions.Timeout:
                self.log(f"获取验证码超时 (尝试 {attempt + 1}/{max_retries})", "ERROR")
                if attempt < max_retries - 1:
                    time.sleep(3)
            except Exception as e:
                self.log(f"获取验证码异常: {str(e)}", "ERROR")
                if attempt < max_retries - 1:
                    time.sleep(3)
        
        # 所有重试都失败，返回默认验证码
        self.log("获取验证码失败，使用默认验证码", "WARN")
        return "123456"

    def register_user(self, username, password, phone, max_retries=3):
        """注册用户，带重试机制"""
        for attempt in range(max_retries):
            try:
                # 先获取验证码
                auth_code = self.get_auth_code(phone)
                
                register_data = {
                    "username": username,
                    "password": password,
                    "telephone": phone,
                    "authCode": auth_code
                }
                
                url = f"{self.base_url}/app/sso/register"
                headers = {'Content-Type': 'application/x-www-form-urlencoded'}
                
                self.log(f"注册用户 (尝试 {attempt + 1}/{max_retries}): {username}")
                self.log(f"注册数据: {register_data}")
                
                # 增加超时时间
                response = self.session.post(url, data=register_data, headers=headers, timeout=60)
                
                self.log(f"注册响应状态码: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    self.log(f"注册响应内容: {result}")
                    
                    if result.get('code') == 200:
                        self.log(f"用户 {username} 注册成功！", "SUCCESS")
                        return True
                    else:
                        error_msg = result.get('message', '未知错误')
                        self.log(f"用户 {username} 注册失败: {error_msg}", "ERROR")
                        
                        # 如果是用户名已存在，不重试
                        if "已存在" in error_msg or "exists" in error_msg.lower():
                            self.log("用户名已存在，跳过重试", "WARN")
                            return False
                            
                elif response.status_code == 504:
                    self.log(f"注册请求超时 (尝试 {attempt + 1}/{max_retries})", "ERROR")
                else:
                    try:
                        error_result = response.json()
                        self.log(f"注册错误响应: {error_result}", "ERROR")
                    except:
                        self.log(f"注册响应内容: {response.text[:200]}", "ERROR")
                    self.log(f"用户 {username} 注册请求失败: HTTP {response.status_code}", "ERROR")
                
                # 如果不是最后一次尝试，等待后重试
                if attempt < max_retries - 1:
                    wait_time = (attempt + 1) * 5
                    self.log(f"等待 {wait_time} 秒后重试...", "WARN")
                    time.sleep(wait_time)
                    
            except requests.exceptions.Timeout:
                self.log(f"注册请求超时 (尝试 {attempt + 1}/{max_retries})", "ERROR")
                if attempt < max_retries - 1:
                    time.sleep(5)
            except Exception as e:
                self.log(f"注册用户 {username} 异常: {str(e)}", "ERROR")
                if attempt < max_retries - 1:
                    time.sleep(5)
        
        self.log(f"用户 {username} 注册失败，已尝试 {max_retries} 次", "ERROR")
        return False

    def test_login(self, username, password):
        """测试用户登录"""
        try:
            login_data = {
                "username": username,
                "password": password
            }
            
            url = f"{self.base_url}/app/sso/login"
            headers = {'Content-Type': 'application/x-www-form-urlencoded'}
            response = self.session.post(url, data=login_data, headers=headers, timeout=30)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 200:
                    token = result.get('data', {}).get('token')
                    if token:
                        self.log(f"用户 {username} 登录测试成功", "SUCCESS")
                        return True
                        
        except Exception as e:
            self.log(f"登录测试异常: {str(e)}", "ERROR")
        
        self.log(f"用户 {username} 登录测试失败", "ERROR")
        return False

    def register_multiple_users(self, count=5):
        """批量注册用户"""
        self.log(f"开始批量注册 {count} 个用户", "WARN")
        
        timestamp = int(time.time())
        success_count = 0
        
        for i in range(count):
            username = f"testuser_{timestamp}_{i}"
            password = "123456"
            phone = f"138{timestamp:08d}{i}"
            
            self.log(f"\n--- 注册第 {i+1}/{count} 个用户 ---", "WARN")
            
            if self.register_user(username, password, phone):
                # 测试登录
                if self.test_login(username, password):
                    success_count += 1
                    self.log(f"用户 {username} 注册并登录成功", "SUCCESS")
                else:
                    self.log(f"用户 {username} 注册成功但登录失败", "WARN")
            
            # 用户间注册间隔
            if i < count - 1:
                wait_time = random.uniform(2, 5)
                self.log(f"等待 {wait_time:.1f} 秒后注册下一个用户...", "INFO")
                time.sleep(wait_time)
        
        self.log(f"\n批量注册完成！成功注册 {success_count}/{count} 个用户", "SUCCESS")
        return success_count

def main():
    # 默认服务器地址
    target_url = "http://8.155.35.211:8090"
    
    if len(sys.argv) > 1:
        target_url = sys.argv[1]
        print(f"使用命令行参数URL: {target_url}")
    else:
        print(f"使用默认服务器地址: {target_url}")
        print("如需使用其他地址，请使用: python register_user.py <目标URL>")
    
    print("\nMall商城用户注册工具")
    print("="*50)
    
    registrar = UserRegistrar(target_url)
    
    # 提供选择菜单
    print("\n请选择操作:")
    print("1. 注册单个用户")
    print("2. 批量注册用户")
    print("3. 测试现有用户登录")
    
    try:
        choice = input("\n请输入选择 (1-3): ").strip()
        
        if choice == "1":
            # 注册单个用户
            username = input("请输入用户名: ").strip()
            password = input("请输入密码 (默认123456): ").strip() or "123456"
            phone = input("请输入手机号: ").strip()
            
            if not username or not phone:
                print("用户名和手机号不能为空！")
                return
            
            if registrar.register_user(username, password, phone):
                print(f"\n✅ 用户 {username} 注册成功！")
                if registrar.test_login(username, password):
                    print(f"✅ 用户 {username} 登录测试成功！")
            else:
                print(f"\n❌ 用户 {username} 注册失败！")
                
        elif choice == "2":
            # 批量注册
            try:
                count = int(input("请输入要注册的用户数量 (默认5): ").strip() or "5")
                if count <= 0 or count > 20:
                    print("用户数量应在1-20之间！")
                    return
                    
                registrar.register_multiple_users(count)
            except ValueError:
                print("请输入有效的数字！")
                
        elif choice == "3":
            # 测试登录
            username = input("请输入用户名: ").strip()
            password = input("请输入密码 (默认123456): ").strip() or "123456"
            
            if not username:
                print("用户名不能为空！")
                return
                
            if registrar.test_login(username, password):
                print(f"\n✅ 用户 {username} 登录成功！")
            else:
                print(f"\n❌ 用户 {username} 登录失败！")
        else:
            print("无效选择！")
            
    except KeyboardInterrupt:
        print("\n\n用户取消操作")
    except Exception as e:
        print(f"\n程序异常: {str(e)}")

if __name__ == "__main__":
    main()
