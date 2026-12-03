"""个人资料编辑与头像存储。"""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import bad_request, conflict
from app.models.user import User
from app.schemas.user import ProfileUpdateRequest

AVATAR_DIR = Path(__file__).resolve().parents[1] / "static" / "avatars"
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
MAX_AVATAR_BYTES = 2 * 1024 * 1024


def update_profile(db: Session, user: User, payload: ProfileUpdateRequest) -> User:
    """仅更新请求中显式传入的字段。"""
    data = payload.model_dump(exclude_unset=True)

    # username 只是展示名，允许重名；UID 才是唯一登录凭证且不可修改
    if "email" in data and data["email"] and data["email"] != user.email:
        exists = db.scalar(select(User).where(User.email == data["email"]))
        if exists and exists.id != user.id:
            raise conflict("该邮箱已被注册", "EMAIL_TAKEN")

    for field, value in data.items():
        setattr(user, field, value)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise conflict("用户名或邮箱已被占用", "ALREADY_EXISTS") from exc
    db.refresh(user)
    return user


async def save_avatar(user_id: int, upload: UploadFile) -> str:
    """保存头像文件，返回可供前端访问的静态 URL。"""
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise bad_request("头像仅支持 png / jpg / jpeg / gif / webp", "INVALID_IMAGE_TYPE")

    content = await upload.read(MAX_AVATAR_BYTES + 1)
    if len(content) > MAX_AVATAR_BYTES:
        raise bad_request("头像不能超过 2MB", "IMAGE_TOO_LARGE")
    if not content:
        raise bad_request("头像文件为空", "EMPTY_IMAGE")

    AVATAR_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"u{user_id}_{uuid.uuid4().hex[:10]}{suffix}"
    target = AVATAR_DIR / filename
    target.write_bytes(content)
    return f"/static/avatars/{filename}"
