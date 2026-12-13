import re
import unicodedata

_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670]")
_ALEF = re.compile(r"[إأآٱ]")
_SEARCH_MARKUP = re.compile(r"[#@\[\]\{\}\*_`~|<>]+")
_ZERO_WIDTH = re.compile(r"[\u200B-\u200F\u202A-\u202E\u2060\uFEFF]")


def normalize_ar(text):
    """ينشئ نسخة بحث خفيفة، مع إبقاء النص الأصلي كما استلمه المستخدم."""
    text = unicodedata.normalize("NFC", text or "")
    text = _ZERO_WIDTH.sub("", text)
    text = _DIACRITICS.sub("", text)
    text = _ALEF.sub("ا", text).replace("ى", "ي")
    text = _SEARCH_MARKUP.sub(" ", text)
    text = "".join(
        " " if unicodedata.category(char) in {"So", "Sk"} else char
        for char in text
    )
    return re.sub(r"\s+", " ", text).strip()
