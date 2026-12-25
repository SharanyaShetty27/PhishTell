"""PhishTell: checks links and messages for signs of phishing, and explains why."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from .limits import RateLimiter
from .routes import pages
from .scanner.online import Online


def create_app(**settings) -> Flask:
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=64 * 1024,  # larger requests are refused before they are read
        SCANS_PER_MINUTE=int(os.environ.get("PHISHTELL_SCANS_PER_MINUTE", 40)),
        CHECK_AGE=os.environ.get("PHISHTELL_CHECK_AGE") == "1",
        BLOCKLIST=os.environ.get("PHISHTELL_BLOCKLIST", "blocklist.txt"),
    )
    app.config.update(settings)

    if os.environ.get("PHISHTELL_BEHIND_PROXY") == "1":
        # Hosts such as Render pass the visitor's address on in a header. Only trust it there.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    app.extensions["limiter"] = RateLimiter(app.config["SCANS_PER_MINUTE"])
    app.extensions["online"] = Online(Path(app.config["BLOCKLIST"]), app.config["CHECK_AGE"])
    app.register_blueprint(pages)
    return app
