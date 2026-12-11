import sqlite3
from datetime import datetime

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS folders (
    id INTEGER PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY,
    folder_id INTEGER,
    title TEXT,
    content TEXT NOT NULL,
    sha256 TEXT UNIQUE NOT NULL,
    source TEXT,
    created_at TEXT,
    FOREIGN KEY(folder_id) REFERENCES folders(id) ON DELETE CASCADE
);

CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
    content, title,
    content='documents',
    content_rowid='id',
    tokenize='unicode61 remove_diacritics 2'
);

CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts_vocab USING fts5vocab(documents_fts, 'row');

CREATE TRIGGER IF NOT EXISTS docs_ai AFTER INSERT ON documents BEGIN
    INSERT INTO documents_fts(rowid, content, title) VALUES (new.id, new.content, new.title);
END;
CREATE TRIGGER IF NOT EXISTS docs_ad AFTER DELETE ON documents BEGIN
    INSERT INTO documents_fts(documents_fts, rowid, content, title) VALUES ('delete', old.id, old.content, old.title);
END;
CREATE TRIGGER IF NOT EXISTS docs_au AFTER UPDATE ON documents BEGIN
    INSERT INTO documents_fts(documents_fts, rowid, content, title) VALUES ('delete', old.id, old.content, old.title);
    INSERT INTO documents_fts(rowid, content, title) VALUES (new.id, new.content, new.title);
END;
"""

def open_db(db_path):
    db = sqlite3.connect(str(db_path))
    try:
        db.executescript(SCHEMA)
    except sqlite3.OperationalError as e:
        if "fts5" in str(e).lower():
            raise RuntimeError("SQLite no FTS5 support")
        raise
    db.commit()
    return db

def _now():
    return datetime.now().isoformat(timespec="seconds")

# --- إدارة المجلدات ---
def create_folder(db, name):
    try:
        cur = db.execute("INSERT INTO folders(name, created_at) VALUES(?,?)", (name.strip(), _now()))
        db.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        return None

def list_folders(db):
    rows = db.execute("SELECT id, name, created_at FROM folders ORDER BY name").fetchall()
    return [{"id": r[0], "name": r[1], "created_at": r[2]} for r in rows]

def delete_folder(db, folder_id):
    cur = db.execute("DELETE FROM folders WHERE id=?", (folder_id,))
    db.commit()
    return cur.rowcount > 0

# --- إدارة النصوص ---
def add_document(db, folder_id, content, source="manual", title=None):
    import hashlib
    content = content.strip()
    if not content: 
        return None
        
    # حساب بصمة النص (SHA-256)
    sha256_hash = hashlib.sha256(content.encode('utf-8')).hexdigest()
    
    # التحقق من التكرار
    existing = db.execute("SELECT id FROM documents WHERE sha256 = ?", (sha256_hash,)).fetchone()
    if existing:
        print(f"⚠ النص موجود مسبقاً (رقم {existing[0]}) — تم تجاهل التكرار.")
        return None # أو يمكنك إرجاع existing[0] إذا أردت الإشارة إلى النسخة القديمة
    
    if not title:
        title = " ".join(content.split())[:50] + "..."
    
    try:
        cur = db.execute(
            "INSERT INTO documents(folder_id, title, content, sha256, source, created_at) VALUES(?,?,?,?,?,?)",
            (folder_id, title, content, sha256_hash, source, _now())
        )
        db.commit()
        return cur.lastrowid
    except sqlite3.IntegrityError:
        # في حال حدوث تعارض نادر جداً
        return None

def get_document(db, doc_id):
    r = db.execute("SELECT id, folder_id, title, content, source, created_at FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not r: return None
    return {"id": r[0], "folder_id": r[1], "title": r[2], "content": r[3], "source": r[4], "created_at": r[5]}

def delete_document(db, doc_id):
    cur = db.execute("DELETE FROM documents WHERE id=?", (doc_id,))
    db.commit()
    return cur.rowcount > 0
