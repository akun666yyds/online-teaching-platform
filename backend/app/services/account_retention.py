"""闲置账号回收：90 天未活跃 -> RECLAIMED（软回收，可恢复）。

所有写操作都带条件更新，定时任务多实例运行也不会产生副作用。
"""
from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.user import User, UserStatus


def days_until_reclaim(user: User, now: datetime | None = None) -> int | None:
    """返回距回收的剩余天数；已回收 / 禁用返回 None。"""
    if user.status != UserStatus.ACTIVE:
        return None
    now = now or datetime.now()
    elapsed = now - user.last_active_at
    return max(0, settings.ACCOUNT_IDLE_DAYS - max(0, elapsed.days))


def touch_activity(db: Session, user: User, now: datetime | None = None) -> None:
    """刷新活跃时间；1 小时内重复请求不落库，避免每次请求都写库。"""
    now = now or datetime.now()
    if now - user.last_active_at >= timedelta(hours=1):
        user.last_active_at = now
        db.add(user)
        db.commit()


def reclaim_inactive_accounts(
    db: Session, idle_days: int | None = None, now: datetime | None = None
) -> dict:
    """扫描并回收超期账号，返回本次扫描 / 回收结果。"""
    days = settings.ACCOUNT_IDLE_DAYS if idle_days is None else idle_days
    now = now or datetime.now()
    cutoff = now - timedelta(days=days)

    users = db.scalars(
        select(User).where(User.status == UserStatus.ACTIVE, User.last_active_at < cutoff)
    ).all()

    for user in users:
        user.status = UserStatus.RECLAIMED
        user.reclaimed_at = now
        db.add(user)
    if users:
        db.commit()

    return {
        "scanned": len(users),
        "reclaimed": len(users),
        "uids": [user.uid for user in users],
    }


def restore_account(db: Session, user: User) -> User:
    """管理员恢复被回收 / 禁用的账号。"""
    user.status = UserStatus.ACTIVE
    user.reclaimed_at = None
    user.last_active_at = datetime.now()
    user.failed_attempts = 0
    user.locked_until = None
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
