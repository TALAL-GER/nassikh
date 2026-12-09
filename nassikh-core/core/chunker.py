import re

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?.…،؛؟])\s+")
_PARAGRAPH_SPLIT = re.compile(r"\n\s*\n")
_WHITESPACE_COLLAPSE = re.compile(r"\s+")


def _split_sentences(text: str) -> list[str]:
    return [p.strip() for p in _SENTENCE_SPLIT.split(text) if p.strip()]


def _hard_split(text: str, max_chars: int, overlap: int) -> list[str]:
    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        chunks.append(text[start:end])
        if end >= n:
            break
        start = end - overlap
        if start < 0:
            start = end
    return chunks


def chunk_text(text: str, max_chars: int = 800, overlap: int = 100) -> list[str]:
    if not text:
        return []
    text = _WHITESPACE_COLLAPSE.sub(" ", text).strip()
    if not text:
        return []
    if max_chars <= 0:
        raise ValueError("max_chars must be positive")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must be non-negative and smaller than max_chars")
    if len(text) <= max_chars:
        return [text]

    min_size = max(1, max_chars // 8)
    chunks: list[str] = []

    for para in _PARAGRAPH_SPLIT.split(text):
        para = para.strip()
        if not para:
            continue
        if len(para) <= max_chars:
            chunks.append(para)
            continue
        for sentence in _split_sentences(para):
            sentence = sentence.strip()
            if not sentence:
                continue
            if len(sentence) > max_chars:
                chunks.extend(_hard_split(sentence, max_chars, overlap))
            else:
                chunks.append(sentence)

    merged: list[str] = []
    current = ""
    for chunk in chunks:
        if not current:
            current = chunk
            continue
        candidate = current + " " + chunk
        if len(candidate) <= max_chars:
            current = candidate
        else:
            merged.append(current)
            current = chunk
    if current:
        merged.append(current)

    if overlap > 0 and len(merged) > 1:
        overlapped: list[str] = [merged[0]]
        for prev, cur in zip(merged, merged[1:]):
            tail = prev[-overlap:]
            overlapped.append(tail + " " + cur if tail else cur)
        merged = overlapped

    result = [c.strip() for c in merged if c.strip()]
    if len(result) <= 1:
        return result
    return [c for c in result if len(c) >= min_size]
