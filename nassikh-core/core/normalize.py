import re
import unicodedata

_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670]")
_ALEF       = re.compile(r"[إأآٱ]")
_TAA_MARBUTA = re.compile(r"ة")
_YAA        = re.compile(r"ى")

def normalize_ar(text: str) -> str:
    if not text:
        return ""
    text = unicodedata.normalize("NFC", text)
    text = _DIACRITICS.sub("", text)
    text = _ALEF.sub("ا", text)
    text = _TAA_MARBUTA.sub("ه", text)
    text = _YAA.sub("ي", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()
