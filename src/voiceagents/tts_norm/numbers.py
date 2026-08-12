"""Number → words in English (Indian grouping: lakh/crore) and Hindi (Devanagari).

Pure functions, no deps — the highest-value unit-test surface in the repo.
"""

from __future__ import annotations

_EN_ONES = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
_EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]

# 0–99, irregular throughout — composition only works from 100 up.
_HI = [
    "शून्य",
    "एक",
    "दो",
    "तीन",
    "चार",
    "पाँच",
    "छह",
    "सात",
    "आठ",
    "नौ",
    "दस",
    "ग्यारह",
    "बारह",
    "तेरह",
    "चौदह",
    "पंद्रह",
    "सोलह",
    "सत्रह",
    "अठारह",
    "उन्नीस",
    "बीस",
    "इक्कीस",
    "बाईस",
    "तेईस",
    "चौबीस",
    "पच्चीस",
    "छब्बीस",
    "सत्ताईस",
    "अट्ठाईस",
    "उनतीस",
    "तीस",
    "इकतीस",
    "बत्तीस",
    "तैंतीस",
    "चौंतीस",
    "पैंतीस",
    "छत्तीस",
    "सैंतीस",
    "अड़तीस",
    "उनतालीस",
    "चालीस",
    "इकतालीस",
    "बयालीस",
    "तैंतालीस",
    "चवालीस",
    "पैंतालीस",
    "छियालीस",
    "सैंतालीस",
    "अड़तालीस",
    "उनचास",
    "पचास",
    "इक्यावन",
    "बावन",
    "तिरपन",
    "चौवन",
    "पचपन",
    "छप्पन",
    "सत्तावन",
    "अट्ठावन",
    "उनसठ",
    "साठ",
    "इकसठ",
    "बासठ",
    "तिरसठ",
    "चौंसठ",
    "पैंसठ",
    "छियासठ",
    "सड़सठ",
    "अड़सठ",
    "उनहत्तर",
    "सत्तर",
    "इकहत्तर",
    "बहत्तर",
    "तिहत्तर",
    "चौहत्तर",
    "पचहत्तर",
    "छिहत्तर",
    "सतहत्तर",
    "अठहत्तर",
    "उन्यासी",
    "अस्सी",
    "इक्यासी",
    "बयासी",
    "तिरासी",
    "चौरासी",
    "पचासी",
    "छियासी",
    "सत्तासी",
    "अट्ठासी",
    "नवासी",
    "नब्बे",
    "इक्यानबे",
    "बानबे",
    "तिरानबे",
    "चौरानबे",
    "पंचानबे",
    "छियानबे",
    "सत्तानबे",
    "अट्ठानबे",
    "निन्यानबे",
]

_MAX_COMPOSED = 10**9 * 100  # beyond 100 crore crore-composition gets silly; read digits


def _en_two(n: int) -> str:
    if n < 20:
        return _EN_ONES[n]
    tens, ones = divmod(n, 10)
    return _EN_TENS[tens] + ("-" + _EN_ONES[ones] if ones else "")


def _en_three(n: int) -> str:
    hundreds, rest = divmod(n, 100)
    parts = []
    if hundreds:
        parts.append(_EN_ONES[hundreds] + " hundred")
    if rest:
        parts.append(_en_two(rest))
    return " ".join(parts)


def num_to_words_en(n: int) -> str:
    """Indian-system English: 1,50,000 -> one lakh fifty thousand."""
    if n < 0:
        return "minus " + num_to_words_en(-n)
    if n == 0:
        return "zero"
    if n >= _MAX_COMPOSED:
        return digits_to_words(str(n), "en")
    crore, rem = divmod(n, 10**7)
    lakh, rem = divmod(rem, 10**5)
    thousand, rem = divmod(rem, 1000)
    parts = []
    if crore:
        parts.append(num_to_words_en(crore) + " crore")
    if lakh:
        parts.append(_en_two(lakh) + " lakh")
    if thousand:
        parts.append(_en_two(thousand) + " thousand")
    if rem:
        parts.append(_en_three(rem))
    return " ".join(parts)


def num_to_words_hi(n: int) -> str:
    if n < 0:
        return "माइनस " + num_to_words_hi(-n)
    if n < 100:
        return _HI[n]
    if n >= _MAX_COMPOSED:
        return digits_to_words(str(n), "hi")
    crore, rem = divmod(n, 10**7)
    lakh, rem = divmod(rem, 10**5)
    thousand, rem = divmod(rem, 1000)
    hundred, rest = divmod(rem, 100)
    parts = []
    if crore:
        parts.append(num_to_words_hi(crore) + " करोड़")
    if lakh:
        parts.append(_HI[lakh] + " लाख")
    if thousand:
        parts.append(_HI[thousand] + " हज़ार")
    if hundred:
        parts.append(_HI[hundred] + " सौ")
    if rest:
        parts.append(_HI[rest])
    return " ".join(parts)


def num_to_words(n: int, lang: str) -> str:
    return num_to_words_hi(n) if lang == "hi" else num_to_words_en(n)


def digits_to_words(digits: str, lang: str, group: int = 5) -> str:
    """Digit-by-digit reading (phone numbers, long ids), comma pause every `group`."""
    table = _HI if lang == "hi" else _EN_ONES
    words = [table[int(d)] for d in digits if d.isdigit()]
    if group and len(words) > group:
        chunks = [" ".join(words[i : i + group]) for i in range(0, len(words), group)]
        return ", ".join(chunks)
    return " ".join(words)


_ORD_SPECIAL = {
    1: "first",
    2: "second",
    3: "third",
    5: "fifth",
    8: "eighth",
    9: "ninth",
    12: "twelfth",
}


def ordinal_en(n: int) -> str:
    """1..31 (dates)."""
    if n in _ORD_SPECIAL:
        return _ORD_SPECIAL[n]
    if n < 20:
        return _EN_ONES[n] + "th"
    if n % 10 == 0:
        return _EN_TENS[n // 10].rstrip("y") + ("ieth" if _EN_TENS[n // 10].endswith("y") else "th")
    tens, ones = divmod(n, 10)
    return _EN_TENS[tens] + "-" + ordinal_en(ones)
