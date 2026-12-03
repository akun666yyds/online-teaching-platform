"""鉴权依赖：当前用户、管理员、活跃时间刷新。"""
from __future__ import annotations

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import forbidden, unauthorized
from app.core.security import ACCESS, decode_token
from app.database import get_db
from app.models.user import User, UserRole, UserStatus
from app.services.account_retention import touch_activity
from app.services.auth import unauthorized_from_token

bearer_scheme = HTTPBearer(auto_error=False, description="Bearer access_token")


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise unauthorized("请先登录")
    try:
        payload = decode_token(credentials.credentials, ACCESS)
    except ValueError as exc:
        raise unauthorized_from_token(str(exc)) from exc

    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise unauthorized()
    if user.status != UserStatus.ACTIVE:
        raise unauthorized("账号状态异常，请联系管理员")
    if user.token_version != payload["ver"]:
        raise unauthorized("密码已变更，请重新登录")

    touch_activity(db, user)
    return user


def get_optional_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> User | None:
    """登录页等场景：有 token 就解析，没有或失效则静默返回 None。"""
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    try:
        payload = decode_token(authorization.split(" ", 1)[1].strip(), ACCESS)
        user = db.get(User, int(payload["sub"]))
        if user and user.status == UserStatus.ACTIVE and user.token_version == payload["ver"]:
            return user
    except (ValueError, TypeError):
        pass
    return None


def get_admin_user(user: User = Depends(get_current_user)) -> User:
    if user.role != UserRole.ADMIN:
        raise forbidden("需要管理员权限")
    return user
