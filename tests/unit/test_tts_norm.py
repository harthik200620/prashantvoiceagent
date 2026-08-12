from __future__ import annotations

from datetime import datetime

from voiceagents.tts_norm import normalize_stream, normalize_text


def test_currency_english():
    assert "one thousand two hundred fifty rupees" in normalize_text("That is ₹1,250 total.")
    assert "one lakh fifty thousand rupees" in normalize_text("Budget ₹1,50,000 hai")
    assert "forty-five rupees and fifty paise" in normalize_text("Rs 45.50 only")


def test_currency_hindi_clause():
    out = normalize_text("पनीर टिक्का ₹320 का है।")
    assert "तीन सौ बीस रुपये" in out


def test_phone_numbers():
    expect = "nine eight seven six five, four three two one zero"
    assert expect in normalize_text("Call 9876543210")
    assert expect in normalize_text("Call 98765 43210 today")
    assert expect in normalize_text("Call +91 9876543210")


def test_times():
    assert "seven thirty PM" in normalize_text("Dinner at 7:30 pm")
    assert "seven PM" in normalize_text("We open at 19:00 daily")
    hi = normalize_text("हम 19:30 पर खुलते हैं")
    assert "शाम सात बजकर तीस मिनट" in hi


def test_dates():
    year = datetime.now().year
    out = normalize_text(f"Table on {year}-08-15 please")
    assert "fifteenth August" in out
    assert str(year) not in out  # current year omitted
    nxt = normalize_text(f"Valid till 5/1/{year + 1}")
    assert "fifth January" in nxt and "thousand" in nxt  # year spoken when not current
    assert "fifteenth August" in normalize_text("Book for 15/8 please")


def test_percent_decimal_int():
    assert "twenty percent" in normalize_text("20% off today")
    assert "four point five" in normalize_text("Rated 4.5 stars")
    assert "table for twelve" in normalize_text("A table for 12")


def test_booking_code_spelled_out():
    out = normalize_text("Your code is SR-7K2M.")
    assert "S R seven K two M" in out


def test_url_and_ampersand():
    out = normalize_text("Menu at https://spiceroute.example.in — veg & non-veg")
    assert "https" not in out
    assert "veg and non-veg" in out


def test_plain_text_untouched():
    text = "Namaste! Main Spice Route ki AI assistant bol rahi hoon."
    assert normalize_text(text) == text


async def test_stream_matches_whole_text():
    parts = ["Aap ka total ₹1,2", "50 hai. Call 98765", "43210 par. Dhanyavaad!"]

    async def gen():
        for p in parts:
            yield p

    streamed = "".join([seg async for seg in normalize_stream(gen())])
    assert streamed == normalize_text("".join(parts))
    assert "one thousand two hundred fifty rupees" in streamed
