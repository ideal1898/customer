import os
from functools import lru_cache
from typing import List

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 系统配置统一放在 /home/ubuntu/sysconfig/dingchuang/.env，所有服务共用这一份。
# 可用环境变量 APP_CONFIG_FILE 覆盖，便于容器/多环境部署。
DEFAULT_CONFIG_FILE = "/home/ubuntu/sysconfig/dingchuang/.env"
CONFIG_FILE = os.getenv("APP_CONFIG_FILE", DEFAULT_CONFIG_FILE)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=CONFIG_FILE, env_file_encoding="utf-8", extra="ignore"
    )

    APP_NAME: str = "鼎创店铺信息系统"
    APP_ENV: str = "production"
    API_V1_PREFIX: str = "/api/v1"
    DEBUG: bool = False

    # --- 数据库：拆成独立字段，避免密码含 @ : / 等字符时 DSN 解析错位 ---
    # 敏感项无默认值，必须从外置 .env 读取；缺失时启动即报错，禁止弱默认入库。
    DB_HOST: str = "127.0.0.1"
    DB_PORT: int = 3306
    DB_USER: str = "app_user"
    DB_PASSWORD: str = Field(...)
    DB_NAME: str = "app_db"

    # --- 服务监听 ---
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    FRONTEND_DEV_PORT: int = 5173
    FRONTEND_PREVIEW_PORT: int = 4173

    # --- 安全：密钥/初始密码无默认值，只从外置 .env 读取 ---
    SECRET_KEY: str = Field(...)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 12
    INITIAL_ADMIN_USERNAME: str = "admin"
    INITIAL_ADMIN_PASSWORD: str = Field(...)

    # --- 浏览器插件（紫鸟 BSR 链接采集）---
    # 主用方式：插件用 ERP 账号登录换 token（Authorization: Bearer）。
    # 插件是长期在线的客户端，ERP 默认 12 小时的登录态对插件太短，
    # 这里单独给插件签一个长效 token，默认 30 天。
    BSR_PLUGIN_TOKEN_DAYS: int = 30

    # 备用方式：固定密钥，插件端放在 X-Api-Key 头里提交；只配在服务器 .env。
    # 留空表示关闭该备用入口，不影响账号登录。
    BSR_PLUGIN_KEY: str = ""

    # --- 紫鸟浏览器开放平台（源数据同步）---
    ZINIAO_API_BASE_URL: str = "https://sbappstoreapi.ziniao.com/openapi-router"
    ZINIAO_API_KEY: str = ""
    ZINIAO_COMPANY_ID: str = ""
    ZINIAO_TIMEOUT: int = 30

    # --- CORS ---
    CORS_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]

    # --- 文件上传：请款申请单附件等，落磁盘不对外直链 ---
    UPLOAD_DIR: str = "/home/ubuntu/app_data/dingchuang/uploads"

    # --- 新品项目图片：独立于前端静态目录，避免部署时被 rsync --delete 清理 ---
    NEW_PRODUCT_FILE_ROOT: str = "/home/ubuntu/sys_dingchuang_files"

    # --- 企业微信自建应用（通讯录同步 + 请款申请单通知）---
    # 密钥只写在服务器 .env，禁止入库
    WECOM_CORP_ID: str = ""
    WECOM_SECRET: str = ""
    WECOM_AGENT_ID: int = 0
    WECOM_SCOPE_DEPT_ID: int = 0
    WECOM_API_BASE: str = "https://qyapi.weixin.qq.com"
    WECOM_TIMEOUT: int = 5
    WECOM_NOTIFY_ENABLED: bool = True
    # 前端站点对外地址（不带尾斜杠），用于免登回调 redirect_uri 与卡片链接
    WECOM_WEB_BASE_URL: str = ""
    # 企微原生审批（请款申请单直连）：模板ID/回调Token/AESKey 只写服务器 .env，禁止入库
    WECOM_APPROVAL_ENABLED: bool = False
    WECOM_APPROVAL_TEMPLATE_ID: str = ""
    WECOM_APPROVAL_TOKEN: str = ""
    WECOM_APPROVAL_AES_KEY: str = ""

    # --- 日志 ---
    LOG_LEVEL: str = "INFO"

    @computed_field  # type: ignore[attr-defined]
    @property
    def SQLALCHEMY_DATABASE_URI(self) -> str:
        from urllib.parse import quote_plus

        pwd = quote_plus(self.DB_PASSWORD)
        return (
            f"mysql+pymysql://{self.DB_USER}:{pwd}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
            "?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
