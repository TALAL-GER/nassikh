import argparse
import sqlite3
from pathlib import Path

from core.db import open_db
from core.pipeline import add_file
from core.searcher import search

DB_PATH = Path("knowledge.db")

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd")
    add = sub.add_parser("add")
    add.add_argument("file")
    srch = sub.add_parser("search")
    srch.add_argument("query")
    srch.add_argument("--limit", type=int, default=20)
    args = parser.parse_args()

    if args.cmd == "add":
        db = open_db(DB_PATH)
        add_file(db, args.file)
        db.close()
    elif args.cmd == "search":
        db = open_db(DB_PATH)
        results = search(db, args.query, limit=args.limit)
        for r in results:
            print(f"[{r['id']}] p{r['page']} {r.get('snippet','')}")
            print(f"    {r.get('raw','')[:200]}")
        db.close()

if __name__ == "__main__":
    main()
