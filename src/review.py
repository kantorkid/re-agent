import uuid
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from langgraph.types import interrupt, Command
from langgraph.checkpoint.memory import InMemorySaver
from src.audit import log_event
from src.compliance import check_hard_rules


class ReviewState(TypedDict):
    reason: str
    reply: Optional[str]


def await_human(state):
    decision = interrupt({"reason": state["reason"]})
    action = decision.get("action") if isinstance(decision, dict) else None
    if action == "reply" and decision.get("text"):
        text = decision["text"]
        verdict = check_hard_rules(text)
        if verdict["status"] == "block":
            log_event("human_reply_blocked", rule=verdict["rule"])
            return {"reply": None}
        log_event("review_resolved", decision="reply")
        return {"reply": text}
    if action == "dismiss":
        log_event("review_resolved", decision="dismiss")
        return {"reply": None}
    log_event("review_resolved", decision="invalid")
    return {"reply": None}


def build_review(checkpointer):
    """Review graph over the given checkpointer. Memory locally; a shared
    (DynamoDB-backed) checkpointer on Lambda so any instance can resolve a review."""
    builder = StateGraph(ReviewState)
    builder.add_node("await_human", await_human)
    builder.add_edge(START, "await_human")
    builder.add_edge("await_human", END)
    return builder.compile(checkpointer=checkpointer)

REVIEW_TTL_SECONDS = 30 * 24 * 3600   # review items hold no conversation text; expire after 30 days


def dynamo_checkpointer(table_name, region_name="us-east-1"):
    """Shared checkpointer for Lambda: any instance can resolve any review."""
    from langgraph_checkpoint_aws import DynamoDBSaver
    return DynamoDBSaver(table_name=table_name, region_name=region_name, ttl_seconds=REVIEW_TTL_SECONDS)


REVIEW = build_review(InMemorySaver())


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