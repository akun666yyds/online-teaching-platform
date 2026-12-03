"""教室聊天图片 / 语音片段上传。

图片按「文件魔数（magic bytes）」识别真实类型，不再依赖文件名扩展名——
粘贴截图、无扩展名文件、现代格式（AVIF 等）都能正确识别。
"""
from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core.errors import bad_request

UPLOAD_DIR = Path(__file__).resolve().parents[1] / "static" / "uploads"
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_AUDIO_BYTES = 10 * 1024 * 1024

AUDIO_EXT = {".webm", ".ogg", ".mp3", ".wav", ".m4a"}


def sniff_image_ext(content: bytes) -> str | None:
    """按魔数识别图片真实类型，返回标准扩展名；无法识别返回 None。"""
    if len(content) < 12:
        return None
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return ".webp"
    if content.startswith(b"BM"):
        return ".bmp"
    # AVIF / HEIC 系：ftyp box
    if content[4:8] == b"ftyp" and content[8:12] in (b"avif", b"avis", b"heic", b"heix", b"mif1"):
        return ".avif" if content[8:12] in (b"avif", b"avis") else ".heic"
    # SVG 是文本：检查开头空白后的标记
    head = content[:256].lstrip().lower()
    if head.startswith((b"<?xml", b"<svg")):
        return ".svg"
    return None


def sniff_audio_ext(content: bytes) -> str | None:
    """按魔数识别音频真实类型（兜底，扩展名优先）。"""
    if len(content) < 12:
        return None
    if content.startswith(b"\x1a\x45\xdf\xa3"):
        return ".webm"
    if content.startswith(b"OggS"):
        return ".ogg"
    if content.startswith(b"ID3") or (content[0] == 0xFF and (content[1] & 0xE0) == 0xE0):
        return ".mp3"
    if content.startswith(b"RIFF") and content[8:12] == b"WAVE":
        return ".wav"
    if content[4:8] == b"ftyp":
        return ".m4a"
    return None


async def save_classroom_file(classroom_id: int, file: UploadFile, category: str) -> str:
    """category = image / voice，返回 /static/uploads/... URL。

    图片：魔数识别优先，扩展名仅作补充校验（二者其一命中即可）。
    语音：扩展名白名单 + 魔数兜底。
    """
    filename = Path(file.filename or "")
    suffix = filename.suffix.lower()

    content = await file.read((MAX_IMAGE_BYTES if category == "image" else MAX_AUDIO_BYTES) + 1)
    limit = MAX_IMAGE_BYTES if category == "image" else MAX_AUDIO_BYTES
    if len(content) > limit:
        raise bad_request(f"文件不能超过 {limit // 1024 // 1024}MB", "FILE_TOO_LARGE")
    if not content:
        raise bad_request("文件为空", "EMPTY_FILE")

    if category == "image":
        # 魔数识别必须命中（防伪装文件）；扩展名仅用于错误提示
        ext = sniff_image_ext(content)
        if ext is None:
            raise bad_request(
                f"无法识别的图片文件类型（扩展名 {suffix or '未知'}，且内容不是 PNG/JPG/GIF/WEBP/BMP/AVIF/HEIC/SVG）",
                "INVALID_FILE_TYPE",
            )
    else:
        ext = suffix if suffix in AUDIO_EXT else None
        if ext is None:
            ext = sniff_audio_ext(content)
        if ext is None:
            raise bad_request(
                f"语音文件类型不支持：{suffix or '未知'}（支持 webm/ogg/mp3/wav/m4a）",
                "INVALID_FILE_TYPE",
            )

    folder = UPLOAD_DIR / category / f"room_{classroom_id}"
    folder.mkdir(parents=True, exist_ok=True)
    saved = f"{uuid.uuid4().hex[:16]}{ext}"
    (folder / saved).write_bytes(content)
    return f"/static/uploads/{category}/room_{classroom_id}/{saved}"
