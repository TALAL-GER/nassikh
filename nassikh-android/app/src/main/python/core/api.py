"""
واجهة برمجة النواة (Core API) — كل ما تحتاجه الواجهات.
"""
import re
import json
from datetime import datetime
from .db import open_db, create_folder, list_folders, delete_folder, add_document, get_document as db_get_doc, delete_document as db_del_doc
from .searcher import search as db_search
from .ingest import from_text, from_any
from .normalize import normalize_ar

# ═══════════════════════════ البحث السياقي ═══════════════════════════

def _highlight_text(text: str, query: str) -> str:
    """
    يضيف علامات [ ] حول كلمات البحث في النص الكامل.
    """
    terms = [t for t in re.sub(r"[^\w\s\u0600-\u06FF]", " ", normalize_ar(query)).split() if t]
    if not terms: return text
    
    # نبحث عن الكلمات مع مراعاة "ال" التعريف
    pattern = "|".join([re.escape(t) for t in terms])
    # نحيط الكلمة بـ [ ] مع تجاهل التشكيل
    def repl(m):
        return f"[{m.group(0)}]"
    
    try:
        return re.sub(f"({pattern})", repl, text, flags=re.IGNORECASE)
    except Exception:
        return text

def search_advanced(db, query: str, limit: int = 10, offset: int = 0) -> dict:
    """
    بحث سياقي: يعيد النتائج مع مقتطفات أطول، وتظليل للكلمات.
    """
    raw_results = db_search(db, query, limit=limit, offset=offset)
    
    results = []
    for r in raw_results:
        # نبحث في النص الكامل عن أول ظهور للكلمة لنعطي سياقاً أوسع
        content = r["content"]
        terms = [t for t in re.sub(r"[^\w\s\u0600-\u06FF]", " ", normalize_ar(query)).split() if t]
        
        # نأخذ أول 300 حرف كسياق
        context = content[:500] if len(content) > 500 else content
        highlighted = _highlight_text(context, query)
        
        results.append({
            "id": r["id"],
            "title": r["title"],
            "folder_id": r["folder_id"],
            "created_at": r["created_at"],
            "context": highlighted,
            "full_length": len(content)
        })
    return {"query": query, "results": results, "count": len(results)}

# ═══════════════════════════ استرجاع كامل ═══════════════════════════

def get_full_document(db, doc_id: int, query: str = None) -> dict:
    """
    يجلب النص الكامل. إذا تم تمرير query، يظلل الكلمات.
    """
    doc = db_get_doc(db, doc_id)
    if not doc: return None
    
    if query:
        doc["content"] = _highlight_text(doc["content"], query)
    
    # جلب اسم المجلد
    folder = db.execute("SELECT name FROM folders WHERE id=?", (doc["folder_id"],)).fetchone()
    doc["folder_name"] = folder[0] if folder else "غير معروف"
    
    return doc

# ═══════════════════════════ التصدير ═══════════════════════════

def export_document(db, doc_id: int, fmt: str = "md") -> str:
    """يصدر وثيقة واحدة بصيغة md أو txt أو json."""
    doc = get_full_document(db, doc_id)
    if not doc: return ""
    
    if fmt == "json":
        return json.dumps(doc, ensure_ascii=False, indent=2)
    elif fmt == "md":
        return f"# {doc['title']}\n\n**التاريخ:** {doc['created_at']}\n**المجلد:** {doc['folder_name']}\n\n---\n\n{doc['content']}"
    else: # txt
        return doc['content']

def export_folder(db, folder_id: int, fmt: str = "md") -> str:
    """يصدر كل نصوص مجلد كملف واحد."""
    rows = db.execute("SELECT id FROM documents WHERE folder_id = ? ORDER BY id", (folder_id,)).fetchall()
    if not rows: return ""
    
    folder = db.execute("SELECT name FROM folders WHERE id=?", (folder_id,)).fetchone()
    folder_name = folder[0] if folder else "مجلد"
    
    docs = []
    for (doc_id,) in rows:
        docs.append(get_full_document(db, doc_id))
        
    if fmt == "json":
        return json.dumps(docs, ensure_ascii=False, indent=2)
        
    output = [f"# مجلد: {folder_name}\n"]
    for d in docs:
        output.append(f"## {d['title']}\n{d['content']}\n\n{'─'*40}\n")
    return "\n".join(output)

# ═══════════════════════════ الإحصاءات ═══════════════════════════

def get_stats(db) -> dict:
    """إحصاءات شاملة عن قاعدة البيانات."""
    folders = db.execute("SELECT COUNT(*) FROM folders").fetchone()[0]
    docs = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    chars = db.execute("SELECT COALESCE(SUM(length(content)),0) FROM documents").fetchone()[0]
    
    # النصوص لكل مجلد
    per_folder = db.execute("""
        SELECT f.name, COUNT(d.id) 
        FROM folders f LEFT JOIN documents d ON f.id = d.folder_id 
        GROUP BY f.id
    """).fetchall()
    
    return {
        "folders": folders,
        "documents": docs,
        "characters": chars,
        "per_folder": {r[0]: r[1] for r in per_folder}
    }

# ═══════════════════════════ الإدارة ═══════════════════════════

def update_document_text(db, doc_id: int, new_text: str) -> bool:
    """تحديث نص وثيقة (ويتحدث معه فهرس البحث تلقائياً)."""
    try:
        db.execute("UPDATE documents SET content=?, title=? WHERE id=?", (new_text, new_text[:50]+"...", doc_id))
        db.commit()
        return True
    except Exception:
        return False

def add_text_to_folder(db, folder_id: int, text: str, source="api") -> int:
    """إضافة نص بسرعة."""
    return add_document(db, folder_id, text, source=source)
