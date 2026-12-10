import asyncio

from fastapi import FastAPI
from fastapi.routing import APIRouter
from fastapi.testclient import TestClient

from backend.config.config import MAX_MULTIPART_PART_SIZE
from backend.main import UploadBodyLimitMiddleware
from backend.upload_limits import LimitedMultipartRoute

LIMIT = 6 * 1024 * 1024


def run_middleware(headers, chunks, path="/api/reviews", method="POST"):
    sent = []
    pending = list(chunks)
    downstream_called = False

    async def downstream(scope, receive, send):
        nonlocal downstream_called
        downstream_called = True
        while True:
            message = await receive()

            if message["type"] != "http.request":
                break

            if not message.get("more_body", False):
                break

        await send({"type": "http.response.start", "status": 204, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    async def receive():
        if pending:
            body = pending.pop(0)
            return {
                "type": "http.request",
                "body": body,
                "more_body": bool(pending),
            }

        return {
            "type": "http.request",
            "body": b"",
            "more_body": False,
        }

    async def send(message):
        sent.append(message)

    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "headers": headers,
    }

    middleware = UploadBodyLimitMiddleware(
        downstream,
        max_body_size=LIMIT,
        paths=frozenset({"/api/reviews", "/api/admin/photos"}),
    )

    asyncio.run(middleware(scope, receive, send))

    response_start = next(
        message for message in sent
        if message["type"] == "http.response.start"
    )
    response_body = b"".join(
        message.get("body", b"")
        for message in sent
        if message["type"] == "http.response.body"
    )

    return response_start["status"], response_body, downstream_called

def test_content_length_over_limit_returns_413_without_endpoint():
    status, body, called = run_middleware(
        headers=[(b"content-length", str(LIMIT + 1).encode())],
        chunks=[],
    )

    assert status == 413
    assert b"Request body prea mare" in body
    assert called is False

def test_invalid_content_length_returns_400_without_endpoint():
    status, body, called = run_middleware(
        headers=[(b"content-length", b"abc")],
        chunks=[b"x"],
    )

    assert status == 400
    assert b"Content-Length invalid" in body
    assert called is False

def test_duplicate_content_length_returns_400_without_endpoint():
    status, body, called = run_middleware(
        headers=[
            (b"content-length", b"1"),
            (b"content-length", b"1"),
        ],
        chunks=[b"x"],
    )

    assert status == 400
    assert called is False

def test_content_length_with_transfer_encoding_returns_400():
    status, body, called = run_middleware(
        headers=[
            (b"content-length", b"1"),
            (b"transfer-encoding", b"chunked"),
        ],
        chunks=[b"x"],
    )

    assert status == 400
    assert b"nu pot fi combinate" in body
    assert called is False

def test_small_content_length_cannot_bypass_real_body_limit():
    status, body, called = run_middleware(
        headers=[(b"content-length", b"1")],
        chunks=[b"x" * (LIMIT + 1)],
    )

    assert status == 413
    assert b"Request body prea mare" in body


def test_chunked_body_over_limit_returns_413():
    half = LIMIT // 2 + 1

    status, body, called = run_middleware(
        headers=[],
        chunks=[b"x" * half, b"x" * half],
    )

    assert status == 413
    assert b"Request body prea mare" in body

def test_small_request_passes_to_endpoint():
    status, body, called = run_middleware(
        headers=[(b"content-length", b"10")],
        chunks=[b"x" * 10],
    )

    assert status == 204
    assert called is True

def test_unprotected_path_bypasses_limit():
    status, body, called = run_middleware(
        headers=[(b"content-length", str(LIMIT + 1).encode())],
        chunks=[],
        path="/api/services",
    )

    assert status == 204
    assert called is True

def make_parser_client() -> TestClient:
    app = FastAPI()
    router = APIRouter(route_class=LimitedMultipartRoute)

    @router.post("/upload")
    async def upload():
        return {"ok": True}

    app.include_router(router)
    return TestClient(app)

def test_multipart_rejects_more_than_one_file():
    client = make_parser_client()

    response = client.post(
        "/upload",
        files=[
            ("file", ("a.png", b"abc", "image/png")),
            ("extra", ("b.png", b"def", "image/png")),
        ],
    )

    assert response.status_code == 400
    assert "Too many files" in response.text

def test_multipart_rejects_too_many_fields():
    client = make_parser_client()

    fields = {f"field_{i}": "x" for i in range(17)}

    response = client.post(
        "/upload",
        data=fields,
        files={"file": ("a.png", b"abc", "image/png")},
    )

    assert response.status_code == 400
    assert "Too many fields" in response.text

def test_multipart_rejects_oversized_text_field():
    client = make_parser_client()

    response = client.post(
        "/upload",
        data={"comment": "x" * (MAX_MULTIPART_PART_SIZE + 1)},
        files={"file": ("a.png", b"abc", "image/png")},
    )

    assert response.status_code == 400
    assert "Part exceeded maximum size" in response.text

def test_multipart_accepts_normal_upload():
    client = make_parser_client()

    response = client.post(
        "/upload",
        data={"comment": "ok"},
        files={"file": ("a.png", b"abc", "image/png")},
    )

    assert response.status_code == 200
    assert response.json() == {"ok": True}

def test_invalid_content_length_rejects_malformed_values():
    for value in (b"", b"-1", b"+5", b"5.0", b"abc"):
        status, body, called = run_middleware(
            headers=[(b"content-length", value)],
            chunks=[b"x"],
        )

        assert status == 400
        assert called is False
