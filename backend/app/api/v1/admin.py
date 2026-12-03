"""管理接口：账号列表、手动触发回收、恢复、禁用。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.response import ok
from app.core.deps import get_admin_user
from app.core.errors import not_found
from app.database import get_db
from app.models.user import User, UserStatus
from app.schemas.user import AdminReclaimResult, ApiResponse, UserOut
from app.services import auth as auth_service
from app.services.account_retention import reclaim_inactive_accounts, restore_account

router = APIRouter(prefix="/admin", tags=["管理"])


@router.get("/accounts", response_model=ApiResponse[list[UserOut]], summary="账号列表")
def list_accounts(
    status: UserStatus | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    stmt = select(User)
    if status:
        stmt = stmt.where(User.status == status)
    stmt = stmt.order_by(User.id).offset(skip).limit(limit)
    return ok([auth_service.to_user_out(user) for user in db.scalars(stmt).all()])


@router.get("/accounts/stats", response_model=ApiResponse[dict], summary="账号状态统计")
def account_stats(db: Session = Depends(get_db), admin: User = Depends(get_admin_user)):
    rows = db.execute(select(User.status, func.count(User.id)).group_by(User.status)).all()
    return ok({status.value: count for status, count in rows})


@router.post(
    "/accounts/reclaim",
    response_model=ApiResponse[AdminReclaimResult],
    summary="手动触发闲置账号回收",
)
def run_reclaim(
    idle_days: int | None = Query(default=None, ge=1, description="覆盖默认 90 天，便于测试"),
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    return ok(reclaim_inactive_accounts(db, idle_days), "回收任务执行完成")


@router.post("/accounts/{user_id}/restore", response_model=ApiResponse[UserOut], summary="恢复账号")
def restore(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    user = db.get(User, user_id)
    if not user:
        raise not_found("账号不存在")
    return ok(auth_service.to_user_out(restore_account(db, user)), "账号已恢复")


@router.post("/accounts/{user_id}/disable", response_model=ApiResponse[UserOut], summary="禁用账号")
def disable(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin_user),
):
    user = db.get(User, user_id)
    if not user:
        raise not_found("账号不存在")
    user.status = UserStatus.DISABLED
    db.add(user)
    db.commit()
    db.refresh(user)
    return ok(auth_service.to_user_out(user), "账号已禁用")
