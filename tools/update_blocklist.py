"""Downloads a public list of known phishing domains (optional).

    python -m tools.update_blocklist

Source: the Phishing.Database project, MIT licence
https://github.com/Phishing-Database/Phishing.Database

Run it daily with cron or a scheduled job, then restart the app. Links that people check are
compared with this file on your own server and never sent anywhere.
"""

from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

SOURCE = "https://phish.co.za/latest/phishing-domains-ACTIVE.txt"
TARGET = Path("blocklist.txt")
MAX_BYTES = 100_000_000
DOMAIN = re.compile(r"(?=.{4,253}$)([a-z0-9_]([a-z0-9_-]{0,61}[a-z0-9_])?\.)+[a-z0-9-]{2,63}")


def clean(text: str) -> list[str]:
    lines = {line.strip().lower().removeprefix("www.") for line in text.splitlines()}
    return sorted(line for line in lines if DOMAIN.fullmatch(line))


def main() -> None:
    request = urllib.request.Request(SOURCE, headers={"User-Agent": "PhishTell"})
    with urllib.request.urlopen(request, timeout=60) as reply:
        domains = clean(reply.read(MAX_BYTES).decode("utf-8", "replace"))
    if len(domains) < 1000:
        sys.exit("The download looks wrong, so the old list was kept.")
    temporary = TARGET.with_suffix(".new")
    temporary.write_text("\n".join(domains) + "\n", encoding="utf-8")
    temporary.replace(TARGET)
    print(f"Saved {len(domains):,} domains to {TARGET}")


if __name__ == "__main__":
    main()
