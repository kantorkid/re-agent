"""Pick storage backends from the environment. Default: local memory/file stores."""
import os
import boto3
from src import web, leads, review
from src.sessions import DynamoSessionStore
from src.ratelimit import DynamoRateLimiter
from src.leads import DynamoLeadStore

TABLE_ENVS = ("SESSIONS_TABLE", "RATELIMIT_TABLE", "LEADS_TABLE", "REVIEWS_TABLE")

def configure():
    mode = os.environ.get("STORAGE", "memory").strip().lower()
    if mode == "memory":
        return "memory"
    if mode != "dynamo":
        raise ValueError(f"unknown STORAGE: {mode!r}")
    names = {k: os.environ.get(k, "").strip() for k in TABLE_ENVS}
    missing = [k for k, v in names.items() if not v]
    if missing:   # check everything before swapping anything
        raise ValueError(f"STORAGE=dynamo needs {', '.join(missing)}")
    db = boto3.resource("dynamodb")
    web.STORE = DynamoSessionStore(db.Table(names["SESSIONS_TABLE"]))
    web.LIMITER = DynamoRateLimiter(db.Table(names["RATELIMIT_TABLE"]))
    leads.STORE = DynamoLeadStore(db.Table(names["LEADS_TABLE"]))
    review.REVIEW = review.build_review(review.dynamo_checkpointer(names["REVIEWS_TABLE"]))
    return "dynamo"