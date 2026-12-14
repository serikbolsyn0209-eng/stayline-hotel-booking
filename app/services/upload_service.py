from pathlib import Path
import secrets

from fastapi import HTTPException, UploadFile, status

from app.config import ALLOWED_IMAGE_EXTENSIONS, MAX_UPLOAD_SIZE_BYTES, UPLOAD_DIR


async def save_room_image(file: UploadFile) -> str:
    """Validate and save uploaded image into app/static/uploads/, returning its public URL."""
    if not file.filename:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Файл изображения не выбран.",
        )

    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Неподдерживаемый формат файла ({ext}). Разрешены: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}.",
        )

    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Размер файла превышает максимально допустимые 5 МБ.",
        )

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = f"room_{secrets.token_hex(8)}{ext}"
    dest = UPLOAD_DIR / safe_name
    dest.write_bytes(content)
    return f"/static/uploads/{safe_name}"
