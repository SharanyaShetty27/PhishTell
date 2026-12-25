"""Optional checks that need outside data. Off unless the site owner turns them on.

- Known-phishing list: a file downloaded by tools/update_blocklist.py and searched locally, so
  the links people check are never sent anywhere.
- Domain age: asks the public RDAP registry when a domain was registered. Only the domain name
  is sent, never the full link.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from .rules import Context, Finding

RDAP_URL = "https://rdap.org/domain/"
TIMEOUT_SECONDS = 4
MAX_REPLY_BYTES = 500_000


class Online:
    def __init__(self, blocklist_path: Path | None = None, check_age: bool = False):
        self.blocked = _read_blocklist(blocklist_path)
        self.check_age = check_age

    def findings(self, ctx: Context) -> list[Finding]:
        found = []
        link = ctx.link
        if not ctx.trusted and self._is_blocked(ctx):
            found.append(
                Finding(
                    "known-phishing",
                    90,
                    "On a list of known phishing sites",
                    "Security volunteers have reported this site.",
                    link.host,
                )  # fmt: skip
            )
        days = self._age(ctx)
        if days is not None and days < 180:
            points = 35 if days < 30 else 15
            found.append(
                Finding(
                    "new-domain",
                    points,
                    "Recently registered",
                    f"{link.registered_domain} was registered {days} days ago. Most scam sites are "
                    "only days or weeks old.",
                    link.registered_domain,
                )  # fmt: skip
            )
        return found

    def good_signs(self, ctx: Context) -> list[str]:
        days = self._age(ctx)
        if days is None or days < 730:
            return []
        years = days // 365
        return [f"{ctx.link.registered_domain} was registered about {years} years ago."]

    def _is_blocked(self, ctx: Context) -> bool:
        host = ctx.link.ascii_host.removeprefix("www.")
        if host in self.blocked:
            return True
        # One bad page on a shared host must not block every other site there.
        return not ctx.public_page and ctx.link.registered_domain in self.blocked

    def _age(self, ctx: Context) -> int | None:
        if not self.check_age or ctx.link.ip or ctx.trusted or ctx.public_page:
            return None
        registered = registration_date(ctx.link.ascii_host_domain)
        return (datetime.now(timezone.utc) - registered).days if registered else None


def _read_blocklist(path: Path | None) -> frozenset[str]:
    if not path or not path.exists():
        return frozenset()
    lines = path.read_text(encoding="utf-8").splitlines()
    return frozenset(line.strip().lower() for line in lines if line and not line.startswith("#"))


@lru_cache(maxsize=2000)
def registration_date(domain: str) -> datetime | None:
    """Look up when a domain was registered. Returns None whenever the answer isn't clear."""
    request = urllib.request.Request(
        RDAP_URL + domain, headers={"Accept": "application/rdap+json", "User-Agent": "PhishTell"}
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as reply:
            data = json.loads(reply.read(MAX_REPLY_BYTES))
        for event in data.get("events", []):
            if event.get("eventAction") == "registration":
                date = datetime.fromisoformat(event["eventDate"].replace("Z", "+00:00"))
                return date if date.tzinfo else date.replace(tzinfo=timezone.utc)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, AttributeError):
        pass
    return None
