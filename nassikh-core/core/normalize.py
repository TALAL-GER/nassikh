import re
import unicodedata
_DIACRITICS = re.compile(r"[\u064B-\u065F\u0670]")
_ALEF = re.compile(r"[إأآٱ]")

def normalize_ar(text):
    text = unicodedata.normalize("NFC", text or "")
    text = _DIACRITICS.sub("", text)
    text = _ALEF.sub("ا", text).replace("ى", "ي")
    return re.sub(r"\s+", " ", text).strip()
