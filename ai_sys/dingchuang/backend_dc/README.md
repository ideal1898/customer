# Backend — FastAPI

## 技术栈
- Python 3.12 + venv（`.venv`）
- FastAPI 0.115 + SQLAlchemy 2.0 + alembic
- MySQL 8.0（驱动 `pymysql`）
- JWT（python-jose）+ bcrypt（passlib）

## 目录
```
app/
├── main.py           应用入口 + /health
├── core/
│   ├── config.py     Settings（DB 拆字段，避免 DSN 转义问题）
│   └── security.py   bcrypt + JWT
├── db/
│   ├── session.py    engine / SessionLocal / Base / get_db
│   └── init_db.py    建表 + 种子数据 + 初始管理员
├── models/           SQLAlchemy 模型
├── schemas/          Pydantic 模型
├── services/         业务逻辑
└── api/
    ├── deps.py       get_current_user / require_superuser
    └── v1/
        ├── auth.py   登录 / 当前用户
        └── users.py  用户 CRUD
alembic/              数据库迁移
```

## 配置
所有配置统一放在 `/home/ubuntu/sysconfig/qiyuan_sys_erp/.env`，后端通过 `APP_CONFIG_FILE` 指向该文件（systemd 的 EnvironmentFile 已设置）。

## 常用命令
```bash
cd /home/ubuntu/apps/qiyuan_sys_erp/backend/qiyuan_sys_erp

# 启动（开发）
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# 生产启动（由 systemd 管理，不要手工执行）
sudo systemctl restart app-api

# 初始化数据库（建表 + 种子 + admin）
.venv/bin/python -m app.db.init_db

# 迁移
.venv/bin/alembic revision --autogenerate -m "描述"
.venv/bin/alembic upgrade head
```

## systemd
```bash
sudo systemctl status app-api
sudo systemctl restart app-api
sudo journalctl -u app-api -f
```

## 文档
- Swagger: http://127.0.0.1:6910/docs
- 健康检查: http://127.0.0.1:6910/health
