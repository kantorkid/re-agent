import hmac
import ipaddress
import os
import re
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from src.agent import run_turn
from src.cards import build_cards
from src.citymap import build_map
from src.sessions import MemorySessionStore
from src.ratelimit import MemoryRateLimiter

HOST = "127.0.0.1"
PORT = 8000
MAX_MESSAGE_CHARS = 1000
MAX_USER_MESSAGES = 20
SESSION_LIMIT_REPLY = "This chat has reached its limit. A licensed agent can help you from here."
PAGE = Path(__file__).parent / "static" / "index.html"

app = FastAPI()
app.router.redirect_slashes = False   # slash redirects are built from Host and ignore BASE_PATH

STORE = MemorySessionStore()

SESSIONS_PER_HOUR = 10
CHATS_PER_MINUTE = 10
RATE_LIMIT_DETAIL = "Too many requests. Please wait a moment and try again."
LIMITER = MemoryRateLimiter()


# Secrets Manager by ARN in production (cached, fails closed); plain env var for local runs.
from src.origin_secret import PLAIN_ENV as ORIGIN_SECRET_ENV, origin_secret  # noqa: E402

VIEWER_HEADER = "x-viewer-ip"  # written by the re-agent-viewer-ip CloudFront Function; viewer-sent values are overwritten

def viewer_ip(header):
    """Exactly one IP from x-viewer-ip -> normalized IP; anything else -> ''."""
    try:
        return str(ipaddress.ip_address(header.strip()))
    except ValueError:
        return ""

@app.middleware("http")
async def require_cloudfront(request: Request, call_next):
    secret = origin_secret()
    if secret:
        sent = request.headers.get("x-origin-verify", "")
        viewer = viewer_ip(request.headers.get(VIEWER_HEADER, ""))
        if not hmac.compare_digest(sent.encode(), secret.encode()) or not viewer:
            return JSONResponse({"detail": "forbidden"}, status_code=403)
    return await call_next(request)

def client_ip(request: Request):
    # Forwarded headers are spoofable. Behind CloudFront, trust its viewer-IP header
    # only after the middleware has verified the origin secret; otherwise use the direct peer.
    if origin_secret():
        return viewer_ip(request.headers[VIEWER_HEADER])
    return request.client.host if request.client else "unknown"

def enforce(scope, request, limit, window_seconds):
    if not LIMITER.allow(f"{scope}:{client_ip(request)}", limit, window_seconds):
        raise HTTPException(status_code=429, detail=RATE_LIMIT_DETAIL)

SESSION_ID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")  # str(uuid.uuid4())


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str = Field(max_length=64)
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


SECURITY_HEADERS = {
    # The homepage embeds /agent in a same-origin iframe; no other site may frame it.
    "Content-Security-Policy": "frame-ancestors 'self'",
    "X-Frame-Options": "SAMEORIGIN",  # older browsers that ignore frame-ancestors
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
}


@app.middleware("http")
async def security_headers(request, call_next):
    # Registered after the origin check, so it runs outermost: every response gets
    # these headers, including origin-check rejections. Assigned, not defaulted,
    # so no route can weaken them.
    response = await call_next(request)
    for name, value in SECURITY_HEADERS.items():
        response.headers[name] = value
    return response


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.post("/session")
def new_session(request: Request):
    enforce("session", request, SESSIONS_PER_HOUR, 3600)
    return {"session_id": STORE.create()}


@app.post("/chat")
def chat(body: ChatIn, request: Request):
    enforce("chat", request, CHATS_PER_MINUTE, 60)
    if not SESSION_ID_RE.fullmatch(body.session_id):   # malformed: never reaches the store
        raise HTTPException(status_code=404, detail="unknown session")
    messages = STORE.get(body.session_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="unknown session")
    buyer_turns = sum(1 for m in messages if m["role"] == "user" and isinstance(m["content"], str))
    if buyer_turns >= MAX_USER_MESSAGES:
        return {"reply": SESSION_LIMIT_REPLY, "cards": [], "map": None}
    messages.append({"role": "user", "content": body.message})
    start = len(messages)
    turn = run_turn(messages)
    reply = turn["reply"]
    cards = build_cards(messages[start:], turn["approved"] is True)   # this turn's search, gate-approved replies only
    messages.append({"role": "assistant", "content": reply})
    STORE.save(body.session_id, messages)
    return {"reply": reply, "cards": cards, "map": build_map(messages[start:], cards)}


def main():
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
