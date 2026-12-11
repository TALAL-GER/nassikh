import re
import sqlite3
import struct


def _fts_query(q: str) -> str | None:
    q = re.sub(r"[^\w\s\u0600-\u06FF]", " ", q)
    terms = [t for t in q.split() if t]
    if not terms:
        return None
    return " AND ".join(f'"{t}"*' for t in terms)


def _serialize_vector(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)


def _search_fts(db: sqlite3.Connection, query: str, limit: int) -> list[dict]:
    fq = _fts_query(query)
    if not fq:
        return []
    rows = db.execute("""
        SELECT c.id, c.doc_id, c.page, c.raw, c.text,
               d.title, d.path, d.kind,
               snippet(chunks_fts, 0, '«', '»', '…', 16) AS snip,
               bm25(chunks_fts) AS score
        FROM chunks_fts
        JOIN chunks c ON c.id = chunks_fts.rowid
        JOIN documents d ON d.id = c.doc_id
        WHERE chunks_fts MATCH ?
        ORDER BY score
        LIMIT ?
    """, (fq, limit)).fetchall()
    keys = ("id", "doc_id", "page", "raw", "text", "title", "path", "kind", "snippet", "score")
    return [dict(zip(keys, r)) for r in rows]


def _search_vector(db: sqlite3.Connection, query: str, limit: int) -> list[dict]:
    """بحث KNN عبر sqlite-vec. يعيد نتائج بنفس بنية FTS."""
    try:
        from .embedder import is_available, embed_query
        if not is_available():
            return []
        q_vec = embed_query(query)
    except Exception:
        return []

    try:
        rows = db.execute("""
            SELECT v.chunk_id, v.distance
            FROM vec_chunks v
            WHERE v.embedding MATCH ? AND k = ?
            ORDER BY v.distance
        """, (_serialize_vector(q_vec), limit)).fetchall()
    except sqlite3.OperationalError:
        return []

    if not rows:
        return []

    ids = [r[0] for r in rows]
    distances = {r[0]: r[1] for r in rows}
    placeholders = ",".join("?" * len(ids))
    details = db.execute(f"""
        SELECT c.id, c.doc_id, c.page, c.raw, c.text,
               d.title, d.path, d.kind
        FROM chunks c
        JOIN documents d ON d.id = c.doc_id
        WHERE c.id IN ({placeholders})
    """, ids).fetchall()

    keys = ("id", "doc_id", "page", "raw", "text", "title", "path", "kind")
    out = []
    for r in details:
        d = dict(zip(keys, r))
        d["snippet"] = (d["raw"] or "")[:120] + "…"
        d["score"] = distances.get(d["id"], 1.0)
        out.append(d)
    out.sort(key=lambda x: x["score"])
    return out


def search(db: sqlite3.Connection, query: str, limit: int = 20,
           k_rrf: int = 60, use_vector: bool = True) -> list[dict]:
    fts = _search_fts(db, query, limit * 2)
    vec = _search_vector(db, query, limit * 2) if use_vector else []

    if not vec:
        return fts[:limit]

    rrf_scores: dict[int, float] = {}
    merged: dict[int, dict] = {}

    for rank, r in enumerate(fts, 1):
        rrf_scores[r["id"]] = rrf_scores.get(r["id"], 0) + 1.0 / (k_rrf + rank)
        merged.setdefault(r["id"], r)
    for rank, r in enumerate(vec, 1):
        rrf_scores[r["id"]] = rrf_scores.get(r["id"], 0) + 1.0 / (k_rrf + rank)
        merged.setdefault(r["id"], r)

    ranked = sorted(rrf_scores.items(), key=lambda x: -x[1])
    return [merged[cid] for cid, _ in ranked[:limit]]
