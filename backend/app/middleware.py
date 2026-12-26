import logging, os, time
from collections import defaultdict, deque
from fastapi.responses import JSONResponse

log = logging.getLogger("supportiq")

hits = defaultdict(deque)

async def guard(request, call_next):
    """Rate limit, login throttling and safe error handling."""
    path = request.url.path
    if path.startswith("/api/") and path != "/api/health":
        login = path in ("/api/auth/login", "/api/auth/register", "/api/auth/forgot", "/api/auth/reset")
        seen, t = hits[(request.client.host, login)], time.monotonic()
        while seen and t - seen[0] > 60: seen.popleft()
        if len(seen) >= (10 if login else int(os.getenv("RATE_LIMIT", "300"))):
            return JSONResponse({"detail": "Too many requests"}, 429)
        seen.append(t)
    try: return await call_next(request)
    except Exception as e:
        log.error("%s %s failed: %s", request.method, path, type(e).__name__)
        return JSONResponse({"detail": "Internal server error"}, 500)
