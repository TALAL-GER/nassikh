import json
from .db import add_document, create_folder, delete_document, get_document, list_folders, update_document
from .ingest import from_any
from .searcher import search

def add_text(db, folder_id, text, source="manual", title=None):
    return add_document(db, folder_id, text, source=source, title=title)

def search_hybrid(db, query, limit=20):
    return search(db, query, limit=limit)

def get_full_document(db, doc_id):
    return get_document(db, doc_id)

def update_text(db, doc_id, text, title=None):
    return update_document(db, doc_id, text, title)

def remove_document(db, doc_id):
    return delete_document(db, doc_id)

def import_file(db, folder_id, path, source=None, title=None):
    text = from_any(path)
    if not text:
        return "empty"
    return add_document(db, folder_id, text, source=source or str(path), title=title)

def export_document(db, doc_id, fmt="txt"):
    doc = get_document(db, doc_id)
    if not doc:
        return ""
    if fmt == "json":
        return json.dumps(doc, ensure_ascii=False, indent=2)
    if fmt == "md":
        return f"# {doc['title']}\n\nالتصنيف: {doc['folder_name']}\n\n{doc['content']}"
    return doc["content"]

def export_library(db):
    """نسخة احتياطية JSON محلية، لا تتصل بالإنترنت."""
    documents = []
    for folder in list_folders(db):
        rows = db.execute("SELECT id,title,content,cleaned,source,created_at,updated_at FROM documents WHERE folder_id=? ORDER BY id", (folder["id"],)).fetchall()
        records = []
        for row in rows:
            record = dict(row)
            record["original_text"] = record["content"]
            record["cleaned_text"] = record["cleaned"]
            records.append(record)
        documents.append({"folder": folder["name"], "documents": records})
    return json.dumps({"format": "nassikh-backup", "version": 1, "folders": documents}, ensure_ascii=False, indent=2)

def import_library(db, backup_text):
    """استعادة نسخة JSON محلية. التكرارات لا تستبدل النصوص الموجودة."""
    try:
        payload = json.loads(backup_text)
        if payload.get("format") != "nassikh-backup":
            return {"status": "invalid", "added": 0, "duplicates": 0}
        added = duplicates = 0
        for group in payload.get("folders", []):
            folder_id = next((f["id"] for f in list_folders(db) if f["name"] == group.get("folder")), None)
            if folder_id is None:
                folder_id = create_folder(db, group.get("folder", "مستورد"))
            if not folder_id:
                continue
            for doc in group.get("documents", []):
                original = doc.get("content", doc.get("original_text", ""))
                result = add_document(db, folder_id, original, source=doc.get("source", "backup"), title=doc.get("title"))
                if result == "duplicate": duplicates += 1
                elif str(result).isdigit(): added += 1
        return {"status": "ok", "added": added, "duplicates": duplicates}
    except (ValueError, TypeError, KeyError):
        return {"status": "invalid", "added": 0, "duplicates": 0}
