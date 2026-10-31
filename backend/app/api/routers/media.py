from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.core.security import CurrentUser, require_roles

router = APIRouter(tags=["media"])


def image_signature_matches(content_type: str, content: bytes) -> bool:
    if content_type == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if content_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/gif":
        return content.startswith((b"GIF87a", b"GIF89a"))
    if content_type == "image/webp":
        return len(content) >= 12 and content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    return False


@router.post("/api/v1/media/upload", status_code=status.HTTP_201_CREATED)
async def upload_image(
    file: UploadFile = File(...),
    _: CurrentUser = Depends(require_roles("admin", "manager")),
):
    settings = get_settings()
    if file.content_type not in settings.allowed_image_type_set:
        raise HTTPException(status_code=415, detail="Unsupported image type")
    content = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image is too large")
    if not content:
        raise HTTPException(status_code=400, detail="Image is empty")
    if not image_signature_matches(file.content_type or "", content):
        raise HTTPException(status_code=415, detail="File content does not match the declared image type")
    extensions = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif",
    }
    extension = extensions[file.content_type]
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}{extension}"
    path = settings.upload_dir / name
    path.write_bytes(content)
    return {"url": f"/media/{name}", "filename": name, "size": len(content)}


@router.get("/media/{filename}")
def get_media(filename: str):
    settings = get_settings()
    safe_name = Path(filename).name
    path = settings.upload_dir / safe_name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Media not found")
    return FileResponse(path)
