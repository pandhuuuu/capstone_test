# apps/analytics/deduplication.py
"""
Mesin deduplikasi teks berbasis TF-IDF + Cosine Similarity (Python murni).
Dirancang ringan tanpa dependensi scikit-learn agar kompatibel dengan batas
serverless Vercel (250 MB) dan akurat dalam memisahkan kejadian seismik berbeda wilayah.
"""
import math
import re
from collections import Counter
from typing import Iterable

ID_STOPWORDS = {
    "yang", "di", "dan", "ke", "dari", "ini", "itu", "untuk", "pada", "adalah", "dengan",
    "oleh", "dalam", "setelah", "mulai", "hingga", "sehingga", "akibat", "merendam",
    "warga", "puluhan", "ratusan", "setinggi", "kawasan", "pemukiman", "jalur", "badan",
    "mengatakan", "terjadi", "saat", "juga", "tersebut", "ada", "bisa", "lebih",
    "akan", "telah", "para", "atau", "tidak", "namun", "karena", "agar", "masih",
}

# Boilerplate ringkasan otomatis dari Google News RSS agar tidak menghasilkan kesamaan palsu
_BOILERPLATE_SUMMARY_RE = re.compile(
    r"laporan\s+kejadian\s+dari\s+[^\n(]{1,80}\([^)]*\)\s*\.{0,3}\s*"
    r"(?:buka\s+tautan\s+sumber\s+asli\s+untuk\s+membaca\s+kronologi\s+lengkap\.?)?",
    re.IGNORECASE,
)
_BOILERPLATE_TAIL_RE = re.compile(
    r"buka\s+tautan\s+sumber\s+asli\s+untuk\s+membaca\s+kronologi\s+lengkap\.?",
    re.IGNORECASE,
)

# Singkatan/alias wilayah setingkat kota/provinsi (bukan nama lokasi spesifik kelurahan/landmark)
REGION_ALIAS_TOKENS = {
    "jakpus", "jakut", "jakbar", "jaksel", "jaktim", "tangsel", "jabodetabek",
    "jabar", "jateng", "jatim", "dki", "jakarta", "diy", "jogja", "yogyakarta",
    "sumut", "sumbar", "sumsel", "babel", "kepri", "kalsel", "kaltim", "kalbar",
    "kalteng", "kaltara", "sulut", "sulteng", "sulsel", "sultra", "sulbar",
    "ntb", "ntt", "malut", "indonesia", "nasional",
}

# Kata generik kebencanaan, waktu, instansi, portal berita, dan kata kerja umum
# yang TIDAK boleh menjadi sinyal kesamaan lokasi/kejadian spesifik di kota yang sama.
GENERIC_EVENT_TOKENS = ID_STOPWORDS | REGION_ALIAS_TOKENS | {
    # Kata kebencanaan & cuaca umum
    "kebakaran", "terbakar", "titik", "padam", "padamkan", "memadamkan", "dipadamkan",
    "pemadaman", "hangus", "hanguskan", "menghanguskan", "ludes", "melalap", "dilahap",
    "kobaran", "asap", "kabut", "karhutla", "hutan", "lahan", "gambut", "kebun",
    "semak", "belukar", "hotspot", "manggala", "agni", "damkar", "pemadam", "gulkarmat",
    "jago", "merah", "hebat", "besar", "kecil", "parah", "dahsyat", "merembet", "meluas",
    "muncul", "berasal", "penyebab", "korsleting", "listrik",
    "banjir", "bandang", "genangan", "genang", "genangi", "menggenangi", "tergenang",
    "terendam", "rendam", "luapan", "luap", "meluap", "sungai", "kali", "danau",
    "tanggul", "jebol", "ambrol", "hujan", "deras", "lebat", "intensitas", "tinggi",
    "cuaca", "ekstrem", "buruk", "angin", "kencang", "puting", "beliung", "badai",
    "siklon", "tropis", "gelombang", "pasang", "abrasi",
    "longsor", "longsoran", "tanah", "tebing", "runtuh", "ambles", "amblas", "bergerak",
    "pergerakan", "material",
    "gempa", "bumi", "tsunami", "guncang", "mengguncang", "diguncang", "guncangan",
    "magnitudo", "susulan", "kedalaman", "seismik",
    "erupsi", "gunung", "meletus", "letusan", "kawah", "vulkanik", "lahar", "dingin",
    "awan", "panas", "lava", "pijar", "guguran", "kekeringan", "bencana", "alam",
    "darurat", "siaga", "tanggap", "waspada", "status",
    # Kata dampak, objek umum, & kata kerja berita
    "rumah", "permukiman", "pemukiman", "perumahan", "padat", "penduduk", "masyarakat",
    "korban", "jiwa", "orang", "keluarga", "pengungsi", "mengungsi", "evakuasi",
    "dievakuasi", "selamat", "selamatkan", "tewas", "meninggal", "dunia", "luka",
    "berat", "sedang", "ringan", "hilang", "rusak", "kerusakan", "roboh", "ambruk",
    "tumbang", "pohon", "bangunan", "gedung", "fasilitas", "umum", "fasum", "infrastruktur",
    "jalan", "jembatan", "akses", "arus", "lalu", "lintas", "lumpuh", "macet",
    "terputus", "putus", "tertutup", "menutupi", "tertimbun", "tertimpa", "terdampak",
    "dampak", "landa", "melanda", "dilanda", "terjang", "menerjang", "diterjang",
    "unit", "buah", "mobil", "armada", "kendaraan", "dikerahkan", "kerahkan", "terjun",
    "turun", "tangan", "petugas", "personel", "gabungan", "regu", "relawan",
    "bpbd", "bnpb", "bmkg", "basarnas", "polisi", "polres", "polda", "polsek", "polri",
    "pemprov", "pemkot", "pemkab", "pemda", "pemerintah", "kepala", "dinas", "posko",
    "bantuan", "logistik", "sembako", "tenda", "dapur", "penanganan", "pendataan", "upaya",
    "kondisi", "situasi", "terkini", "terbaru", "update", "info", "informasi", "berita",
    "laporan", "melaporkan", "dilaporkan", "kejadian", "peristiwa", "insiden", "tragedi",
    "kronologi", "sumber", "data", "catat", "mencatat", "tercatat", "sebut", "menyebut",
    "sebutkan", "ungkap", "mengungkap", "ungkapkan", "jelaskan", "menjelaskan", "katakan",
    "pastikan", "memastikan", "berhasil", "segera", "langsung", "diduga", "duga",
    "picu", "memicu", "dipicu", "sebab", "sebabkan", "menyebabkan", "disebabkan",
    "akibatnya", "alami", "mengalami", "perkirakan", "diperkirakan", "sementara", "total",
    "jumlah", "ribuan", "belasan", "sejumlah", "beberapa", "banyak", "semua", "seluruh",
    # Bilangan, satuan, waktu, arah, unit administratif
    "satu", "tiga", "empat", "lima", "enam", "tujuh", "delapan", "sembilan", "sepuluh",
    "meter", "sentimeter", "kilometer", "hektar", "hektare", "persen",
    "menit", "detik", "hari", "pagi", "siang", "sore", "malam", "dini", "tadi",
    "kemarin", "besok", "pekan", "minggu", "bulan", "tahun", "senin", "selasa",
    "rabu", "kamis", "jumat", "sabtu", "januari", "februari", "maret", "april",
    "juni", "juli", "agustus", "september", "oktober", "november", "desember",
    "lokasi", "daerah", "wilayah", "area", "tempat", "sekitar", "sekitarnya", "setempat",
    "bagian", "selatan", "utara", "timur", "barat", "tengah", "pusat", "hulu", "hilir",
    "pesisir", "pantai", "laut", "pulau", "kota", "kabupaten", "provinsi", "kecamatan",
    "kelurahan", "desa", "kampung", "dusun", "blok", "gang",
    # Kata tugas & boilerplate
    "buka", "tautan", "asli", "membaca", "lengkap", "sudah", "belum", "kembali", "terus",
    "sempat", "hanya", "saja", "jadi", "menjadi", "dapat", "harus", "perlu", "bukan",
    "tanpa", "serta", "tetapi", "sampai", "ketika", "usai", "sebelum", "sejak", "kini",
    "baru", "lama", "lain", "lainnya", "antara", "yakni", "yaitu", "seperti", "kurang",
    "sangat", "cukup", "paling", "pihak", "soal", "terkait", "begini", "berikut",
    "awal", "mula", "cepat", "lambat", "rendah", "luas",
    # Nama portal berita umum
    "detikcom", "detiknews", "kompas", "kompascom", "okezone", "tribun", "tribunnews",
    "antaranews", "cnnindonesia", "tempo", "sindonews", "liputan6", "kumparan",
    "merdeka", "suara", "viva", "jpnn", "republika", "tvri", "metrotv", "inews",
    "idxchannel", "beritasatu", "medcom", "idntimes", "pikiran", "rakyat", "jawapos",
}


def _strip_boilerplate(text: str) -> str:
    cleaned = _BOILERPLATE_SUMMARY_RE.sub(" ", text or "")
    cleaned = _BOILERPLATE_TAIL_RE.sub(" ", cleaned)
    return cleaned


def clean_text(text: str) -> str:
    text = _strip_boilerplate(text).lower()
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    tokens = [w for w in text.split() if w not in ID_STOPWORDS and len(w) > 2]
    return " ".join(tokens)


def extract_distinctive_tokens(
    text: str,
    *,
    exclude_locations: Iterable[str] = (),
) -> set[str]:
    """
    Mengekstrak token lokasi/topik spesifik (seperti nama kelurahan, jalan, sungai,
    gunung, atau objek khas seperti 'karet', 'tengsin', 'dayeuhkolot', 'citarum', 'lapak')
    dengan membuang stopword, kata generik bencana/berita, angka murni, serta nama
    kabupaten/kota dan provinsi pembanding.
    """
    loc_excluded: set[str] = set()
    for loc_str in exclude_locations:
        if not loc_str:
            continue
        for tok in re.findall(r"[a-z0-9]+", str(loc_str).lower()):
            if tok:
                loc_excluded.add(tok)

    raw = _strip_boilerplate(text).lower()
    raw = re.sub(r"<[^>]+>", " ", raw)
    raw = re.sub(r"[^a-z0-9\s]", " ", raw)
    result: set[str] = set()
    for tok in raw.split():
        if len(tok) < 4 or tok.isdigit() or tok[0].isdigit():
            continue
        if tok in GENERIC_EVENT_TOKENS or tok in loc_excluded:
            continue
        result.add(tok)
    return result


def _norm_loc(value: str | None) -> str:
    return re.sub(r"\s+", " ", (value or "").strip().lower())


def _extract_loc_meta(art: dict) -> dict[str, str]:
    loc = art.get("_loc_match") or {}
    id_wil = (loc.get("id_wilayah") or "").strip()
    parts = [p for p in id_wil.split(".") if p]

    prov_code = (art.get("_prov_code") or (parts[0] if len(parts) >= 1 else "")).strip()
    kab_code = (art.get("_kab_code") or (f"{parts[0]}.{parts[1]}" if len(parts) >= 2 else "")).strip()
    prov_norm = _norm_loc(art.get("_prov_norm") or loc.get("provinsi"))
    kab_norm = _norm_loc(art.get("_kab_norm") or loc.get("kab_kota"))
    kec_norm = _norm_loc(art.get("_kec_norm") or loc.get("kecamatan"))
    return {
        "prov_code": prov_code,
        "kab_code": kab_code,
        "prov_norm": prov_norm,
        "kab_norm": kab_norm,
        "kec_norm": kec_norm,
    }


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


def should_merge_event_records(
    art_a: dict,
    art_b: dict,
    *,
    sim_score: float,
    threshold: float = 0.60,
    high_threshold: float = 0.85,
    subloc_window_seconds: float = 86400.0,
) -> tuple[bool, float]:
    """
    Menentukan apakah dua artikel/kejadian merujuk peristiwa bencana yang sama:
    1. Seismik BMKG/USGS: kedekatan waktu (<= 15 menit) & koordinat/provinsi.
    2. Gempa lintas sumber (BMKG + media): provinsi & magnitudo sama dalam <= 6 jam.
    3. Sub-lokasi (Kab/Kota atau Kecamatan) & kategori sama dalam jendela waktu:
       - Kecamatan persis sama -> gabung.
       - Kab/Kota sama + minimal 1 token lokasi/topik spesifik sama -> gabung.
       - Provinsi sama (tanpa konflik Kab/Kota) + minimal 2 token spesifik sama -> gabung.
    4. Jika berada di Kab/Kota sama namun kedua berita menyebut token spesifik yang
       sama sekali tidak beririsan (misal Karet Tengsin vs Kemayoran), tahan penggabungan
       kecuali kemiripan teks mencapai high_threshold.
    5. Fallback standar TF-IDF cosine similarity >= threshold (dan >= high_threshold
       jika berbeda provinsi/kab-kota/kecamatan).
    """
    eff_high = max(threshold, high_threshold)
    is_seismic_a = art_a.get("event_type") == "SEISMIC"
    is_seismic_b = art_b.get("event_type") == "SEISMIC"

    # 1. Pasangan data seismik BMKG/USGS
    if is_seismic_a and is_seismic_b:
        if _same_seismic_event(art_a, art_b):
            return True, max(sim_score, 0.90)
        return False, sim_score

    # 2. Validasi kesamaan kategori
    cat_a = art_a.get("_cat_id")
    cat_b = art_b.get("_cat_id")
    if cat_a and cat_b and cat_a != cat_b:
        return False, sim_score
    same_cat = bool(cat_a and cat_b and cat_a == cat_b)

    # 3. Pasangan berita gempa lintas sumber (misal BMKG vs Detik/TVRI)
    if same_cat and _same_quake_cross_source(art_a, art_b):
        return True, max(sim_score, 0.88)

    # 4. Metadata lokasi & rentang waktu
    meta_a = _extract_loc_meta(art_a)
    meta_b = _extract_loc_meta(art_b)

    same_prov = bool(
        meta_a["prov_code"] and meta_b["prov_code"] and meta_a["prov_code"] == meta_b["prov_code"]
    )
    diff_prov = bool(
        meta_a["prov_code"] and meta_b["prov_code"] and meta_a["prov_code"] != meta_b["prov_code"]
    )

    same_kab = (
        (bool(meta_a["kab_code"]) and bool(meta_b["kab_code"]) and meta_a["kab_code"] == meta_b["kab_code"])
        or (bool(meta_a["kab_norm"]) and bool(meta_b["kab_norm"]) and meta_a["kab_norm"] == meta_b["kab_norm"])
    )
    diff_kab = (
        (bool(meta_a["kab_code"]) and bool(meta_b["kab_code"]) and meta_a["kab_code"] != meta_b["kab_code"])
        or (bool(meta_a["kab_norm"]) and bool(meta_b["kab_norm"]) and meta_a["kab_norm"] != meta_b["kab_norm"])
    )

    kec_set_a = {k.strip() for k in meta_a["kec_norm"].split(",") if k.strip()}
    kec_set_b = {k.strip() for k in meta_b["kec_norm"].split(",") if k.strip()}
    same_exact_kec = bool(kec_set_a and kec_set_b and (kec_set_a & kec_set_b)) and not diff_kab and not diff_prov
    diff_kec = bool(kec_set_a and kec_set_b and not (kec_set_a & kec_set_b))

    ts_a = art_a.get("_pub_ts")
    ts_b = art_b.get("_pub_ts")
    within_window = True
    if ts_a is not None and ts_b is not None:
        within_window = abs(float(ts_a) - float(ts_b)) <= subloc_window_seconds

    # 5. Konflik wilayah (beda provinsi / kab-kota / kecamatan): hanya gabung jika sangat identik
    if diff_prov or diff_kab or diff_kec:
        return sim_score >= eff_high, sim_score

    # 6. Token lokasi/topik spesifik
    exclude_locs = (
        meta_a["prov_norm"],
        meta_a["kab_norm"],
        meta_b["prov_norm"],
        meta_b["kab_norm"],
    )
    text_a = art_a.get("_raw_text") or f"{art_a.get('title', '')} {art_a.get('summary', '')}"
    text_b = art_b.get("_raw_text") or f"{art_b.get('title', '')} {art_b.get('summary', '')}"
    tokens_a = extract_distinctive_tokens(text_a, exclude_locations=exclude_locs)
    tokens_b = extract_distinctive_tokens(text_b, exclude_locations=exclude_locs)
    shared_distinctive = tokens_a & tokens_b

    # 7. Penggabungan adaptif untuk kategori & lokasi sama dalam jendela waktu
    if same_cat and within_window:
        if same_exact_kec:
            return True, max(sim_score, 0.82)
        if same_kab and len(shared_distinctive) >= 1:
            boosted = min(0.92, 0.72 + 0.06 * len(shared_distinctive))
            return True, max(sim_score, boosted)
        if same_prov and len(shared_distinctive) >= 2:
            boosted = min(0.90, 0.70 + 0.05 * len(shared_distinctive))
            return True, max(sim_score, boosted)

    # 8. Lindungi dari false-positive di kota sama saat lokasi/topik spesifik berbeda total
    if same_kab and tokens_a and tokens_b and not shared_distinctive:
        return sim_score >= eff_high, sim_score

    if sim_score >= threshold:
        return True, sim_score

    return False, sim_score


class DeduplicationEngine:
    def __init__(
        self,
        threshold: float = 0.60,
        high_threshold: float = 0.85,
        subloc_window_seconds: float = 86400.0,
    ):
        self.threshold = threshold
        self.high_threshold = max(threshold, high_threshold)
        self.subloc_window_seconds = subloc_window_seconds

    def _should_merge(self, lead: dict, candidate: dict, sim_score: float) -> tuple[bool, float]:
        return should_merge_event_records(
            lead,
            candidate,
            sim_score=sim_score,
            threshold=self.threshold,
            high_threshold=self.high_threshold,
            subloc_window_seconds=self.subloc_window_seconds,
        )

    def _is_cluster_compatible(self, lead: dict, candidate: dict, lead_sim: float) -> bool:
        """
        Menjaga agar ekspansi klaster multi-artikel (A-B-C-D) tidak melompati
        batas kategori, wilayah administratif yang bertentangan, atau jendela waktu.
        """
        is_seismic_a = lead.get("event_type") == "SEISMIC"
        is_seismic_b = candidate.get("event_type") == "SEISMIC"
        if is_seismic_a and is_seismic_b:
            return _same_seismic_event(lead, candidate)

        cat_a = lead.get("_cat_id")
        cat_b = candidate.get("_cat_id")
        if cat_a and cat_b and cat_a != cat_b:
            return False
        if cat_a and cat_a == cat_b and _same_quake_cross_source(lead, candidate):
            return True

        if lead_sim >= self.high_threshold:
            return True

        meta_a = _extract_loc_meta(lead)
        meta_b = _extract_loc_meta(candidate)

        if meta_a["prov_code"] and meta_b["prov_code"] and meta_a["prov_code"] != meta_b["prov_code"]:
            return False
        if meta_a["kab_code"] and meta_b["kab_code"] and meta_a["kab_code"] != meta_b["kab_code"]:
            return False
        if meta_a["kab_norm"] and meta_b["kab_norm"] and meta_a["kab_norm"] != meta_b["kab_norm"]:
            return False
        kec_a = {k.strip() for k in meta_a["kec_norm"].split(",") if k.strip()}
        kec_b = {k.strip() for k in meta_b["kec_norm"].split(",") if k.strip()}
        if kec_a and kec_b and not (kec_a & kec_b):
            return False

        ts_a = lead.get("_pub_ts")
        ts_b = candidate.get("_pub_ts")
        if (
            ts_a is not None
            and ts_b is not None
            and abs(float(ts_a) - float(ts_b)) > self.subloc_window_seconds
            and lead_sim < self.threshold
        ):
            return False

        return True

    def cluster_articles(self, articles: list[dict]) -> list[dict]:
        """
        articles: list of dicts with 'title', 'summary', 'source_name'/'source'
        Mengembalikan kelompok klaster kejadian hasil deduplikasi dengan
        pencocokan berantai terhadap seluruh anggota klaster aktif.
        """
        if not articles:
            return []

        cleaned_texts = [
            clean_text(a.get("_raw_text") or f"{a.get('title', '')} {a.get('summary', '')}")
            for a in articles
        ]
        sim_matrix = compute_tfidf_similarity_matrix(cleaned_texts)

        visited: set[int] = set()
        clusters: list[dict] = []

        for i in range(len(articles)):
            if i in visited:
                continue

            cluster_indices = [i]
            current_cluster = [articles[i]]
            visited.add(i)

            changed = True
            while changed:
                changed = False
                for j in range(i + 1, len(articles)):
                    if j in visited:
                        continue
                    if not self._is_cluster_compatible(articles[i], articles[j], sim_matrix[i][j]):
                        continue

                    best_ok = False
                    best_eff = 0.0
                    for m_idx in cluster_indices:
                        ok, eff_score = self._should_merge(
                            articles[m_idx], articles[j], sim_matrix[m_idx][j]
                        )
                        if ok and eff_score >= best_eff:
                            best_ok = True
                            best_eff = eff_score

                    if best_ok:
                        item_copy = dict(articles[j])
                        item_copy["similarity_score"] = round(best_eff, 4)
                        current_cluster.append(item_copy)
                        cluster_indices.append(j)
                        visited.add(j)
                        changed = True

            clusters.append(
                {
                    "lead_article": current_cluster[0],
                    "all_articles": current_cluster,
                    "total_sources": len(current_cluster),
                    "is_duplicated": len(current_cluster) > 1,
                }
            )

        return clusters
