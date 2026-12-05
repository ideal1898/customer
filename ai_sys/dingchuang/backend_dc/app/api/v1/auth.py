from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import RedirectResponse

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.services import wecom_oauth
from app.schemas import ChangePasswordRequest, LoginRequest, Token, UserOut

router = APIRouter(prefix="/auth", tags=["认证"])


@router.post("/login", response_model=Token, summary="登录")
def login(payload: LoginRequest, db: DbSession) -> Token:
    user = db.query(User).filter(User.username == payload.username).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="用户名或密码错误"
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="账号已被禁用")

    token = create_access_token(str(user.id))
    return Token(
        access_token=token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.get("/me", response_model=UserOut, summary="当前登录用户")
def read_me(user: CurrentUser) -> User:
    return user


@router.post("/change-password", summary="修改当前用户密码")
def change_password(payload: ChangePasswordRequest, db: DbSession, user: CurrentUser) -> dict:
    if not verify_password(payload.old_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="当前密码不正确"
        )
    if payload.old_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="新密码不能与当前密码相同"
        )

    user.hashed_password = hash_password(payload.new_password)
    db.add(user)
    db.commit()
    return {"detail": "密码修改成功"}

@router.get("/wecom/login", summary="企业微信免登入口")
def wecom_login(redirect: str = "/dashboard"):
    """构造企微 OAuth 授权链接并 302；在企微内点击后静默授权回跳。"""
    if not settings.WECOM_NOTIFY_ENABLED:
        raise HTTPException(status_code=503, detail="企业微信对接未启用")
    return RedirectResponse(url=wecom_oauth.authorize_url(redirect), status_code=302)


@router.get("/wecom/callback", summary="企业微信免登回调")
def wecom_callback(request: Request, db: DbSession):
    """code 换 userid → 映射 ERP 用户 → 签 JWT → 302 回前端落地页。"""
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    if not code or not state:
        raise HTTPException(status_code=400, detail="缺少 code 或 state")

    user = wecom_oauth.resolve_code(db, code, state)
    payload = wecom_oauth._verify(state)
    token = wecom_oauth.issue_token(user)
    landing = wecom_oauth.callback_landing_url(token, payload.get("r"))
    return RedirectResponse(url=landing, status_code=302)


@router.get("/wecom/config", summary="前端免登可用性探测")
def wecom_login_config() -> dict:
    return {"enabled": settings.WECOM_NOTIFY_ENABLED, "configured": bool(settings.WECOM_CORP_ID)}

