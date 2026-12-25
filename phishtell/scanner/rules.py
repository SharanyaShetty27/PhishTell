"""The individual checks. Each one looks at a parsed link and may return a finding.

Points say how much a sign should worry you, not how likely phishing is:
    40+    strong, enough to need real caution alone
    15-39  worth noticing
    1-14   weak, common on ordinary sites too
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import parse_qsl, unquote, urlsplit

from .brands import Brand, find_imitation, load_brands, official_brand
from .parser import Link, hosting_platform

SHORTENERS = {
    "bit.ly", "tinyurl.com", "goo.gl", "is.gd", "v.gd", "buff.ly", "ow.ly", "cutt.ly", "rb.gy",
    "shorturl.at", "t.ly", "tiny.cc", "rebrand.ly", "bl.ink", "s.id", "shorte.st", "adf.ly",
    "t.co", "lnkd.in", "bit.do", "clck.ru", "urlz.fr", "qrco.de", "tinyurl.in",
}  # fmt: skip
LURE_WORDS = {
    "login", "signin", "logon", "verify", "verification", "secure", "security", "account",
    "update", "password", "confirm", "wallet", "kyc", "unlock", "suspended", "refund", "reward",
    "otp", "netbanking", "ebanking", "support", "helpdesk", "customercare", "billing", "claim",
}  # fmt: skip
RISKY_ENDINGS = {
    "zip", "mov", "top", "xyz", "click", "work", "country", "gq", "cf", "tk", "ml", "ga", "buzz",
    "icu", "cyou", "rest", "cam", "monster", "sbs", "cfd", "bond", "quest", "live", "vip", "loan",
}  # fmt: skip
# Endings that only checked organisations can register.
RESERVED_ENDINGS = {
    "bank.in": "Only licensed Indian banks can register a .bank.in address.",
    "fin.in": "Only approved Indian financial companies can register a .fin.in address.",
    "gov.in": "Only Indian government bodies can register a .gov.in address.",
    "nic.in": "Only Indian government bodies can register a .nic.in address.",
    "gov": "Only US government bodies can register a .gov address.",
    "gov.uk": "Only UK government bodies can register a .gov.uk address.",
}
# Pages on these hosts are made by members of the public, even though the owner is well known.
PUBLIC_PAGES = {
    "sites.google.com", "docs.google.com", "forms.gle", "drive.google.com", "forms.office.com",
    "storage.googleapis.com", "firebasestorage.googleapis.com", "script.google.com",
}  # fmt: skip
PUBLIC_PAGE_DOMAINS = {
    "sharepoint.com", "github.io", "githubusercontent.com", "dropbox.com",
    "dropboxusercontent.com", "amazonaws.com",
}  # fmt: skip
DOWNLOADS = {
    "apk": "an Android app from outside the Play Store",
    "exe": "a Windows program", "msi": "a Windows program", "scr": "a Windows program",
    "bat": "a Windows script", "js": None, "vbs": "a Windows script", "iso": "a disk image",
    "dmg": "a Mac app", "jar": "a Java program", "hta": "a Windows script",
}  # fmt: skip


@dataclass(frozen=True)
class Finding:
    id: str
    points: int
    title: str
    detail: str
    evidence: str = ""  # the exact piece of the link to highlight


@dataclass(frozen=True)
class Context:
    """Facts that several checks need."""

    link: Link
    official: Brand | None  # set when the link is on a brand's own domain
    public_page: bool  # True when anyone could have made this page
    platform: str | None  # for example github.io

    @property
    def trusted(self) -> bool:
        reserved = self.link.suffix in RESERVED_ENDINGS
        return bool(self.official or reserved) and not self.public_page


def build_context(link: Link) -> Context:
    domain = link.registered_domain
    platform = hosting_platform(link)
    public = link.host in PUBLIC_PAGES or domain in PUBLIC_PAGE_DOMAINS or platform is not None
    return Context(link, official_brand(domain), public, platform)


def lure_words_in(text: str) -> list[str]:
    tokens = re.split(r"[^a-z]+", unquote(text).lower())
    return [t for t in dict.fromkeys(tokens) if t in LURE_WORDS]


# ---------- who the link belongs to ----------


def brand_in_domain(ctx: Context) -> Finding | None:
    link = ctx.link
    if ctx.trusted or ctx.official or link.ip:
        return None
    label = link.name
    if ctx.platform:  # check the name the person chose: "sbi-login" in sbi-login.github.io
        label = link.ascii_host.removesuffix(f".{ctx.platform}").split(".")[-1]
        label = label if not label.startswith("xn--") else link.host.split(".")[0]
    match = find_imitation(label)
    if not match:
        return None
    brand, domain = match.brand, link.registered_domain
    real = sorted(brand.domains, key=len)[0]
    if match.kind == "lookalike":
        return Finding(
            "brand-lookalike", 65, f"Imitates {brand.name}",
            f"“{match.found}” is written to look like “{match.word}”, but this isn't a {brand.name} "
            f"address.", match.found,
        )  # fmt: skip
    if match.kind == "typo":
        return Finding(
            "brand-typo", 45, f"One letter away from {brand.name}",
            f"“{match.found}” is almost “{match.word}”. Misspelt addresses are often registered to "
            "catch people out.", match.found,
        )  # fmt: skip
    if match.kind == "ending":
        ending = link.suffix.rsplit(".", 1)[-1]
        # Big companies own their name in many countries: google.ru, amazon.co.za.
        country = len(ending) == 2 and ending not in RISKY_ENDINGS
        return Finding(
            "brand-ending", 12 if country else 15 if brand.common_word else 25, f"Unfamiliar ending for {brand.name}",
            f"{domain} uses the {brand.name} name, but it isn't on our list of its addresses, such "
            f"as {real}. It may be genuine, so check with the company.", domain,
        )  # fmt: skip
    has_lure = bool(lure_words_in(link.host + link.parts.path))
    points = 15 if brand.common_word and not has_lure else 50 if has_lure else 35
    return Finding(
        "brand-name", points, f"Uses the {brand.name} name",
        f"The address includes “{match.found}”, but {domain} isn't on our list of {brand.name} "
        "addresses.", match.found,
    )  # fmt: skip


def brand_in_subdomain(ctx: Context) -> Finding | None:
    link = ctx.link
    if ctx.trusted or ctx.official or not link.subdomain or ctx.platform:
        return None
    for brand in load_brands():
        for domain in brand.domains:
            if len(domain) > 5 and f".{link.subdomain}.".find(f".{domain}.") >= 0:
                return Finding(
                    "brand-prefix", 65, f"Pretends to be {domain}",
                    f"It starts with “{domain}”, but the part that counts is at the end: the page "
                    f"belongs to {link.registered_domain}.", domain,
                )  # fmt: skip
    for label in link.subdomain.split("."):
        match = find_imitation(label)
        if not match or match.kind == "typo":
            continue
        points = {"lookalike": 55, "ending": 30, "name": 30}[match.kind]
        if match.brand.common_word:
            points = 12
        elif lure_words_in(link.host + link.parts.path):
            points = max(points, 45)
        return Finding(
            "brand-subdomain", points, f"{match.brand.name} name in front of another site",
            f"“{label}” suggests {match.brand.name}, but the page belongs to "
            f"{link.registered_domain}.", label,
        )  # fmt: skip
    return None


def brand_in_path(ctx: Context) -> Finding | None:
    link = ctx.link
    if ctx.trusted or ctx.official or not lure_words_in(link.parts.path):
        return None
    tokens = set(re.split(r"[^a-z0-9]+", link.parts.path.lower()))
    for brand in load_brands():
        word = next((w for w in brand.words if w in tokens and not brand.common_word), None)
        if word and word not in link.name:
            return Finding(
                "brand-path", 20, f"{brand.name} sign-in page on another site",
                f"The page address mentions {brand.name}, but the site is "
                f"{link.registered_domain}.", word,
            )  # fmt: skip
    return None


def ip_address(ctx: Context) -> Finding | None:
    link = ctx.link
    if not link.ip:
        return None
    address = ipaddress.ip_address(link.ip)
    if address.is_private or address.is_loopback:
        return Finding(
            "ip-private", 10, "Points to a local device",
            f"{link.ip} is an address inside a home or office network, not a public website.",
            link.host,
        )  # fmt: skip
    if str(address) != link.host:
        return Finding(
            "ip-disguised", 60, "Hides an IP address",
            f"This is a disguised way of writing {link.ip}. Genuine websites have no reason to do "
            "it.", link.host,
        )  # fmt: skip
    return Finding(
        "ip", 40, "Uses an IP address instead of a name",
        "Companies use named websites. A bare number hides who runs the page.", link.host,
    )  # fmt: skip


# ---------- tricks that hide the destination ----------


def user_info(ctx: Context) -> Finding | None:
    netloc = ctx.link.parts.netloc
    if "@" not in netloc:
        return None
    before = netloc.rsplit("@", 1)[0]
    return Finding(
        "at-sign", 55, "Hides the real site after an @",
        f"Browsers ignore everything before the @. The link really opens {ctx.link.host}.", before,
    )  # fmt: skip


def mixed_alphabets(ctx: Context) -> Finding | None:
    link = ctx.link
    if link.host.isascii():
        return None
    for label in link.host.split("."):
        latin = any(c.isascii() and c.isalpha() for c in label)
        foreign = any(not c.isascii() and c.isalpha() and ord(c) > 0x24F for c in label)
        if latin and foreign:
            return Finding(
                "mixed-alphabets", 40, "Mixes different alphabets",
                "Some letters only look like English ones. This is a common way to copy a "
                "well-known name.", label,
            )  # fmt: skip
    return Finding(
        "non-latin", 8, "Uses non-English letters",
        "This is normal for sites in many languages, but check that the name is what you expect.",
        link.host,
    )  # fmt: skip


def shortener(ctx: Context) -> Finding | None:
    if ctx.link.registered_domain not in SHORTENERS:
        return None
    return Finding(
        "shortener", 25, "Shortened link",
        "The real destination is hidden, so this result says little about it. Ask the sender for "
        "the full link.", ctx.link.host,
    )  # fmt: skip


def redirect(ctx: Context) -> Finding | None:
    for _, value in parse_qsl(ctx.link.parts.query):
        if not re.match(r"^(https?:)?//", value, re.I):
            continue
        try:
            target = (urlsplit(value).hostname or "").lower()
        except ValueError:
            continue
        domain = ctx.link.registered_domain
        if target and target != domain and not target.endswith(f".{domain}"):
            same_owner = ctx.official and any(
                target == d or target.endswith(f".{d}") for d in ctx.official.domains
            )
            if not same_owner and not (ctx.trusted and "openid" in value):
                return Finding(
                    "redirect", 12, "May send you on to another site",
                    f"The link carries a second address, {target}.", target,
                )  # fmt: skip
    return None


def odd_port(ctx: Context) -> Finding | None:
    port = ctx.link.parts.port
    if port in (None, 80, 443):
        return None
    return Finding(
        "port", 10, "Unusual port number", f"Public websites rarely need :{port}.", f":{port}"
    )


# ---------- how the link is written ----------


def lure_words(ctx: Context) -> Finding | None:
    if ctx.trusted:
        return None
    link = ctx.link
    in_host = lure_words_in(link.subdomain + "." + link.name)
    if in_host:
        return Finding(
            "lure-host", 15, "Pressure words in the site name",
            f"Words such as “{in_host[0]}” in a site's name are common in scam links.", in_host[0],
        )  # fmt: skip
    in_path = lure_words_in(link.path_and_query)
    if in_path:
        return Finding(
            "lure-path", 6, "Asks about an account",
            f"The page address mentions “{in_path[0]}”. That's normal on a site you know, and a "
            "warning on one you don't.", in_path[0],
        )  # fmt: skip
    return None


def risky_ending(ctx: Context) -> Finding | None:
    ending = ctx.link.suffix.rsplit(".", 1)[-1]
    if ctx.trusted or ending not in RISKY_ENDINGS:
        return None
    return Finding(
        "ending", 12, f"“.{ending}” ending",
        "Many good sites use it, but it's also cheap and popular with scammers.", f".{ending}",
    )  # fmt: skip


def no_https(ctx: Context) -> Finding | None:
    link = ctx.link
    if not link.scheme_given or link.parts.scheme.lower() == "https":
        return None
    risky = bool(lure_words_in(link.host + link.path_and_query))
    return Finding(
        "no-https", 12 if risky else 6, "No secure connection",
        "Anything you type on an http page can be read on the way. Never enter a password on one.",
        "http://",
    )  # fmt: skip


def busy_host(ctx: Context) -> Finding | None:
    link = ctx.link
    if ctx.trusted or link.ip:
        return None
    levels = len([p for p in link.subdomain.split(".") if p and p != "www"])
    if levels >= 3:
        return Finding(
            "subdomains", 15, "Very long site name",
            f"Extra parts push the real site, {link.registered_domain}, out of sight on a phone.",
            link.subdomain,
        )  # fmt: skip
    if link.name.count("-") >= 2:
        return Finding(
            "hyphens", 10, "Several hyphens in the name",
            "Scam sites often join words with hyphens to sound official.", link.name,
        )  # fmt: skip
    return None


def random_name(ctx: Context) -> Finding | None:
    name = ctx.link.name
    if ctx.trusted or ctx.link.ip or len(name) < 10 or not name.isascii():
        return None
    letters = re.sub(r"[^a-z]", "", name)
    digits = sum(c.isdigit() for c in name)
    longest = max((len(run) for run in re.findall(r"[bcdfghjklmnpqrstvwxz]+", name)), default=0)
    if longest >= 6 or (digits >= 4 and letters and digits / len(name) > 0.3):
        return Finding(
            "random-name", 12, "Random-looking name",
            "Automatically made names are typical of throwaway sites.", name,
        )  # fmt: skip
    return None


def public_page(ctx: Context) -> Finding | None:
    if not ctx.public_page:
        return None
    place = ctx.platform or ctx.link.host
    return Finding(
        "public-page", 8, "Page made by a member of the public",
        f"Anyone can publish on {place} for free. The well-known name doesn't vouch for the page.",
        place,
    )  # fmt: skip


def download(ctx: Context) -> Finding | None:
    ending = ctx.link.parts.path.rsplit("/", 1)[-1].rsplit(".", 1)
    kind = DOWNLOADS.get(ending[-1].lower()) if len(ending) == 2 else None
    if not kind or ctx.trusted:
        return None
    return Finding(
        "download", 30, f"Downloads {kind}",
        "Don't open it unless you went looking for it. Fake bank and bill apps spread this way.",
        f".{ending[-1]}",
    )  # fmt: skip


def hidden_text(ctx: Context) -> Finding | None:
    path = ctx.link.path_and_query
    disguised = re.search(r"%(?:3[0-9]|4[1-9a-f]|5[0-9a]|6[1-9a-f]|7[0-9a])", path, re.I)
    if "%25" not in path and not disguised:
        return None
    return Finding(
        "encoded", 10, "Hides ordinary letters",
        "Plain letters are written as codes, which can hide words from you and from filters.",
        disguised.group() if disguised else "%25",
    )  # fmt: skip


def hacked_site(ctx: Context) -> Finding | None:
    match = re.search(r"/(wp-includes|wp-content|wp-admin|\.well-known)/.+", ctx.link.parts.path)
    page = re.search(r"\.(php|html?)$|/$", ctx.link.parts.path)
    if not match or not page:
        return None
    return Finding(
        "hacked-site", 25, "Page in a system folder",
        f"Visitors aren't normally sent to “{match.group(1)}”. Attackers often hide pages there on "
        "hacked sites.", match.group(1),
    )  # fmt: skip


RULES: tuple[Callable[[Context], Finding | None], ...] = (
    brand_in_domain, brand_in_subdomain, brand_in_path, ip_address, user_info, mixed_alphabets,
    shortener, redirect, odd_port, lure_words, risky_ending, no_https, busy_host, random_name,
    public_page, download, hidden_text, hacked_site,
)  # fmt: skip


def run_rules(ctx: Context) -> list[Finding]:
    found = [finding for rule in RULES if (finding := rule(ctx))]
    return sorted(found, key=lambda f: -f.points)


def good_signs(ctx: Context) -> list[str]:
    signs = []
    link = ctx.link
    if ctx.trusted and ctx.official:
        signs.append(f"{link.registered_domain} is an official {ctx.official.name} address.")
    if link.suffix in RESERVED_ENDINGS:
        signs.append(RESERVED_ENDINGS[link.suffix])
    if link.scheme_given and link.parts.scheme.lower() == "https":
        signs.append("The connection is encrypted. Scam sites have this too, so it isn't proof.")
    return signs
