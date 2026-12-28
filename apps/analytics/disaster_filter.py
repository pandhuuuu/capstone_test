# apps/analytics/disaster_filter.py
"""
Filter relevansi berita bencana alam Indonesia untuk Pusdalops BNPB.
Memastikan hanya kejadian bencana alam aktual yang terjadi di wilayah Indonesia
dan masih dalam jendela waktu terbaru yang lolos ke pipeline ingestion.
"""
from __future__ import annotations

import datetime
import email.utils
import html
import re
import zoneinfo
from typing import Optional

WIB = zoneinfo.ZoneInfo("Asia/Jakarta")

_ID_MONTHS = {
    "jan": 1, "januari": 1,
    "feb": 2, "februari": 2,
    "mar": 3, "maret": 3,
    "apr": 4, "april": 4,
    "mei": 5, "may": 5,
    "jun": 6, "juni": 6,
    "jul": 7, "juli": 7,
    "agu": 8, "agt": 8, "agustus": 8, "aug": 8,
    "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oktober": 10, "oct": 10,
    "nov": 11, "november": 11,
    "des": 12, "desember": 12, "dec": 12,
}

# Kata kunci bencana alam spesifik (wajib word-boundary; hindari kata umum seperti 'korban', 'hujan', 'kebakaran', 'rob' lepas)
NATURAL_DISASTER_PATTERNS = [
    re.compile(r"\bbanjir(?:\s+bandang|\s+lahar|\s+rob)?\b", re.IGNORECASE),
    re.compile(r"\b(?:air|pasang|gelombang)\s+rob\b", re.IGNORECASE),
    re.compile(r"\btanggul\s+(?:jebol|ambrol|rusak)\b", re.IGNORECASE),
    re.compile(r"\bluapan\s+(?:sungai|kali|air|danau)\b", re.IGNORECASE),
    re.compile(r"\b(?:sungai|kali)\s+\w*\s*meluap\b", re.IGNORECASE),
    re.compile(r"\b(?:tanah\s+)?longsor(?:an)?\b", re.IGNORECASE),
    re.compile(r"\btebing\s+(?:runtuh|longsor|ambrol)\b", re.IGNORECASE),
    re.compile(r"\b(?:tanah\s+bergerak|pergerakan\s+tanah|tanah\s+ambl[ae]s)\b", re.IGNORECASE),
    re.compile(r"\bgempa(?:\s*bumi|\s+susulan|\s+tektonik|\s+vulkanik|\s+m\s*\d)?\b", re.IGNORECASE),
    re.compile(r"\btsunami\b", re.IGNORECASE),
    re.compile(r"\berupsi\b", re.IGNORECASE),
    re.compile(r"\bgunung\s+(?:api\s+)?(?:meletus|erupsi)\b", re.IGNORECASE),
    re.compile(r"\b(?:abu\s+vulkanik|lahar\s+dingin|lahar\s+hujan|awan\s+panas|lava\s+pijar|guguran\s+lava|letusan\s+gunung)\b", re.IGNORECASE),
    re.compile(r"\b(?:karhutla|kebakaran\s+hutan(?:\s+dan\s+lahan)?|kebakaran\s+lahan|lahan\s+gambut\s+terbakar|hutan\s+terbakar)\b", re.IGNORECASE),
    re.compile(r"\b(?:puting\s+beliung|angin\s+kencang|cuaca\s+ekstrem|badai\s+tropis|siklon\s+tropis|hujan\s+es|gelombang\s+tinggi|gelombang\s+pasang|abrasi)\b", re.IGNORECASE),
    re.compile(r"\bkekeringan\b", re.IGNORECASE),
]

# URL kanal non-kebencanaan (otomotif, olahraga, hiburan, gaya hidup, dll.)
EXCLUDED_URL_PATTERNS = [
    re.compile(
        r"(?:otomotif|olahraga|sport|hiburan|entertainment|lifestyle|gaya-hidup|kuliner|properti|bisnis|ekonomi|tekno|bola|seleb|travel|edukasi)\.",
        re.IGNORECASE,
    ),
    re.compile(
        r"/(?:otomotif|olahraga|sport|hiburan|entertainment|lifestyle|gaya-hidup|kuliner|properti|tekno|bola|seleb|wisata|video)/",
        re.IGNORECASE,
    ),
]

# Pola judul/ringkasan non-kejadian: tips, panduan, sejarah, kriminal, hiburan, olahraga, politik
HARD_NOISE_TITLE_PATTERNS = [
    # Tips, panduan, daftar, edukasi umum, otomotif, kesehatan umum
    re.compile(
        r"\b(?:tips|panduan|kiat|trik|cara\s+(?:aman|mengatasi|mencegah|menghadapi|merawat)|"
        r"wajib\s+diperiksa|disarankan\s+tidak|jangan\s+menerobos|catat\s+nomor\s+darurat|"
        r"daftar\s+nomor|nomor\s+penting|cocok\s+ditanam|tanaman\s+yang\s+cocok|"
        r"batas\s+kualitas\s+udara|standar\s+ispu|risiko\s+penyakit|penyakit\s+ispa|"
        r"kenali\s+tanda|apa\s+itu|begini\s+cara)\b",
        re.IGNORECASE,
    ),
    re.compile(r"^\s*\d+\s+(?:tips|cara|hal|bagian|tanaman|penyakit|langkah|fakta)\b", re.IGNORECASE),
    # Peringatan sejarah / refleksi / museum / seminar / opini umum
    re.compile(
        r"\b(?:peringatan\s+\d+\s+tahun|\d+\s+tahun\s+(?:tsunami|gempa|bencana)|"
        r"mengenang\s+(?:tragedi|bencana|tsunami|gempa)|ziarah\s+kuburan|museum\s+tsunami|"
        r"pendidikan\s+kebencanaan|kaleidoskop|kilas\s+balik|refleksi\s+akhir\s+tahun|"
        r"dinamika\s+ekonomi|gejolak\s+politik|dana\s+otsus|bagaimana\s+negara\s+bertanggung\s+jawab|"
        r"mengapa\s+kawasan\s+wisata)\b",
        re.IGNORECASE,
    ),
    # Kriminal, hukum, kecelakaan lalu lintas, hiburan, konser, olahraga, satwa/wisata
    re.compile(
        r"\b(?:penipu(?:an)?|tiket\s+(?:konser|bts)|konser\s+bts|army\s+tanpa\s+tiket|"
        r"tppo|perdagangan\s+orang|pembunuhan|dakwaan|kejagung|jaksa|sidang\s+perkara|"
        r"penganiayaan|bullying|laka\s+lantas|kecelakaan\s+lalu\s+lintas|korban\s+tabrakan|"
        r"santunan\s+korban\s+laka|ambil\s+rapor|wali\s+siswa|rebut\s+gelar|turnamen|"
        r"menang\s+dua\s+set|petenis|sepak\s+bola|timnas|liga\s+\d|orang\s*utan|"
        r"pendakian\s+.*\s+dibuka|kembali\s+dibuka|ramp\s+check|bus\s+pariwisata|"
        r"kamtibmas|sambangi\s+warga|dialog\s+kemanusiaan)\b",
        re.IGNORECASE,
    ),
    # Berita seremonial / PR politisi / penyaluran bantuan / anggaran / peralatan / galeri foto arsip
    # (bukan kejadian bencana alam baru; keluhan hambatan bantuan tetap lolos)
    re.compile(
        r"(?:^\s*foto\s*:|\b(?:"
        r"anggota\s+dpr|dpr\s+ri|dprd|fraksi|partai|politisi|ketum|tp\s+pkk|"
        r"(?:salurkan|menyalurkan|serahkan|menyerahkan|berikan|memberikan|bagikan|membagikan|"
        r"kirim(?:kan)?|mengirim(?:kan)?|distribusi(?:kan)?|mendistribusikan)\s+"
        r"(?:paket\s+|ribuan\s+|ratusan\s+|puluhan\s+|\d+[\.\d]*\s+)?(?:bantuan|sembako|logistik|obat|vitamin|donasi|santunan|uang\s+tunai)|"
        r"bantuan\s+uang\s+tunai|paket\s+sembako|banpres|bantuan\s+presiden|peralatan\s+bpbd|"
        r"anggaran\s+(?:bencana|karhutla|banjir)|renovasi\s+total|turun\s+langsung\s+cek|"
        r"siapkan\s+pemulihan|perbaikan\s+.*\s+pascabencana|bersihkan\s+dampak|gerak\s+cepat\s+bersihkan"
        r")\b)",
        re.IGNORECASE,
    ),
]

# Pola ekstraksi magnitudo gempa & bukti dampak gempa signifikan
_MAGNITUDE_PATTERN = re.compile(
    r"(?:\b(?:bermagnitudo|magnitudo|mag\.?|m)\s*[:=]?\s*(\d+(?:[.,]\d+)?)\b|\b(\d+(?:[.,]\d+)?)\s*(?:m|sr)\b)",
    re.IGNORECASE,
)
_QUAKE_IMPACT_PATTERN = re.compile(
    r"\b(?:rusak|merusak|roboh|ambruk|retak|tewas|meninggal|luka|hilang|mengungsi|evakuasi|tsunami\s+menerjang|berpotensi\s+tsunami)\b",
    re.IGNORECASE,
)
_MMI_SIGNIFICANT_PATTERN = re.compile(r"\b(?:III|IV|V|VI|VII|VIII|IX|X)\s*(?:-\s*(?:III|IV|V|VI|VII|VIII|IX|X))?\s*MMI\b")

# Pola kesiapsiagaan / peringatan dini / sosialisasi tanpa kejadian aktual
PREPAREDNESS_ONLY_PATTERN = re.compile(
    r"\b(?:antisipasi|siagakan|bersiaga|masuk\s+radar\s+siaga|mengintai|ingatkan\s+(?:warga|kamtibmas|karhutla)|"
    r"sosialisasi|imbau(?:an)?|waspada(?:i)?\s+potensi|prakiraan\s+cuaca|prediksi\s+cuaca|"
    r"apel\s+siaga|simulasi\s+bencana|latihan\s+evakuasi)\b",
    re.IGNORECASE,
)

# Kata bukti kejadian bencana benar-benar telah terjadi / sedang berlangsung
ACTUAL_EVENT_EVIDENCE_PATTERN = re.compile(
    r"\b(?:terjadi|melanda|menerjang|terjang|merendam|rendam|terendam|genangi|menggenangi|"
    r"mengguncang|guncang|diguncang|erupsi|meletus|lontarkan|melontarkan|semburkan|"
    r"rusak|merusak|roboh|ambruk|tumbang|tertimpa|tertimbun|tertutup|terputus|putus|lumpuh|"
    r"terdampak|mengungsi|dievakuasi|evakuasi|tewas|meninggal|luka|hilang|terbakar|"
    r"pascabencana|pasca\s+bencana|korban\s+(?:banjir|longsor|gempa|erupsi|puting\s+beliung|angin\s+kencang|karhutla|tsunami)|"
    r"cek\s+dampak|salurkan\s+bantuan|perbaikan\s+.*\s+pascabencana|kandas\s+akibat\s+cuaca)\b",
    re.IGNORECASE,
)

# Daftar negara / wilayah luar negeri agar berita bencana/konflik global tidak ikut masuk
# Catatan: JANGAN masukkan 'timor' atau 'papua' sendirian karena ada Timor Tengah (NTT) & Papua (Indonesia).
FOREIGN_LOCATION_PATTERN = re.compile(
    r"\b(?:"
    r"ekuador|ecuador|sudan|palestina|palestine|gaza|israel|lebanon|suriah|syria|yaman|yemen|"
    r"filipina|philippines|sarangani|mindanao|manila|luzon|cebu|"
    r"timor\s+leste|timor-leste|lospalos|dili|baucau|"
    r"malaysia|sabah|sarawak|kuala\s+lumpur|singapura|singapore|brunei|"
    r"thailand|bangkok|vietnam|hanoi|myanmar|kamboja|cambodia|laos|"
    r"papua\s+nugini|papua\s+new\s+guinea|port\s+moresby|"
    r"jepang|japan|tokyo|osaka|fukushima|okinawa|china|tiongkok|beijing|taiwan|hong\s+kong|"
    r"korea\s+selatan|korea\s+utara|seoul|india|new\s+delhi|pakistan|afghanistan|nepal|bangladesh|sri\s+lanka|"
    r"iran|irak|iraq|turki|turkey|rusia|russia|ukraina|ukraine|"
    r"amerika\s+serikat|california|texas|florida|hawaii|alaska|kanada|canada|"
    r"meksiko|mexico|brasil|brazil|chile|peru|kolombia|colombia|argentina|haiti|"
    r"australia|sydney|melbourne|queensland|selandia\s+baru|new\s+zealand|"
    r"spanyol|spain|italia|italy|prancis|france|jerman|germany|inggris|britania|yunani|greece|"
    r"maroko|morocco|libya|mesir|egypt|nigeria|kenya|somalia|ethiopia|afrika\s+selatan"
    r")\b",
    re.IGNORECASE,
)


def strip_html(text: str) -> str:
    cleaned = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", cleaned).strip()


def extract_magnitude(text: str) -> Optional[float]:
    """Mengekstrak nilai magnitudo gempa (misal 'M 5,2', '5.2 M', 'Magnitudo 3.7') dari teks."""
    m = _MAGNITUDE_PATTERN.search(text or "")
    if not m:
        return None
    raw_num = m.group(1) or m.group(2)
    if not raw_num:
        return None
    try:
        val = float(raw_num.replace(",", "."))
        return val if 1.0 <= val <= 10.0 else None
    except ValueError:
        return None


def is_significant_earthquake(title: str, summary: str = "", *, dirasakan: str = "") -> bool:
    """
    Memeriksa kriteria signifikansi gempa sesuai SOP Pusdalops BNPB:
    - M >= 5.0, ATAU
    - M >= 4.5 dengan intensitas >= III MMI, ATAU
    - Ada laporan dampak nyata (korban/kerusakan/evakuasi/berpotensi tsunami).
    Gempa kecil M < 5.0 maupun berita gempa tanpa magnitudo & tanpa dampak ditolak.
    """
    combined = f"{strip_html(title)} {strip_html(summary)}"
    cleaned_impact = re.sub(r"\b(?:tidak|tak)\s+berpotensi\s+tsunami\b", " ", combined, flags=re.IGNORECASE)
    has_impact = bool(_QUAKE_IMPACT_PATTERN.search(cleaned_impact))
    has_mmi = bool(
        _MMI_SIGNIFICANT_PATTERN.search(dirasakan or "")
        or _MMI_SIGNIFICANT_PATTERN.search(combined)
    )

    mag = extract_magnitude(combined)
    if mag is None:
        return has_impact or has_mmi
    if mag >= 5.0:
        return True
    if mag >= 4.5 and has_mmi:
        return True
    return has_impact


def extract_initial_impacts(text: str) -> tuple[dict, dict]:
    """
    Ekstraksi konservatif angka dampak awal dari teks berita (misal '300 rumah terendam',
    '450 warga mengungsi') sebagai nilai awal sebelum verifikasi petugas piket.
    """
    t = strip_html(text).lower()
    korban = {}
    kerusakan = {}

    def _to_int(num_str: str) -> int:
        digits = re.sub(r"[^\d]", "", num_str or "")
        return int(digits) if digits else 0

    m_terendam = re.search(r"\b(\d{1,3}(?:\.\d{3})*|\d+)\s+(?:unit\s+)?rumah\s+(?:warga\s+)?terendam\b", t)
    if m_terendam:
        kerusakan["rumah_terendam"] = _to_int(m_terendam.group(1))

    m_rusak = re.search(r"\b(\d{1,3}(?:\.\d{3})*|\d+)\s+(?:unit\s+)?rumah\s+(?:warga\s+)?(?:rusak\s+berat|roboh|ambruk)\b", t)
    if m_rusak:
        kerusakan["rumah_rb"] = _to_int(m_rusak.group(1))

    m_mengungsi = re.search(r"\b(\d{1,3}(?:\.\d{3})*|\d+)\s+(?:jiwa|orang|warga)\s+(?:mengungsi|dievakuasi)\b", t)
    if m_mengungsi:
        korban["mengungsi"] = _to_int(m_mengungsi.group(1))

    m_tewas = re.search(r"\b(\d{1,3})\s+(?:jiwa|orang|warga)\s+(?:tewas|meninggal(?:\s+dunia)?)\b", t)
    if m_tewas:
        korban["meninggal"] = _to_int(m_tewas.group(1))

    return korban, kerusakan


# Konteks lokasi / objek / dampak untuk kategori Non-Alam (misal Kebakaran Pemukiman)
# agar berita kriminal/kiasan tidak ikut lolos meski memuat kata kunci kategori kustom.
NON_ALAM_CONTEXT_PATTERN = re.compile(
    r"\b(?:rumah|warga|pemukiman|permukiman|perumahan|kios|pasar|gudang|ruko|pabrik|"
    r"bangunan|sekolah|gedung|kapal|pesawat|kereta|mengungsi|pengungsi|dievakuasi|evakuasi|"
    r"tewas|meninggal|luka|korban|hangus|ludes|terbakar|terdampak|bpbd|bnpb|damkar|pemadam)\b",
    re.IGNORECASE,
)


def has_natural_disaster_signal(text: str) -> bool:
    if not text:
        return False
    return any(p.search(text) for p in NATURAL_DISASTER_PATTERNS)


def has_custom_category_signal(
    title: str,
    summary: str = "",
    custom_categories: Optional[list[dict]] = None,
) -> bool:
    """
    Mencocokkan judul berita terhadap kata kunci kategori aktif dari Master Kategori
    (Sanity CMS), termasuk kategori Non-Alam buatan Admin seperti 'Kebakaran Pemukiman'.
    Untuk kategori NON_ALAM, mewajibkan konteks objek/dampak nyata agar berita non-bencana tersaring.
    """
    if not title or not custom_categories:
        return False

    title_low = strip_html(title).lower()
    combined_low = f"{title_low} {strip_html(summary).lower()}".strip()
    if not title_low:
        return False

    for cat in custom_categories:
        nama = (cat.get("nama_kategori") or "").strip().lower()
        kelompok = (cat.get("kelompok_bencana") or "HIDROMETEOROLOGI").strip().upper()
        raw_kws = [str(k).strip().lower() for k in (cat.get("kata_kunci") or []) if str(k).strip()]
        terms = list(dict.fromkeys(([nama] if nama else []) + raw_kws))

        matched = False
        for term in terms:
            if len(term) < 3:
                continue
            if term == "rob":
                if re.search(r"\b(?:banjir|air|pasang|gelombang)\s+rob\b", title_low):
                    matched = True
                    break
                continue
            if re.search(r"\b" + re.escape(term) + r"\b", title_low):
                matched = True
                break

        if not matched:
            continue

        if kelompok == "NON_ALAM":
            if NON_ALAM_CONTEXT_PATTERN.search(combined_low):
                return True
        else:
            return True

    return False


def is_foreign_news(title: str, summary: str = "") -> bool:
    """Mengembalikan True jika judul/ringkasan merujuk ke luar negeri."""
    t = strip_html(title)
    s = strip_html(summary)
    if FOREIGN_LOCATION_PATTERN.search(t):
        return True
    # Jika ringkasan menyebut negara asing (dan judul tidak menyebut 'Indonesia' secara eksplisit)
    if s and FOREIGN_LOCATION_PATTERN.search(s) and not re.search(r"\bindonesia\b", t, re.IGNORECASE):
        return True
    return False


def parse_published_datetime(raw_value: str) -> Optional[datetime.datetime]:
    """Mem-parsing berbagai format tanggal dari RSS (RFC 2822), ISO-8601, BMKG, dan USGS ke timezone WIB."""
    if not raw_value:
        return None
    val = str(raw_value).strip()
    if not val:
        return None

    # 1. ISO-8601 (misal BMKG DateTime: 2026-12-27T11:05:35+00:00)
    try:
        iso_dt = datetime.datetime.fromisoformat(val.replace("Z", "+00:00"))
        if iso_dt.tzinfo is None:
            return iso_dt.replace(tzinfo=WIB)
        return iso_dt.astimezone(WIB)
    except ValueError:
        pass

    # 2. RFC 2822 (RSS: Sun, 27 Dec 2026 11:34:55 GMT / +0700)
    try:
        rfc_dt = email.utils.parsedate_to_datetime(val)
        if rfc_dt is not None:
            if rfc_dt.tzinfo is None:
                return rfc_dt.replace(tzinfo=WIB)
            return rfc_dt.astimezone(WIB)
    except (TypeError, ValueError, IndexError):
        pass

    # 3. Format USGS internal: 27/12/2026 11:49 WIB
    m_slash = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?", val)
    if m_slash:
        day, month, year = int(m_slash.group(1)), int(m_slash.group(2)), int(m_slash.group(3))
        hour = int(m_slash.group(4) or 0)
        minute = int(m_slash.group(5) or 0)
        sec = int(m_slash.group(6) or 0)
        try:
            return datetime.datetime(year, month, day, hour, minute, sec, tzinfo=WIB)
        except ValueError:
            pass

    # 4. Format BMKG Indonesia: 27 Des 2026 18:05:35 WIB
    m_id = re.search(
        r"(\d{1,2})\s+([A-Za-z]+)\s+(\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?",
        val,
    )
    if m_id:
        day = int(m_id.group(1))
        month_name = m_id.group(2).lower()
        month = _ID_MONTHS.get(month_name)
        year = int(m_id.group(3))
        if month:
            hour = int(m_id.group(4) or 0)
            minute = int(m_id.group(5) or 0)
            sec = int(m_id.group(6) or 0)
            try:
                return datetime.datetime(year, month, day, hour, minute, sec, tzinfo=WIB)
            except ValueError:
                pass

    return None


def is_recent_article(
    published_at: str,
    *,
    now: Optional[datetime.datetime] = None,
    max_age_hours: float = 36.0,
) -> bool:
    """
    Memeriksa apakah artikel masih dalam rentang waktu terbaru (default 36 jam).
    Jika tanggal tidak tersedia, tetap diizinkan agar tidak salah buang sumber tanpa timestamp.
    """
    dt = parse_published_datetime(published_at)
    if dt is None:
        return True
    ref_now = (now or datetime.datetime.now(WIB)).astimezone(WIB)
    age_hours = (ref_now - dt).total_seconds() / 3600.0
    # Izinkan sedikit toleransi clock skew (+2 jam ke depan)
    return -2.0 <= age_hours <= max_age_hours


def is_relevant_disaster_article(
    title: str,
    summary: str = "",
    url: str = "",
    published_at: str = "",
    *,
    max_age_hours: float = 36.0,
    now: Optional[datetime.datetime] = None,
    custom_categories: Optional[list[dict]] = None,
) -> tuple[bool, str]:
    """
    Validasi menyeluruh untuk artikel berita (RSS Media Nasional & Google News).
    Mendukung sinyal bencana alam bawaan sekaligus kata kunci dinamis dari Master Kategori.
    Mengembalikan (is_valid, reason).
    """
    clean_title = strip_html(title)
    clean_summary = strip_html(summary)
    url_str = (url or "").strip()

    if not clean_title:
        return False, "Judul kosong"

    # 1. Tolak artikel lama (bukan kejadian terkini)
    if published_at and not is_recent_article(published_at, now=now, max_age_hours=max_age_hours):
        return False, "Artikel sudah kedaluwarsa (> batas siklus)"

    # 2. Tolak URL kanal non-kebencanaan (otomotif, olahraga, hiburan, dll.)
    if url_str and any(p.search(url_str) for p in EXCLUDED_URL_PATTERNS):
        return False, "Kanal URL non-kebencanaan"

    # 3. Tolak berita luar negeri
    if is_foreign_news(clean_title, clean_summary):
        return False, "Lokasi luar negeri"

    # 4. Tolak konten non-kejadian (tips, sejarah, kriminal, konser, olahraga, politik)
    if any(p.search(clean_title) for p in HARD_NOISE_TITLE_PATTERNS):
        return False, "Konten non-kejadian (tips/sejarah/kriminal/opini)"

    # 5. Judul wajib memuat sinyal bencana alam spesifik atau kata kunci kategori aktif (Master Kategori)
    has_nat = has_natural_disaster_signal(clean_title)
    has_custom = False if has_nat else has_custom_category_signal(clean_title, clean_summary, custom_categories)
    if not has_nat and not has_custom:
        return False, "Judul tidak memuat indikator bencana atau kata kunci kategori aktif"

    # 6. Tolak artikel kesiapsiagaan / peringatan dini / sosialisasi semata tanpa kejadian aktual
    combined = f"{clean_title} {clean_summary}"
    if PREPAREDNESS_ONLY_PATTERN.search(clean_title) and not ACTUAL_EVENT_EVIDENCE_PATTERN.search(combined):
        return False, "Hanya imbauan/kesiapsiagaan tanpa kejadian aktual"

    # 7. Tolak berita gempa minor (M < 5.0) tanpa dampak/kerusakan atau >= III MMI
    if re.search(r"\bgempa\b", clean_title, re.IGNORECASE):
        if not is_significant_earthquake(clean_title, clean_summary):
            return False, "Gempa minor (M < 5.0) tanpa laporan dampak/kerusakan"

    return True, "OK"
