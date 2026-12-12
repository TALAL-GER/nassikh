#!/usr/bin/env python3
import argparse
from pathlib import Path
from core.api import add_text, export_document, import_file, remove_document, search_hybrid, update_text
from core.db import create_folder, get_document, list_documents, list_folders, open_db, stats

def main(argv=None):
    p=argparse.ArgumentParser(prog="nassikh"); p.add_argument("--db",default="knowledge.db"); sub=p.add_subparsers(dest="cmd",required=True)
    x=sub.add_parser("folder"); x.add_argument("name")
    x=sub.add_parser("add"); x.add_argument("folder_id",type=int); x.add_argument("path")
    x=sub.add_parser("paste"); x.add_argument("folder_id",type=int); x.add_argument("text")
    x=sub.add_parser("search"); x.add_argument("query",nargs="+"); x.add_argument("--limit",type=int,default=20)
    x=sub.add_parser("show"); x.add_argument("doc_id",type=int)
    x=sub.add_parser("delete"); x.add_argument("doc_id",type=int)
    x=sub.add_parser("list"); x.add_argument("--folder",type=int)
    x=sub.add_parser("stats")
    a=p.parse_args(argv); db=open_db(a.db)
    if a.cmd=="folder": print(create_folder(db,a.name))
    elif a.cmd=="add": print(import_file(db,a.folder_id,a.path))
    elif a.cmd=="paste": print(add_text(db,a.folder_id,a.text))
    elif a.cmd=="search":
        for r in search_hybrid(db," ".join(a.query),a.limit): print(f"{r['id']}\t{r['folder_name']}\t{r['title']}\n{r['snippet']}\n")
    elif a.cmd=="show": print(export_document(db,a.doc_id))
    elif a.cmd=="delete": print(remove_document(db,a.doc_id))
    elif a.cmd=="list": print(list_documents(db,a.folder))
    elif a.cmd=="stats": print(stats(db))
    return 0
if __name__=="__main__": raise SystemExit(main())
