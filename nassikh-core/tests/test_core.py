from core.api import add_text, get_full_document, search_hybrid, update_text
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


def test_backup_roundtrip(tmp_path):
    from core.api import export_library, import_library
    db = open_db(tmp_path / "knowledge.db")
    folder = create_folder(db, "قوانين")
    add_text(db, folder, "نص قانوني محفوظ")
    backup = export_library(db)
    db2 = open_db(tmp_path / "restored.db")
    result = import_library(db2, backup)
    assert result["added"] == 1
    assert search_hybrid(db2, "قانوني")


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
    content = "# [معلومة] *مهمة* 😊 @ناسخ"
    doc_id = add_text(db, folder, content)
    assert doc_id.isdigit()
    stored = get_full_document(db, int(doc_id))
    assert stored["content"] == content
    assert search_hybrid(db, "معلومة مهمة ناسخ")
