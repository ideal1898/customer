import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models import User
from app.core.security import decode_access_token

bearer_scheme = HTTPBearer(auto_error=False)

DbSession = Annotated[Session, Depends(get_db)]


def user_from_token(db: Session, token: str) -> User:
    """把 JWT 换成用户；无效、过期、被禁用都抛 401/403。"""
    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效或已过期的凭证",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已被禁用")
    return user


def get_current_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未提供认证信息",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_from_token(db, credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_superuser(user: CurrentUser) -> User:
    if not user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要超级管理员权限")
    return user


SuperUser = Annotated[User, Depends(require_superuser)]


def verify_plugin_key(
    x_api_key: Annotated[str | None, Header(alias="X-Api-Key")] = None,
) -> str:
    """浏览器插件固定密钥校验（备用通道）。

    插件正常走账号登录，这里留给脚本/命令行兜底；.env 没配
    BSR_PLUGIN_KEY 就视为该通道关闭。
    """
    expected = (settings.BSR_PLUGIN_KEY or "").strip()
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="服务端未配置插件密钥 BSR_PLUGIN_KEY",
        )
    if not x_api_key or not secrets.compare_digest(x_api_key.strip(), expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="插件密钥无效",
        )
    return "plugin"


PluginAuth = Annotated[str, Depends(verify_plugin_key)]


def resolve_ingest_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    x_api_key: Annotated[str | None, Header(alias="X-Api-Key")] = None,
) -> User | None:
    """插件入队鉴权：优先账号 token，其次固定密钥。

    返回登录用户；走固定密钥时返回 None（身份未知，靠 payload 里的
    collected_by 记一笔）。两种都不成立才 401。
    """
    if credentials is not None:
        return user_from_token(db, credentials.credentials)

    expected = (settings.BSR_PLUGIN_KEY or "").strip()
    if x_api_key and expected and secrets.compare_digest(x_api_key.strip(), expected):
        return None

    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录：请在插件里用 ERP 账号登录后再采集",
            headers={"WWW-Authenticate": "Bearer"},
        )
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="登录已过期或凭证无效，请重新登录",
        headers={"WWW-Authenticate": "Bearer"},
    )


IngestUser = Annotated[User | None, Depends(resolve_ingest_user)]

def require_permission(code: str):
    """生成接口级权限依赖：用户任一角色含该权限码即放行，超管始终放行。

    用法：_: None = Depends(require_permission("ziniao:device:view"))
    """

    def check(user: CurrentUser) -> User:
        if user.is_superuser:
            return user
        codes = {p.code for role in user.roles for p in role.permissions}
        if code not in codes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"无权限：{code}",
            )
        return user

    return check
