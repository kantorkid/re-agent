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

def empty_path_is_root(asgi_app):
    """Mangum strips BASE_PATH; a bare '/agent' leaves '' which no route matches."""
    async def wrapped(scope, receive, send):
        if scope.get("type") == "http" and scope.get("path") == "":
            scope = dict(scope, path="/", raw_path=b"/")
        await asgi_app(scope, receive, send)
    return wrapped

def make_handler():
    startup()
    from src.web import app
    return Mangum(empty_path_is_root(app), lifespan="off",
                  api_gateway_base_path=os.environ.get("BASE_PATH", "/"))
    return Mangum(app, lifespan="off", api_gateway_base_path=os.environ.get("BASE_PATH", "/"))

# Built at import only on Lambda (cold start). Elsewhere, importing has no side effects.
handler = make_handler() if os.environ.get("AWS_LAMBDA_FUNCTION_NAME") else None

