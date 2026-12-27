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


class KemendagriMatcher:
    def __init__(self, master_data_path=None):
        if master_data_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            full_path = os.path.join(base_dir, "data", "kemendagri_indonesia.json")
            sample_path = os.path.join(base_dir, "data", "kemendagri_sample.json")
            master_data_path = full_path if os.path.exists(full_path) else sample_path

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

        for row in self.master_data:
            kec_nama = row.get("kecamatan_nama", "").strip().lower()
            if kec_nama:
                self.kecamatans[kec_nama] = row

            kab_nama = row.get("kab_kota_nama", "").strip().lower()
            if kab_nama:
                self.kab_kotas[kab_nama] = row
                self.kab_kotas_compact[_normalize_key(kab_nama)] = row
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
            prov_kode = (row.get("provinsi_kode") or "").strip()
            if prov_nama:
                self.provinsis[prov_nama] = row
            if prov_kode and prov_kode not in self.provinsis_by_code:
                self.provinsis_by_code[prov_kode] = row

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
        text_clean = (text or "").lower()
        for pat in NON_LOCATION_PHRASES:
            text_clean = re.sub(pat, " ", text_clean)
        text_clean = re.sub(r"[^\w\s]", " ", text_clean)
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
                    hierarchy = f"{data['provinsi_nama']} > {data['kab_kota_nama']} > {data['kecamatan_nama']}"
                    return {
                        "matched_level": "KECAMATAN",
                        "id_wilayah": data["kecamatan_kode"],
                        "kecamatan": data["kecamatan_nama"],
                        "kab_kota": data["kab_kota_nama"],
                        "provinsi": data["provinsi_nama"],
                        "hierarchy": hierarchy,
                        "confidence": 1.0,
                        "keterangan": f"Ditemukan pencocokan presisi pada Kecamatan {data['kecamatan_nama']}",
                    }

        # 1b. Pencocokan Landmark Geografis / Gunung Api / Ibu Kota Kabupaten
        for landmark in sorted(LANDMARK_TO_KAB.keys(), key=len, reverse=True):
            pattern = r"\b" + re.escape(landmark) + r"\b"
            if re.search(pattern, text_clean):
                data = self._resolve_kab_row(LANDMARK_TO_KAB[landmark])
                if data:
                    hierarchy = f"{data['provinsi_nama']} > {data['kab_kota_nama']}"
                    return {
                        "matched_level": "KAB_KOTA",
                        "id_wilayah": data["kab_kota_kode"],
                        "kecamatan": None,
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
                    hierarchy = f"{data['provinsi_nama']} > {data['kab_kota_nama']}"
                    return {
                        "matched_level": "KAB_KOTA",
                        "id_wilayah": data["kab_kota_kode"],
                        "kecamatan": None,
                        "kab_kota": data["kab_kota_nama"],
                        "provinsi": data["provinsi_nama"],
                        "hierarchy": hierarchy,
                        "confidence": 0.90,
                        "keterangan": f"Ditemukan pencocokan pada {data['kab_kota_nama']}",
                    }

        # 2b. Pencocokan variasi ejaan tanpa spasi (misal 'baubau' -> KOTA BAU BAU, 'gunung kidul' -> GUNUNGKIDUL)
        tokens = text_clean.split()
        bigrams = {f"{tokens[i]}{tokens[i + 1]}" for i in range(len(tokens) - 1)}
        candidates_compact = set(tokens) | bigrams
        for compact_key, data in self.kab_kotas_compact.items():
            if len(compact_key) >= 6 and compact_key in candidates_compact:
                hierarchy = f"{data['provinsi_nama']} > {data['kab_kota_nama']}"
                return {
                    "matched_level": "KAB_KOTA",
                    "id_wilayah": data["kab_kota_kode"],
                    "kecamatan": None,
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
                hierarchy = f"{data['provinsi_nama']} > {data['kab_kota_nama']}"
                return {
                    "matched_level": "KAB_KOTA",
                    "id_wilayah": data["kab_kota_kode"],
                    "kecamatan": None,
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
                    return {
                        "matched_level": "PROVINSI",
                        "id_wilayah": data["provinsi_kode"],
                        "kecamatan": None,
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
                    return {
                        "matched_level": "PROVINSI",
                        "id_wilayah": data["provinsi_kode"],
                        "kecamatan": None,
                        "kab_kota": None,
                        "provinsi": data["provinsi_nama"],
                        "hierarchy": data["provinsi_nama"],
                        "confidence": 0.75,
                        "keterangan": f"Teridentifikasi tingkat Provinsi {data['provinsi_nama']}",
                    }

        return None
