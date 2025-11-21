import json
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
import redis.asyncio as redis
from app.config import settings

class IdempotencyMiddleware(BaseHTTPMiddleware):
    def __init__(self, app):
        super().__init__(app)
        self.redis = redis.from_url(settings.REDIS_URL, decode_responses=True)
        self.expiry = 60 * 60 * 24  # 24 hours

    async def dispatch(self, request: Request, call_next):
        idempotency_key = request.headers.get("Idempotency-Key")

        if not idempotency_key:
            return await call_next(request)

        # 1. Check if key exists (Cached Response)
        cached_response = await self.redis.get(f"idempotency:{idempotency_key}")
        if cached_response:
            data = json.loads(cached_response)
            return JSONResponse(content=data, status_code=200)

        # 2. Acquire Lock (Prevent concurrent processing)
        lock_key = f"lock:{idempotency_key}"
        is_locked = await self.redis.set(lock_key, "locked", nx=True, ex=30) # 30s lock timeout
        
        if not is_locked:
            return JSONResponse(
                content={"detail": "Request currently being processed"},
                status_code=409
            )

        try:
            # 3. Process Request
            response = await call_next(request)

            # 4. Cache Response (Only if successful 2xx)
            if 200 <= response.status_code < 300:
                # We need to read the response body to cache it.
                # This is tricky with streaming responses, but for JSON APIs it's usually fine.
                # We'll consume the iterator and reconstruct the response.
                response_body = []
                async for section in response.body_iterator:
                    response_body.append(section)
                
                content = b"".join(response_body).decode()
                
                try:
                    # Ensure it's valid JSON before caching
                    json_content = json.loads(content)
                    await self.redis.set(
                        f"idempotency:{idempotency_key}", 
                        json.dumps(json_content), 
                        ex=self.expiry
                    )
                except json.JSONDecodeError:
                    pass # Don't cache non-JSON responses
                
                # Create a new async iterator for the response
                async def body_iterator():
                    for section in response_body:
                        yield section
                
                response.body_iterator = body_iterator()

            return response

        finally:
            # 5. Release Lock
            await self.redis.delete(lock_key)
