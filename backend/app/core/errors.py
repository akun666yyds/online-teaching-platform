"""统一业务异常与错误码。"""
from __future__ import annotations


class AppError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def bad_request(message: str, code: str = "BAD_REQUEST") -> AppError:
    return AppError(code, message, 400)


def unauthorized(message: str = "登录状态已失效，请重新登录") -> AppError:
    return AppError("UNAUTHORIZED", message, 401)


def forbidden(message: str = "没有操作权限") -> AppError:
    return AppError("FORBIDDEN", message, 403)


def not_found(message: str = "资源不存在") -> AppError:
    return AppError("NOT_FOUND", message, 404)


def conflict(message: str, code: str = "CONFLICT") -> AppError:
    return AppError(code, message, 409)
