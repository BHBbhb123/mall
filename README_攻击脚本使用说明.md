# Mall商城系统横向越权攻击脚本使用说明

## 概述

本项目包含了针对Mall商城系统的横向越权漏洞检测工具，共提供了三个不同级别的Python脚本：

1. **`horizontal_privilege_escalation_attack.py`** - 完整功能的攻击脚本
2. **`simple_privilege_escalation_test.py`** - 简化版测试脚本  
3. **`advanced_mall_security_scanner.py`** - 高级安全扫描器

## 🚨 重要声明

**这些脚本仅用于安全测试和漏洞研究，请确保在合法授权的环境中使用！**
**未经授权对他人系统进行渗透测试是违法行为！**

## 环境要求

### Python版本
- Python 3.6+

### 依赖包安装
```bash
pip install requests urllib3
```

或者使用requirements.txt:
```bash
pip install -r requirements.txt
```

requirements.txt内容：
```
requests>=2.25.1
urllib3>=1.26.0
```

## 脚本功能对比

| 功能 | 基础版 | 简化版 | 高级版 |
|------|--------|--------|--------|
| 自动用户注册登录 | ✅ | ✅ | ✅ |
| 订单详情横向越权测试 | ✅ | ✅ | ✅ |
| 购物车横向越权测试 | ✅ | ❌ | ✅ |
| 订单ID遍历攻击 | ✅ | ✅ | ✅ |
| 多线程扫描 | ❌ | ❌ | ✅ |
| 详细报告生成 | ✅ | ✅ | ✅ |
| JSON报告导出 | ❌ | ❌ | ✅ |
| 彩色输出 | ❌ | ❌ | ✅ |
| 命令行参数 | ❌ | ❌ | ✅ |

## 使用方法

### 1. 简化版脚本 (推荐新手)

```bash
python3 simple_privilege_escalation_test.py http://target-url:port
```

**特点：**
- 代码简洁易懂
- 自动化测试流程
- 基础的漏洞检测
- 适合学习和理解

**示例：**
```bash
python3 simple_privilege_escalation_test.py http://localhost:8080
```

### 2. 完整功能脚本

```bash
python3 horizontal_privilege_escalation_attack.py http://target-url:port
```

**特点：**
- 功能最全面
- 详细的漏洞分析
- 多种攻击向量
- 完整的测试报告

### 3. 高级安全扫描器 (推荐专业用户)

```bash
python3 advanced_mall_security_scanner.py http://target-url:port [选项]
```

**选项：**
- `-t, --timeout`: 请求超时时间 (默认: 10秒)
- `--threads`: 线程数量 (默认: 1)
- `-v, --verbose`: 详细输出
- `-h, --help`: 显示帮助信息

**示例：**
```bash
# 基础扫描
python3 advanced_mall_security_scanner.py http://localhost:8080

# 多线程扫描
python3 advanced_mall_security_scanner.py http://localhost:8080 --threads 5

# 设置超时时间
python3 advanced_mall_security_scanner.py http://localhost:8080 -t 15
```

## 测试目标配置

### 默认服务器配置
所有脚本已硬编码您的服务器地址：`http://8.155.35.211:8085` (前台商城系统)

```bash
# 直接运行，使用默认服务器地址
python3 simple_privilege_escalation_test.py

# 或者指定其他地址
python3 simple_privilege_escalation_test.py http://other-server:port
```

### 连接测试
```bash
# 首先测试服务器连通性
python3 test_connection.py
```

### 服务架构说明
系统架构和端口配置：
- **前台商城系统**: 端口8085 (用户注册、登录、购物车、订单等)
- **后台管理系统**: 端口8080 (管理员功能)
- **搜索系统**: 端口8081 (商品搜索)
- **网关系统**: 端口8090 (路由转发)

**注意**: 攻击脚本直接访问前台商城系统(8085端口)，无需通过网关

## 输出说明

### 日志级别
- `[+]` INFO - 一般信息
- `[*]` WARN - 警告信息  
- `[-]` ERROR - 错误信息
- `[!]` VULN - 发现漏洞
- `[✓]` SUCCESS - 操作成功

### 漏洞严重程度
- **高危** 🔴 - 可直接获取敏感信息
- **中危** 🟡 - 可能导致信息泄露
- **低危** 🟢 - 潜在安全风险

## 检测的漏洞类型

### 1. 订单详情查询横向越权 (高危)
- **位置**: `/order/detail/{id}`
- **原理**: 缺少用户身份验证
- **影响**: 泄露订单详情、收货地址等敏感信息

### 2. 购物车操作横向越权 (中危)
- **位置**: `/cart/update/quantity`
- **原理**: 参数验证不足
- **影响**: 可能修改他人购物车

### 3. 订单ID枚举 (中危)
- **位置**: 订单ID生成机制
- **原理**: ID可预测
- **影响**: 批量获取订单信息

### 4. 后台权限控制不足 (高危)
- **位置**: `/admin/order/{id}`
- **原理**: 管理员权限过大
- **影响**: 内部数据泄露风险

## 报告文件

运行高级扫描器后会生成：
- **控制台报告**: 实时显示扫描进度和结果
- **JSON报告**: `mall_security_report_YYYYMMDD_HHMMSS.json`

JSON报告包含：
```json
{
  "scan_info": {
    "target": "http://target-url",
    "scan_time": "2024-01-01T12:00:00",
    "scanner_version": "2.0"
  },
  "statistics": {
    "total_tests": 50,
    "successful_tests": 45,
    "failed_tests": 5,
    "vulnerabilities_found": 3
  },
  "vulnerabilities": [
    {
      "type": "订单详情查询横向越权",
      "severity": "高危",
      "endpoint": "/order/detail/123",
      "leaked_data": {...}
    }
  ]
}
```

## 常见问题

### Q: 脚本运行失败怎么办？
A: 检查以下几点：
1. 目标系统是否正常运行
2. 网络连接是否正常
3. Python依赖包是否安装完整
4. 目标URL是否正确

### Q: 没有发现漏洞是否正常？
A: 是的，这说明：
1. 系统可能已经修复了相关漏洞
2. 系统有良好的权限控制机制
3. 测试环境可能与真实环境不同

### Q: 如何提高检测成功率？
A: 可以尝试：
1. 调整请求间隔时间
2. 修改用户代理字符串
3. 使用不同的测试数据
4. 检查系统的具体实现

### Q: 脚本会对目标系统造成影响吗？
A: 脚本设计为：
1. 只进行读取操作，不修改数据
2. 使用随机延迟避免对系统造成压力
3. 测试完成后会清理测试数据

## 修复建议

发现漏洞后的修复建议：

### 1. 立即修复
```java
// 在订单详情查询中添加权限验证
@Override
public OmsOrderDetail detail(Long orderId) {
    UmsMember member = memberService.getCurrentMember();
    OmsOrder omsOrder = orderMapper.selectByPrimaryKey(orderId);
    
    // 添加权限验证
    if (omsOrder == null || !member.getId().equals(omsOrder.getMemberId())) {
        Asserts.fail("订单不存在或无权访问！");
    }
    
    // ... 其他逻辑
}
```

### 2. 长期改进
1. 实施统一的权限验证框架
2. 使用不可预测的资源ID
3. 添加访问日志和监控
4. 定期进行安全审计

## 法律声明

本工具仅供安全研究和测试使用，使用者需要：

1. **获得明确授权** - 只能在自己拥有或获得明确授权的系统上使用
2. **遵守法律法规** - 不得用于非法入侵他人系统
3. **负责任披露** - 发现漏洞应及时通知相关方进行修复
4. **承担责任** - 使用者对自己的行为承担全部法律责任

## 联系信息

如有技术问题或安全建议，请通过以下方式联系：
- 技术讨论: 创建GitHub Issue
- 安全报告: 私信或邮件联系
- 改进建议: 提交Pull Request

## 更新日志

### v2.1 - 2024年版本
- ✅ 硬编码服务器地址：`http://8.155.35.211:8085` (前台商城系统)
- ✅ 修正API路径，直接访问前台商城系统
- ✅ 修复用户注册/登录接口使用form data格式
- ✅ 添加验证码获取功能
- ✅ 添加连接测试脚本 `test_connection.py`
- ✅ 支持命令行参数覆盖默认地址
- ✅ 优化错误处理和详细调试输出

### 快速开始
```bash
# 1. 测试连接
python3 test_connection.py

# 2. 运行简单测试
python3 simple_privilege_escalation_test.py

# 3. 运行高级扫描
python3 advanced_mall_security_scanner.py
```

---

**再次提醒：请在合法授权的环境中使用这些工具！**
