# apps/analytics/deduplication.py
"""
Mesin deduplikasi teks berbasis TF-IDF + Cosine Similarity (Python murni).
Dirancang ringan tanpa dependensi scikit-learn agar kompatibel dengan batas
serverless Vercel (250 MB) dan cepat saat scraping berita harian.
"""
import math
import re
from collections import Counter

ID_STOPWORDS = {
    "yang", "di", "dan", "ke", "dari", "ini", "itu", "untuk", "pada", "adalah", "dengan",
    "oleh", "dalam", "setelah", "mulai", "hingga", "sehingga", "akibat", "merendam",
    "warga", "puluhan", "ratusan", "setinggi", "kawasan", "pemukiman", "jalur", "badan",
    "mengatakan", "terjadi", "saat", "juga", "tersebut", "ada", "bisa", "lebih",
    "akan", "telah", "para", "atau", "tidak", "namun", "karena", "agar", "masih",
}


def clean_text(text: str) -> str:
    text = (text or "").lower()
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    tokens = [w for w in text.split() if w not in ID_STOPWORDS and len(w) > 2]
    return " ".join(tokens)


def compute_tfidf_similarity_matrix(cleaned_docs: list[str]) -> list[list[float]]:
    """Menghitung matriks Cosine Similarity berbasis TF-IDF (smoothed IDF)."""
    n = len(cleaned_docs)
    if n == 0:
        return []

    tokenized = [doc.split() for doc in cleaned_docs]
    df: Counter[str] = Counter()
    for tokens in tokenized:
        for term in set(tokens):
            df[term] += 1

    idf = {
        term: math.log((1 + n) / (1 + count)) + 1.0
        for term, count in df.items()
    }

    vectors: list[dict[str, float]] = []
    norms: list[float] = []
    for tokens in tokenized:
        if not tokens:
            vectors.append({})
            norms.append(0.0)
            continue
        tf = Counter(tokens)
        vec = {term: (freq * idf[term]) for term, freq in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values()))
        vectors.append(vec)
        norms.append(norm)

    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        matrix[i][i] = 1.0 if norms[i] > 0 else 0.0
        for j in range(i + 1, n):
            if norms[i] == 0 or norms[j] == 0:
                score = 0.0
            else:
                va, vb = vectors[i], vectors[j]
                if len(va) > len(vb):
                    va, vb = vb, va
                dot = sum(val * vb.get(term, 0.0) for term, val in va.items())
                score = dot / (norms[i] * norms[j])
            matrix[i][j] = score
            matrix[j][i] = score
    return matrix


def pairwise_similarity(text_a: str, text_b: str) -> float:
    mat = compute_tfidf_similarity_matrix([clean_text(text_a), clean_text(text_b)])
    return mat[0][1] if len(mat) == 2 else 0.0


class DeduplicationEngine:
    def __init__(self, threshold: float = 0.60):
        self.threshold = threshold

    def cluster_articles(self, articles: list[dict]) -> list[dict]:
        """
        articles: list of dicts with 'title', 'summary', 'source_name'/'source'
        Mengembalikan kelompok klaster kejadian hasil deduplikasi.
        """
        if not articles:
            return []

        cleaned_texts = [
            clean_text(f"{a.get('title', '')} {a.get('summary', '')}")
            for a in articles
        ]
        sim_matrix = compute_tfidf_similarity_matrix(cleaned_texts)

        visited = set()
        clusters = []

        for i in range(len(articles)):
            if i in visited:
                continue

            current_cluster = [articles[i]]
            visited.add(i)

            for j in range(i + 1, len(articles)):
                if j not in visited and sim_matrix[i][j] >= self.threshold:
                    item_copy = dict(articles[j])
                    item_copy["similarity_score"] = round(sim_matrix[i][j], 4)
                    current_cluster.append(item_copy)
                    visited.add(j)

            clusters.append(
                {
                    "lead_article": current_cluster[0],
                    "all_articles": current_cluster,
                    "total_sources": len(current_cluster),
                    "is_duplicated": len(current_cluster) > 1,
                }
            )

        return clusters
