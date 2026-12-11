import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .db import open_db
from .extractor import extract_text_from_pdf, ocr_image_or_scanned_pdf
from .repairer import repair_pdf
from .normalize import normalize_ar
from .chunker import chunk_text


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def detect_file(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        pages = extract_text_from_pdf(path)
        if pages and sum(len(p) for p in pages) > 100:
            return "pdf-text"
        return "pdf-scanned-or-corrupt"
    if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}:
        return "image"
    if path.suffix.lower() in {".txt", ".md", ".csv"}:
        return "text"
    return "unknown"


def add_file(db: sqlite3.Connection, file_path: str | Path, kind: str = "book", lang: str = "ara") -> bool:
    p = Path(file_path).expanduser().resolve()
    if not p.exists():
        print(f"✗ ملف غير موجود: {p}")
        return False

    file_type = detect_file(p)
    print(f"  نوع الملف المكتشف: {file_type}")

    pages_text = None

    if file_type == "pdf-text":
        pages_text = extract_text_from_pdf(p)

    elif file_type == "pdf-scanned-or-corrupt":
        print("  محاولة إصلاح PDF...")
        repaired = repair_pdf(p)
        pages_text = extract_text_from_pdf(repaired)
        if not pages_text or sum(len(x) for x in pages_text) < 50:
            print("  لا يوجد نص، تشغيل OCR...")
            pages_text = ocr_image_or_scanned_pdf(repaired, lang=lang)

    elif file_type == "image":
        print("  تشغيل OCR على الصورة...")
        pages_text = ocr_image_or_scanned_pdf(p, lang=lang)

    elif file_type == "text":
        pages_text = [p.read_text(encoding="utf-8", errors="replace")]

    if not pages_text:
        print("✗ لم نستطع استخراج نص من هذا الملف.")
        return False

    pages_text = [t for t in pages_text if t and t.strip()]
    if not pages_text:
        return False

    sha = sha256_of(p)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    try:
        cur = db.execute(
            "INSERT INTO documents(sha256,path,title,kind,source,pages,text_length,added_at,meta)"
            " VALUES(?,?,?,?,?,?,?,?,?)",
            (sha, str(p), p.stem, kind, "disk", len(pages_text),
             sum(len(t) for t in pages_text), now,
             json.dumps({"ext": p.suffix}, ensure_ascii=False)),
        )
    except sqlite3.IntegrityError:
        print("  (الملف موجود مسبقًا، تم تجاهله)")
        return False

    doc_id = cur.lastrowid
    ordn = 0
    for pno, text in enumerate(pages_text, 1):
        for chunk in chunk_text(text):
            db.execute(
                "INSERT INTO chunks(doc_id, page, ord, text, raw) VALUES(?,?,?,?,?)",
                (doc_id, pno, ordn, normalize_ar(chunk), chunk),
            )
            ordn += 1

    db.commit()
    print(f"✓ أُضيف: {p.name} ({len(pages_text)} صفحة، {ordn} مقطع)")
    return True


def add_directory(db, dir_path, kind: str = "book", lang: str = "ara+eng") -> int:
    """يضيف كل ملفات PDF/صور/نصوص في مجلد (متكررًا). يعيد عدد الملفات المضافة."""
    root = Path(dir_path).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        return 0
    supported = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp",
                 ".txt", ".md"}
    count = 0
    for f in sorted(root.rglob("*")):
        if f.is_file() and f.suffix.lower() in supported:
            if add_file(db, f, kind=kind):
                count += 1
                db.commit()
    return count
