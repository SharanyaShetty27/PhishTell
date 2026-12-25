from datetime import datetime, timedelta, timezone

import pytest

from phishtell.scanner import online, scan_url
from phishtell.scanner.online import Online
from tools.update_blocklist import clean


@pytest.fixture
def blocklist(tmp_path):
    path = tmp_path / "list.txt"
    path.write_text("bad-site.com\ngithub.io\npaypal.com\n", encoding="utf-8")
    return Online(path)


def test_known_phishing_site_is_high_risk(blocklist):
    assert scan_url("https://login.bad-site.com/x", blocklist)["level"] == "high"


def test_blocklist_mistakes_do_not_hit_official_or_shared_sites(blocklist):
    for url in ("https://www.paypal.com", "https://someone.github.io/blog"):
        assert "known-phishing" not in {f["id"] for f in scan_url(url, blocklist)["findings"]}


def test_missing_blocklist_is_fine(tmp_path):
    assert Online(tmp_path / "none.txt").blocked == frozenset()


def registered(days_ago):
    return lambda domain: datetime.now(timezone.utc) - timedelta(days=days_ago)


def test_new_domains_are_flagged(monkeypatch):
    monkeypatch.setattr(online, "registration_date", registered(5))
    result = scan_url("https://some-shop.in", Online(check_age=True))
    assert "new-domain" in {f["id"] for f in result["findings"]}


def test_old_domains_are_a_good_sign(monkeypatch):
    monkeypatch.setattr(online, "registration_date", registered(4000))
    result = scan_url("https://some-shop.in", Online(check_age=True))
    assert any("registered about 10 years ago" in sign for sign in result["good_signs"])


def test_age_lookup_failures_change_nothing(monkeypatch):
    def fail(*_, **__):
        raise OSError("offline")

    online.registration_date.cache_clear()
    monkeypatch.setattr(online.urllib.request, "urlopen", fail)
    url = "https://some-shop.in"
    assert scan_url(url, Online(check_age=True))["score"] == scan_url(url)["score"]


def test_downloaded_list_is_cleaned():
    assert clean("# note\nWWW.Bad.com\nbad.com\n<html>\n\n1.2.3.4x y\n") == ["bad.com"]
