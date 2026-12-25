import pytest

from phishtell.scanner import scan_message
from phishtell.scanner.message import find_links
from phishtell.scanner.parser import InvalidURL


@pytest.mark.parametrize(
    "text",
    [
        "Your SBI account will be blocked today. Update PAN at http://sbi-yono-kyc.top/update",
        "Congratulations! You have won Rs 25 lakh in the KBC lottery. Call to claim your prize",
        "Scan this code and enter your UPI PIN to receive Rs 5000",
        "Electricity will be disconnected tonight at 9.30 pm. Call the officer immediately",
        "Earn up to Rs 5000 daily from your phone. Part time job, message now",
    ],
)
def test_scam_messages_are_flagged(text):
    assert scan_message(text)["level"] != "low"


@pytest.mark.parametrize(
    "text",
    [
        "Are we still on for lunch at 1? Menu is at zomato.com/bangalore",
        "Your OTP for login is 482913. Do not share it with anyone. - HDFC Bank",
        "Your order has shipped. Track: https://www.amazon.in/gp/your-account/order-history",
        "Meeting notes are in file.txt, e.g. the plan v2.0. See www.python.org.",
    ],
)
def test_ordinary_messages_stay_low(text):
    assert scan_message(text)["level"] == "low"


def test_links_are_found_without_sentence_punctuation():
    text = "See (https://a.com/x_(y)), b.in/z. Or mail me@c.com! Again: https://a.com/x_(y)"
    assert find_links(text) == ["https://a.com/x_(y)", "b.in/z"]


def test_only_ten_links_are_checked():
    text = " ".join(f"https://site{n}.com" for n in range(30))
    assert len(scan_message(text)["links"]) == 10


@pytest.mark.parametrize("text", ["", "  ", None, 5, "a" * 10_001])
def test_bad_messages_get_a_clear_error(text):
    with pytest.raises(InvalidURL):
        scan_message(text)


def test_long_hostile_text_is_quick():
    import time

    start = time.perf_counter()
    for text in ("a." * 5000, "share " * 1600, "(" * 10_000, "http://" * 1400):
        scan_message(text)
    assert time.perf_counter() - start < 3
