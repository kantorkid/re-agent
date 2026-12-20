"""Startup guards: refuse configurations that could leak real data."""
import os
from src import listings

TRACING_ENVS = ("LANGSMITH_TRACING", "LANGCHAIN_TRACING_V2")
OFF_VALUES = {"", "0", "false", "no", "off"}

def tracing_on():
    return any(os.environ.get(k, "").strip().lower() not in OFF_VALUES for k in TRACING_ENVS)

def check_tracing():
    if tracing_on() and listings.data_mode() != "mock":
        raise RuntimeError("LangSmith tracing is dev-only and requires DATA_MODE=mock")