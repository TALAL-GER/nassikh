from core.api import add_text, export_library, get_full_document, search_hybrid, update_text
from core.db import create_folder, delete_document, list_documents, open_db
from core.ingest import from_any


def test_paste_search_update_delete(tmp_path):
    db = open_db(tmp_path / "knowledge.db")
    folder = create_folder(db, "سوابق مدنية")
    doc_id = add_text(db, folder, "حكمت المحكمة في دعوى مدنية تتعلق بعقد البيع")
    assert doc_id.isdigit()
    assert add_text(db, folder, "حكمت المحكمة في دعوى مدنية تتعلق بعقد البيع") == "duplicate"
    results = search_hybrid(db, "عقد البيع")
    assert len(results) == 1 and results[0]["id"] == int(doc_id)
    assert update_text(db, int(doc_id), "نص معدل عن عقد الإيجار", "قرار معدل") == "ok"
    assert search_hybrid(db, "الإيجار")[0]["title"] == "قرار معدل"
    assert db.execute("SELECT COUNT(*) FROM documents_fts WHERE documents_fts MATCH 'البيع'").fetchone()[0] == 0
    assert db.execute("DELETE FROM documents WHERE id=?", (int(doc_id),)).rowcount == 1
    db.commit()
    assert list_documents(db) == []


def test_full_document_and_folder_cascade(tmp_path):
    db = open_db(tmp_path / "knowledge.db")
    folder = create_folder(db, "مذكرات")
    doc_id = int(add_text(db, folder, "مذكرة قانونية كاملة"))
    assert get_full_document(db, doc_id)["folder_name"] == "مذكرات"
    db.execute("DELETE FROM folders WHERE id=?", (folder,)); db.commit()
    assert get_full_document(db, doc_id) is None


def test_plain_ingest(tmp_path):
    path = tmp_path / "note.txt"
    path.write_text("نص عربي واضح", encoding="utf-8")
    assert from_any(path) == "نص عربي واضح"
    assert from_any(tmp_path / "scan.pdf") == ""

    html = tmp_path / "note.html"
    html.write_text(
        "<html><head><style>ignore</style></head><body>"
        "<h1>عنوان</h1><p>فقرة مهمة</p><ul><li>عنصر</li></ul>"
        "<table><tr><td>اسم</td><td>قيمة</td></tr></table>"
        "</body></html>",
        encoding="utf-8",
    )
    html_text = from_any(html)
    assert "عنوان" in html_text and "فقرة مهمة" in html_text
    assert "• عنصر" in html_text and "اسم" in html_text and "قيمة" in html_text

    from zipfile import ZIP_DEFLATED, ZipFile
    docx = tmp_path / "note.docx"
    document_xml = """<?xml version="1.0" encoding="UTF-8"?>
    <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
      <w:body>
        <w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>عنوان DOCX</w:t></w:r></w:p>
        <w:p><w:r><w:t>فقرة DOCX</w:t></w:r></w:p>
        <w:tbl><w:tr><w:tc><w:p><w:r><w:t>اسم</w:t></w:r></w:p></w:tc>
          <w:tc><w:p><w:r><w:t>قيمة</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
      </w:body>
    </w:document>"""
    with ZipFile(docx, "w", ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", document_xml)
    docx_text = from_any(docx)
    assert "عنوان DOCX" in docx_text and "فقرة DOCX" in docx_text
    assert "اسم | قيمة" in docx_text

    broken = tmp_path / "broken.docx"
    broken.write_bytes(b"not a docx")
    assert from_any(broken) == ""


def test_ingest_rejects_oversized_input(tmp_path):
    from core.ingest import MAX_INPUT_BYTES

    oversized = tmp_path / "oversized.txt"
    with oversized.open("wb") as target:
        target.truncate(MAX_INPUT_BYTES + 1)
    assert from_any(oversized) == ""


def test_backup_roundtrip(tmp_path):
    import json
    from core.api import export_library, import_library
    db = open_db(tmp_path / "knowledge.db")
    folder = create_folder(db, "قوانين")
    add_text(db, folder, "نص قانوني محفوظ")
    backup = export_library(db)
    payload = json.loads(backup)
    assert payload["schema_version"] == 2
    assert payload["counts"] == {"folders": 1, "documents": 1}
    assert payload["backup_id"] and payload["created_at"]
    assert payload["folders"][0]["documents"][0]["cleaned_text"] == "نص قانوني محفوظ"
    db2 = open_db(tmp_path / "restored.db")
    result = import_library(db2, backup)
    assert result["added"] == 1
    assert search_hybrid(db2, "قانوني")


def test_folder_export_markdown_and_jsonl(tmp_path):
    import json
    from core.api import export_folder

    db = open_db(tmp_path / "knowledge.db")
    folder = create_folder(db, "سوابق")
    add_text(db, folder, "النص الخام\n# مع زخرفة 😊", source="manual", title="سابقة أولى")

    markdown = export_folder(db, folder, "md")
    assert markdown.startswith("# سوابق")
    assert "## 1. سابقة أولى" in markdown
    assert "النص الخام\n# مع زخرفة 😊" in markdown

    jsonl = export_folder(db, folder, "jsonl")
    record = json.loads(jsonl)
    assert record["folder"] == "سوابق"
    assert record["original_text"] == "النص الخام\n# مع زخرفة 😊"
    assert record["cleaned_text"]


def test_backup_validation_and_atomic_restore(tmp_path):
    import json
    from core.api import import_library

    db = open_db(tmp_path / "knowledge.db")
    payload = {
        "format": "nassikh-backup",
        "schema_version": 2,
        "folders": [
            {"folder": "سيُلغى عند الفشل", "documents": [{"content": "نص أول"}]},
            {"folder": "", "documents": [{"content": "نص ثان"}]},
        ],
    }
    result = import_library(db, json.dumps(payload, ensure_ascii=False))
    assert result["status"] == "invalid"
    assert not db.execute("SELECT 1 FROM folders WHERE name=?", ("سيُلغى عند الفشل",)).fetchone()

    invalid = import_library(db, "{not-json")
    assert invalid["status"] == "invalid"


def test_sqlite_connection_settings_and_duplicate_scope(tmp_path):
    db = open_db(tmp_path / "knowledge.db")
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert db.execute("PRAGMA busy_timeout").fetchone()[0] >= 5000

    first_folder = create_folder(db, "الأول")
    second_folder = create_folder(db, "الثاني")
    content = "معلومة محفوظة"
    assert add_text(db, first_folder, content).isdigit()
    assert add_text(db, first_folder, content) == "duplicate"
    assert add_text(db, second_folder, content).isdigit()


def test_search_normalization_removes_light_markup_and_emoji(tmp_path):
    db = open_db(tmp_path / "knowledge.db")
    folder = create_folder(db, "ملاحظات")
    content = "\n# [معلومة] *مهمة* 😊 @ناسخ\n"
    doc_id = add_text(db, folder, content)
    assert doc_id.isdigit()
    stored = get_full_document(db, int(doc_id))
    assert stored["content"] == content
    assert search_hybrid(db, "معلومة مهمة ناسخ")


def test_raw_cleaned_normalized_layers_and_legacy_migration(tmp_path):
    import sqlite3

    path = tmp_path / "legacy.db"
    legacy = sqlite3.connect(path)
    legacy.executescript("""
        CREATE TABLE folders (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
        CREATE TABLE documents (
            id INTEGER PRIMARY KEY, folder_id INTEGER NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL,
            normalized TEXT NOT NULL, sha256 TEXT NOT NULL, source TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        INSERT INTO folders VALUES (1, 'قديم', '2026-01-01T00:00:00+00:00');
        INSERT INTO documents VALUES (1, 1, 'عنوان', '# [معلومة] 😊', 'معلومة', 'legacy-hash', 'manual', '2026-01-01T00:00:00+00:00', '2026-01-01T00:00:00+00:00');
    """)
    legacy.commit()
    legacy.close()

    db = open_db(path)
    document = get_full_document(db, 1)
    assert document["content"] == "# [معلومة] 😊"
    assert document["cleaned"] == "معلومة"
    assert search_hybrid(db, "معلومة")

    backup = export_library(db)
    assert '"original_text": "# [معلومة] 😊"' in backup
    assert '"cleaned_text": "معلومة"' in backup
