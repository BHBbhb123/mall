#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
正常下单流程演示脚本（授权测试）

流程：登录 -> 选择商品与SKU -> 加入购物车(正常价格) -> 生成确认单 -> 创建收货地址(如无) -> 生成订单 -> 模拟支付
默认通过网关访问：BASE_URL = http://8.155.35.211:8090/app

注意：仅用于授权测试，请勿用于未授权环境。
"""

import sys
import time
import requests
from typing import Optional, Dict, Any, List, Tuple


class NormalOrderFlow:
    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0',
            'Accept': 'application/json'
        })

    def log(self, msg: str, level: str = 'INFO') -> None:
        prefix = {'INFO': '[+]', 'WARN': '[*]', 'ERROR': '[-]', 'SUCCESS': '[+]'}
        ts = time.strftime('%H:%M:%S', time.localtime())
        print(f"{prefix.get(level, '[+]')} {ts} {msg}")

    def login(self, username: str, password: str) -> bool:
        url = f"{self.base_url}/sso/login"
        data = {'username': username, 'password': password}
        r = self.session.post(url, data=data, timeout=15)
        self.log(f"登录HTTP {r.status_code}")
        if r.status_code != 200:
            self.log(r.text[:300], 'ERROR')
            return False
        j = r.json()
        if j.get('code') == 200 and j.get('data') and j['data'].get('token'):
            token = j['data']['token']
            token_head = j['data'].get('tokenHead', 'Bearer ')
            self.session.headers['Authorization'] = f"{token_head}{token}"
            self.log("登录成功", 'SUCCESS')
            return True
        self.log(str(j), 'ERROR')
        return False

    def get_auth_code(self, phone: str) -> Optional[str]:
        url = f"{self.base_url}/sso/getAuthCode"
        r = self.session.get(url, params={"telephone": phone}, timeout=10)
        self.log(f"获取验证码HTTP {r.status_code}")
        if r.status_code == 200:
            try:
                j = r.json()
                if j.get('code') == 200 and j.get('data'):
                    return str(j.get('data'))
                else:
                    self.log(f"获取验证码失败: {j}", 'ERROR')
            except Exception:
                self.log(f"验证码响应非JSON: {r.text[:200]}", 'ERROR')
        return None

    def register_user(self, username: str, password: str, phone: str) -> bool:
        # 独立session避免被上一个用户状态污染
        self.session = requests.Session()
        self.session.headers.update({'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
        code = self.get_auth_code(phone)
        if not code:
            return False
        url = f"{self.base_url}/sso/register"
        data = {
            'username': username,
            'password': password,
            'telephone': phone,
            'authCode': code
        }
        r = self.session.post(url, data=data, timeout=15)
        self.log(f"注册HTTP {r.status_code}")
        if r.status_code == 200 and r.json().get('code') == 200:
            self.log(f"注册成功: {username}", 'SUCCESS')
            return True
        self.log(f"注册失败: {r.text[:200]}", 'ERROR')
        return False

    def list_home_products(self, page_size: int = 6) -> List[Dict[str, Any]]:
        url = f"{self.base_url}/home/recommendProductList?pageSize={page_size}&pageNum=1"
        r = self.session.get(url, timeout=10)
        if r.status_code == 200 and r.json().get('code') == 200:
            return r.json().get('data') or []
        return []

    def get_product_detail(self, product_id: int) -> Optional[Dict[str, Any]]:
        url = f"{self.base_url}/product/detail/{product_id}"
        r = self.session.get(url, timeout=10)
        if r.status_code == 200 and r.json().get('code') == 200:
            return r.json().get('data')
        return None

    def select_product_and_sku(self) -> Optional[Tuple[Dict[str, Any], Dict[str, Any]]]:
        products = self.list_home_products()
        for p in products:
            d = self.get_product_detail(p['id'])
            if not d:
                continue
            skus = d.get('skuStockList') or []
            for sku in skus:
                stock = sku.get('stock')
                if stock is None or stock > 0:
                    self.log(f"选择商品: id={p['id']} sku={sku.get('id')} 价格={sku.get('price')}", 'INFO')
                    return p, sku
        return None

    def add_to_cart(self, product: Dict[str, Any], sku: Dict[str, Any], quantity: int = 1) -> Optional[int]:
        url = f"{self.base_url}/cart/add"
        payload = {
            "productId": product.get('id'),
            "productSkuId": sku.get('id'),
            "quantity": quantity,
            # 不伪造价格，走正常流程
            "productPic": product.get('pic'),
            "productName": product.get('name'),
            "productSubTitle": product.get('subTitle'),
            "productSkuCode": sku.get('skuCode'),
            "productCategoryId": product.get('productCategoryId'),
            "productBrand": product.get('brandName') or product.get('brandId'),
            "productSn": product.get('productSn'),
            "productAttr": "[]",
        }
        r = self.session.post(url, json=payload, timeout=10)
        self.log(f"加购HTTP {r.status_code} {r.text[:200]}")
        if r.status_code != 200 or r.json().get('code') != 200:
            return None
        # 读取购物车列表找到cartId
        list_url = f"{self.base_url}/cart/list"
        r2 = self.session.get(list_url, timeout=10)
        if r2.status_code == 200 and r2.json().get('code') == 200:
            items = r2.json().get('data') or []
            for it in reversed(items):
                if it.get('productId') == product.get('id') and it.get('productSkuId') == sku.get('id'):
                    return it.get('id')
        return None

    def ensure_address(self) -> Optional[int]:
        list_url = f"{self.base_url}/member/address/list"
        r = self.session.get(list_url, timeout=10)
        if r.status_code == 200 and r.json().get('code') == 200 and r.json().get('data'):
            return r.json()['data'][0]['id']
        # 创建一个地址
        add_url = f"{self.base_url}/member/address/add"
        payload = {
            "name": "Test Receiver",
            "phoneNumber": "13800000000",
            "defaultStatus": 1,
            "postCode": "000000",
            "province": "TestProvince",
            "city": "TestCity",
            "region": "TestRegion",
            "detailAddress": "Test Street 1"
        }
        r2 = self.session.post(add_url, json=payload, timeout=10)
        self.log(f"创建地址HTTP {r2.status_code}")
        # 再次获取
        r3 = self.session.get(list_url, timeout=10)
        if r3.status_code == 200 and r3.json().get('code') == 200 and r3.json().get('data'):
            return r3.json()['data'][0]['id']
        return None

    def generate_confirm(self, cart_ids: List[int]) -> bool:
        url = f"{self.base_url}/order/generateConfirmOrder"
        r = self.session.post(url, json=cart_ids, timeout=10)
        self.log(f"确认单HTTP {r.status_code} {r.text[:200]}")
        return r.status_code == 200 and r.json().get('code') == 200

    def create_order(self, address_id: int, cart_ids: List[int], pay_type: int = 1) -> Optional[int]:
        url = f"{self.base_url}/order/generateOrder"
        payload = {
            "memberReceiveAddressId": address_id,
            "couponId": None,
            "useIntegration": 0,
            "payType": pay_type,
            "cartIds": cart_ids
        }
        r = self.session.post(url, json=payload, timeout=15)
        self.log(f"下单HTTP {r.status_code} {r.text[:200]}")
        if r.status_code == 200 and r.json().get('code') == 200:
            ord_obj = r.json().get('data', {}).get('order') or {}
            order_id = ord_obj.get('id')
            self.log(f"下单成功: orderId={order_id}", 'SUCCESS')
            return order_id
        return None

    def pay(self, order_id: int, pay_type: int = 1) -> bool:
        url = f"{self.base_url}/order/paySuccess"
        r = self.session.post(url, data={"orderId": order_id, "payType": pay_type}, timeout=10)
        self.log(f"支付HTTP {r.status_code} {r.text[:200]}")
        return r.status_code == 200 and r.json().get('code') == 200

    def run(self, username: str, password: str) -> None:
        if not self.login(username, password):
            return
        # 选品
        selected = self.select_product_and_sku()
        if not selected:
            self.log("未找到可用商品SKU", 'ERROR')
            return
        product, sku = selected
        # 加购
        cart_id = self.add_to_cart(product, sku, 1)
        if not cart_id:
            self.log("加入购物车失败", 'ERROR')
            return
        # 确认单
        if not self.generate_confirm([cart_id]):
            self.log("生成确认单失败", 'ERROR')
            return
        # 地址
        addr_id = self.ensure_address()
        if not addr_id:
            self.log("收货地址不可用", 'ERROR')
            return
        # 下单
        order_id = self.create_order(addr_id, [cart_id], 1)
        if not order_id:
            return
        # 支付
        if self.pay(order_id, 1):
            self.log("订单流程完成", 'SUCCESS')

    def run_batch_register_and_order(self, count: int = 10) -> None:
        # 先统一选定商品/sku，所有账号下单同一商品
        # 使用一个临时会话登录演示账号获取推荐商品
        if not self.login("member", "member123"):
            return
        selected = self.select_product_and_sku()
        if not selected:
            self.log("未找到可用商品SKU", 'ERROR')
            return
        product, sku = selected
        self.log(f"批量下单商品: productId={product.get('id')} skuId={sku.get('id')}", 'INFO')

        base_password = "123456"
        users: List[tuple] = []
        for i in range(count):
            uname = f"{int(time.time())}{i}"
            phone = f"175{int(time.time()*1000)%100000000:08d}"[:11]
            if self.register_user(uname, base_password, phone):
                users.append((uname, base_password))
            time.sleep(0.1)

        if not users:
            self.log("批量注册失败", 'ERROR')
            return

        # 使用相同的地址信息为每个账号下单同一商品
        success_orders = 0
        for uname, pwd in users:
            # 新会话登录每个账号
            self.session = requests.Session()
            self.session.headers.update({'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
            if not self.login(uname, pwd):
                continue
            cart_id = self.add_to_cart(product, sku, 1)
            if not cart_id:
                self.log(f"{uname} 加入购物车失败", 'ERROR')
                continue
            if not self.generate_confirm([cart_id]):
                self.log(f"{uname} 生成确认单失败", 'ERROR')
                continue
            addr_id = self.ensure_address()
            if not addr_id:
                self.log(f"{uname} 地址不可用", 'ERROR')
                continue
            order_id = self.create_order(addr_id, [cart_id], 1)
            if not order_id:
                continue
            if self.pay(order_id, 1):
                success_orders += 1
        self.log(f"批量下单完成: 成功={success_orders}, 失败={len(users)-success_orders}", 'SUCCESS')


def main():
    BASE_URL = "http://8.155.35.211:8090/app"
    if len(sys.argv) > 1:
        BASE_URL = sys.argv[1]
    print(f"目标: {BASE_URL}")

    # 运行批量注册后统一下单
    tool = NormalOrderFlow(BASE_URL)
    tool.run_batch_register_and_order(count=10)


if __name__ == "__main__":
    main()


