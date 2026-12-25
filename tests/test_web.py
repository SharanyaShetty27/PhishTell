import json

import pytest

from phishtell import create_app
from phishtell.limits import RateLimiter


@pytest.fixture
def client():
    return create_app(TESTING=True, SCANS_PER_MINUTE=1000).test_client()


@pytest.mark.parametrize(
    "path", ["/", "/how-it-works", "/practice", "/api/health", "/api/practice"]
)
def test_pages_open(client, path):
    assert client.get(path).status_code == 200


def test_scan_returns_a_result(client):
    reply = client.post("/api/scan", json={"url": "https://paypa1.com"})
    assert reply.status_code == 200
    assert reply.json["level"] == "high"
    assert reply.headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize(
    "body",
    ["{", "null", '["x"]', "5", "{}", '{"url": 123}', '{"url": ["a"]}', '{"url": "http://[abc"}'],
)
@pytest.mark.parametrize("path", ["/api/scan", "/api/scan-message"])
def test_odd_requests_never_crash(client, path, body):
    reply = client.post(path, data=body, content_type="application/json")
    assert reply.status_code == 400
    assert reply.json["error"]


def test_huge_requests_are_refused(client):
    reply = client.post("/api/scan", json={"url": "https://a.com/" + "a" * 100_000})
    assert reply.status_code == 413


def test_security_headers_are_set(client):
    headers = client.get("/").headers
    assert "script-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_too_many_scans_are_slowed_down():
    client = create_app(SCANS_PER_MINUTE=2).test_client()
    codes = [client.post("/api/scan", json={"url": "a.com"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_limiter_forgets_after_a_minute():
    limiter = RateLimiter(1)
    assert limiter.allow("a", now=0)
    assert not limiter.allow("a", now=59)
    assert limiter.allow("b", now=59)
    assert limiter.allow("a", now=60)


def test_practice_answers_match_the_scanner(client):
    for question in json.loads(client.get("/api/practice").data):
        level = client.post("/api/scan", json={"url": question["link"]}).json["level"]
        assert (level != "low") == question["phishing"], question["link"]
