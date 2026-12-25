"""Combines the checks into one result that explains itself."""

from __future__ import annotations

from dataclasses import asdict

from ..ml.model import predict
from .online import Online
from .parser import Link, parse_link
from .rules import Finding, build_context, good_signs, run_rules

HIGH, MEDIUM = 50, 25
ML_POINTS = {"suspicious": 25, "unsure": 10, "ordinary": 0}

LEVELS = {
    "high": (
        "High risk",
        "Don't open this link or enter anything on it.",
        "If it claims to be a company you use, open that company's app or type its address yourself.",
    ),
    "medium": (
        "Be careful",
        "Something here deserves a second look.",
        "Check with the sender another way before you open it, and don't enter passwords or OTPs.",
    ),
    "low": (
        "No clear warning signs",
        "We found little to worry about in the link itself.",
        "This isn't proof that it's safe. Be wary if the message was unexpected or in a hurry.",
    ),
}


def level_for(score: int) -> str:
    return "high" if score >= HIGH else "medium" if score >= MEDIUM else "low"


def scan_url(raw: str, online: Online | None = None) -> dict:
    """Check one link. Raises InvalidURL when the text isn't a web link."""
    link = parse_link(raw)
    ctx = build_context(link)
    findings = run_rules(ctx)
    signs = good_signs(ctx)

    if online:
        findings += online.findings(ctx)
        signs += online.good_signs(ctx)

    model = predict(link.url)
    # The model only reads spelling patterns, so it doesn't get a say on verified addresses.
    model["counted"] = not ctx.trusted
    rule_score = sum(f.points for f in findings)
    score = min(100, rule_score + (ML_POINTS[model["verdict"]] if model["counted"] else 0))

    level = level_for(score)
    label, summary, advice = LEVELS[level]
    if level == "medium" and rule_score < 10:
        summary = "No single thing looks wrong, but the address resembles known phishing links."
        advice = (
            "This can be a false alarm. If you know the site, compare the name letter by letter."
        )
    return {
        "input": raw.strip(),
        "real_site": link.registered_domain,
        "official_brand": ctx.official.name if ctx.trusted and ctx.official else None,
        "score": score,
        "level": level,
        "label": label,
        "summary": summary,
        "advice": advice,
        "findings": [asdict(f) for f in sorted(findings, key=lambda f: -f.points)],
        "good_signs": signs,
        "model": {**model, "points": ML_POINTS[model["verdict"]] if model["counted"] else 0},
        "pieces": split_for_display(link, findings),
    }


def split_for_display(link: Link, findings: list[Finding]) -> list[dict]:
    """Cut the link into pieces, marking the real site and anything a check pointed at."""
    shown = link.url if link.scheme_given else link.url.removeprefix("http://")
    if not link.host.isascii() or link.ascii_host != link.host:
        shown = shown.replace(link.ascii_host, link.host, 1)
    lower = shown.lower()
    marks = [""] * len(shown)

    host_start = lower.find(link.host, lower.find("@") + 1 if "@" in link.parts.netloc else 0)
    host_end = host_start + len(link.host)
    if host_start >= 0:
        for i in range(host_end - len(link.registered_domain), host_end):
            marks[i] = "site"
    for finding in findings:
        piece = finding.evidence.lower()
        at = lower.find(piece) if piece else -1
        if at >= 0:
            for i in range(at, at + len(piece)):
                marks[i] = "site-flagged" if marks[i].startswith("site") else "flagged"

    pieces: list[dict] = []
    for char, mark in zip(shown, marks, strict=True):
        if pieces and pieces[-1]["mark"] == mark:
            pieces[-1]["text"] += char
        else:
            pieces.append({"text": char, "mark": mark})
    return pieces
