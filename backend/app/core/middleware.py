"""请求链路追踪中间件：生成/透传 X-Request-ID。"""
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware


class RequestIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        rid = (request.headers.get("X-Request-ID") or "").strip()[:64]
        if not rid:
            rid = f"req_{uuid4().hex}"
        request.state.request_id = rid
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response
