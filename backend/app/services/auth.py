"""注册 / 登录 / 刷新 / 改密的业务逻辑。"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.core.errors import AppError, bad_request, conflict
from app.core.security import (
    ACCESS,
    REFRESH,
    create_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.models.user import User, UserRole, UserStatus
from app.schemas.user import ChangePasswordRequest, LoginRequest, RegisterRequest, UserOut
from app.services.account_retention import days_until_reclaim, touch_activity

# UID 不存在时也做一次哈希校验，避免通过响应耗时枚举账号
_DUMMY_HASH = hash_password("dummy-password-for-timing-equalization")


def to_user_out(user: User) -> UserOut:
    data = UserOut.model_validate(user)
    data.days_until_reclaim = days_until_reclaim(user)
    return data


def _issue_tokens(user: User) -> dict:
    return {
        "access_token": create_token(user.id, user.token_version, ACCESS),
        "refresh_token": create_token(user.id, user.token_version, REFRESH),
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


def register(db: Session, payload: RegisterRequest, role: UserRole | None = None) -> User:
    uid = payload.uid.strip()
    username = (payload.username or uid).strip()
    email = payload.email.strip().lower() if payload.email else None
    final_role = role or payload.role

    exists = db.scalar(select(User).where(or_(User.uid == uid, User.email == email if email else False)))
    if exists:
        if exists.uid == uid:
            raise conflict("该 UID 已被注册", "UID_TAKEN")
        raise conflict("该邮箱已被注册", "EMAIL_TAKEN")

    user = User(
        uid=uid,
        username=username,
        email=email,
        job=payload.job,
        password_hash=hash_password(payload.password),
        role=final_role,
        status=UserStatus.ACTIVE,
        last_active_at=datetime.now(),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict("UID 或邮箱已被注册", "ALREADY_EXISTS") from exc
    db.refresh(user)
    return user


def authenticate(db: Session, payload: LoginRequest) -> dict:
    user = db.scalar(select(User).where(User.uid == payload.uid.strip()))
    if not user:
        verify_password(payload.password, _DUMMY_HASH)
        raise AppError("INVALID_CREDENTIALS", "UID 或密码错误", 401)

    if user.locked_until and user.locked_until > datetime.now():
        remaining = int((user.locked_until - datetime.now()).total_seconds() // 60) + 1
        raise AppError("ACCOUNT_LOCKED", f"尝试次数过多，请 {remaining} 分钟后再试", 423)

    if user.status == UserStatus.RECLAIMED:
        raise AppError("ACCOUNT_RECLAIMED", "账号因长期未使用已被回收，请联系管理员恢复", 410)
    if user.status == UserStatus.DISABLED:
        raise AppError("ACCOUNT_DISABLED", "账号已被禁用", 403)

    if not verify_password(payload.password, user.password_hash):
        user.failed_attempts += 1
        if user.failed_attempts >= settings.MAX_FAILED_LOGIN:
            user.locked_until = datetime.now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            user.failed_attempts = 0
        db.add(user)
        db.commit()
        raise AppError("INVALID_CREDENTIALS", "UID 或密码错误", 401)

    user.failed_attempts = 0
    user.locked_until = None
    user.last_active_at = datetime.now()
    db.add(user)
    db.commit()
    return _issue_tokens(user)


def refresh_tokens(db: Session, refresh_token: str) -> dict:
    try:
        payload = decode_token(refresh_token, REFRESH)
    except ValueError as exc:
        raise unauthorized_from_token(str(exc)) from exc

    user = db.get(User, int(payload["sub"]))
    if not user or user.status != UserStatus.ACTIVE or user.token_version != payload["ver"]:
        raise AppError("UNAUTHORIZED", "登录状态已失效，请重新登录", 401)
    touch_activity(db, user)
    return _issue_tokens(user)


def change_password(
    db: Session, payload: ChangePasswordRequest, current_user: User | None = None
) -> None:
    """携带 Bearer Token 时改当前账号；否则用「UID + 原密码」自助改密。"""
    if current_user is not None:
        # get_optional_user 使用的是另一个数据库会话，必须在本会话里重新加载
        user = db.get(User, current_user.id)
        if user is None:
            raise AppError("UNAUTHORIZED", "登录状态已失效，请重新登录", 401)
    else:
        if not payload.uid:
            raise bad_request("请提供 UID")
        user = db.scalar(select(User).where(User.uid == payload.uid.strip()))
        if not user:
            verify_password(payload.old_password, _DUMMY_HASH)
            raise AppError("INVALID_CREDENTIALS", "UID 或原密码错误", 401)

    if user.status != UserStatus.ACTIVE:
        raise AppError("ACCOUNT_NOT_ACTIVE", "当前账号状态不允许修改密码", 403)
    if not verify_password(payload.old_password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "原密码错误", 401)
    if verify_password(payload.new_password, user.password_hash):
        raise bad_request("新密码不能与原密码相同", "PASSWORD_UNCHANGED")

    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1  # 使所有旧 token 立即失效
    user.failed_attempts = 0
    user.locked_until = None
    user.last_active_at = datetime.now()
    db.add(user)
    db.commit()


def unauthorized_from_token(reason: str) -> AppError:
    message = "登录已过期，请重新登录" if reason == "TOKEN_EXPIRED" else "登录状态无效，请重新登录"
    return AppError("UNAUTHORIZED", message, 401)
