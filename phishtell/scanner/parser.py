"""Turns raw user input into a parsed link, including the domain that really owns it."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import SplitResult, urlsplit

import tldextract

MAX_URL_LENGTH = 2048

# Uses the public suffix list bundled with tldextract, so no network call is made.
# bank.in and fin.in are run by India's central bank system, and each bank registers a name below.
EXTRA_SUFFIXES = ("bank.in", "fin.in")
_extract = tldextract.TLDExtract(suffix_list_urls=(), cache_dir=None, extra_suffixes=EXTRA_SUFFIXES)
_extract_private = tldextract.TLDExtract(
    suffix_list_urls=(),
    cache_dir=None,
    extra_suffixes=EXTRA_SUFFIXES,
    include_psl_private_domains=True,
)


class InvalidURL(ValueError):
    """The text cannot be checked as a web link. The message is safe to show to users."""


@dataclass(frozen=True)
class Link:
    url: str  # the link with a scheme
    scheme_given: bool  # False when we had to add http:// ourselves
    parts: SplitResult
    host: str  # lower-case, without a trailing dot, Unicode if it was punycode
    ascii_host: str  # the same host as browsers send it
    subdomain: str  # "login.secure" in login.secure.example.co.in
    name: str  # "example"
    suffix: str  # "co.in"
    ip: str | None  # normalised IP address, when the host is one

    @property
    def registered_domain(self) -> str:
        """The part someone has to register: example.co.in. An IP address stands for itself."""
        if self.ip:
            return self.host
        return f"{self.name}.{self.suffix}" if self.suffix else self.host

    @property
    def ascii_host_domain(self) -> str:
        """The registered domain in the form that registries and DNS use."""
        labels = 1 + len(self.suffix.split("."))
        return self.host if self.ip else ".".join(self.ascii_host.split(".")[-labels:])

    @property
    def path_and_query(self) -> str:
        query = f"?{self.parts.query}" if self.parts.query else ""
        return self.parts.path + query


def parse_link(raw: str) -> Link:
    if not isinstance(raw, str):
        raise InvalidURL("Please send the link as text.")
    text = raw.strip()
    if not text:
        raise InvalidURL("Please enter a link to check.")
    if len(text) > MAX_URL_LENGTH:
        raise InvalidURL(f"That link is too long. The limit is {MAX_URL_LENGTH} characters.")
    if re.search(r"[\s\x00-\x1f\x7f]", text):
        raise InvalidURL(
            "A link can't contain spaces. To check a whole message, use the Message tab."
        )

    # Browsers treat backslashes as forward slashes, and attackers use that to hide the host.
    text = text.replace("\\", "/")
    scheme_given = bool(re.match(r"^[a-z][a-z0-9+.-]*://", text, re.I))
    if not scheme_given:
        if re.match(r"^(javascript|data|vbscript|file|mailto|tel|blob):", text, re.I):
            raise InvalidURL("Only web links (http and https) can be checked.")
        text = f"http://{text}"

    try:
        parts = urlsplit(text)
        host = (parts.hostname or "").rstrip(".").lower()
        _ = parts.port  # raises ValueError when the port is not valid
    except ValueError as error:
        raise InvalidURL("That doesn't look like a valid web address.") from error
    if parts.scheme.lower() not in {"http", "https"}:
        raise InvalidURL("Only web links (http and https) can be checked.")

    ip = _as_ip(host)
    if ip:
        return Link(text, scheme_given, parts, host, host, "", host, "", ip)

    ascii_host, unicode_host = _host_forms(host)
    split = _extract(ascii_host)
    if not split.suffix or not split.domain:
        raise InvalidURL(
            "That doesn't look like a real web address. Check the ending, such as .com or .in."
        )
    name = _to_unicode(split.domain)
    subdomain = _to_unicode(split.subdomain)
    return Link(
        text, scheme_given, parts, unicode_host, ascii_host, subdomain, name, split.suffix, None
    )


def hosting_platform(link: Link) -> str | None:
    """Return "github.io" for user.github.io, where anyone can publish a site."""
    split = _extract_private(link.ascii_host)
    return split.suffix if split.is_private and split.domain else None


def _as_ip(host: str) -> str | None:
    """Recognise ordinary IP addresses and the disguised forms browsers also accept."""
    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        pass
    pieces = host.split(".")
    if not 1 <= len(pieces) <= 4 or not all(re.fullmatch(r"0x[0-9a-f]*|\d+", p) for p in pieces):
        return None
    try:
        numbers = [
            int(p, 16)
            if p.startswith("0x") and len(p) > 2
            else int(p, 8)
            if len(p) > 1 and p.startswith("0") and not p.startswith("0x")
            else int(p.replace("0x", "0"))
            for p in pieces
        ]
    except ValueError:
        return None
    *leading, last = numbers
    if any(n > 255 for n in leading) or last >= 256 ** (4 - len(leading)):
        return None
    value = last
    for position, number in enumerate(leading):
        value += number << (8 * (3 - position))
    return str(ipaddress.IPv4Address(value))


def _host_forms(host: str) -> tuple[str, str]:
    """Return the punycode and Unicode spellings of a host, or reject it."""
    labels = []
    for label in host.split("."):
        if not label or len(label) > 63:
            raise InvalidURL("That doesn't look like a valid web address.")
        if label.isascii():
            if not re.fullmatch(r"[a-z0-9_]([a-z0-9_-]*[a-z0-9_])?", label):
                raise InvalidURL("That doesn't look like a valid web address.")
            labels.append(label)
            continue
        try:
            labels.append("xn--" + label.encode("punycode").decode("ascii"))
        except UnicodeError as error:
            raise InvalidURL("That doesn't look like a valid web address.") from error
    ascii_host = ".".join(labels)
    if len(ascii_host) > 253:
        raise InvalidURL("That doesn't look like a valid web address.")
    return ascii_host, _to_unicode(ascii_host)


def _to_unicode(host: str) -> str:
    def decode(label: str) -> str:
        if not label.startswith("xn--"):
            return label
        try:
            return label[4:].encode("ascii").decode("punycode")
        except UnicodeError:
            return label

    return ".".join(decode(label) for label in host.split("."))
