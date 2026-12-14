import hashlib
import sqlite3
from datetime import datetime, timezone
from .normalize import clean_text, normalize_ar

SCHEMA = """
PRAGMA foreign_keys=ON;
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS folders (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS documents (
 id INTEGER PRIMARY KEY, folder_id INTEGER NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL,
 cleaned TEXT NOT NULL DEFAULT '',
 normalized TEXT NOT NULL, sha256 TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'manual',
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 FOREIGN KEY(folder_id) REFERENCES folders(id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_folder_hash ON documents(folder_id, sha256);
CREATE INDEX IF NOT EXISTS idx_documents_folder ON documents(folder_id);
CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(title, content, content='documents', content_rowid='id', tokenize='unicode61 remove_diacritics 2');
CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN INSERT INTO documents_fts(rowid,title,content) VALUES(new.id,new.title,new.normalized); END;
CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN INSERT INTO documents_fts(documents_fts,rowid,title,content) VALUES('delete',old.id,old.title,old.normalized); END;
CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
 INSERT INTO documents_fts(documents_fts,rowid,title,content) VALUES('delete',old.id,old.title,old.normalized);
 INSERT INTO documents_fts(rowid,title,content) VALUES(new.id,new.title,new.normalized);
END;
"""

def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def open_db(db_path):
    db = sqlite3.connect(str(db_path))
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA busy_timeout=5000")
        had_fts = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='documents_fts'").fetchone() is not None
        db.executescript(SCHEMA)
    except sqlite3.OperationalError as exc:
        db.close()
        if "fts5" in str(exc).lower():
            raise RuntimeError("SQLite FTS5 غير متاح في هذا الجهاز") from exc
        raise
    _migrate_documents(db, had_fts)
    db.commit()
    return db

def _migrate_documents(db, had_fts):
    columns = {row[1] for row in db.execute("PRAGMA table_info(documents)")}
    if "cleaned" not in columns:
        db.execute("ALTER TABLE documents ADD COLUMN cleaned TEXT NOT NULL DEFAULT ''")
    db.execute("DROP TRIGGER IF EXISTS documents_au")
    changed = False
    rows = db.execute("SELECT id,content,cleaned FROM documents").fetchall()
    for row in rows:
        cleaned = clean_text(row[1])
        if row[2] != cleaned:
            changed = True
            db.execute(
                "UPDATE documents SET cleaned=?,normalized=? WHERE id=?",
                (cleaned, normalize_ar(cleaned), row[0]),
            )
    if had_fts and changed:
        db.execute("DELETE FROM documents_fts")
        db.execute("INSERT INTO documents_fts(rowid,title,content) SELECT id,title,normalized FROM documents")
    elif not had_fts:
        db.execute("INSERT INTO documents_fts(rowid,title,content) SELECT id,title,normalized FROM documents")
    db.executescript("""
    CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
      INSERT INTO documents_fts(documents_fts,rowid,title,content) VALUES('delete',old.id,old.title,old.normalized);
      INSERT INTO documents_fts(rowid,title,content) VALUES(new.id,new.title,new.normalized);
    END;
    """)
    db.execute("PRAGMA user_version=1")

def close_db(db):
    """إغلاق اتصال SQLite بعد انتهاء العملية، بما في ذلك الجسر Android."""
    if db is not None:
        db.close()

def create_folder(db, name, commit=True):
    name = (name or "").strip()
    if not name: return None
    try:
        cur = db.execute("INSERT INTO folders(name,created_at) VALUES(?,?)", (name, _now()))
        if commit:
            db.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None

def list_folders(db):
    return [dict(r) for r in db.execute("SELECT id,name,created_at FROM folders ORDER BY name COLLATE NOCASE")]

def delete_folder(db, folder_id):
    cur = db.execute("DELETE FROM folders WHERE id=?", (folder_id,)); db.commit(); return cur.rowcount > 0

def add_document(db, folder_id, content, source="manual", title=None, normalized=None, commit=True):
    content = content or ""
    if not content.strip(): return "empty"
    if not db.execute("SELECT 1 FROM folders WHERE id=?", (folder_id,)).fetchone(): return "folder_not_found"
    digest = _hash(content)
    if db.execute("SELECT 1 FROM documents WHERE folder_id=? AND sha256=?", (folder_id, digest)).fetchone(): return "duplicate"
    title = (title or " ".join(content.split())[:80]).strip() or "بدون عنوان"
    cleaned = clean_text(content)
    now = _now()
    cur = db.execute("""INSERT INTO documents(folder_id,title,content,cleaned,normalized,sha256,source,created_at,updated_at)
                       VALUES(?,?,?,?,?,?,?,?,?)""", (folder_id,title,content,cleaned,normalized or normalize_ar(cleaned),digest,source,now,now))
    if commit:
        db.commit()
    return str(cur.lastrowid)

def get_document(db, doc_id):
    row = db.execute("""SELECT d.*, f.name AS folder_name FROM documents d
                       JOIN folders f ON f.id=d.folder_id WHERE d.id=?""", (doc_id,)).fetchone()
    return dict(row) if row else None

def list_documents(db, folder_id=None):
    query = """SELECT d.id,d.folder_id,d.title,d.source,d.created_at,d.updated_at,f.name AS folder_name
               FROM documents d JOIN folders f ON f.id=d.folder_id"""
    params = ()
    if folder_id is not None: query += " WHERE d.folder_id=?"; params = (folder_id,)
    query += " ORDER BY d.updated_at DESC"
    return [dict(r) for r in db.execute(query, params)]

def update_document(db, doc_id, content, title=None):
    content = content or ""
    if not content.strip(): return "empty"
    current = get_document(db, doc_id)
    if not current: return "not_found"
    digest = _hash(content)
    if db.execute("SELECT 1 FROM documents WHERE folder_id=? AND sha256=? AND id!=?", (current["folder_id"],digest,doc_id)).fetchone(): return "duplicate"
    title = (title or current["title"]).strip() or "بدون عنوان"
    cleaned = clean_text(content)
    db.execute("""UPDATE documents SET title=?,content=?,cleaned=?,normalized=?,sha256=?,updated_at=? WHERE id=?""", (title,content,cleaned,normalize_ar(cleaned),digest,_now(),doc_id))
    db.commit(); return "ok"

def delete_document(db, doc_id):
    cur = db.execute("DELETE FROM documents WHERE id=?", (doc_id,)); db.commit(); return cur.rowcount > 0

def stats(db):
    return {"folders": db.execute("SELECT COUNT(*) FROM folders").fetchone()[0], "documents": db.execute("SELECT COUNT(*) FROM documents").fetchone()[0], "characters": db.execute("SELECT COALESCE(SUM(length(content)),0) FROM documents").fetchone()[0]}
