"""账号接口：注册、登录、刷新、当前用户、改密、登出。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.response import ok
from app.core.deps import get_current_user, get_optional_user
from app.database import get_db
from app.models.user import User
from app.schemas.user import (
    ApiResponse,
    ChangePasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["账号"])


@router.post("/register", response_model=ApiResponse[UserOut], summary="注册新账号")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    user = auth_service.register(db, payload)
    return ok(auth_service.to_user_out(user), "注册成功")


@router.post("/login", response_model=ApiResponse[TokenResponse], summary="账号密码登录")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    return ok(auth_service.authenticate(db, payload), "登录成功")


@router.post("/refresh", response_model=ApiResponse[TokenResponse], summary="刷新令牌")
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)):
    return ok(auth_service.refresh_tokens(db, payload.refresh_token), "刷新成功")


@router.get("/me", response_model=ApiResponse[UserOut], summary="当前用户信息")
def me(user: User = Depends(get_current_user)):
    return ok(auth_service.to_user_out(user))


@router.post("/change-password", response_model=ApiResponse[dict], summary="修改密码")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    auth_service.change_password(db, payload, current_user)
    return ok({"relogin_required": True}, "密码修改成功，请重新登录")


@router.post("/logout", response_model=ApiResponse[dict], summary="登出（吊销全部令牌）")
def logout(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    user.token_version += 1
    db.add(user)
    db.commit()
    return ok({}, "已退出登录")
