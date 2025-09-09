// 初始化脚本：在 admin 库创建用户 newUser，授予 accesslog 数据库读写权限
// 注意：此脚本在容器首次启动且数据目录为空时自动执行

db = db.getSiblingDB('admin');

db.createUser({
  user: 'newUser',
  pwd: 'newPassword',
  roles: [
    { role: 'readWrite', db: 'accesslog' }
  ]
});


