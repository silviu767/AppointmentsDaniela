from slowapi import Limiter
from slowapi.util import get_remote_address
from backend.config.config import REDIS_URL

limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=REDIS_URL,
    default_limits=["120/minute"],
    headers_enabled=True,
    in_memory_fallback_enabled=True,
    swallow_errors=True,
)
