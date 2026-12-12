import re
from .normalize import normalize_ar

def _terms(query):
    return [t for t in re.findall(r"[\w\u0600-\u06FF]+", normalize_ar(query)) if t]

def _fts_query(query):
    terms = _terms(query)
    if not terms: return None
    expanded=[]
    for term in terms:
        expanded.extend([term, term[2:] if term.startswith("ال") and len(term)>3 else term])
    return " OR ".join(dict.fromkeys('"'+t+'"*' for t in expanded if t))

def search(db, query, limit=20, offset=0):
    fq = _fts_query(query)
    if not fq: return []
    rows = db.execute("""SELECT d.id,d.title,d.folder_id,d.created_at,d.content,f.name AS folder_name,
                               snippet(documents_fts,1,'«','»','…',24) AS snippet,
                               bm25(documents_fts) AS score
                        FROM documents_fts JOIN documents d ON d.id=documents_fts.rowid
                        JOIN folders f ON f.id=d.folder_id WHERE documents_fts MATCH ?
                        ORDER BY score LIMIT ? OFFSET ?""", (fq,limit,offset)).fetchall()
    return [dict(r) for r in rows]
