from io import BytesIO
from fastapi import HTTPException, UploadFile
from PIL import Image
import pytest
from uuid import UUID

from backend.services.storage import MAX_FILE_SIZE, _validate_and_read

def image_bytes(fmt: str, size: tuple[int, int] = (16, 16)) ->bytes:
    buffer = BytesIO()
    Image.new("RGB", size, "red").save(buffer, format = fmt)
    return buffer.getvalue()

def make_upload(data: bytes, content_type: str) -> UploadFile:
    return UploadFile(
        file=BytesIO(data),
        filename="client-file",
        headers={"content-type": content_type},
    )
@pytest.mark.parametrize(
    ("fmt", "declared_type", "ext"),
    [
    ("JPEG", "image/jpeg", "jpg"),
    ("PNG", "image/png", "png"),
    ("WEBP", "image/webp", "webp"),
    ],
)

def test_valid_image_returns_canonical_metadata(fmt, declared_type, ext):
    content = image_bytes(fmt)

    stored_content, filename, content_type = _validate_and_read(
        make_upload(content, declared_type)
    )

    assert stored_content == content
    assert content_type == declared_type
    assert filename.endswith(f".{ext}")
    assert "client-file" not in filename

    stored_uuid = filename.removesuffix(f".{ext}")
    assert str(UUID(stored_uuid)) == stored_uuid

def test_real_format_must_match_declarated_content_type():
    with pytest.raises(HTTPException) as exc:
        _validate_and_read(make_upload(image_bytes("PNG"), "image/jpeg"))

    assert exc.value.status_code == 415
    assert exc.value.detail == "Continutul nu corespunde tipului declarat"

def test_unallowed_content_type_is_rejected():
    with pytest.raises(HTTPException) as exc:
        _validate_and_read(make_upload(image_bytes("PNG"), "image/gif"))

    assert exc.value.status_code == 415
    assert exc.value.detail == "Tip de fisier invalid"

def test_file_over_size_limit_is_rejected():
    with pytest.raises(HTTPException) as exc:
        _validate_and_read(
            make_upload(b"x" * (MAX_FILE_SIZE + 1), "image/jpeg")
        )
    assert exc.value.status_code == 413

def test_decompression_bomb_id_rejected(monkeypatch):
    payload = image_bytes("PNG", size=(20, 20))
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    with pytest.raises(HTTPException) as exc:
        _validate_and_read(make_upload(payload, "image/png"))

    assert exc.value.status_code == 415

def test_text_disguised_as_image_is_rejected():
    with pytest.raises(HTTPException) as exc:
        _validate_and_read(make_upload(b"not an image", "image/png"))

    assert exc.value.status_code == 415
