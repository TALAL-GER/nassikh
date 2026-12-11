"""استخراج نص PDF — المكتبة القياسية فقط، مع إصلاح النص العربي المعكوس."""
from __future__ import annotations
import re
import zlib

_STREAM_STRICT = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
_STREAM_LOOSE  = re.compile(rb"stream\s(.*?)endstream", re.DOTALL)
_TJ_ARRAY_RE   = re.compile(rb"\[(.*?)\]\s*TJ", re.DOTALL)
_TJ_SINGLE_RE  = re.compile(rb"\(((?:[^()\\]|\\.)*)\)\s*(?:Tj|'|\")", re.DOTALL)
_TJ_HEX_RE     = re.compile(rb"<([0-9A-Fa-f\s]+)>\s*(?:Tj|'|\")")
_STR_IN_ARRAY  = re.compile(rb"\(((?:[^()\\]|\\.)*)\)", re.DOTALL)
_OCTAL_RE      = re.compile(rb"\\([0-7]{1,3})")


def extract_text(path) -> list[str] | None:
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if not data.startswith(b"%PDF"):
        return None

    pages: list[str] = []
    matched = False
    for m in _STREAM_STRICT.finditer(data):
        matched = True
        t = _process_stream(m.group(1))
        if t:
            pages.append(t)
    if not matched:
        for m in _STREAM_LOOSE.finditer(data):
            t = _process_stream(m.group(1))
            if t:
                pages.append(t)
    return pages if pages else None


def _process_stream(stream: bytes) -> str | None:
    content = _try_decompress(stream)
    if content is None:
        content = stream
    return _extract_from_stream(content)


def _try_decompress(stream: bytes) -> bytes | None:
    attempts = [stream, stream.lstrip(b"\r\n"), stream.rstrip(b"\r\n"), stream.strip(b"\r\n")]
    for a in attempts:
        try:
            return zlib.decompress(a)
        except zlib.error:
            pass
    for a in attempts:
        try:
            return zlib.decompress(a, -15)
        except zlib.error:
            pass
    return None


def _extract_from_stream(content: bytes) -> str:
    parts: list[str] = []
    for arr in _TJ_ARRAY_RE.finditer(content):
        for s in _STR_IN_ARRAY.finditer(arr.group(1)):
            parts.append(_decode_pdf_string(s.group(1)))
    for s in _TJ_SINGLE_RE.finditer(content):
        parts.append(_decode_pdf_string(s.group(1)))
    for h in _TJ_HEX_RE.finditer(content):
        hex_clean = re.sub(rb"\s", b"", h.group(1))
        try:
            raw = bytes.fromhex(hex_clean.decode("ascii"))
        except (ValueError, UnicodeDecodeError):
            continue
        parts.append(_decode_raw_bytes(raw))
    return " ".join(p for p in parts if p)


def _decode_pdf_string(s: bytes) -> str:
    def repl(m):
        try:
            return bytes([int(m.group(1), 8) & 0xFF])
        except ValueError:
            return m.group(0)
    s = _OCTAL_RE.sub(repl, s)
    s = s.replace(b"\\\\", b"\x03")
    s = s.replace(b"\\n", b"\n").replace(b"\\r", b"\r").replace(b"\\t", b"\t")
    s = s.replace(b"\\b", b"\b").replace(b"\\f", b"\f")
    s = s.replace(b"\\(", b"\x00").replace(b"\\)", b"\x01")
    s = s.replace(b"\x03", b"\\")
    s = s.replace(b"\x00", b"(").replace(b"\x01", b")")
    return _decode_raw_bytes(s)


def _decode_raw_bytes(raw: bytes) -> str:
    if raw.startswith(b"\xfe\xff"):
        try:
            return raw[2:].decode("utf-16-be", errors="replace")
        except UnicodeDecodeError:
            pass
    if len(raw) >= 2 and len(raw) % 2 == 0 and raw[0] == 0 and raw[1] != 0:
        try:
            return raw.decode("utf-16-be", errors="replace")
        except UnicodeDecodeError:
            pass
    try:
        text = raw.decode("utf-8")
        if any("\u0600" <= c <= "\u06FF" for c in text) or text.isprintable():
            return text
    except UnicodeDecodeError:
        pass
    return raw.decode("latin-1", errors="replace")


# ═════════════════════════ إصلاح النص المعكوس ═════════════════════════

_COMMON_ARABIC_WORDS = {
    "الله", "بسم", "الرحمن", "الرحيم", "من", "في", "على", "إلى", "عن", "أن",
    "قال", "قالت", "هذا", "هذه", "ذلك", "تلك", "الذي", "التي", "الذين",
    "كان", "كانت", "يكون", "تكون", "لا", "ما", "هل", "ثم", "قد", "كل",
    "بعد", "قبل", "بين", "عند", "حتى", "إذا", "لو", "أو", "و", "ف",
    "باب", "فصل", "كتاب", "مسألة", "الحمد", "لله", "صلى", "عليه", "وسلم",
}


def _is_arabic_text(s: str) -> bool:
    if not s:
        return False
    arabic_count = sum(1 for c in s if '\u0600' <= c <= '\u06FF')
    return arabic_count > len(s) * 0.4


def _is_reversed_arabic(text: str) -> bool:
    """يكتشف إن كان النص العربي معكوساً حرفياً."""
    if not _is_arabic_text(text):
        return False
    sample = text[:800]
    words = re.findall(r'[\u0600-\u06FF]{3,}', sample)
    if not words:
        return False
    reversed_matches = 0
    for w in words:
        reversed_w = w[::-1]
        if reversed_w in _COMMON_ARABIC_WORDS:
            reversed_matches += 1
    return reversed_matches >= 3


def _reverse_arabic_line(line: str) -> str:
    """يعكس ترتيب الكلمات في السطر."""
    return " ".join(word[::-1] for word in line.split())


def _reverse_full_line(line: str) -> str:
    """يعكس السطر بالكامل حرفياً (كل حرف في مكانه)."""
    return line[::-1]


def fix_arabic_direction(pages: list[str]) -> list[str]:
    """
    يفحص كل صفحة:
    - إن كانت معكوسة حرفياً (كل كلمة معكوسة) → يعكس السطر كاملاً.
    - إن كانت معكوسة بالكلمات فقط (كل كلمة صحيحة، ترتيبها معكوس) → يعكس ترتيب الكلمات.
    - إن كانت سليمة → يتركها.
    """
    fixed = []
    for page in pages:
        if _is_reversed_arabic(page):
            lines = page.split("\n")
            # جرب الطريقتين واختر الأفضل
            # الطريقة 1: عكس كل سطر حرفياً
            candidate1 = "\n".join(_reverse_full_line(l) for l in lines)
            # الطريقة 2: عكس ترتيب الكلمات فقط
            candidate2 = "\n".join(_reverse_arabic_line(l) for l in lines)
            
            # اختر الأفضل بناءً على عدد الكلمات العربية الشائعة
            score1 = sum(1 for w in re.findall(r'[\u0600-\u06FF]{3,}', candidate1[:500]) if w in _COMMON_ARABIC_WORDS)
            score2 = sum(1 for w in re.findall(r'[\u0600-\u06FF]{3,}', candidate2[:500]) if w in _COMMON_ARABIC_WORDS)
            
            fixed.append(candidate1 if score1 >= score2 else candidate2)
        else:
            fixed.append(page)
    return fixed
