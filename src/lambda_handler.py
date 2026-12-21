"""AWS Lambda entry point. Startup runs once per cold start, in a fixed order."""
from mangum import Mangum
from src import guards, apikey, storage

def startup():
    guards.check_tracing()        # refuse unsafe config before touching secrets
    apikey.load_anthropic_key()
    return storage.configure()

def make_handler():
    startup()
    from src.web import app
    return Mangum(app, lifespan="off")

handler = make_handler()