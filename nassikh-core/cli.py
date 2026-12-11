#!/usr/bin/env python3
"""ناسخ — واجهة سطر الأوامر."""
import argparse
import sys
from pathlib import Path

from core.db import (
    open_db, list_documents, get_document, delete_document,
    update_document_metadata, list_chunks, stats as db_stats,
)
from core.pipeline import add_file, add_directory
from core.searcher import search as do_search


DEFAULT_DB = "knowledge.db"


def cmd_add(args):
    db = open_db(args.db)
    ok = add_file(db, args.path, kind=args.kind, lang=args.lang)
    print("✓" if ok else "— لم يُضف (مكرر أو غير مدعوم)")


def cmd_add_dir(args):
    db = open_db(args.db)
    n = add_directory(db, args.path, kind=args.kind, lang=args.lang)
    print(f"✓ أُضيف {n} ملف")


def cmd_list(args):
    db = open_db(args.db)
    docs = list_documents(db, kind=args.kind)
    if not docs:
        print("(المكتبة فارغة)")
        return
    print(f"{'#':<5} {'النوع':<10} {'صفحات':<7} {'حروف':<10} {'العنوان'}")
    print("─" * 70)
    for d in docs:
        print(f"{d['id']:<5} {d['kind'] or '—':<10} {d['pages'] or 0:<7} "
              f"{d['text_length'] or 0:<10} {d['title']}")


def cmd_show(args):
    db = open_db(args.db)
    doc = get_document(db, args.doc_id)
    if not doc:
        print(f"✗ لا توجد وثيقة برقم {args.doc_id}")
        return
    print(f"# {doc['id']} — {doc['title']}")
    print(f"النوع: {doc['kind']}")
    print(f"الصفحات: {doc['pages']}")
    print(f"الحروف: {doc['text_length']}")
    print(f"أُضيف: {doc['added_at']}")
    print(f"المسار: {doc['path']}")
    print()
    print("─ مقاطع ─")
    for c in list_chunks(db, args.doc_id, limit=args.limit):
        preview = (c["raw"] or "")[:200].replace("\n", " ")
        print(f"[صفحة {c['page']}] {preview}...")


def cmd_delete(args):
    db = open_db(args.db)
    ok = delete_document(db, args.doc_id)
    print("✓ حُذفت" if ok else "✗ لم تُوجد")


def cmd_rename(args):
    db = open_db(args.db)
    ok = update_document_metadata(db, args.doc_id, title=args.title)
    print("✓" if ok else "✗")


def cmd_kind(args):
    db = open_db(args.db)
    ok = update_document_metadata(db, args.doc_id, kind=args.kind)
    print("✓" if ok else "✗")


def cmd_search(args):
    db = open_db(args.db)
    results = do_search(db, " ".join(args.query), limit=args.limit)
    if not results:
        print("لا نتائج.")
        return
    for r in results:
        print(f"\n━━━ {r['title']}  [صفحة {r['page'] or '—'}]  ({r['kind']})")
        print(f"    {r['snippet']}")


def cmd_stats(args):
    db = open_db(args.db)
    s = db_stats(db)
    print(f"الوثائق: {s['documents']}")
    print(f"المقاطع: {s['chunks']}")
    print(f"إجمالي الحروف: {s['characters']:,}")
    if s['by_kind']:
        print("\nحسب النوع:")
        for k, n in s['by_kind'].items():
            print(f"  {k or '—':15s} {n}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="nassikh", description="ناسخ — قاعدة معرفة شخصية")
    p.add_argument("--db", default=DEFAULT_DB)
    p.add_argument("--lang", default="ara+eng")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add");     a.add_argument("path"); a.add_argument("--kind", default="book"); a.set_defaults(func=cmd_add)
    a = sub.add_parser("add-dir"); a.add_argument("path"); a.add_argument("--kind", default="book"); a.set_defaults(func=cmd_add_dir)
    a = sub.add_parser("list");    a.add_argument("--kind", default=None); a.set_defaults(func=cmd_list)
    a = sub.add_parser("show");    a.add_argument("doc_id", type=int); a.add_argument("--limit", type=int, default=20); a.set_defaults(func=cmd_show)
    a = sub.add_parser("delete");  a.add_argument("doc_id", type=int); a.set_defaults(func=cmd_delete)
    a = sub.add_parser("rename");  a.add_argument("doc_id", type=int); a.add_argument("title"); a.set_defaults(func=cmd_rename)
    a = sub.add_parser("kind");    a.add_argument("doc_id", type=int); a.add_argument("kind"); a.set_defaults(func=cmd_kind)
    a = sub.add_parser("search");  a.add_argument("query", nargs="+"); a.add_argument("--limit", type=int, default=20); a.set_defaults(func=cmd_search)
    a = sub.add_parser("stats");   a.set_defaults(func=cmd_stats)

    args = p.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
