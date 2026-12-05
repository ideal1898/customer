from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentUser, DbSession, SuperUser
from app.core.security import hash_password
from app.models import Role, User
from app.schemas import UserCreate, UserOut, UserUpdate

router = APIRouter(prefix="/users", tags=["用户管理"])


def _conflict_detail(exc: IntegrityError) -> str:
    """把唯一索引冲突翻译成可读提示，避免直接抛 500 数据库异常。"""
    message = str(getattr(exc, "orig", exc))
    if "users.email" in message or "email" in message:
        return "该邮箱已被其他用户使用，请更换邮箱或留空"
    if "users.username" in message or "ix_users_username" in message:
        return "用户名已存在"
    return "数据唯一性冲突，请检查后重试"


@router.get("", response_model=list[UserOut], summary="用户列表")
def list_users(
    db: DbSession,
    _: SuperUser,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
) -> list[User]:
    return db.query(User).order_by(User.id).offset(skip).limit(limit).all()


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED, summary="创建用户")
def create_user(payload: UserCreate, db: DbSession, _: SuperUser) -> User:
    exists = db.query(User).filter(User.username == payload.username).first()
    if exists:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="用户名已存在")
    if payload.email:
        email_taken = db.query(User).filter(User.email == payload.email).first()
        if email_taken is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该邮箱已被其他用户使用，请更换邮箱或留空",
            )

    user = User(
        username=payload.username,
        email=payload.email,
        phone=payload.phone,
        full_name=payload.full_name,
        department_id=payload.department_id,
        is_active=payload.is_active,
        hashed_password=hash_password(payload.password),
    )
    if payload.role_ids:
        user.roles = db.query(Role).filter(Role.id.in_(payload.role_ids)).all()
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:  # 并发下唯一索引兜底
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=_conflict_detail(exc)
        ) from exc
    db.refresh(user)
    return user


@router.get("/me/profile", response_model=UserOut, summary="我的信息")
def my_profile(user: CurrentUser) -> User:
    return user


@router.get("/{user_id}", response_model=UserOut, summary="用户详情")
def get_user(user_id: int, db: DbSession, _: SuperUser) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    return user


@router.patch("/{user_id}", response_model=UserOut, summary="更新用户")
def update_user(user_id: int, payload: UserUpdate, db: DbSession, _: SuperUser) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")

    data = payload.model_dump(exclude_unset=True)
    role_ids = data.pop("role_ids", None)
    password = data.pop("password", None)

    if "email" in data and data["email"]:
        email_taken = (
            db.query(User).filter(User.email == data["email"], User.id != user_id).first()
        )
        if email_taken is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="该邮箱已被其他用户使用，请更换邮箱或留空",
            )

    for key, value in data.items():
        setattr(user, key, value)
    if password:
        user.hashed_password = hash_password(password)
    if role_ids is not None:
        user.roles = db.query(Role).filter(Role.id.in_(role_ids)).all()

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=_conflict_detail(exc)
        ) from exc
    db.refresh(user)
    return user


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, summary="删除用户")
def delete_user(user_id: int, db: DbSession, _: SuperUser) -> None:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="用户不存在")
    if user.is_superuser:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="不能删除超级管理员")
    db.delete(user)
    db.commit()
