"""Web pages and the JSON API."""

from __future__ import annotations

import json
from pathlib import Path

from flask import Blueprint, Response, current_app, jsonify, render_template, request
from werkzeug.exceptions import HTTPException

from .ml.model import report
from .scanner import scan_message, scan_url
from .scanner.brands import load_brands
from .scanner.parser import InvalidURL

pages = Blueprint("pages", __name__)
DATA = Path(__file__).parent / "data"

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; "
        "img-src 'self' blob: data:; connect-src 'self'; form-action 'self'; "
        "base-uri 'none'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


@pages.after_app_request
def add_security_headers(response: Response) -> Response:
    for name, value in SECURITY_HEADERS.items():
        response.headers.setdefault(name, value)
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@pages.app_errorhandler(HTTPException)
def show_error(error: HTTPException):
    messages = {
        404: "We couldn't find that page.",
        413: "That's too much text to check at once.",
        500: "Something went wrong on our side. Please try again.",
    }
    message = messages.get(error.code, error.description)
    if request.path.startswith("/api/"):
        return jsonify(error=message), error.code
    return render_template("error.html", message=message), error.code


@pages.get("/")
def home():
    return render_template("index.html")


@pages.get("/how-it-works")
def how_it_works():
    evaluation = json.loads((DATA / "evaluation.json").read_text(encoding="utf-8"))
    return render_template(
        "how.html", results=evaluation, model=report(), brand_count=len(load_brands())
    )


@pages.get("/practice")
def practice():
    return render_template("practice.html")


@pages.get("/api/practice")
def practice_questions():
    return jsonify(json.loads((DATA / "practice.json").read_text(encoding="utf-8")))


@pages.get("/api/health")
def health():
    return jsonify(status="ok")


@pages.post("/api/scan")
def api_scan():
    return _run(scan_url, "url")


@pages.post("/api/scan-message")
def api_scan_message():
    return _run(scan_message, "text")


def _run(check, field: str):
    if not current_app.extensions["limiter"].allow(request.remote_addr or "unknown"):
        return jsonify(error="That's a lot of checks. Please wait a minute and try again."), 429
    body = request.get_json(silent=True)
    if not isinstance(body, dict) or not isinstance(body.get(field), str):
        return jsonify(error=f"Send JSON with a “{field}” text value."), 400
    try:
        return jsonify(check(body[field], current_app.extensions["online"]))
    except InvalidURL as error:
        return jsonify(error=str(error)), 400
