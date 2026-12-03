from fastapi import APIRouter

from app.api.v1 import admin, auth, classrooms, users

router = APIRouter()
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(classrooms.router)
router.include_router(admin.router)

__all__ = ["router"]
