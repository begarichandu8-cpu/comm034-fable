"""HTTP and timer entry points for the same Fable domain services."""
from functools import lru_cache
import azure.functions as func
from app import create_app
from shelf import publish
from storage import AzureTables

app = func.FunctionApp(http_auth_level=func.AuthLevel.ANONYMOUS)
storage = lru_cache(maxsize=1)(AzureTables)


@lru_cache(maxsize=1)
def web():
    return func.WsgiMiddleware(create_app(storage()).wsgi_app)


@app.route(route="{*path}", methods=["GET", "POST"])
def reader(req: func.HttpRequest, context: func.Context) -> func.HttpResponse:
    return web().handle(req, context)


@app.timer_trigger(schedule="%FABLE_CLOCK%", arg_name="alarm",
                   run_on_startup=False, use_monitor=True)
def librarian(alarm: func.TimerRequest):
    publish(storage(), "timer")
