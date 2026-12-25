"""Checks a whole SMS, WhatsApp message or email: every link in it, and the wording."""

from __future__ import annotations

import re

from .engine import LEVELS, level_for, scan_url
from .online import Online
from .parser import InvalidURL

MAX_MESSAGE_LENGTH = 10_000
MAX_LINKS = 10

FULL_LINK = re.compile(r"\bhttps?://[^\s<>\"'“”]+", re.I)
BARE_LINK = re.compile(
    r"(?<![@\w.-])(?:[a-z0-9\u00a1-\uffff_-]+\.)+[a-z]{2,24}(?:[/?][^\s<>\"'“”]*)?", re.I
)

# (id, points, title, explanation, pattern)
WORDING = [
    (
        "urgency", 15, "Rushes you",
        "Scammers create panic so you act before you think.",
        r"\b(urgent(ly)?|immediate(ly)?|within \d+ ?(hours?|hrs?|minutes?|mins?)|today only|"
        r"last (chance|warning|date)|expir(es?|ing|ed) (today|tonight|soon|in)|act now|"
        r"final notice|tonight)\b",
    ),
    (
        "threat", 20, "Threatens to cut something off",
        "Banks and utilities don't cancel services through a link in a message.",
        r"\b((will|has|have|is|are|get|be) (been |be )?(temporarily |permanently )?"
        r"(blocked|suspended|deactivated|disconnected|closed|terminated|frozen|locked)|"
        r"legal action|arrest|penalty|court case|police case|disconnection)\b",
    ),
    (
        "secrets", 25, "Asks for secret details",
        "No genuine company asks for an OTP, PIN, CVV or password in a message.",
        r"\b((share|send|enter|provide|confirm|verify|update|submit|give|tell)\b[^.\n]{0,40}"
        r"\b(otp|pin|cvv|password|passcode|card (number|details)|bank details|aadhaar|aadhar|"
        r"pan( card)?( number)?|upi pin))\b",
    ),
    (
        "kyc", 20, "KYC update request",
        "“Update your KYC” links are among the most common bank scams in India.",
        r"\b(e-?kyc|kyc|re-?kyc|pan card (update|link)|update (your )?pan)\b",
    ),
    (
        "prize", 30, "Promises money or a prize",
        "Unexpected winnings and refunds are bait.",
        r"\b(you('ve| have)? won|winner|lottery|lucky draw|prize|jackpot|cash ?back of|"
        r"claim (your|the) (reward|refund|prize|gift)|free gift|gift card|refund of|"
        r"reward points? (worth|expir))\b",
    ),
    (
        "job", 25, "Easy money offer",
        "Part-time job messages that promise daily pay are usually scams.",
        r"\b(part[- ]?time job|work from home|earn (upto |up to )?(rs\.?|₹|inr|\$) ?\d|"
        r"daily (income|salary|payout)|guaranteed returns?|double your money)\b",
    ),
    (
        "remote", 25, "Wants control of your device",
        "Screen-sharing apps let a scammer watch you type your PIN.",
        r"\b(any ?desk|team ?viewer|quick ?support|screen ?shar(e|ing)|install (the|this|our) app|"
        r"download (the|this) (app|apk))\b",
    ),
    (
        "receive-pin", 40, "Says you need a PIN to receive money",
        "You never enter a UPI PIN or scan a code to receive money, only to pay it.",
        r"\b((scan|enter|upi pin|approve)[^.\n]{0,40}\b(to )?(receive|get|collect|credit)|"
        r"(receive|collect)[^.\n]{0,40}\b(scan|enter (your )?(upi )?pin))\b",
    ),
]  # fmt: skip
WORDING = [(*rest, re.compile(pattern, re.I)) for *rest, pattern in WORDING]


def find_links(text: str) -> list[str]:
    links = []
    for match in FULL_LINK.finditer(text):
        links.append((match.start(), match.group()))
    without = FULL_LINK.sub(lambda m: " " * len(m.group()), text)
    for match in BARE_LINK.finditer(without):
        links.append((match.start(), match.group()))
    cleaned = [_trim(link) for _, link in sorted(links)]
    return list(dict.fromkeys(link for link in cleaned if link))


def _trim(link: str) -> str:
    """Drop sentence punctuation that isn't part of the link."""
    link = link.rstrip(".,;:!?*_~|")
    while link.endswith((")", "]")):
        opening = "(" if link.endswith(")") else "["
        if link.count(opening) >= link.count(link[-1]):
            break
        link = link[:-1].rstrip(".,;:!?")
    return link


def scan_message(text: str, online: Online | None = None) -> dict:
    if not isinstance(text, str) or not text.strip():
        raise InvalidURL("Please paste the message you want to check.")
    if len(text) > MAX_MESSAGE_LENGTH:
        raise InvalidURL(f"That message is too long. The limit is {MAX_MESSAGE_LENGTH} characters.")

    results = []
    candidates = find_links(text)
    for candidate in candidates:
        if len(results) == MAX_LINKS:
            break
        try:
            results.append(scan_url(candidate, online))
        except InvalidURL:
            continue  # words such as "e.g" or "file.txt" look like links but aren't

    signs = []
    for sign_id, points, title, detail, pattern in WORDING:
        if match := pattern.search(text):
            signs.append(
                {"id": sign_id, "points": points, "title": title, "detail": detail,
                 "evidence": match.group().strip()}
            )  # fmt: skip
    signs.sort(key=lambda s: -s["points"])

    worst = max((r["score"] for r in results), default=0)
    wording = sum(s["points"] for s in signs)
    # Pushy wording matters most next to a link that isn't verified.
    all_official = bool(results) and all(r["official_brand"] for r in results)
    score = min(100, worst + (wording // 2 if all_official else wording))
    level = level_for(score)
    label, summary, advice = LEVELS[level]
    if level != "low":
        summary = {
            "high": "This message looks like a scam.",
            "medium": "Something in this message deserves a second look.",
        }[level]
    else:
        summary = "We found little to worry about in this message."
    return {
        "score": score,
        "level": level,
        "label": label,
        "summary": summary,
        "advice": advice,
        "wording": signs,
        "links": results,
    }
