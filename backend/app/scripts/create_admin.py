"""创建 / 重置管理员账号：python -m app.scripts.create_admin"""
from __future__ import annotations

import os

from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models.user import User, UserRole, UserStatus
from app.schemas.user import RegisterRequest
from app.services.auth import hash_password, register

uid = os.getenv("ADMIN_UID", os.getenv("ADMIN_USERNAME", "admin"))
password = os.getenv("ADMIN_PASSWORD", "Admin@123456")
email = os.getenv("ADMIN_EMAIL") or None

if len(password) < 8:
    raise SystemExit("ADMIN_PASSWORD 至少需要 8 位")

db = SessionLocal()
try:
    user = db.scalar(select(User).where(User.uid == uid))
    if user is None:
        user = register(
            db,
            RegisterRequest(uid=uid, username="管理员", password=password, email=email),
            role=UserRole.ADMIN,
        )
        print(f"[OK] 管理员已创建：{user.uid} (id={user.id})")
    else:
        user.role = UserRole.ADMIN
        user.status = UserStatus.ACTIVE
        user.password_hash = hash_password(password)
        user.token_version += 1
        db.add(user)
        db.commit()
        print(f"[OK] 管理员已重置：{user.uid} (id={user.id})")
finally:
    db.close()

print(f"[INFO] JWT_SECRET={'已配置' if settings.JWT_SECRET != 'please-change-this-secret-in-production' else '仍为默认值，生产环境请修改'}")
