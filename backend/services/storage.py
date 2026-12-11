import os
import uuid

import boto3
from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from io import BytesIO
from PIL import Image, UnidentifiedImageError
import warnings
from backend.config.config import (
    CDN_BASE_URL,
    S3_ACCESS_KEY_ID,
    S3_BUCKET_NAME,
    S3_ENDPOINT_URL,
    S3_SECRET_ACCESS_KEY,
    STORAGE_BACKEND,
)

ALLOWED_CONTENT_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


CONTENT_TYPE_BY_EXT = {
    ext : content_type 
    for content_type, ext in ALLOWED_CONTENT_TYPES.items()
    }
    

ALLOWED_FORMATS = {
        "JPEG": "jpg",
        "PNG": "png",
        "WEBP": "webp"
}

MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

def _validate_and_read(file: UploadFile) -> tuple[bytes, str, str]:
    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Tip de fisier invalid")

    content = file.file.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="Fisier prea mare")
    with warnings.catch_warnings():
        warnings.simplefilter("error", Image.DecompressionBombWarning)

        try: 
            image = Image.open(BytesIO(content))
            image_format = image.format
            image.verify()
        except (UnidentifiedImageError,
                OSError,
                Image.DecompressionBombError,
                Image.DecompressionBombWarning,):
            raise HTTPException(status_code=415,
                                detail="Fisierul nu este o imagine valida")from None
        

    if image_format not in ALLOWED_FORMATS:
        raise HTTPException(status_code=415,
                            detail="Format neacceptat")
    
    ext = ALLOWED_FORMATS[image_format]

    if ALLOWED_CONTENT_TYPES[file.content_type] != ext:
        raise HTTPException(
            status_code=415,
            detail="Continutul nu corespunde tipului declarat"
        )

    content_type = CONTENT_TYPE_BY_EXT[ext]
    filename = f"{uuid.uuid4()}.{ext}"

    return content, filename, content_type


def _s3_client():
    return boto3.client(
        "s3",
        endpoint_url=S3_ENDPOINT_URL,
        aws_access_key_id=S3_ACCESS_KEY_ID,
        aws_secret_access_key=S3_SECRET_ACCESS_KEY,
    )


def upload_public_photo(file: UploadFile) -> dict:
    content, filename, content_type = _validate_and_read(file)
    key = f"public/{filename}"

    if STORAGE_BACKEND == "local":
        os.makedirs("uploads/public", exist_ok=True)
        with open(f"uploads/public/{filename}", "wb") as buffer:
            buffer.write(content)
        return {
            "key": key,
            "url": f"/media/public/{filename}",
        }

    _s3_client().put_object(
        Bucket=S3_BUCKET_NAME,
        Key=key,
        Body=content,
        ContentType=content_type,
    )

    return {
        "key": key,
        "url": f"{CDN_BASE_URL}/{key}",
    }


def upload_private_photo(file: UploadFile) -> str:
    content, filename, content_type = _validate_and_read(file)
    key = f"private/{filename}"

    if STORAGE_BACKEND == "local":
        os.makedirs("uploads/private", exist_ok=True)
        with open(f"uploads/private/{filename}", "wb") as buffer:
            buffer.write(content)
        return key

    _s3_client().put_object(
        Bucket=S3_BUCKET_NAME,
        Key=key,
        Body=content,
        ContentType=content_type,
    )

    return key


def delete_stored_photo(storage_key: str):
    if STORAGE_BACKEND == "local":
        path = os.path.join("uploads", storage_key)
        if os.path.exists(path):
            os.remove(path)
        return

    _s3_client().delete_object(Bucket=S3_BUCKET_NAME, Key=storage_key)


def build_private_photo_response(storage_key: str):
    if STORAGE_BACKEND == "local":
        path = os.path.join("uploads", storage_key)
        if not os.path.exists(path):
            raise HTTPException(
                status_code=404,
                detail="Fotografia nu a fost gasita",
            )
        return FileResponse(path)

    obj = _s3_client().get_object(Bucket=S3_BUCKET_NAME, Key=storage_key)

    return StreamingResponse(
        obj["Body"],
        media_type=obj.get("ContentType", "image/jpeg"),
    )