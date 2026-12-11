from slowapi import Limiter
from slowapi.util import get_remote_address
from backend.config.config import REDIS_URL
from fastapi import Request
import hashlib

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=REDIS_URL,
    default_limits=["120/minute"],
    headers_enabled=False,
    in_memory_fallback_enabled=True,
    swallow_errors=True,
)

def user_or_ip(request:Request) -> str:
    user = getattr(request.state, "user", None)

    if user is not None:
        return f"user:{user.user_id}"

    return f"ip:{get_remote_address(request)}"

user_limiter = Limiter(
    key_func=user_or_ip,
    storage_uri=REDIS_URL,
    headers_enabled=False,
    in_memory_fallback_enabled=True,
    swallow_errors=True,
)

def email_key(normalized_email: str) ->str:
    digest = hashlib.sha256(normalized_email.strip().lower().encode()).hexdigest()
    return f"email:{digest}"