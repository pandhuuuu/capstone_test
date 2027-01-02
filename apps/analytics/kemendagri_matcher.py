# apps/analytics/kemendagri_matcher.py
"""
Mesin Pencocokan Wilayah Administratif Kemendagri Otomatis (NLP / Regex Matcher).
Mendukung pencarian hierarki: KECAMATAN -> KABUPATEN/KOTA -> PROVINSI
berdasarkan 38 Provinsi & 514 Kabupaten/Kota se-Indonesia, dengan proteksi
terhadap kata ambigu (misal: 'Polda Metro Jaya' != Kota Metro) dan fallback
koordinat seismik (BMKG/USGS) ke provinsi terdekat.
"""

import json
import math
import os
import re

PROVINSI_ALIASES = {
    "jabar": "JAWA BARAT",
    "jateng": "JAWA TENGAH",
    "jatim": "JAWA TIMUR",
    "dki": "DKI JAKARTA",
    "jakarta": "DKI JAKARTA",
    "diy": "DI YOGYAKARTA",
    "jogja": "DI YOGYAKARTA",
    "yogyakarta": "DI YOGYAKARTA",
    "sumut": "SUMATERA UTARA",
    "sumbar": "SUMATERA BARAT",
    "sumsel": "SUMATERA SELATAN",
    "babel": "KEPULAUAN BANGKA BELITUNG",
    "kepri": "KEPULAUAN RIAU",
    "kalsel": "KALIMANTAN SELATAN",
    "kaltim": "KALIMANTAN TIMUR",
    "kalbar": "KALIMANTAN BARAT",
    "kalteng": "KALIMANTAN TENGAH",
    "kaltara": "KALIMANTAN UTARA",
    "sulut": "SULAWESI UTARA",
    "sulteng": "SULAWESI TENGAH",
    "sulsel": "SULAWESI SELATAN",
    "sultra": "SULAWESI TENGGARA",
    "sulbar": "SULAWESI BARAT",
    "ntb": "NUSA TENGGARA BARAT",
    "ntt": "NUSA TENGGARA TIMUR",
    "malut": "MALUKU UTARA",
}

# Nama kab/kota pendek yang sering muncul sebagai kata umum bahasa Indonesia
# sehingga TIDAK boleh dicocokkan telanjang tanpa prefiks resmi atau konteks wilayah.
AMBIGUOUS_BARE_KABS = {
    "metro",   # Polda Metro Jaya, Metro TV
    "batu",    # batu besar, hujan batu
    "puncak",  # puncak musim hujan, puncak arus mudik
    "serang",  # kata kerja 'serang'
    "buru",    # kata kerja 'buru' (polisi buru pelaku)
    "medan",   # medan berat, medan terjal, medan perang
    "palu",    # ketuk palu
}

# Frasa non-lokasi yang harus dibersihkan sebelum mencocokkan nama wilayah
NON_LOCATION_PHRASES = [
    r"\bpolda\s+metro\s+jaya\b",
    r"\bpolres\s+metro\b",
    r"\bmetro\s+tv\b",
    r"\bmetropolitan\b",
    r"\bmedan\s+(?:berat|terjal|sulit|perang|tempur|magnet|laga|ekstrem)\b",
    r"\bketuk\s+palu\b",
    r"\bpuncak\s+(?:musim|hujan|arus|banjir|kemarau|gunung|kawah|acara)\b",
]

# Alias Landmark Geografis Bencana, Gunung Api, & Ibu Kota Daerah ke Kabupaten/Kota resmi
LANDMARK_TO_KAB = {
    # Singkatan kota besar
    "jakpus": "KOTA JAKARTA PUSAT",
    "jakut": "KOTA JAKARTA UTARA",
    "jakbar": "KOTA JAKARTA BARAT",
    "jaksel": "KOTA JAKARTA SELATAN",
    "jaktim": "KOTA JAKARTA TIMUR",
    "tangsel": "KOTA TANGERANG SELATAN",
    # Ejaan umum / singkatan kabupaten
    "sitaro": "KABUPATEN KEPULAUAN SIAU TAGULANDANG BIARO",
    "kepulauan sitaro": "KABUPATEN KEPULAUAN SIAU TAGULANDANG BIARO",
    "mentawai": "KABUPATEN KEPULAUAN MENTAWAI",
    "nias": "KABUPATEN NIAS",
    "talaud": "KABUPATEN KEPULAUAN TALAUD",
    "sangihe": "KABUPATEN KEPULAUAN SANGIHE",
    "tanimbar": "KABUPATEN KEPULAUAN TANIMBAR",
    "inhil": "KABUPATEN INDRAGIRI HILIR",
    "tembilahan": "KABUPATEN INDRAGIRI HILIR",
    "inhu": "KABUPATEN INDRAGIRI HULU",
    "rengat": "KABUPATEN INDRAGIRI HULU",
    "rohil": "KABUPATEN ROKAN HILIR",
    "rohul": "KABUPATEN ROKAN HULU",
    "kuansing": "KABUPATEN KUANTAN SINGINGI",
    "tapteng": "KABUPATEN TAPANULI TENGAH",
    "taput": "KABUPATEN TAPANULI UTARA",
    "tapsel": "KABUPATEN TAPANULI SELATAN",
    "batang toru": "KABUPATEN TAPANULI SELATAN",
    "madina": "KABUPATEN MANDAILING NATAL",
    "sergai": "KABUPATEN SERDANG BEDAGAI",
    "muba": "KABUPATEN MUSI BANYUASIN",
    "muratara": "KABUPATEN MUSI RAWAS UTARA",
    "limapuluh kota": "KABUPATEN LIMA PULUH KOTA",
    "kukar": "KABUPATEN KUTAI KARTANEGARA",
    "kubar": "KABUPATEN KUTAI BARAT",
    "kutim": "KABUPATEN KUTAI TIMUR",
    "bolmong": "KABUPATEN BOLAANG MONGONDOW",
    "minsel": "KABUPATEN MINAHASA SELATAN",
    "minut": "KABUPATEN MINAHASA UTARA",
    "mitra": "KABUPATEN MINAHASA TENGGARA",
    "parimo": "KABUPATEN PARIGI MOUTONG",
    "touna": "KABUPATEN TOJO UNA UNA",
    "morut": "KABUPATEN MOROWALI UTARA",
    "pangkep": "KABUPATEN PANGKAJENE DAN KEPULAUAN",
    "sidrap": "KABUPATEN SIDENRENG RAPPANG",
    "flotim": "KABUPATEN FLORES TIMUR",
    "lotim": "KABUPATEN LOMBOK TIMUR",
    "loteng": "KABUPATEN LOMBOK TENGAH",
    "lobar": "KABUPATEN LOMBOK BARAT",
    "halbar": "KABUPATEN HALMAHERA BARAT",
    "halut": "KABUPATEN HALMAHERA UTARA",
    "halsel": "KABUPATEN HALMAHERA SELATAN",
    "halteng": "KABUPATEN HALMAHERA TENGAH",
    "haltim": "KABUPATEN HALMAHERA TIMUR",
    "kelok 44": "KABUPATEN AGAM",
    "maninjau": "KABUPATEN AGAM",
    "tayan hulu": "KABUPATEN SANGGAU",
    # Gunung api aktif & landmark kebencanaan
    "karangetang": "KABUPATEN KEPULAUAN SIAU TAGULANDANG BIARO",
    "gunung ruang": "KABUPATEN KEPULAUAN SIAU TAGULANDANG BIARO",
    "sinabung": "KABUPATEN KARO",
    "semeru": "KABUPATEN LUMAJANG",
    "lewotobi": "KABUPATEN FLORES TIMUR",
    "ile lewotolok": "KABUPATEN LEMBATA",
    "marapi": "KABUPATEN AGAM",
    "gunung merapi": "KABUPATEN SLEMAN",
    "gunung ibu": "KABUPATEN HALMAHERA BARAT",
    "dukono": "KABUPATEN HALMAHERA UTARA",
    "anak krakatau": "KABUPATEN LAMPUNG SELATAN",
    "gunung agung": "KABUPATEN KARANGASEM",
    "rinjani": "KABUPATEN LOMBOK TIMUR",
    "raung": "KABUPATEN BANYUWANGI",
    "kelud": "KABUPATEN KEDIRI",
    "gamalama": "KOTA TERNATE",
    "lokon": "KOTA TOMOHON",
    "soputan": "KABUPATEN MINAHASA TENGGARA",
    "gunung slamet": "KABUPATEN BANYUMAS",
    # Titik rujukan BMKG / ibu kota kabupaten / kawasan rawan
    "kuta selatan": "KABUPATEN BADUNG",
    "kuta utara": "KABUPATEN BADUNG",
    "nusa dua": "KABUPATEN BADUNG",
    "pulaukaratung": "KABUPATEN KEPULAUAN TALAUD",
    "pulau karatung": "KABUPATEN KEPULAUAN TALAUD",
    "melonguane": "KABUPATEN KEPULAUAN TALAUD",
    "tahuna": "KABUPATEN KEPULAUAN SANGIHE",
    "larantuka": "KABUPATEN FLORES TIMUR",
    "tambolaka": "KABUPATEN SUMBA BARAT DAYA",
    "waingapu": "KABUPATEN SUMBA TIMUR",
    "waikabubak": "KABUPATEN SUMBA BARAT",
    "maumere": "KABUPATEN SIKKA",
    "ruteng": "KABUPATEN MANGGARAI",
    "labuan bajo": "KABUPATEN MANGGARAI BARAT",
    "bajawa": "KABUPATEN NGADA",
    "kefamenanu": "KABUPATEN TIMOR TENGAH UTARA",
    "atambua": "KABUPATEN BELU",
    "kalabahi": "KABUPATEN ALOR",
    "amahai": "KABUPATEN MALUKU TENGAH",
    "masohi": "KABUPATEN MALUKU TENGAH",
    "saumlaki": "KABUPATEN KEPULAUAN TANIMBAR",
    "namlea": "KABUPATEN BURU",
    "dobo": "KABUPATEN KEPULAUAN ARU",
    "sanana": "KABUPATEN KEPULAUAN SULA",
    "daruba": "KABUPATEN PULAU MOROTAI",
    "tobelo": "KABUPATEN HALMAHERA UTARA",
    "jailolo": "KABUPATEN HALMAHERA BARAT",
    "labuha": "KABUPATEN HALMAHERA SELATAN",
    "ranai": "KABUPATEN NATUNA",
    "wamena": "KABUPATEN JAYAWIJAYA",
    "timika": "KABUPATEN MIMIKA",
    "sentani": "KABUPATEN JAYAPURA",
    "serui": "KABUPATEN KEPULAUAN YAPEN",
    "dayeuhkolot": "KABUPATEN BANDUNG",
    "baleendah": "KABUPATEN BANDUNG",
    "puncak bogor": "KABUPATEN BOGOR",
    "jalur puncak": "KABUPATEN BOGOR",
    "kawasan puncak": "KABUPATEN BOGOR",
    "muara angke": "KOTA JAKARTA UTARA",
    "palabuhanratu": "KABUPATEN SUKABUMI",
    "pelabuhanratu": "KABUPATEN SUKABUMI",
    "mandeh": "KABUPATEN PESISIR SELATAN",
    "tapandullu": "KABUPATEN MAMUJU",
    "bayah": "KABUPATEN LEBAK",
    "calang": "KABUPATEN ACEH JAYA",
    "meulaboh": "KABUPATEN ACEH BARAT",
    "sinabang": "KABUPATEN SIMEULUE",
    "tapaktuan": "KABUPATEN ACEH SELATAN",
    "sigli": "KABUPATEN PIDIE",
    "takengon": "KABUPATEN ACEH TENGAH",
    "tarutung": "KABUPATEN TAPANULI UTARA",
    "tuapejat": "KABUPATEN KEPULAUAN MENTAWAI",
    "luwuk": "KABUPATEN BANGGAI",
    "bungku": "KABUPATEN MOROWALI",
    "ampana": "KABUPATEN TOJO UNA UNA",
    "polewali": "KABUPATEN POLEWALI MANDAR",
    "unaaha": "KABUPATEN KONAWE",
    "andoolo": "KABUPATEN KONAWE SELATAN",
    "raha": "KABUPATEN MUNA",
}

# Titik tengah (lat, lon) 38 Provinsi Indonesia sebagai fallback khusus koordinat gempa BMKG/USGS di laut
PROVINCE_CENTROIDS = [
    ("11", "ACEH", 4.695, 96.749),
    ("12", "SUMATERA UTARA", 2.115, 99.545),
    ("13", "SUMATERA BARAT", -0.739, 100.800),
    ("14", "RIAU", 0.293, 101.707),
    ("15", "JAMBI", -1.610, 103.613),
    ("16", "SUMATERA SELATAN", -3.319, 103.914),
    ("17", "BENGKULU", -3.792, 102.260),
    ("18", "LAMPUNG", -4.558, 105.407),
    ("19", "KEPULAUAN BANGKA BELITUNG", -2.741, 106.440),
    ("21", "KEPULAUAN RIAU", 0.916, 104.458),
    ("31", "DKI JAKARTA", -6.208, 106.845),
    ("32", "JAWA BARAT", -6.917, 107.619),
    ("33", "JAWA TENGAH", -7.151, 110.140),
    ("34", "DI YOGYAKARTA", -7.795, 110.369),
    ("35", "JAWA TIMUR", -7.536, 112.238),
    ("36", "BANTEN", -6.405, 106.064),
    ("51", "BALI", -8.409, 115.189),
    ("52", "NUSA TENGGARA BARAT", -8.653, 117.361),
    ("53", "NUSA TENGGARA TIMUR", -8.657, 121.079),
    ("61", "KALIMANTAN BARAT", -0.278, 111.475),
    ("62", "KALIMANTAN TENGAH", -1.681, 113.382),
    ("63", "KALIMANTAN SELATAN", -3.092, 115.284),
    ("64", "KALIMANTAN TIMUR", 0.538, 116.419),
    ("65", "KALIMANTAN UTARA", 3.073, 116.041),
    ("71", "SULAWESI UTARA", 0.625, 123.975),
    ("72", "SULAWESI TENGAH", -1.430, 121.445),
    ("73", "SULAWESI SELATAN", -3.668, 119.974),
    ("74", "SULAWESI TENGGARA", -4.145, 122.174),
    ("75", "GORONTALO", 0.699, 122.447),
    ("76", "SULAWESI BARAT", -2.844, 119.232),
    ("81", "MALUKU", -3.238, 130.145),
    ("82", "MALUKU UTARA", 1.571, 127.808),
    ("91", "PAPUA", -2.533, 140.718),
    ("92", "PAPUA BARAT", -1.336, 133.174),
    ("93", "PAPUA SELATAN", -7.500, 139.500),
    ("94", "PAPUA TENGAH", -3.669, 136.500),
    ("95", "PAPUA PEGUNUNGAN", -4.100, 138.950),
    ("96", "PAPUA BARAT DAYA", -1.000, 131.500),
]


def _normalize_key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


_BOILERPLATE_SUMMARY_RE = re.compile(
    r"Laporan kejadian dari .*?Buka tautan sumber asli untuk membaca kronologi lengkap\.?",
    re.IGNORECASE,
)
_MEDIA_DOMAIN_SUFFIX_RE = re.compile(
    r"\s+[-–—|]\s+[A-Za-z0-9\s.&']+\.(?:com|id|net|org|co\.id|go\.id)\s*$",
    re.IGNORECASE,
)
_EXPLICIT_KEC_RE = re.compile(
    r"\b(?P<prefix>kecamatan|kec\.?|distrik|kapanewon|kemantren)\s+",
    re.IGNORECASE,
)
_DIRECTION_WORDS = {
    "utara", "selatan", "timur", "barat", "tengah", "pusat",
    "hulu", "hilir", "ulu", "ilir", "kota", "pesisir",
    "wetan", "kulon", "lor", "kidul", "raya", "baru", "lama",
    "atas", "bawah", "dalam", "luar", "jaya", "indah", "makmur",
}
_KEC_STOPWORDS = {
    # Preposisi, konjungsi, kata tunjuk, kuantifier
    "di", "ke", "dari", "yang", "pada", "untuk", "oleh", "dengan", "dalam",
    "hingga", "sampai", "akibat", "usai", "saat", "sejak", "karena", "sehingga",
    "agar", "atau", "ini", "itu", "tersebut", "lain", "lainnya", "setempat",
    "sekitar", "sekitarnya", "seluruh", "sejumlah", "beberapa", "banyak",
    "semua", "masing", "setiap", "antara", "yakni", "yaitu", "seperti",
    # Unit administratif / kata lokasi umum
    "kabupaten", "kab", "kota", "provinsi", "prov", "desa", "kelurahan", "kel",
    "kampung", "dusun", "nagari", "gampong", "pekon", "banjar", "wilayah",
    "daerah", "lokasi", "titik", "kawasan", "area", "perbatasan", "jalur",
    "jalan", "akses", "sungai", "kali", "gunung", "laut", "pantai", "pulau",
    # Kata kebencanaan / berita / instansi / waktu
    "banjir", "longsor", "gempa", "tsunami", "erupsi", "karhutla", "kebakaran",
    "angin", "puting", "beliung", "cuaca", "ekstrem", "badai", "rob", "bencana",
    "terendam", "terdampak", "dilanda", "terkepung", "terputus", "tertimbun",
    "tertimpa", "terjadi", "mengalami", "melanda", "menerjang", "merendam",
    "menggenangi", "mengungsi", "dievakuasi", "evakuasi", "rusak", "roboh",
    "ambruk", "tumbang", "lumpuh", "masih", "telah", "sudah", "kembali",
    "mulai", "kini", "juga", "hanya", "akan", "sedang", "belum", "tidak",
    "bukan", "hari", "pagi", "siang", "sore", "malam", "senin", "selasa",
    "rabu", "kamis", "jumat", "sabtu", "minggu", "warga", "rumah", "jiwa",
    "orang", "korban", "keluarga", "kk", "bpbd", "bnpb", "bmkg", "trc",
    "basarnas", "polres", "polda", "tni", "polri", "pemkab", "pemkot", "pemprov",
    "melaporkan", "mencatat", "mengatakan", "memastikan", "menyebut", "terus",
    "hujan", "deras", "lebat", "tinggi", "meter", "sentimeter", "cm", "km",
} | set(PROVINSI_ALIASES.keys())


def clean_news_text_for_location(text: str) -> str:
    """Membersihkan HTML, boilerplate summary otomatis, dan akhiran nama domain portal."""
    if not text:
        return ""
    cleaned = re.sub(r"<[^>]+>", " ", str(text))
    cleaned = _BOILERPLATE_SUMMARY_RE.sub(" ", cleaned)
    cleaned = _MEDIA_DOMAIN_SUFFIX_RE.sub("", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


class KemendagriMatcher:
    def __init__(self, master_data_path=None, kecamatan_data_path=None):
        base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if master_data_path is None:
            full_path = os.path.join(base_dir, "data", "kemendagri_indonesia.json")
            sample_path = os.path.join(base_dir, "data", "kemendagri_sample.json")
            master_data_path = full_path if os.path.exists(full_path) else sample_path

        if kecamatan_data_path is None:
            kecamatan_data_path = os.path.join(base_dir, "data", "kemendagri_kecamatan.json")

        self.master_data = []
        if os.path.exists(master_data_path):
            with open(master_data_path, "r", encoding="utf-8") as f:
                self.master_data = json.load(f)

        self.kecamatans = {}
        self.kab_kotas = {}
        self.kab_kotas_compact = {}  # variasi tanpa spasi (misal 'baubau' -> KOTA BAU BAU)
        self.ambiguous_kab_rows = {}
        self.provinsis = {}
        self.provinsis_by_code = {}
        self.kab_rows_by_prov = {}
        self.kab_by_code = {}
        self.unique_kab_rows_by_prov = {}

        for row in self.master_data:
            kec_nama = row.get("kecamatan_nama", "").strip().lower()
            if kec_nama:
                self.kecamatans[kec_nama] = row

            prov_kode = (row.get("provinsi_kode") or "").strip()
            kab_kode = (row.get("kab_kota_kode") or "").strip()
            kab_nama = row.get("kab_kota_nama", "").strip().lower()
            if kab_nama:
                self.kab_kotas[kab_nama] = row
                self.kab_kotas_compact[_normalize_key(kab_nama)] = row
                if prov_kode:
                    self.kab_rows_by_prov.setdefault(prov_kode, []).append(row)
                if kab_kode and (kab_kode not in self.kab_by_code or not kec_nama):
                    self.kab_by_code[kab_kode] = {
                        "provinsi_kode": prov_kode,
                        "provinsi_nama": (row.get("provinsi_nama") or "").strip(),
                        "kab_kota_kode": kab_kode,
                        "kab_kota_nama": (row.get("kab_kota_nama") or "").strip(),
                        "kecamatan_kode": "",
                        "kecamatan_nama": "",
                    }
                clean_kab = re.sub(r"^(kabupaten|kota|kab\.?)\s+", "", kab_nama).strip()
                if clean_kab and len(clean_kab) >= 4:
                    if clean_kab in AMBIGUOUS_BARE_KABS:
                        self.ambiguous_kab_rows[clean_kab] = row
                    else:
                        self.kab_kotas[clean_kab] = row
                        compact_clean = _normalize_key(clean_kab)
                        if compact_clean and len(compact_clean) >= 6:
                            self.kab_kotas_compact[compact_clean] = row

            prov_nama = row.get("provinsi_nama", "").strip().lower()
            if prov_nama:
                self.provinsis[prov_nama] = row
            if prov_kode and prov_kode not in self.provinsis_by_code:
                self.provinsis_by_code[prov_kode] = row

        for kab_row in self.kab_by_code.values():
            pk = kab_row["provinsi_kode"]
            if pk:
                self.unique_kab_rows_by_prov.setdefault(pk, []).append(kab_row)
        for pk in self.unique_kab_rows_by_prov:
            self.unique_kab_rows_by_prov[pk].sort(
                key=lambda r: (r["kab_kota_nama"], r["kab_kota_kode"])
            )

        self.kecamatan_by_kab_kota = {}
        self.kecamatan_by_code = {}
        if kecamatan_data_path and os.path.exists(kecamatan_data_path):
            with open(kecamatan_data_path, "r", encoding="utf-8") as f:
                raw_kec_map = json.load(f)
            if isinstance(raw_kec_map, dict):
                for kab_kode, kec_list in raw_kec_map.items():
                    if not isinstance(kec_list, list):
                        continue
                    cleaned_list = []
                    for item in kec_list:
                        k_kode = (item.get("kode") or "").strip()
                        k_nama = (item.get("nama") or "").strip()
                        if k_kode and k_nama:
                            entry = {"kode": k_kode, "nama": k_nama}
                            cleaned_list.append(entry)
                            self.kecamatan_by_code[k_kode] = (kab_kode, entry)
                    cleaned_list.sort(key=lambda x: (x["nama"], x["kode"]))
                    self.kecamatan_by_kab_kota[kab_kode] = cleaned_list

    def _resolve_kab_row(self, kab_target: str):
        kab_key = kab_target.lower().strip()
        clean_target = re.sub(r"^(kabupaten|kota|kab\.?)\s+", "", kab_key).strip()
        return (
            self.kab_kotas.get(kab_key)
            or self.kab_kotas.get(clean_target)
            or self.ambiguous_kab_rows.get(clean_target)
            or self.kab_kotas_compact.get(_normalize_key(kab_key))
            or self.kab_kotas_compact.get(_normalize_key(clean_target))
        )

    def _sanitize_text(self, text: str) -> str:
        text_clean = clean_news_text_for_location(text).lower()
        for pat in NON_LOCATION_PHRASES:
            text_clean = re.sub(pat, " ", text_clean)
        text_clean = re.sub(r"[^\w\s]", " ", text_clean)
        text_clean = re.sub(r"\b(?:kab|pemkab)\s+", "kabupaten ", text_clean)
        text_clean = re.sub(r"\bpemkot\s+", "kota ", text_clean)
        return re.sub(r"\s+", " ", text_clean).strip()

    def match_province_from_coords(self, lat: float, lon: float, max_dist_deg: float = 5.5):
        """
        Fallback khusus koordinat gempa resmi (BMKG/USGS) di perairan Indonesia
        untuk menentukan provinsi terdekat (bukan default DKI Jakarta).
        """
        best = None
        best_dist = float("inf")
        for code, _name, plat, plon in PROVINCE_CENTROIDS:
            dist = math.hypot(lat - plat, lon - plon)
            if dist < best_dist:
                best_dist = dist
                best = code

        if best and best_dist <= max_dist_deg:
            data = self.provinsis_by_code.get(best)
            if data:
                return {
                    "matched_level": "PROVINSI",
                    "id_wilayah": data["provinsi_kode"],
                    "kecamatan": None,
                    "kab_kota": None,
                    "provinsi": data["provinsi_nama"],
                    "hierarchy": data["provinsi_nama"],
                    "confidence": 0.70,
                    "keterangan": f"Dipetakan dari koordinat seismik ({lat:.2f}, {lon:.2f}) ke Provinsi {data['provinsi_nama']}",
                }
        return None

    def extract_kecamatan_from_text(
        self,
        raw_text: str,
        *,
        kab_kota_name: str = "",
        provinsi_name: str = "",
    ) -> str:
        """
        Mengekstrak nama kecamatan dari teks berita secara konservatif:
        1. Pola eksplisit ('Kecamatan ...', 'Kec. ...', 'Distrik ...', 'Kapanewon ...', 'Kemantren ...')
        2. Pencocokan master kecamatan Kemendagri bila pola eksplisit tidak ditemukan.
        """
        cleaned = clean_news_text_for_location(raw_text)
        if not cleaned:
            return ""

        clean_kab = re.sub(r"^(kabupaten|kota|kab\.?)\s+", "", (kab_kota_name or "").strip().lower()).strip()
        clean_prov = (provinsi_name or "").strip().lower()
        prov_first_words = {p.split()[0] for p in self.provinsis.keys() if p}
        kab_tokens = set(clean_kab.split()) if clean_kab else set()
        prov_tokens = set(clean_prov.split()) if clean_prov else set()

        extracted: list[str] = []
        seen_lower: set[str] = set()

        def _add_candidate(words: list[str], prefix_used: str = "") -> None:
            if not words:
                return
            name = " ".join(words).strip(" ,.-;:")
            if len(name) < 3:
                return
            if prefix_used.lower() == "distrik" and not name.lower().startswith("distrik "):
                name = f"Distrik {name}"
            key = name.lower()
            if key not in seen_lower:
                seen_lower.add(key)
                extracted.append(name)

        for match in _EXPLICIT_KEC_RE.finditer(cleaned):
            prefix_used = match.group("prefix")
            tail = cleaned[match.end() : match.end() + 140]
            # Hilangkan titik singkatan umum ('Kec.', 'Kab.', 'Prov.') sebelum memotong di titik akhir kalimat
            tail = re.sub(r"\b(kec|kab|prov|kel|ds|kp)\.", r"\1", tail, flags=re.IGNORECASE)
            # Potong di tanda baca penutup klausa
            clause = re.split(r"[.;:!?()\[\]]", tail, maxsplit=1)[0]
            # Tokenisasi mempertahankan koma & konektor
            raw_tokens = re.findall(r",|&|/|[A-Za-z0-9'-]+", clause)

            current: list[str] = []
            segment_count = 0
            for idx, tok in enumerate(raw_tokens):
                low = tok.lower().strip("'-")
                if not low:
                    continue

                # Pemisah daftar kecamatan: ',', '&', '/', 'dan', 'serta'
                if tok in (",", "&", "/") or low in ("dan", "serta"):
                    if current:
                        _add_candidate(current, prefix_used)
                        segment_count += 1
                        current = []
                    elif tok == ",":
                        break
                    continue

                # Abaikan pengulangan kata 'Kec.' / 'Kecamatan' pada daftar: 'Kec. A, Kec. B'
                if low in ("kec", "kec.", "kecamatan", "distrik", "kapanewon", "kemantren"):
                    if current:
                        _add_candidate(current, prefix_used)
                        segment_count += 1
                        current = []
                    continue

                if tok.isdigit() or low in _KEC_STOPWORDS:
                    break

                # Jika sudah ada segmen/kata, hentikan bila bertemu nama Kab/Kota atau Provinsi
                if current or segment_count > 0:
                    next_low = raw_tokens[idx + 1].lower().strip("'-") if idx + 1 < len(raw_tokens) else ""
                    two_words = f"{low} {next_low}".strip()
                    if clean_kab and (
                        low == clean_kab
                        or two_words == clean_kab
                        or (len(current) >= 1 and low in kab_tokens and low not in _DIRECTION_WORDS)
                    ):
                        break
                    if clean_prov and (
                        low == clean_prov
                        or two_words == clean_prov
                        or (low in prov_tokens and low not in _DIRECTION_WORDS)
                    ):
                        break
                    if segment_count > 0 and low not in _DIRECTION_WORDS and (
                        low in self.kab_kotas or low in self.provinsis or low in prov_first_words
                    ):
                        break

                # Di teks narasi huruf campuran, kata huruf kecil bukan arah/konektor menandakan akhir nama diri
                is_capitalized = tok[0].isupper()
                if not is_capitalized:
                    if not (current and low in _DIRECTION_WORDS):
                        break

                current.append(tok)
                if len(current) >= 3:
                    # Batasi maksimal 3 kata per nama kecamatan kecuali kata berikutnya arah
                    next_low = raw_tokens[idx + 1].lower() if idx + 1 < len(raw_tokens) else ""
                    if next_low not in _DIRECTION_WORDS:
                        _add_candidate(current, prefix_used)
                        segment_count += 1
                        current = []
                        if next_low not in (",", "&", "/", "dan", "serta"):
                            break

            if current:
                _add_candidate(current, prefix_used)

            if extracted:
                break

        if extracted:
            return ", ".join(extracted[:4])

        # Fallback: cocokkan daftar kecamatan resmi Kemendagri yang tersedia
        text_clean = self._sanitize_text(cleaned)
        if text_clean:
            # 2a. Jika Kab/Kota diketahui, cek daftar kecamatan resmi milik Kab/Kota tersebut saja (5-40 item)
            if clean_kab and self.kecamatan_by_kab_kota:
                prov_code_hint = ""
                if clean_prov and clean_prov in self.provinsis:
                    prov_code_hint = (self.provinsis[clean_prov].get("provinsi_kode") or "").strip()
                kab_code_hint = self.find_kab_kota_code(prov_code_hint, kab_kota_name)
                official_kecs = self.kecamatan_by_kab_kota.get(kab_code_hint, []) if kab_code_hint else []
                if official_kecs:
                    for item in sorted(official_kecs, key=lambda x: len(x["nama"]), reverse=True):
                        kec_lower = item["nama"].lower().strip()
                        kec_match_key = re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", kec_lower)).strip()
                        if len(kec_match_key) < 4:
                            continue
                        if (
                            kec_match_key in _KEC_STOPWORDS
                            or kec_match_key in _DIRECTION_WORDS
                            or kec_match_key in AMBIGUOUS_BARE_KABS
                        ):
                            continue
                        if kec_match_key == clean_kab or kec_match_key in kab_tokens:
                            continue
                        if clean_prov and (kec_match_key == clean_prov or kec_match_key in prov_tokens):
                            continue
                        pattern = r"\b" + re.escape(kec_match_key) + r"\b"
                        if re.search(pattern, text_clean):
                            return item["nama"]

            # 2b. Fallback daftar kecamatan master prioritas (jika tidak ada Kab/Kota atau belum ketemu)
            for kec_name, data in sorted(self.kecamatans.items(), key=lambda x: len(x[0]), reverse=True):
                if len(kec_name) < 4:
                    continue
                if clean_kab:
                    row_kab_clean = re.sub(
                        r"^(kabupaten|kota|kab\.?)\s+", "", (data.get("kab_kota_nama") or "").strip().lower()
                    ).strip()
                    if row_kab_clean and row_kab_clean != clean_kab:
                        continue
                pattern = r"\b" + re.escape(kec_name) + r"\b"
                if re.search(pattern, text_clean):
                    return data["kecamatan_nama"]

        return ""

    def match_hierarchy_from_text(self, text: str):
        """
        Menganalisis judul berita, ringkasan, atau isi teks untuk mendeteksi
        wilayah Kemendagri paling spesifik: Kecamatan -> Kabupaten/Kota -> Provinsi.
        """
        if not text:
            return None

        text_clean = self._sanitize_text(text)
        if not text_clean:
            return None

        # 1. Prioritas 1: Pencocokan Kecamatan (Tingkat Paling Spesifik)
        for kec_name, data in self.kecamatans.items():
            if len(kec_name) >= 4:
                pattern = r"\b" + re.escape(kec_name) + r"\b"
                if re.search(pattern, text_clean):
                    explicit_kec = self.extract_kecamatan_from_text(
                        text,
                        kab_kota_name=data["kab_kota_nama"],
                        provinsi_name=data["provinsi_nama"],
                    )
                    kec_label = explicit_kec or data["kecamatan_nama"]
                    hierarchy = f"{data['provinsi_nama']} > {data['kab_kota_nama']} > {kec_label}"
                    return {
                        "matched_level": "KECAMATAN",
                        "id_wilayah": data["kecamatan_kode"],
                        "kecamatan": kec_label,
                        "kab_kota": data["kab_kota_nama"],
                        "provinsi": data["provinsi_nama"],
                        "hierarchy": hierarchy,
                        "confidence": 1.0,
                        "keterangan": f"Ditemukan pencocokan presisi pada Kecamatan {kec_label}",
                    }

        # 1b. Pencocokan Landmark Geografis / Gunung Api / Ibu Kota Kabupaten
        for landmark in sorted(LANDMARK_TO_KAB.keys(), key=len, reverse=True):
            pattern = r"\b" + re.escape(landmark) + r"\b"
            if re.search(pattern, text_clean):
                data = self._resolve_kab_row(LANDMARK_TO_KAB[landmark])
                if data:
                    explicit_kec = self.extract_kecamatan_from_text(
                        text,
                        kab_kota_name=data["kab_kota_nama"],
                        provinsi_name=data["provinsi_nama"],
                    )
                    hierarchy = (
                        f"{data['provinsi_nama']} > {data['kab_kota_nama']} > {explicit_kec}"
                        if explicit_kec
                        else f"{data['provinsi_nama']} > {data['kab_kota_nama']}"
                    )
                    return {
                        "matched_level": "KAB_KOTA",
                        "id_wilayah": data["kab_kota_kode"],
                        "kecamatan": explicit_kec or None,
                        "kab_kota": data["kab_kota_nama"],
                        "provinsi": data["provinsi_nama"],
                        "hierarchy": hierarchy,
                        "confidence": 0.95,
                        "keterangan": f"Ditemukan pencocokan landmark '{landmark}' -> {data['kab_kota_nama']}",
                    }

        # 2. Prioritas 2: Pencocokan Kabupaten / Kota (urutan terpanjang lebih dulu)
        sorted_kabs = sorted(self.kab_kotas.keys(), key=len, reverse=True)
        for kab_name in sorted_kabs:
            if len(kab_name) >= 4:
                pattern = r"\b" + re.escape(kab_name) + r"\b"
                if re.search(pattern, text_clean):
                    data = self.kab_kotas[kab_name]
                    explicit_kec = self.extract_kecamatan_from_text(
                        text,
                        kab_kota_name=data["kab_kota_nama"],
                        provinsi_name=data["provinsi_nama"],
                    )
                    hierarchy = (
                        f"{data['provinsi_nama']} > {data['kab_kota_nama']} > {explicit_kec}"
                        if explicit_kec
                        else f"{data['provinsi_nama']} > {data['kab_kota_nama']}"
                    )
                    return {
                        "matched_level": "KAB_KOTA",
                        "id_wilayah": data["kab_kota_kode"],
                        "kecamatan": explicit_kec or None,
                        "kab_kota": data["kab_kota_nama"],
                        "provinsi": data["provinsi_nama"],
                        "hierarchy": hierarchy,
                        "confidence": 0.90,
                        "keterangan": f"Ditemukan pencocokan pada {data['kab_kota_nama']}",
                    }

        # 2b. Pencocokan variasi ejaan tanpa spasi (misal 'baubau' -> KOTA BAU BAU, 'serambagiantimur', 'limapuluh kota')
        tokens = text_clean.split()
        bigrams = {f"{tokens[i]}{tokens[i + 1]}" for i in range(len(tokens) - 1)}
        trigrams = {f"{tokens[i]}{tokens[i + 1]}{tokens[i + 2]}" for i in range(len(tokens) - 2)}
        candidates_compact = set(tokens) | bigrams | trigrams
        for compact_key, data in self.kab_kotas_compact.items():
            if len(compact_key) >= 6 and compact_key in candidates_compact:
                explicit_kec = self.extract_kecamatan_from_text(
                    text,
                    kab_kota_name=data["kab_kota_nama"],
                    provinsi_name=data["provinsi_nama"],
                )
                hierarchy = (
                    f"{data['provinsi_nama']} > {data['kab_kota_nama']} > {explicit_kec}"
                    if explicit_kec
                    else f"{data['provinsi_nama']} > {data['kab_kota_nama']}"
                )
                return {
                    "matched_level": "KAB_KOTA",
                    "id_wilayah": data["kab_kota_kode"],
                    "kecamatan": explicit_kec or None,
                    "kab_kota": data["kab_kota_nama"],
                    "provinsi": data["provinsi_nama"],
                    "hierarchy": hierarchy,
                    "confidence": 0.88,
                    "keterangan": f"Ditemukan pencocokan variasi ejaan -> {data['kab_kota_nama']}",
                }

        # 2c. Pencocokan nama Kab/Kota ambigu hanya jika disertai konteks lokasi yang jelas
        for ambig_name, data in self.ambiguous_kab_rows.items():
            prov_lower = data["provinsi_nama"].lower()
            prov_aliases = [k for k, v in PROVINSI_ALIASES.items() if v.lower() == prov_lower]
            prov_terms = [re.escape(prov_lower)] + [re.escape(a) for a in prov_aliases]
            prov_group = "|".join(prov_terms)

            contextual_patterns = [
                r"\b(?:kabupaten|kab|kota|pemkab|pemkot|bpbd|wilayah|daerah|pulau)\s+" + re.escape(ambig_name) + r"\b",
                r"\b" + re.escape(ambig_name) + r"\s+(?:" + prov_group + r")\b",
            ]
            # Untuk kota/kab tertentu yang umum didahului 'di ...' (hindari 'di batu', 'di puncak', 'di metro')
            if ambig_name in {"medan", "palu", "serang", "buru"}:
                contextual_patterns.append(r"\bdi\s+" + re.escape(ambig_name) + r"\b")

            if any(re.search(pat, text_clean) for pat in contextual_patterns):
                explicit_kec = self.extract_kecamatan_from_text(
                    text,
                    kab_kota_name=data["kab_kota_nama"],
                    provinsi_name=data["provinsi_nama"],
                )
                hierarchy = (
                    f"{data['provinsi_nama']} > {data['kab_kota_nama']} > {explicit_kec}"
                    if explicit_kec
                    else f"{data['provinsi_nama']} > {data['kab_kota_nama']}"
                )
                return {
                    "matched_level": "KAB_KOTA",
                    "id_wilayah": data["kab_kota_kode"],
                    "kecamatan": explicit_kec or None,
                    "kab_kota": data["kab_kota_nama"],
                    "provinsi": data["provinsi_nama"],
                    "hierarchy": hierarchy,
                    "confidence": 0.88,
                    "keterangan": f"Ditemukan pencocokan kontekstual pada {data['kab_kota_nama']}",
                }

        # 3. Prioritas 3: Pencocokan Singkatan / Alias Provinsi (Jatim, Jabar, Jateng, dll.)
        for alias, prov_full in PROVINSI_ALIASES.items():
            pattern = r"\b" + re.escape(alias) + r"\b"
            if re.search(pattern, text_clean):
                prov_key = prov_full.lower()
                if prov_key in self.provinsis:
                    data = self.provinsis[prov_key]
                    explicit_kec = self.extract_kecamatan_from_text(
                        text,
                        provinsi_name=data["provinsi_nama"],
                    )
                    return {
                        "matched_level": "PROVINSI",
                        "id_wilayah": data["provinsi_kode"],
                        "kecamatan": explicit_kec or None,
                        "kab_kota": None,
                        "provinsi": data["provinsi_nama"],
                        "hierarchy": data["provinsi_nama"],
                        "confidence": 0.80,
                        "keterangan": f"Teridentifikasi via alias Provinsi {data['provinsi_nama']}",
                    }

        # 4. Prioritas 4: Pencocokan Nama Provinsi Lengkap (Papua Selatan sebelum Papua)
        sorted_provs = sorted(self.provinsis.keys(), key=len, reverse=True)
        for prov_name in sorted_provs:
            if len(prov_name) >= 4:
                pattern = r"\b" + re.escape(prov_name) + r"\b"
                if re.search(pattern, text_clean):
                    data = self.provinsis[prov_name]
                    explicit_kec = self.extract_kecamatan_from_text(
                        text,
                        provinsi_name=data["provinsi_nama"],
                    )
                    return {
                        "matched_level": "PROVINSI",
                        "id_wilayah": data["provinsi_kode"],
                        "kecamatan": explicit_kec or None,
                        "kab_kota": None,
                        "provinsi": data["provinsi_nama"],
                        "hierarchy": data["provinsi_nama"],
                        "confidence": 0.75,
                        "keterangan": f"Teridentifikasi tingkat Provinsi {data['provinsi_nama']}",
                    }

        return None

    def extract_location_from_articles(
        self,
        articles: list[dict],
        *,
        provinsi_hint: str = "",
        kab_hint: str = "",
    ) -> dict:
        """
        Mengekstrak lokasi terstruktur (provinsi, kabupaten/kota, kecamatan) dari daftar
        artikel berita kejadian (memprioritaskan judul berita utama lalu ringkasan & rujukan lain).
        """
        result = {
            "provinsi_kode": "",
            "provinsi_nama": "",
            "kab_kota_kode": "",
            "kab_kota_nama": "",
            "kecamatan_nama": "",
        }
        if not articles:
            return result

        ordered = sorted(articles, key=lambda a: (0 if a.get("is_master_source") else 1))

        # 1. Cocokkan Provinsi & Kab/Kota (prioritaskan judul sebelum ringkasan)
        for art in ordered:
            title = clean_news_text_for_location(art.get("judul") or art.get("title") or "")
            summary = clean_news_text_for_location(art.get("isi_ringkas") or art.get("summary") or "")
            for segment in (title, f"{title} {summary}".strip()):
                if not segment:
                    continue
                loc = self.match_hierarchy_from_text(segment)
                if not loc:
                    continue
                prov_code = (loc.get("id_wilayah") or "").split(".")[0]
                if not result["provinsi_nama"] and loc.get("provinsi"):
                    result["provinsi_kode"] = prov_code
                    result["provinsi_nama"] = loc["provinsi"]
                if not result["kab_kota_nama"] and loc.get("kab_kota"):
                    result["provinsi_kode"] = prov_code
                    result["provinsi_nama"] = loc.get("provinsi") or result["provinsi_nama"]
                    result["kab_kota_nama"] = loc["kab_kota"]
                    if loc.get("matched_level") == "KAB_KOTA":
                        result["kab_kota_kode"] = loc.get("id_wilayah") or ""
                    elif loc.get("matched_level") == "KECAMATAN":
                        parts = (loc.get("id_wilayah") or "").split(".")
                        if len(parts) >= 2:
                            result["kab_kota_kode"] = f"{parts[0]}.{parts[1]}"
                if not result["kecamatan_nama"] and loc.get("kecamatan"):
                    result["kecamatan_nama"] = loc["kecamatan"]
                if result["kab_kota_nama"] and result["kecamatan_nama"]:
                    break
            if result["kab_kota_nama"] and result["kecamatan_nama"]:
                break

        # 2. Jika kecamatan belum terdeteksi, pindai eksplisit seluruh teks berita dengan konteks Kab/Kota & Provinsi
        if not result["kecamatan_nama"]:
            ctx_kab = kab_hint or result["kab_kota_nama"]
            ctx_prov = provinsi_hint or result["provinsi_nama"]
            for art in ordered:
                title = clean_news_text_for_location(art.get("judul") or art.get("title") or "")
                summary = clean_news_text_for_location(art.get("isi_ringkas") or art.get("summary") or "")
                for segment in (title, summary):
                    if not segment:
                        continue
                    kec = self.extract_kecamatan_from_text(
                        segment,
                        kab_kota_name=ctx_kab,
                        provinsi_name=ctx_prov,
                    )
                    if kec:
                        result["kecamatan_nama"] = kec
                        break
                if result["kecamatan_nama"]:
                    break

        return result

    def list_kab_kota_by_prov(self, provinsi_code: str) -> list[dict]:
        """Mengembalikan daftar Kabupaten/Kota resmi dalam provinsi tertentu, terurut alfabetis."""
        prov_code = (provinsi_code or "").strip().removeprefix("wilayah-").strip()
        if not prov_code:
            return []
        rows = self.unique_kab_rows_by_prov.get(prov_code, [])
        return [
            {
                "kode": row["kab_kota_kode"],
                "nama": row["kab_kota_nama"],
                "provinsi_kode": row["provinsi_kode"],
                "provinsi_nama": row["provinsi_nama"],
            }
            for row in rows
        ]

    def list_kecamatan_by_kab_kota(self, kab_kota_kode: str) -> list[dict]:
        """Mengembalikan daftar Kecamatan resmi dalam Kabupaten/Kota tertentu, terurut alfabetis."""
        kab_code = (kab_kota_kode or "").strip().removeprefix("wilayah-").strip()
        if not kab_code:
            return []
        kecs = self.kecamatan_by_kab_kota.get(kab_code, [])
        kab_row = self.kab_by_code.get(kab_code) or {}
        prov_kode = kab_row.get("provinsi_kode") or (kab_code.split(".")[0] if "." in kab_code else "")
        prov_nama = kab_row.get("provinsi_nama") or (
            (self.provinsis_by_code.get(prov_kode) or {}).get("provinsi_nama", "")
        )
        kab_nama = kab_row.get("kab_kota_nama", "")
        return [
            {
                "kode": item["kode"],
                "nama": item["nama"],
                "kab_kota_kode": kab_code,
                "kab_kota_nama": kab_nama,
                "provinsi_kode": prov_kode,
                "provinsi_nama": prov_nama,
            }
            for item in kecs
        ]

    def _match_kab_row(self, provinsi_code: str = "", kab_kota_text: str = ""):
        """Mencocokkan teks/kode Kabupaten/Kota ke baris kanonik Kemendagri."""
        prov_code = (provinsi_code or "").strip().removeprefix("wilayah-").strip()
        kab_raw = (kab_kota_text or "").strip()
        if not kab_raw:
            return None

        # 1. Cek apakah input sudah berupa kab_kota_kode resmi (misal '32.04' atau 'wilayah-32.04')
        code_cand = kab_raw.removeprefix("wilayah-").strip()
        if code_cand in self.kab_by_code:
            row = self.kab_by_code[code_cand]
            if not prov_code or row["provinsi_kode"] == prov_code:
                return row

        candidate_rows = (
            self.unique_kab_rows_by_prov.get(prov_code, [])
            if prov_code
            else list(self.kab_by_code.values())
        )
        if not candidate_rows:
            return None

        kab_norm = self._sanitize_text(kab_raw)
        if not kab_norm:
            return None
        kab_norm_std = re.sub(r"^(kabupaten|kota)\s+(?:administrasi|adm)\s+", r"\1 ", kab_norm).strip()
        kab_clean = re.sub(r"^(?:kabupaten|kota)(?:\s+(?:administrasi|adm))?\s+", "", kab_norm).strip()
        kab_compact = _normalize_key(kab_norm_std)
        kab_clean_compact = _normalize_key(kab_clean)
        wants_kab = kab_norm.startswith("kabupaten ")
        wants_kota = kab_norm.startswith("kota ")

        # a. Cocok persis nama lengkap ('kabupaten bandung' / 'kota bandung')
        for row in candidate_rows:
            rk = (row.get("kab_kota_nama") or "").strip().lower()
            if rk and rk in (kab_norm, kab_norm_std):
                return row

        # b. Cocok nama bersih tanpa prefiks, hormati prefiks kabupaten/kota bila ditulis
        best_clean = None
        for row in candidate_rows:
            rk = (row.get("kab_kota_nama") or "").strip().lower()
            rk_clean = re.sub(r"^(?:kabupaten|kota)(?:\s+(?:administrasi|adm))?\s+", "", rk).strip()
            if not rk_clean:
                continue
            if rk_clean == kab_clean or _normalize_key(rk_clean) in (kab_compact, kab_clean_compact):
                if wants_kab and rk.startswith("kabupaten "):
                    return row
                if wants_kota and rk.startswith("kota "):
                    return row
                if best_clean is None:
                    best_clean = row
        if best_clean is not None:
            return best_clean

        # c. Cocokkan alias / singkatan (misal 'sitaro', 'tangsel', 'jakpus', 'inhil')
        for alias_key in (kab_norm, kab_norm_std, kab_clean):
            target = LANDMARK_TO_KAB.get(alias_key)
            if target:
                row = self._resolve_kab_row(target)
                if row and (not prov_code or row.get("provinsi_kode") == prov_code):
                    return self.kab_by_code.get(row.get("kab_kota_kode", ""), row)

        return None

    def find_kab_kota_code(self, provinsi_code: str, kab_kota_text: str) -> str:
        """Menemukan kab_kota_kode resmi (format 'XX.YY') dari provinsi_code dan teks Kab/Kota."""
        matched_row = self._match_kab_row(provinsi_code=provinsi_code, kab_kota_text=kab_kota_text)
        return matched_row["kab_kota_kode"] if matched_row else ""

    def resolve_manual_wilayah(
        self,
        *,
        provinsi_code: str = "",
        kab_kota_text: str = "",
        kecamatan_text: str = "",
    ):
        """
        Memetakan input teks/kode manual (Provinsi + Kabupaten/Kota + Kecamatan) ke dokumen
        masterWilayah Kemendagri yang paling spesifik bila cocok, tanpa melompat provinsi
        ketika pengguna sudah memilih provinsi tertentu.
        """
        prov_code = (provinsi_code or "").strip().removeprefix("wilayah-").strip()
        kab_raw = (kab_kota_text or "").strip()
        kec_raw = (kecamatan_text or "").strip()

        matched_kab_row = self._match_kab_row(provinsi_code=prov_code, kab_kota_text=kab_raw) if kab_raw else None

        def _build_kec_resolved(kab_r: dict, kec_kode: str, kec_nama: str) -> dict:
            full_row = {
                "provinsi_kode": kab_r["provinsi_kode"],
                "provinsi_nama": kab_r["provinsi_nama"],
                "kab_kota_kode": kab_r["kab_kota_kode"],
                "kab_kota_nama": kab_r["kab_kota_nama"],
                "kecamatan_kode": kec_kode,
                "kecamatan_nama": kec_nama,
            }
            return {
                "matched_level": "KECAMATAN",
                "id_wilayah": kec_kode,
                "provinsi": full_row["provinsi_nama"],
                "kab_kota": full_row["kab_kota_nama"],
                "kecamatan": kec_nama,
                "row": full_row,
            }

        # 1. Coba cocokkan Kecamatan resmi Kemendagri (dari 7.200+ daftar resmi)
        if kec_raw:
            kec_code_cand = kec_raw.removeprefix("wilayah-").strip()
            kec_norm = re.sub(
                r"^(?:kecamatan|kec\.?|distrik|kapanewon|kemantren)\s+",
                "",
                kec_raw.lower(),
            ).strip()
            kec_compact = _normalize_key(kec_norm)

            if self.kecamatan_by_kab_kota:
                # 1a. Kab/Kota diketahui -> cari di daftar kecamatan Kab/Kota tersebut saja (O(5..40))
                if matched_kab_row:
                    kab_code = matched_kab_row["kab_kota_kode"]
                    for item in self.kecamatan_by_kab_kota.get(kab_code, []):
                        if (
                            item["kode"] == kec_code_cand
                            or item["nama"].lower() == kec_norm
                            or (kec_compact and _normalize_key(item["nama"]) == kec_compact)
                        ):
                            return _build_kec_resolved(matched_kab_row, item["kode"], item["nama"])

                # 1b. Kab/Kota kosong -> cek kode kecamatan langsung atau nama unik dalam provinsi/nasional
                elif not kab_raw:
                    if kec_code_cand in self.kecamatan_by_code:
                        k_kab_code, item = self.kecamatan_by_code[kec_code_cand]
                        kab_r = self.kab_by_code.get(k_kab_code)
                        if kab_r and (not prov_code or kab_r["provinsi_kode"] == prov_code):
                            return _build_kec_resolved(kab_r, item["kode"], item["nama"])

                    scope_kabs = (
                        self.unique_kab_rows_by_prov.get(prov_code, [])
                        if prov_code
                        else list(self.kab_by_code.values())
                    )
                    matches = []
                    for kab_r in scope_kabs:
                        for item in self.kecamatan_by_kab_kota.get(kab_r["kab_kota_kode"], []):
                            if item["nama"].lower() == kec_norm or (
                                kec_compact and _normalize_key(item["nama"]) == kec_compact
                            ):
                                matches.append((kab_r, item))
                                break
                        if len(matches) > 1:
                            break
                    if len(matches) == 1:
                        kab_r, item = matches[0]
                        return _build_kec_resolved(kab_r, item["kode"], item["nama"])
            else:
                # Fallback jika file kemendagri_kecamatan.json tidak tersedia (misal custom master_data_path)
                candidate_rows = self.kab_rows_by_prov.get(prov_code, []) if prov_code else self.master_data
                for row in candidate_rows:
                    row_kec = (row.get("kecamatan_nama") or "").strip().lower()
                    row_kec_clean = re.sub(
                        r"^(?:kecamatan|kec\.?|distrik|kapanewon|kemantren)\s+", "", row_kec
                    ).strip()
                    if not row_kec or (row_kec != kec_norm and row_kec_clean != kec_norm):
                        continue
                    if kab_raw:
                        kab_norm = self._sanitize_text(kab_raw)
                        row_kab = (row.get("kab_kota_nama") or "").strip().lower()
                        row_kab_clean = re.sub(r"^(kabupaten|kota)\s+", "", row_kab).strip()
                        if kab_norm not in (row_kab, row_kab_clean) and _normalize_key(kab_norm) != _normalize_key(row_kab_clean):
                            continue
                    return {
                        "matched_level": "KECAMATAN",
                        "id_wilayah": row["kecamatan_kode"],
                        "provinsi": row["provinsi_nama"],
                        "kab_kota": row["kab_kota_nama"],
                        "kecamatan": row["kecamatan_nama"],
                        "row": row,
                    }

        # 2. Coba cocokkan Kabupaten / Kota Kemendagri (prioritas dalam provinsi terpilih)
        if matched_kab_row:
            return {
                "matched_level": "KAB_KOTA",
                "id_wilayah": matched_kab_row["kab_kota_kode"],
                "provinsi": matched_kab_row["provinsi_nama"],
                "kab_kota": matched_kab_row["kab_kota_nama"],
                "kecamatan": None,
                "row": matched_kab_row,
            }

        # 3. Fallback ke Provinsi terpilih
        if prov_code and prov_code in self.provinsis_by_code:
            row = self.provinsis_by_code[prov_code]
            return {
                "matched_level": "PROVINSI",
                "id_wilayah": row["provinsi_kode"],
                "provinsi": row["provinsi_nama"],
                "kab_kota": None,
                "kecamatan": None,
                "row": row,
            }

        return None


_MATCHER_INSTANCE = None


def get_kemendagri_matcher() -> KemendagriMatcher:
    """Singleton KemendagriMatcher agar JSON 514 Kab/Kota tidak dibaca ulang tiap request."""
    global _MATCHER_INSTANCE
    if _MATCHER_INSTANCE is None:
        _MATCHER_INSTANCE = KemendagriMatcher()
    return _MATCHER_INSTANCE
