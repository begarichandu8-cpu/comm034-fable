"""Small HTTP transactions. The browser shares four slots across up to eight stories."""
from pathlib import Path
from werkzeug.exceptions import HTTPException
from flask import Flask, request, render_template, jsonify
import os
from profiles import analyse, LIMIT
from shelf import publish, dashboard

STORIES = Path(__file__).parent / "stories"


def create_app(store):
    app = Flask(__name__)
    app.config.update(MAX_CONTENT_LENGTH=LIMIT+8192, MAX_FORM_PARTS=7)

    @app.after_request
    def response_headers(reply):
        reply.headers.update({"Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                       "object-src 'none'; frame-ancestors 'none'; base-uri 'none'",
            "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})
        return reply

    @app.errorhandler(Exception)
    def problem(exc):
        if isinstance(exc, HTTPException):
            return jsonify(error=exc.description), exc.code
        if isinstance(exc, UnicodeDecodeError):
            return jsonify(error="Save the story as UTF-8 text."), 400
        if isinstance(exc, ValueError):
            return jsonify(error=str(exc)), 400
        if isinstance(exc, BlockingIOError):
            return jsonify(error=str(exc)), 429
        app.logger.exception("Story service unavailable")
        return jsonify(error="The shelf is busy. Try again in a moment."), 503

    @app.get("/")
    def home():
        return render_template("home.html")

    @app.get("/samples")
    def samples():
        return jsonify([{"name": n+".txt", "text": (STORIES/(n+".txt")).read_text("utf8")}
                        for n in ("lantern","river","echo")])

    @app.post("/inspect")
    def inspect():
        uploads = request.files.getlist("story")
        if len(uploads) != 1:
            raise ValueError("Send one story in each request.")
        f = uploads[0]
        answer = analyse(store, f.filename or "", f.read(), request.form.getlist("show"))
        if not answer:
            return jsonify(status="reading"), 202, {"Retry-After": "1"}
        return jsonify(answer)

    @app.get("/library")
    def collection():
        return render_template("library.html", data=dashboard(store))

    @app.get("/library.json")
    def summary():
        return jsonify(dashboard(store))

    @app.post("/publish")
    def update():
        if request.headers.get("X-Fable") != "publish":
            return jsonify(error="Use Publish in the library."), 400
        return jsonify(publish(store, "manual"))

    @app.get("/health")
    def status():
        return jsonify(storage=type(store).__name__, build=os.getenv("FABLE_BUILD","local"),
                       schedule=os.getenv("FABLE_CLOCK","local interval"))

    return app
