import math
import re
from collections import Counter
from .normalize import normalize_ar
from .searcher import search as fts_search

def _tokenize(text):
    """تقطيع النص لكلمات (بعد التطبيع)."""
    if not text: return []
    text = normalize_ar(text)
    # استخراج الكلمات فقط (حروف عربية وإنجليزية وأرقام)
    return re.findall(r'[^\s\W]+', text)

def _build_tfidf_index(db):
    """بناء مصفوفة TF-IDF لكل النصوص في قاعدة البيانات."""
    # جلب كل النصوص
    docs = db.execute("SELECT id, content FROM documents").fetchall()
    N = len(docs)
    if N == 0: return {}, {}
    
    df = Counter() # Document Frequency
    doc_tfs = {}   # Term Frequency per document
    
    for doc_id, content in docs:
        tokens = _tokenize(content)
        tf = Counter(tokens)
        doc_tfs[doc_id] = tf
        for term in tf.keys():
            df[term] += 1
            
    # حساب IDF (Inverse Document Frequency)
    idf = {term: math.log((N + 1) / (freq + 1)) + 1 for term, freq in df.items()}
    return doc_tfs, idf

def search_tfidf(db, query, limit=10):
    """بحث Vector (إحصائي) يعيد قائمة (id, score)."""
    doc_tfs, idf = _build_tfidf_index(db)
    if not doc_tfs: return []
    
    query_tokens = _tokenize(query)
    if not query_tokens: return []
    
    query_tf = Counter(query_tokens)
    
    # بناء متجه الاستعلام
    query_vec = {}
    for term, count in query_tf.items():
        if term in idf:
            query_vec[term] = count * idf[term]
            
    q_norm = math.sqrt(sum(v**2 for v in query_vec.values()))
    if q_norm == 0: return []
    
    results = []
    for doc_id, tf in doc_tfs.items():
        doc_vec = {}
        for term, count in tf.items():
            if term in idf:
                doc_vec[term] = count * idf[term]
                
        d_norm = math.sqrt(sum(v**2 for v in doc_vec.values()))
        if d_norm == 0: continue
        
        # حساب التشابه (Cosine Similarity)
        dot_product = sum(query_vec.get(t, 0) * doc_vec.get(t, 0) for t in set(query_vec) & set(doc_vec))
        similarity = dot_product / (q_norm * d_norm)
        
        if similarity > 0.01:
            results.append({"id": doc_id, "score": similarity})
            
    results.sort(key=lambda x: x["score"], reverse=True)
    return results[:limit]

def search_hybrid(db, query, limit=10):
    """
    محرك البحث الهجين (RRF):
    يدمج نتائج FTS5 (الكلمات) مع TF-IDF (المعنى) في ترتيب واحد.
    """
    # 1) نتائج الكلمات المفتاحية
    fts_results = fts_search(db, query, limit=limit*2)
    
    # 2) نتائج الإحصاء (المتجهات)
    tfidf_results = search_tfidf(db, query, limit=limit*2)
    
    # 3) دمج النتائج (Reciprocal Rank Fusion)
    k = 60 # ثابت RRF القياسي
    scores = {}
    doc_map = {}
    
    for rank, r in enumerate(fts_results, 1):
        doc_id = r["id"]
        scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank)
        doc_map[doc_id] = r # نحتفظ ببيانات FTS5 لأنها تحتوي على المقتطفات
        
    for rank, r in enumerate(tfidf_results, 1):
        doc_id = r["id"]
        scores[doc_id] = scores.get(doc_id, 0) + 1.0 / (k + rank)
        if doc_id not in doc_map:
            # إذا وجدنا وثيقة في TF-IDF فقط (لم تظهر في FTS5)، نجلب بياناتها
            row = db.execute("SELECT id, title, folder_id, created_at, content FROM documents WHERE id=?", (doc_id,)).fetchone()
            if row:
                doc_map[doc_id] = {
                    "id": row[0], "title": row[1], "folder_id": row[2],
                    "created_at": row[3], "content": row[4],
                    "snippet": row[4][:150] + "..."
                }
                
    # ترتيب النتائج النهائية
    ranked_ids = sorted(scores.keys(), key=lambda x: scores[x], reverse=True)
    return [doc_map[i] for i in ranked_ids[:limit]]
