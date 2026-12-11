import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.config.config import (
    FRONTEND_URL,
    MAX_UPLOAD_REQUEST_SIZE,
    UPLOAD_LIMITED_PATHS,
)
from backend.limiter import limiter
from backend.routers.admin import router as admin_router
from backend.routers.appointments import router as appointments_router
from backend.routers.photos import router as photos_router
from backend.routers.reviews import router as review_router
from backend.routers.services import router as services_router
from backend.routers.slots import router as slots_router
from backend.routers.users import router as users_router


class _RequestBodyTooLarge(Exception):
    pass


class UploadBodyLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        *,
        max_body_size: int,
        paths: frozenset[str],
    ) -> None:
        self.app = app
        self.max_body_size = max_body_size
        self.paths = paths

    async def __call__(
        self,
        scope: Scope,
        receive: Receive,
        send: Send,
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        if path != "/":
            path = path.rstrip("/")

        if scope.get("method") != "POST" or path not in self.paths:
            await self.app(scope, receive, send)
            return

        async def reject(status_code: int, detail: str) -> None:
            response = JSONResponse(
                content={"detail": detail},
                status_code=status_code,
                headers={"Connection": "close"},
            )
            await response(scope, receive, send)

        headers = scope.get("headers", [])

        content_lengths = [
            value
            for name, value in headers
            if name.lower() == b"content-length"
        ]
        transfer_encodings = [
            value
            for name, value in headers
            if name.lower() == b"transfer-encoding"
        ]

        if len(content_lengths) > 1:
            await reject(400, "Content-Length duplicat")
            return

        if content_lengths and transfer_encodings:
            await reject(
                400,
                "Content-Length si Transfer-Encoding nu pot fi combinate",
            )
            return

        if content_lengths:
            raw_length = content_lengths[0].strip()

            if not raw_length.isdigit():
                await reject(400, "Content-Length invalid")
                return

            try:
                content_length = int(raw_length)
            except ValueError:
                await reject(400, "Content-Length invalid")
                return

            if content_length > self.max_body_size:
                await reject(413, "Request body prea mare")
                return

        received = 0

        async def limited_receive() -> Message:
            nonlocal received

            message = await receive()

            if message["type"] == "http.request":
                received += len(message.get("body", b""))

                if received > self.max_body_size:
                    raise _RequestBodyTooLarge

            return message

        try:
            await self.app(scope, limited_receive, send)
        except _RequestBodyTooLarge:
            await reject(413, "Request body prea mare")


app = FastAPI(title="Programari Salon Daniela")

os.makedirs("uploads/public", exist_ok=True)
os.makedirs("uploads/private", exist_ok=True)

app.mount(
    "/media/public",
    StaticFiles(directory="uploads/public"),
    name="public_media",
)

app.state.limiter = limiter
app.add_exception_handler(
    RateLimitExceeded,
    _rate_limit_exceeded_handler,
)

app.add_middleware(SlowAPIMiddleware)

app.add_middleware(
    UploadBodyLimitMiddleware,
    max_body_size=MAX_UPLOAD_REQUEST_SIZE,
    paths=UPLOAD_LIMITED_PATHS,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_URL],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Retry-After"],
)

app.include_router(slots_router)
app.include_router(services_router)
app.include_router(users_router)
app.include_router(appointments_router)
app.include_router(admin_router)
app.include_router(photos_router)
app.include_router(review_router)
