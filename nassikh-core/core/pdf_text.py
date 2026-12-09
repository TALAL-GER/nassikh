# core/pdf_text.py
"""استخراج نص PDF — المكتبة القياسية فقط."""
from __future__ import annotations
import re
import zlib

# ─── أنماط stream (مرنة مع نهايات الأسطر) ───
_STREAM_STRICT = re.compile(rb"stream\r?\n(.*?)\r?\nendstream", re.DOTALL)
_STREAM_LOOSE  = re.compile(rb"stream\s(.*?)endstream", re.DOTALL)

# ─── عوامل النص في PDF ───
_TJ_ARRAY_RE  = re.compile(rb"\[(.*?)\]\s*TJ", re.DOTALL)
_TJ_SINGLE_RE = re.compile(rb"\(((?:[^()\\]|\\.)*)\)\s*(?:Tj|'|\")", re.DOTALL)
_TJ_HEX_RE    = re.compile(rb"<([0-9A-Fa-f\s]+)>\s*(?:Tj|'|\")")
_STR_IN_ARRAY = re.compile(rb"\(((?:[^()\\]|\\.)*)\)", re.DOTALL)

# ─── Octal escape: \NNN ───
_OCTAL_RE = re.compile(rb"\\([0-7]{1,3})")


def extract_text(path) -> list[str] | None:
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if not data.startswith(b"%PDF"):
        return None

    pages: list[str] = []

    # محاولة 1: strict regex
    matched = False
    for m in _STREAM_STRICT.finditer(data):
        matched = True
        t = _process_stream(m.group(1))
        if t:
            pages.append(t)

    # محاولة 2: loose regex (بعض الملفات لا تضع \n بعد stream)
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
    """محاولات متعددة: zlib، raw deflate، مع/بدون \r\n."""
    attempts = [
        stream,
        stream.lstrip(b"\r\n"),
        stream.rstrip(b"\r\n"),
        stream.strip(b"\r\n"),
    ]
    for a in attempts:
        try:
            return zlib.decompress(a)
        except zlib.error:
            pass
    for a in attempts:
        try:
            return zlib.decompress(a, -15)  # raw deflate
        except zlib.error:
            pass
    return None


def _extract_from_stream(content: bytes) -> str:
    parts: list[str] = []

    # TJ arrays
    for arr in _TJ_ARRAY_RE.finditer(content):
        for s in _STR_IN_ARRAY.finditer(arr.group(1)):
            parts.append(_decode_pdf_string(s.group(1)))

    # Tj / ' / "
    for s in _TJ_SINGLE_RE.finditer(content):
        parts.append(_decode_pdf_string(s.group(1)))

    # Hex <...>
    for h in _TJ_HEX_RE.finditer(content):
        hex_clean = re.sub(rb"\s", b"", h.group(1))
        try:
            raw = bytes.fromhex(hex_clean.decode("ascii"))
        except (ValueError, UnicodeDecodeError):
            continue
        parts.append(_decode_raw_bytes(raw))

    return " ".join(p for p in parts if p)


def _decode_pdf_string(s: bytes) -> str:
    """
    1) فك Octal escapes (\\NNN) → بايتات فعلية.
    2) فك الهروب القياسي (\\( \\) \\\\ \\n \\r \\t).
    3) فك الترميز (UTF-16BE / UTF-8 / Latin-1).
    """
    # 1) Octal
    def repl(m):
        try:
            return bytes([int(m.group(1), 8) & 0xFF])
        except ValueError:
            return m.group(0)
    s = _OCTAL_RE.sub(repl, s)

    # 2) الهروب القياسي — بترتيب آمن
    s = s.replace(b"\\\\", b"\x03")   # حماية الشرطة المزدوجة أولاً
    s = s.replace(b"\\n", b"\n").replace(b"\\r", b"\r").replace(b"\\t", b"\t")
    s = s.replace(b"\\b", b"\b").replace(b"\\f", b"\f")
    s = s.replace(b"\\(", b"\x00").replace(b"\\)", b"\x01")
    s = s.replace(b"\x03", b"\\")
    s = s.replace(b"\x00", b"(").replace(b"\x01", b")")

    # 3) فك الترميز
    return _decode_raw_bytes(s)


def _decode_raw_bytes(raw: bytes) -> str:
    # UTF-16BE مع BOM
    if raw.startswith(b"\xfe\xff"):
        try:
            return raw[2:].decode("utf-16-be", errors="replace")
        except UnicodeDecodeError:
            pass
    # UTF-16BE بدون BOM (حالة شائعة في العربية: البايت الأول دائمًا 0)
    if len(raw) >= 2 and len(raw) % 2 == 0 and raw[0] == 0 and raw[1] != 0:
        try:
            return raw.decode("utf-16-be", errors="replace")
        except UnicodeDecodeError:
            pass
    # UTF-8
    try:
        text = raw.decode("utf-8")
        if any("\u0600" <= c <= "\u06FF" for c in text) or text.isprintable():
            return text
    except UnicodeDecodeError:
        pass
    return raw.decode("latin-1", errors="replace")
