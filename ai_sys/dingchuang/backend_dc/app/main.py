import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import RequestContextMiddleware, register_exception_handlers

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "启动完成 | 应用=%s | 库=%s | API=%s",
        settings.APP_NAME,
        settings.DB_NAME,
        settings.API_V1_PREFIX,
    )
    print(f"[startup] {settings.APP_NAME} ready on {settings.API_V1_PREFIX}", flush=True)
    sys.stdout.flush()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    description="基于 FastAPI + Vue3 + Element Plus + MySQL 的后台管理系统",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    # 浏览器扩展的请求来源是 chrome-extension://<扩展ID>，ID 在每台机器上
    # 可能不同（紫鸟打包后会变），没法写死进白名单，用正则放行扩展协议。
    allow_origin_regex=r"chrome-extension://[a-z0-9]+",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 后添加的中间件在外层：跟踪号能覆盖到 CORS 与异常处理器产出的响应
app.add_middleware(RequestContextMiddleware)

# 统一异常处理：结构化错误体 + 完整堆栈日志
register_exception_handlers(app)

app.include_router(api_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["系统"], summary="健康检查")
def health() -> dict:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "env": settings.APP_ENV,
        "version": app.version,
        "debug": settings.DEBUG,
    }
