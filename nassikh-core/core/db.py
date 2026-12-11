# core/db.py
import sqlite3

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    sha256 TEXT UNIQUE,
    path TEXT,
    title TEXT,
    kind TEXT,
    source TEXT,
    pages INTEGER,
    text_length INTEGER,
    added_at TEXT,
    meta TEXT
);

CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY,
    doc_id INTEGER NOT NULL,
    page INTEGER,
    ord INTEGER,
    text TEXT NOT NULL,
    raw TEXT,
    FOREIGN KEY(doc_id) REFERENCES documents(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
    text,
    content='chunks',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vocab USING fts5vocab(chunks_fts, 'row');

CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
    INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.id, old.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
    INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES ('delete', old.id, old.text);
    INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
END;
"""


def open_db(db_path) -> sqlite3.Connection:
    db = sqlite3.connect(str(db_path))
    try:
        db.executescript(SCHEMA)
    except sqlite3.OperationalError as e:
        if "fts5" in str(e).lower():
            raise RuntimeError("هذه النسخة من SQLite لا تدعم FTS5.") from e
        raise
    db.commit()
    return db


# ═════════════════════════ دوال الإدارة (للواجهات) ═════════════════════════

def list_documents(db, kind=None) -> list[dict]:
    """يعيد قائمة الوثائق، اختياريًا مفلترة حسب النوع."""
    if kind:
        rows = db.execute(
            "SELECT id, title, kind, pages, text_length, added_at, path "
            "FROM documents WHERE kind = ? ORDER BY added_at DESC", (kind,)
        ).fetchall()
    else:
        rows = db.execute(
            "SELECT id, title, kind, pages, text_length, added_at, path "
            "FROM documents ORDER BY added_at DESC"
        ).fetchall()
    keys = ("id", "title", "kind", "pages", "text_length", "added_at", "path")
    return [dict(zip(keys, r)) for r in rows]


def get_document(db, doc_id: int) -> dict | None:
    """يعيد بيانات وثيقة واحدة، أو None."""
    row = db.execute(
        "SELECT id, title, kind, pages, text_length, added_at, path, meta "
        "FROM documents WHERE id = ?", (doc_id,)
    ).fetchone()
    if not row:
        return None
    keys = ("id", "title", "kind", "pages", "text_length", "added_at", "path", "meta")
    return dict(zip(keys, row))


def delete_document(db, doc_id: int) -> bool:
    """يحذف وثيقة وكل مقاطعها (بفضل ON DELETE CASCADE)."""
    cur = db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    db.commit()
    return cur.rowcount > 0


def update_document_metadata(db, doc_id: int, title=None, kind=None) -> bool:
    """يحدّث العنوان أو النوع. أي منهما None يعني لا تغيير."""
    updates = []
    params = []
    if title is not None:
        updates.append("title = ?")
        params.append(title)
    if kind is not None:
        updates.append("kind = ?")
        params.append(kind)
    if not updates:
        return False
    params.append(doc_id)
    cur = db.execute(f"UPDATE documents SET {', '.join(updates)} WHERE id = ?", params)
    db.commit()
    return cur.rowcount > 0


def list_chunks(db, doc_id: int, limit: int = 100) -> list[dict]:
    """يعيد مقاطع وثيقة معينة (لعرضها في واجهة القراءة)."""
    rows = db.execute(
        "SELECT id, page, ord, raw FROM chunks WHERE doc_id = ? ORDER BY ord LIMIT ?",
        (doc_id, limit)
    ).fetchall()
    keys = ("id", "page", "ord", "raw")
    return [dict(zip(keys, r)) for r in rows]


def stats(db) -> dict:
    """إحصاءات عامة للمكتبة."""
    total_docs = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    total_chunks = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    total_chars = db.execute("SELECT COALESCE(SUM(text_length),0) FROM documents").fetchone()[0]
    by_kind = {r[0]: r[1] for r in db.execute(
        "SELECT kind, COUNT(*) FROM documents GROUP BY kind ORDER BY 2 DESC"
    ).fetchall()}
    return {
        "documents": total_docs,
        "chunks": total_chunks,
        "characters": total_chars,
        "by_kind": by_kind,
    }
