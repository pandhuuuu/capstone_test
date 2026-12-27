# apps/analytics/deduplication.py
"""
Mesin deduplikasi teks berbasis TF-IDF + Cosine Similarity (Python murni).
Dirancang ringan tanpa dependensi scikit-learn agar kompatibel dengan batas
serverless Vercel (250 MB) dan akurat dalam memisahkan kejadian seismik berbeda wilayah.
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


def _same_seismic_event(art_a: dict, art_b: dict) -> bool:
    """
    Memeriksa apakah dua laporan seismik (BMKG/USGS) merujuk gempa yang sama
    berdasarkan kedekatan waktu (<= 15 menit) dan jarak koordinat (<= 3.0 derajat) atau provinsi sama.
    Mencegah template teks BMKG/USGS menggabungkan gempa di pulau berbeda.
    """
    ts_a = art_a.get("_pub_ts")
    ts_b = art_b.get("_pub_ts")
    if ts_a is not None and ts_b is not None:
        if abs(ts_a - ts_b) > 900:  # > 15 menit -> pasti gempa berbeda
            return False

    lat_a, lon_a = art_a.get("lat"), art_a.get("lon")
    lat_b, lon_b = art_b.get("lat"), art_b.get("lon")
    if lat_a is not None and lon_a is not None and lat_b is not None and lon_b is not None:
        return math.hypot(lat_a - lat_b, lon_a - lon_b) <= 3.0

    prov_a = art_a.get("_prov_code")
    prov_b = art_b.get("_prov_code")
    if prov_a and prov_b:
        return prov_a == prov_b

    return False


def _same_quake_cross_source(art_a: dict, art_b: dict) -> bool:
    """
    Mendeteksi dua berita/data gempa (BMKG + media berita, atau dua media berita)
    yang melaporkan gempa yang sama berdasarkan kesamaan provinsi, magnitudo (<= 0.3),
    dan rentang waktu <= 6 jam.
    """
    mag_a = art_a.get("magnitude")
    mag_b = art_b.get("magnitude")
    if mag_a is None or mag_b is None:
        return False
    if abs(float(mag_a) - float(mag_b)) > 0.3:
        return False

    prov_a = art_a.get("_prov_code")
    prov_b = art_b.get("_prov_code")
    if not prov_a or not prov_b or prov_a != prov_b:
        return False

    ts_a = art_a.get("_pub_ts")
    ts_b = art_b.get("_pub_ts")
    if ts_a is not None and ts_b is not None and abs(ts_a - ts_b) > 21600:  # 6 jam
        return False

    return True


class DeduplicationEngine:
    def __init__(self, threshold: float = 0.60, high_threshold: float = 0.85):
        self.threshold = threshold
        self.high_threshold = max(threshold, high_threshold)

    def _should_merge(self, lead: dict, candidate: dict, sim_score: float) -> tuple[bool, float]:
        is_seismic_a = lead.get("event_type") == "SEISMIC"
        is_seismic_b = candidate.get("event_type") == "SEISMIC"

        # Khusus pasangan data seismik BMKG/USGS: gunakan pencocokan waktu + koordinat/provinsi
        if is_seismic_a and is_seismic_b:
            if _same_seismic_event(lead, candidate):
                return True, max(sim_score, 0.90)
            return False, sim_score

        # Pasangan berita gempa lintas sumber (misal BMKG vs Detik/TVRI) pada gempa & provinsi sama
        cat_a = lead.get("_cat_id")
        cat_b = candidate.get("_cat_id")
        if cat_a and cat_a == cat_b and _same_quake_cross_source(lead, candidate):
            return True, max(sim_score, 0.88)

        if sim_score < self.threshold:
            return False, sim_score

        if cat_a and cat_b and cat_a != cat_b:
            return False, sim_score

        prov_a = lead.get("_prov_code")
        prov_b = candidate.get("_prov_code")
        if prov_a and prov_b and prov_a != prov_b:
            # Beda provinsi hanya digabung jika teks sangat identik (lapis 1)
            return sim_score >= self.high_threshold, sim_score

        return True, sim_score

    def cluster_articles(self, articles: list[dict]) -> list[dict]:
        """
        articles: list of dicts with 'title', 'summary', 'source_name'/'source'
        Mengembalikan kelompok klaster kejadian hasil deduplikasi.
        """
        if not articles:
            return []

        cleaned_texts = [
            clean_text(a.get("_raw_text") or f"{a.get('title', '')} {a.get('summary', '')}")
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
                if j in visited:
                    continue
                ok, eff_score = self._should_merge(articles[i], articles[j], sim_matrix[i][j])
                if ok:
                    item_copy = dict(articles[j])
                    item_copy["similarity_score"] = round(eff_score, 4)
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
