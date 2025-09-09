# Mall Gateway 网关配置说明

## 🚀 服务架构

```
前端应用 → API Gateway (8090) → 后端服务
                ↓
        路由规则：
        /admin/**  → mall-admin (8080)
        /app/**    → mall-portal (8085)
        /search/** → mall-search (8081)
```

## 📱 前端配置修改

### 后台管理系统 (mall-admin-web)
- **开发环境**: `http://localhost:8090/admin`
- **API调用示例**: 
  - 原来: `http://localhost:8080/admin/login`
  - 现在: `http://localhost:8090/admin/admin/login`
  - 网关路由后: `mall-admin:8080/admin/login`

### 前台商城系统 (mall-app-web)  
- **开发环境**: `http://localhost:8090/app`
- **API调用示例**:
  - 原来: `http://localhost:8085/sso/login`
  - 现在: `http://localhost:8090/app/sso/login`
  - 网关路由后: `mall-portal:8085/sso/login`

## 🔧 网关功能

### 基础功能
- ✅ 请求路由和负载均衡
- ✅ CORS跨域支持
- ✅ 统一入口管理
- ✅ 监控端点 (`/actuator`)

### 待扩展功能
- ⏳ JWT认证统一验证
- ⏳ 请求限流和熔断
- ⏳ 请求日志和监控
- ⏳ API版本管理

## 🏃‍♂️ 启动顺序

1. **启动后端服务**:
   ```bash
   # 启动数据库、Redis等基础服务
   docker-compose -f document/docker/docker-compose-env.yml up -d
   
   # 启动后端应用服务
   java -jar mall-admin/target/mall-admin-1.0-SNAPSHOT.jar
   java -jar mall-portal/target/mall-portal-1.0-SNAPSHOT.jar  
   java -jar mall-search/target/mall-search-1.0-SNAPSHOT.jar
   ```

2. **启动网关服务**:
   ```bash
   java -jar mall-gateway/target/mall-gateway-1.0-SNAPSHOT.jar
   ```

3. **启动前端应用**:
   ```bash
   # 后台管理系统
   cd mall-admin-web-master && npm run dev
   
   # 前台商城系统 (使用HBuilderX或uni-app开发工具)
   ```

## 🌐 访问地址

- **网关服务**: http://localhost:8090
- **网关监控**: http://localhost:8090/actuator/gateway/routes
- **后台管理**: http://localhost:3000 (前端开发服务器)
- **前台商城**: 通过uni-app开发工具访问

## 🔍 调试建议

1. **检查网关路由**: 访问 `http://localhost:8090/actuator/gateway/routes`
2. **检查服务状态**: 访问 `http://localhost:8090/actuator/health`
3. **查看网关日志**: 检查控制台输出的路由匹配信息
4. **测试API调用**: 使用Postman测试各个路由是否正常工作
