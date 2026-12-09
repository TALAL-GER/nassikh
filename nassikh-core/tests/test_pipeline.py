from pathlib import Path

from core.db import open_db
from core.pipeline import add_file
from core.searcher import search


FIXTURE = Path(__file__).parent / "fixtures" / "sample_text.pdf"


def test_add_file_inserts_docs_and_chunks(tmp_path):
    db = open_db(tmp_path / "knowledge.db")
    ok = add_file(db, FIXTURE)
    assert ok is True
    docs = db.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    chunks = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
    assert docs >= 1
    assert chunks >= 1


def test_search_returns_expected_word(tmp_path):
    db = open_db(tmp_path / "knowledge.db")
    add_file(db, FIXTURE)
    results = search(db, "nnn")
    assert results
    assert any("nnn" in str(r).lower() for r in results)


def test_readd_same_file_returns_false(tmp_path):
    db = open_db(tmp_path / "knowledge.db")
    assert add_file(db, FIXTURE) is True
    assert add_file(db, FIXTURE) is False
