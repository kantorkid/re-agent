"""AWS Lambda entry point. Startup runs once per cold start, in a fixed order."""
import os
from mangum import Mangum
from src import guards, config, storage

def startup():
    guards.check_tracing()   # refuse unsafe config before building credentials
    config.make_client()     # fail the cold start on bad credential config, not the first chat
    return storage.configure()

def make_handler():
    startup()
    from src.web import app
    return Mangum(app, lifespan="off")

# Built at import only on Lambda (cold start). Elsewhere, importing has no side effects.
handler = make_handler() if os.environ.get("AWS_LAMBDA_FUNCTION_NAME") else None