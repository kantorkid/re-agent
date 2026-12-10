import uuid
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver


class ReviewState(TypedDict):
    reason: str
    reply: Optional[str]


def await_human(state):
    decision = interrupt({"reason": state["reason"]})
    if isinstance(decision, dict) and decision.get("action") == "reply" and decision.get("text"):
        return {"reply": decision["text"]}
    return {"reply": None}


builder = StateGraph(ReviewState)
builder.add_node("await_human", await_human)
builder.add_edge(START, "await_human")
builder.add_edge("await_human", END)
REVIEW = builder.compile(checkpointer=InMemorySaver())


def config_for(review_id):
    return {"configurable": {"thread_id": review_id}}


def open_review(reason):
    review_id = str(uuid.uuid4())
    REVIEW.invoke({"reason": reason, "reply": None}, config_for(review_id))
    return review_id


def is_pending(review_id):
    return bool(REVIEW.get_state(config_for(review_id)).next)


def resolve(review_id, decision):
    if not is_pending(review_id):
        raise ValueError("no pending review")
    result = REVIEW.invoke(Command(resume=decision), config_for(review_id))
    return result["reply"]