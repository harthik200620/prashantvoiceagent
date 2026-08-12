from __future__ import annotations

import pytest

from voiceagents.tts_norm.numbers import (
    digits_to_words,
    num_to_words_en,
    num_to_words_hi,
    ordinal_en,
)


@pytest.mark.parametrize(
    ("n", "words"),
    [
        (0, "zero"),
        (7, "seven"),
        (19, "nineteen"),
        (45, "forty-five"),
        (100, "one hundred"),
        (320, "three hundred twenty"),
        (1250, "one thousand two hundred fifty"),
        (150000, "one lakh fifty thousand"),
        (20000000, "two crore"),
        (12345678, "one crore twenty-three lakh forty-five thousand six hundred seventy-eight"),
    ],
)
def test_en_indian_grouping(n, words):
    assert num_to_words_en(n) == words


@pytest.mark.parametrize(
    ("n", "words"),
    [
        (0, "शून्य"),
        (21, "इक्कीस"),
        (55, "पचपन"),
        (99, "निन्यानबे"),
        (100, "एक सौ"),
        (320, "तीन सौ बीस"),
        (1250, "एक हज़ार दो सौ पचास"),
        (150000, "एक लाख पचास हज़ार"),
    ],
)
def test_hi_numbers(n, words):
    assert num_to_words_hi(n) == words


@pytest.mark.parametrize(
    ("n", "words"),
    [
        (1, "first"),
        (4, "fourth"),
        (12, "twelfth"),
        (21, "twenty-first"),
        (30, "thirtieth"),
        (31, "thirty-first"),
    ],
)
def test_ordinals(n, words):
    assert ordinal_en(n) == words


def test_phone_digit_grouping():
    assert (
        digits_to_words("9876543210", "en") == "nine eight seven six five, four three two one zero"
    )
