import json
import uuid
from datetime import datetime, timezone

from .db import add_document, create_folder, get_document, list_folders, update_document
from .ingest import from_any
from .searcher import search

BACKUP_FORMAT = "nassikh-backup"
BACKUP_VERSION = 2
MAX_BACKUP_BYTES = 25 * 1024 * 1024


def add_text(db, folder_id, text, source="manual", title=None):
    return add_document(db, folder_id, text, source=source, title=title)


def search_hybrid(db, query, limit=20):
    return search(db, query, limit=limit)


def get_full_document(db, doc_id):
    return get_document(db, doc_id)


def update_text(db, doc_id, text, title=None):
    return update_document(db, doc_id, text, title)


def remove_document(db, doc_id):
    from .db import delete_document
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


def export_folder(db, folder_id, fmt="md"):
    """يصدر تصنيفاً بصيغة Markdown المقروءة أو JSONL المناسبة للاستيراد."""
    folder = db.execute("SELECT id,name FROM folders WHERE id=?", (folder_id,)).fetchone()
    if not folder or fmt not in {"md", "jsonl"}:
        return ""
    rows = db.execute(
        "SELECT id,title,content,cleaned,normalized,source,created_at,updated_at "
        "FROM documents WHERE folder_id=? ORDER BY id",
        (folder_id,),
    ).fetchall()
    if fmt == "jsonl":
        records = []
        for row in rows:
            record = dict(row)
            record["folder"] = folder["name"]
            record["original_text"] = record["content"]
            record["cleaned_text"] = record["cleaned"]
            records.append(json.dumps(record, ensure_ascii=False, separators=(",", ":")))
        return "\n".join(records) + ("\n" if records else "")

    lines = [f"# {folder['name']}", "", f"عدد النصوص: {len(rows)}", ""]
    for index, row in enumerate(rows, 1):
        lines.extend([
            f"## {index}. {row['title']}",
            "",
            f"المعرّف: {row['id']}",
            f"المصدر: {row['source']}",
            "",
            row["content"],
            "",
            "---",
            "",
        ])
    return "\n".join(lines).rstrip() + "\n"


def export_library(db):
    """ينشئ نسخة محلية تحمل النص الخام والمنظف دون اتصال بالإنترنت."""
    documents = []
    document_count = 0
    for folder in list_folders(db):
        rows = db.execute(
            "SELECT id,title,content,cleaned,source,created_at,updated_at "
            "FROM documents WHERE folder_id=? ORDER BY id",
            (folder["id"],),
        ).fetchall()
        records = []
        for row in rows:
            record = dict(row)
            record["original_text"] = record["content"]
            record["cleaned_text"] = record["cleaned"]
            records.append(record)
        document_count += len(records)
        documents.append({"folder": folder["name"], "documents": records})
    payload = {
        "format": BACKUP_FORMAT,
        "version": BACKUP_VERSION,
        "schema_version": BACKUP_VERSION,
        "backup_id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "counts": {"folders": len(documents), "documents": document_count},
        "folders": documents,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def _validate_backup(payload, backup_text):
    if len(backup_text.encode("utf-8")) > MAX_BACKUP_BYTES:
        return "backup_too_large"
    if not isinstance(payload, dict) or payload.get("format") != BACKUP_FORMAT:
        return "invalid_format"
    version = payload.get("schema_version", payload.get("version", 1))
    if version not in (1, BACKUP_VERSION):
        return "unsupported_version"
    if not isinstance(payload.get("folders", []), list):
        return "invalid_folders"
    for group in payload.get("folders", []):
        if not isinstance(group, dict) or not isinstance(group.get("documents", []), list):
            return "invalid_folder"
        for document in group.get("documents", []):
            if not isinstance(document, dict):
                return "invalid_document"
            if not isinstance(document.get("content", document.get("original_text", "")), str):
                return "invalid_content"
    return None


def import_library(db, backup_text):
    """يستعيد النسخ القديمة والجديدة داخل معاملة واحدة قابلة للتراجع."""
    try:
        payload = json.loads(backup_text)
        error = _validate_backup(payload, backup_text)
        if error:
            return {"status": "invalid", "reason": error, "added": 0, "duplicates": 0}
        added = duplicates = 0
        db.execute("BEGIN")
        for group in payload.get("folders", []):
            folder_id = next((f["id"] for f in list_folders(db) if f["name"] == group.get("folder")), None)
            if folder_id is None:
                folder_id = create_folder(db, group.get("folder", "مستورد"), commit=False)
            if not folder_id:
                raise ValueError("invalid_folder")
            for document in group.get("documents", []):
                original = document.get("content", document.get("original_text", ""))
                result = add_document(
                    db,
                    folder_id,
                    original,
                    source=document.get("source", "backup"),
                    title=document.get("title"),
                    commit=False,
                )
                if result == "duplicate":
                    duplicates += 1
                elif str(result).isdigit():
                    added += 1
        db.commit()
        return {"status": "ok", "added": added, "duplicates": duplicates}
    except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
        db.rollback()
        return {"status": "invalid", "reason": str(exc), "added": 0, "duplicates": 0}
