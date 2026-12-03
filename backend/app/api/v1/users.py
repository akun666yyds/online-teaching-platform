"""当前用户资料接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.response import ok
from app.core.deps import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.user import ApiResponse, ProfileUpdateRequest, UserOut
from app.services import auth as auth_service
from app.services import profile as profile_service

router = APIRouter(prefix="/users", tags=["个人资料"])


@router.patch("/me", response_model=ApiResponse[UserOut], summary="编辑个人资料")
def update_profile(
    payload: ProfileUpdateRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    updated = profile_service.update_profile(db, user, payload)
    return ok(auth_service.to_user_out(updated), "资料已保存")


@router.post("/me/avatar", response_model=ApiResponse[dict], summary="上传头像")
async def upload_avatar(
    file: UploadFile = File(..., description="png / jpg / jpeg / gif / webp，最大 2MB"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    url = await profile_service.save_avatar(user.id, file)
    user.avatar = url
    db.add(user)
    db.commit()
    return ok({"url": url}, "头像已上传")
