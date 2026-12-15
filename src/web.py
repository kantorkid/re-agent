from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from src.agent import run_agent
from src.sessions import MemorySessionStore
from src.ratelimit import MemoryRateLimiter

HOST = "127.0.0.1"
PORT = 8000
MAX_MESSAGE_CHARS = 1000
MAX_USER_MESSAGES = 20
SESSION_LIMIT_REPLY = "This chat has reached its limit. A licensed agent can help you from here."
PAGE = Path(__file__).parent / "static" / "index.html"

app = FastAPI()
STORE = MemorySessionStore()

SESSIONS_PER_HOUR = 10
CHATS_PER_MINUTE = 10
RATE_LIMIT_DETAIL = "Too many requests. Please wait a moment and try again."
LIMITER = MemoryRateLimiter()


def client_ip(request: Request):
    # Direct peer only; forwarded headers are spoofable. Behind CloudFront this
    # becomes CloudFront's viewer-IP header, trusted only once the origin is locked to CloudFront.
    return request.client.host if request.client else "unknown"


def enforce(scope, request, limit, window_seconds):
    if not LIMITER.allow(f"{scope}:{client_ip(request)}", limit, window_seconds):
        raise HTTPException(status_code=429, detail=RATE_LIMIT_DETAIL)

class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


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
    messages = STORE.get(body.session_id)
    if messages is None:
        raise HTTPException(status_code=404, detail="unknown session")
    buyer_turns = sum(1 for m in messages if m["role"] == "user" and isinstance(m["content"], str))
    if buyer_turns >= MAX_USER_MESSAGES:
        return {"reply": SESSION_LIMIT_REPLY}
    messages.append({"role": "user", "content": body.message})
    reply = run_agent(messages)
    messages.append({"role": "assistant", "content": reply})
    STORE.save(body.session_id, messages)
    return {"reply": reply}


def main():
    import uvicorn
    uvicorn.run(app, host=HOST, port=PORT)
