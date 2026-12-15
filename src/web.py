from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field
from src.agent import run_agent
from src.sessions import MemorySessionStore

HOST = "127.0.0.1"
PORT = 8000
MAX_MESSAGE_CHARS = 1000
MAX_USER_MESSAGES = 20
SESSION_LIMIT_REPLY = "This chat has reached its limit. A licensed agent can help you from here."
PAGE = Path(__file__).parent / "static" / "index.html"

app = FastAPI()
STORE = MemorySessionStore()


class ChatIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: str
    message: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.post("/session")
def new_session():
    return {"session_id": STORE.create()}


@app.post("/chat")
def chat(body: ChatIn):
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
