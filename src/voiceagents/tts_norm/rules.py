"""Text → speakable text, per clause, language-aware (en / hi via Devanagari detection).

Rule order matters: URLs → booking codes → currency → phones → dates → times →
percent → decimals → bare integers → symbols. Latin-script (Hinglish) clauses get
English number words — that is how code-mixed speakers actually say numbers.
"""

from __future__ import annotations

import re
from datetime import datetime

from voiceagents.tts_norm.numbers import digits_to_words, num_to_words, ordinal_en

DEVANAGARI_RE = re.compile(r"[ऀ-ॿ]")

MONTHS_EN = [
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
]
MONTHS_HI = [
    "जनवरी",
    "फ़रवरी",
    "मार्च",
    "अप्रैल",
    "मई",
    "जून",
    "जुलाई",
    "अगस्त",
    "सितंबर",
    "अक्टूबर",
    "नवंबर",
    "दिसंबर",
]

URL_RE = re.compile(r"https?://\S+|www\.\S+")
CODE_RE = re.compile(r"\b([A-Z]{2}-[A-Z0-9]{3,6})\b")
CUR_RE = re.compile(r"(?:₹|\bRs\.?\s*|\bINR\s*)\s*([\d,]+(?:\.\d{1,2})?)", re.IGNORECASE)
PHONE_SPLIT_RE = re.compile(r"(?:\+?91[\s-]?)?\b([6-9]\d{4})[\s-](\d{5})\b")
PHONE_RE = re.compile(r"(?:\+?91[\s-]?)?\b([6-9]\d{9})\b")
DATE_ISO_RE = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
DATE_DMY_RE = re.compile(r"\b([0-3]?\d)/([01]?\d)(?:/(\d{4}))?\b")
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)(?:\s*([ap])\.?m\.?)?\b", re.IGNORECASE)
PCT_RE = re.compile(r"\b([\d,]+(?:\.\d+)?)\s*%")
DECIMAL_RE = re.compile(r"\b(\d+)\.(\d+)\b")
INT_RE = re.compile(r"\b\d{1,3}(?:,\d{2,3})+\b|\b\d+\b")


def detect_lang(text: str) -> str:
    return "hi" if DEVANAGARI_RE.search(text) else "en"


def _int_words(raw: str, lang: str) -> str:
    digits = raw.replace(",", "")
    if len(digits) > 9:  # long ids: read digit by digit
        return digits_to_words(digits, lang)
    return num_to_words(int(digits), lang)


def _currency_words(raw: str, lang: str) -> str:
    whole_s, _, frac_s = raw.partition(".")
    whole = int(whole_s.replace(",", "") or 0)
    out = num_to_words(whole, lang) + (" रुपये" if lang == "hi" else " rupees")
    if frac_s:
        paise = int(frac_s.ljust(2, "0")[:2])
        if paise:
            if lang == "hi":
                out += " और " + num_to_words(paise, "hi") + " पैसे"
            else:
                out += " and " + num_to_words(paise, "en") + " paise"
    return out


def _code_words(raw: str, lang: str) -> str:
    parts = []
    for ch in raw:
        if ch == "-":
            continue
        parts.append(num_to_words(int(ch), lang) if ch.isdigit() else ch)
    return " ".join(parts)


def _time_words(h: int, m: int, mer: str | None, lang: str) -> str:
    h24 = h
    if mer:
        mer = mer.lower()
        if mer == "p" and h != 12:
            h24 = h + 12
        if mer == "a" and h == 12:
            h24 = 0
    disp = h24 % 12 or 12
    if lang == "hi":
        if 5 <= h24 <= 11:
            period = "सुबह"
        elif 12 <= h24 <= 16:
            period = "दोपहर"
        elif 17 <= h24 <= 20:
            period = "शाम"
        else:
            period = "रात"
        if m == 0:
            return f"{period} {num_to_words(disp, 'hi')} बजे"
        return f"{period} {num_to_words(disp, 'hi')} बजकर {num_to_words(m, 'hi')} मिनट"
    suffix = ""
    if mer is not None or h >= 12:
        suffix = " PM" if 12 <= h24 <= 23 else " AM"
    hour_words = num_to_words(disp, "en")
    if m == 0:
        return hour_words + (suffix if suffix else " o'clock")
    return f"{hour_words} {num_to_words(m, 'en')}{suffix}"


def _date_words(day: int, month: int, year: int | None, lang: str) -> str | None:
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return None
    if lang == "hi":
        out = f"{num_to_words(day, 'hi')} {MONTHS_HI[month - 1]}"
    else:
        out = f"{ordinal_en(day)} {MONTHS_EN[month - 1]}"
    if year and year != datetime.now().year:
        out += " " + num_to_words(year, lang)
    return out


def normalize_clause(text: str, lang: str | None = None) -> str:
    if not text.strip():
        return text
    lang = lang or detect_lang(text)

    text = URL_RE.sub(" ", text)
    text = CODE_RE.sub(lambda m: _code_words(m.group(1), lang), text)
    text = CUR_RE.sub(lambda m: _currency_words(m.group(1), lang), text)
    text = PHONE_SPLIT_RE.sub(lambda m: digits_to_words(m.group(1) + m.group(2), lang), text)
    text = PHONE_RE.sub(lambda m: digits_to_words(m.group(1), lang), text)

    def _iso(m: re.Match) -> str:
        out = _date_words(int(m.group(3)), int(m.group(2)), int(m.group(1)), lang)
        return out if out is not None else m.group(0)

    def _dmy(m: re.Match) -> str:
        year = int(m.group(3)) if m.group(3) else None
        out = _date_words(int(m.group(1)), int(m.group(2)), year, lang)
        return out if out is not None else m.group(0)

    text = DATE_ISO_RE.sub(_iso, text)
    text = DATE_DMY_RE.sub(_dmy, text)
    text = TIME_RE.sub(
        lambda m: _time_words(int(m.group(1)), int(m.group(2)), m.group(3), lang), text
    )
    text = PCT_RE.sub(
        lambda m: (
            _int_words(m.group(1).partition(".")[0], lang)
            + (" प्रतिशत" if lang == "hi" else " percent")
        ),
        text,
    )
    text = DECIMAL_RE.sub(
        lambda m: (
            _int_words(m.group(1), lang)
            + (" दशमलव " if lang == "hi" else " point ")
            + digits_to_words(m.group(2), lang, group=0)
        ),
        text,
    )
    text = INT_RE.sub(lambda m: _int_words(m.group(0), lang), text)
    text = text.replace("&", " और " if lang == "hi" else " and ")
    text = re.sub(r" {2,}", " ", text)
    return text


# ---------------------------------------------------------------- segmentation

_BOUNDARY_CHARS = ".?!।;"


def _flush_point(buf: str, force_after: int = 120) -> int | None:
    """Index AFTER which a prefix is safe to normalize+emit, else None.

    A boundary needs a following char so streamed decimals ("4." + "5") and
    "Rs." are never split; the trailing remainder is flushed at stream end.
    """
    for i, ch in enumerate(buf):
        if ch not in _BOUNDARY_CHARS:
            continue
        if i + 1 >= len(buf):
            break  # end of buffer: wait for more (or final flush)
        nxt = buf[i + 1]
        if ch == ".":
            if nxt.isdigit():
                continue
            if buf[max(0, i - 2) : i].lower() == "rs":
                continue
        return i + 1
    if len(buf) > force_after:
        window = buf[:force_after]
        for j in range(len(window) - 1, 0, -1):
            if window[j] == " " and not window[j + 1 : j + 2].isdigit():
                return j + 1
        return force_after
    return None


def split_segments(text: str) -> list[str]:
    segs = []
    buf = text
    while True:
        cut = _flush_point(buf)
        if cut is None:
            break
        segs.append(buf[:cut])
        buf = buf[cut:]
    if buf:
        segs.append(buf)
    return segs
