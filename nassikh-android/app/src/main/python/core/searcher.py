import re
import difflib
from .normalize import normalize_ar

# قاموس جذور موسّع (قانوني، فقهي، عام)
_ROOTS = {
    "الطاعن": "طعن", "الطعون": "طعن", "طاعن": "طعن", "طعون": "طعن", "مطعون": "طعن",
    "المدعي": "دعو", "مدعي": "دعو", "الدعوى": "دعو", "دعوى": "دعو", "ادعاء": "دعو",
    "المستأنف": "استأنف", "الاستئناف": "استئناف", "مستأنف": "استأنف",
    "الحكم": "حكم", "أحكام": "حكم", "المحكوم": "حكم", "محكوم": "حكم", "حاكم": "حكم",
    "المحكمة": "حكم", "محكمة": "حكم", "محاكم": "حكم", "القاضي": "قضي", "قضاة": "قضي",
    "العقد": "عقد", "عقود": "عقد", "العقود": "عقد", "تعاقد": "عقد", "عاقد": "عقد",
    "البيع": "بيع", "بيوع": "بيع", "المبيع": "بيع", "بائع": "بيع",
    "الشراء": "شري", "شراء": "شري", "المشتري": "شري", "مشتري": "شري",
    "الإيجار": "أجر", "إيجار": "أجر", "المستأجر": "أجر", "مستأجر": "أجر", "الأجرة": "أجر",
    "المحامي": "محو", "محامي": "محو", "المحامين": "محو",
    "المتهم": "تهم", "متهم": "تهم", "الاتهام": "تهم", "تهمة": "تهم",
    "الجريمة": "جرم", "جريمة": "جرم", "جرائم": "جرم", "مجرم": "جرم",
    "العقوبة": "عقب", "عقوبة": "عقب", "عقوبات": "عقب", "معاقبة": "عقب",
    "الحبس": "حبس", "محبوس": "حبس", "حبس": "حبس",
    "الغرامة": "غرم", "غرامة": "غرم", "غرامات": "غرم",
    "القصاص": "قصص", "قصاص": "قصص",
    "الدية": "ديو", "دية": "ديو",
    "الميراث": "ورث", "ميراث": "ورث", "وارث": "ورث", "ورثة": "ورث",
    "الوصية": "وصي", "وصية": "وصي", "موصي": "وصي",
    "الوقف": "وقف", "أوقاف": "وقف", "واقف": "وقف",
    "الزواج": "زوج", "زواج": "زوج", "الزوج": "زوج", "الزوجة": "زوج", "متزوج": "زوج",
    "الطلاق": "طلق", "طلاق": "طلق", "مطلق": "طلق", "المطلقة": "طلق",
    "النفقة": "نفق", "نفقة": "نفق", "ينفق": "نفق",
    "الحضانة": "حضن", "حضانة": "حضن", "حاضن": "حضن",
    "الميراث": "ورث", "الإرث": "ورث", "تركة": "ورث",
    # عربية عامة
    "الله": "أله", "الإله": "أله", "الرحمن": "رحم", "الرحيم": "رحم", "رحمة": "رحم",
    "قال": "قول", "يقول": "قول", "القول": "قول", "أقوال": "قول", "مقول": "قول",
    "كان": "كون", "يكون": "كون", "الكون": "كون", "الكائن": "كون",
    "الأمر": "أمر", "أوامر": "أمر", "المأمور": "أمر", "يأمر": "أمر",
}

_AR_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "ب", "ل", "ف", "و", "ك")
_AR_SUFFIXES = ("ون", "ين", "ان", "ات", "ها", "هم", "هن", "نا", "كم", "كن", "ية", "ه", "ي")

def _stem_arabic(word: str) -> str:
    if word in _ROOTS: return _ROOTS[word]
    if len(word) < 4: return word
    for p in _AR_PREFIXES:
        if word.startswith(p) and len(word) - len(p) >= 3:
            word = word[len(p):]
            break
    if word in _ROOTS: return _ROOTS[word]
    for s in _AR_SUFFIXES:
        if word.endswith(s) and len(word) - len(s) >= 3:
            word = word[:-len(s)]
            break
    if word in _ROOTS: return _ROOTS[word]
    return word

def _safe_terms(q: str) -> list[str]:
    q = re.sub(r"[^\w\s\u0600-\u06FF]", " ", q or "")
    return [t for t in q.split() if t]

def _build_fts_query(terms: list[str], prefix: bool = True) -> str | None:
    if not terms: return None
    expanded_terms = []
    for t in terms:
        expanded_terms.append(t)
        if t.startswith("ال") and len(t) > 3: expanded_terms.append(t[2:])
        elif not t.startswith("ال") and len(t) > 2: expanded_terms.append("ال" + t)
    expanded_terms = list(dict.fromkeys(expanded_terms))
    or_terms = []
    for t in expanded_terms:
        or_terms.append(f'"{t}"*' if prefix else f'"{t}"')
    return " OR ".join(or_terms)

def _run_fts(db, fq: str, limit: int, offset: int = 0) -> list[dict]:
    try:
        rows = db.execute("""
            SELECT d.id, d.title, d.folder_id, d.created_at,
                   snippet(documents_fts, 0, '«', '»', '…', 16) AS snippet,
                   bm25(documents_fts) AS score, d.content
            FROM documents_fts
            JOIN documents d ON d.id = documents_fts.rowid
            WHERE documents_fts MATCH ?
            ORDER BY score LIMIT ? OFFSET ?
        """, (fq, limit, offset)).fetchall()
    except Exception: return []
    return [{"id": r[0], "title": r[1], "folder_id": r[2], "created_at": r[3], "snippet": r[4], "score": r[5], "content": r[6]} for r in rows]

def _expand_with_difflib(db, terms: list[str]) -> list[str]:
    try: vocab = [r[0] for r in db.execute("SELECT term FROM documents_fts_vocab").fetchall()]
    except Exception: return terms
    if not vocab: return terms
    expanded = []
    for t in terms:
        if t in vocab: expanded.append(t); continue
        stemmed = _stem_arabic(t)
        if stemmed != t and stemmed in vocab: expanded.append(stemmed); continue
        matches = difflib.get_close_matches(t, vocab, n=3, cutoff=0.7)
        if not matches and stemmed != t: matches = difflib.get_close_matches(stemmed, vocab, n=3, cutoff=0.7)
        expanded.extend(matches if matches else [t])
    return expanded

def search(db, query: str, limit: int = 20, offset: int = 0, use_fuzzy: bool = True) -> list[dict]:
    terms = _safe_terms(normalize_ar(query))
    if not terms: return []

    # 1) بحث مباشر
    fq = _build_fts_query(terms, prefix=True)
    if fq:
        results = _run_fts(db, fq, limit, offset)
        if results: return results

    # 2) بحث بالتجذيع
    stemmed = [_stem_arabic(t) for t in terms]
    if stemmed != terms:
        fq2 = _build_fts_query(stemmed, prefix=True)
        if fq2:
            results = _run_fts(db, fq2, limit, offset)
            if results: return results

    # 3) بحث ضبابي
    if use_fuzzy:
        expanded = _expand_with_difflib(db, terms)
        if expanded != terms:
            fq3 = _build_fts_query(expanded, prefix=True)
            if fq3:
                results = _run_fts(db, fq3, limit, offset)
                if results: return results

    # 4) كلمات كاملة
    fq4 = _build_fts_query(terms, prefix=False)
    if fq4: return _run_fts(db, fq4, limit, offset)
    return []
