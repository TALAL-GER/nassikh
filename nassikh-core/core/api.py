import json
from .db import add_document, delete_document, get_document, list_documents, update_document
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
    if not text: return "empty"
    return add_document(db, folder_id, text, source=source or str(path), title=title)

def export_document(db, doc_id, fmt="txt"):
    doc = get_document(db, doc_id)
    if not doc: return ""
    if fmt == "json": return json.dumps(doc, ensure_ascii=False, indent=2)
    if fmt == "md": return f"# {doc['title']}\n\n{doc['content']}"
    return doc["content"]
