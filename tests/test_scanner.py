import pytest

from phishtell.scanner import scan_url
from phishtell.scanner.parser import InvalidURL, parse_link


def ids(url):
    return {finding["id"] for finding in scan_url(url)["findings"]}


@pytest.mark.parametrize(
    ("url", "finding"),
    [
        ("https://paypa1.com", "brand-lookalike"),
        ("https://arnazon.in/orders", "brand-lookalike"),
        ("https://micros0ft-support.com/login", "brand-lookalike"),
        ("https://\u0430pple.com", "brand-lookalike"),  # Cyrillic "a"
        ("https://xn--pple-43d.com", "brand-lookalike"),  # the same address in punycode
        ("https://sbi-kyc.in", "brand-name"),
        ("https://sbi-login.netlify.app", "brand-name"),
        ("https://paypal.com.evil-site.com", "brand-prefix"),
        ("https://icici.bank.in.verify-kyc.com", "brand-prefix"),
        ("https://trusted.com@evil-site.com/", "at-sign"),
        ("http://0x08080808/login", "ip-disguised"),
    ],
)
def test_strong_tricks_are_high_risk(url, finding):
    assert finding in ids(url)
    assert scan_url(url)["level"] == "high"


@pytest.mark.parametrize(
    ("url", "finding"),
    [
        ("https://flipkrat.com", "brand-typo"),
        ("https://bit.ly/3abcd", "shortener"),
        ("http://8.8.8.8/login", "ip"),
        ("http://some-site.in/update.apk", "download"),
        ("https://some-site.in/wp-includes/x/index.php", "hacked-site"),
    ],
)
def test_other_warning_signs_are_never_low(url, finding):
    assert finding in ids(url)
    assert scan_url(url)["level"] != "low"


@pytest.mark.parametrize(
    "url",
    [
        "https://accounts.google.com/signin",
        "https://www.amazon.in/ap/signin?openid.return_to=https%3A%2F%2Fwww.amazon.in%2F&openid.identity=http%3A%2F%2Fspecs.openid.net%2Fauth%2F2.0%2Fidentifier_select",
        "https://retail.onlinesbi.sbi/retail/login.htm",
        "https://netbanking.hdfcbank.com/netbanking/",
        "https://www.icici.bank.in",
        "https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
        "https://incometax.gov.in/iec/foportal/",
        "https://en.wikipedia.org/wiki/Caf%C3%A9",
        "https://stackoverflow.com/questions/1/how-to-update-account-password",
        "https://meltdown-app.netlify.app/",
        "https://www.python.org/",
        "google.com",
    ],
)
def test_real_sites_stay_low(url):
    assert scan_url(url)["level"] == "low"


def test_real_site_is_read_from_the_end():
    link = parse_link("https://hdfcbank.com.verify.example.co.in/kyc")
    assert link.registered_domain == "example.co.in"
    assert link.subdomain == "hdfcbank.com.verify"


def test_official_brand_is_named():
    assert scan_url("https://www.paypal.com")["official_brand"] == "PayPal"
    assert scan_url("https://paypa1.com")["official_brand"] is None


def test_public_pages_do_not_borrow_the_owners_trust():
    result = scan_url("https://sites.google.com/view/bank-kyc-update")
    assert result["official_brand"] is None
    assert "public-page" in {f["id"] for f in result["findings"]}


@pytest.mark.parametrize("address", ["127.0.0.1", "2130706433", "0x7f.1", "0177.0.0.1"])
def test_every_spelling_of_an_ip_address_is_understood(address):
    assert parse_link(f"http://{address}/").ip == "127.0.0.1"


def test_backslashes_cannot_hide_the_host():
    assert scan_url("https://evil-site.com\\@paypal.com")["real_site"] == "evil-site.com"


@pytest.mark.parametrize(
    "text",
    ["", "   ", "hello", "two words.com", "ftp://example.com", "javascript:alert(1)", "http://[abc",
     "http://...", "http://-", "https://example.com:99999", "http://a..com", "https://x.notreal",
     "https://example.com/" + "a" * 3000, None, 12, ["a"]],
)  # fmt: skip
def test_bad_input_gets_a_clear_message(text):
    with pytest.raises(InvalidURL):
        scan_url(text)


@pytest.mark.parametrize(
    "url", ["https://paypa1.com/a", "example.com", "https://xn--pple-43d.com/x", "http://a@b.com/c"]
)
def test_highlighted_pieces_rebuild_the_link(url):
    result = scan_url(url)
    text = "".join(piece["text"] for piece in result["pieces"])
    assert text.endswith(url[-2:])
    site = "".join(p["text"] for p in result["pieces"] if p["mark"].startswith("site"))
    assert site == result["real_site"]


def test_score_is_the_sum_of_its_parts():
    result = scan_url("https://free-gift.xyz/claim")
    parts = sum(f["points"] for f in result["findings"]) + result["model"]["points"]
    assert result["score"] == min(100, parts)


def test_the_model_alone_cannot_reach_high_risk():
    from phishtell.scanner.engine import HIGH, ML_POINTS

    assert max(ML_POINTS.values()) < HIGH
