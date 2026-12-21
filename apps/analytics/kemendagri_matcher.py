# apps/analytics/kemendagri_matcher.py
"""
Mesin Pencocokan Wilayah Administratif Kemendagri Otomatis (NLP / Regex Matcher).
Mendukung pencarian hierarki: KECAMATAN -> KABUPATEN/KOTA -> PROVINSI
berdasarkan 38 Provinsi & 514 Kabupaten/Kota se-Indonesia.
"""

import json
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

# Alias Landmark Geografis Bencana & Ibu Kota Daerah ke Kabupaten/Kota
LANDMARK_TO_KAB = {
    "tambolaka": "KABUPATEN SUMBA BARAT DAYA",
    "ranai": "KABUPATEN NATUNA",
    "tahuna": "KABUPATEN KEPULAUAN SANGIHE",
    "wamena": "KABUPATEN JAYAWIJAYA",
    "sinabung": "KABUPATEN KARO",
    "semeru": "KABUPATEN LUMAJANG",
    "lewotobi": "KABUPATEN FLORES TIMUR",
    "marapi": "KABUPATEN AGAM",
    "labuan bajo": "KABUPATEN MANGGARAI BARAT",
    "dayeuhkolot": "KABUPATEN BANDUNG",
    "baleendah": "KABUPATEN BANDUNG",
    "puncak": "KABUPATEN BOGOR",
    "morowali": "KABUPATEN MOROWALI",
}


class KemendagriMatcher:
    def __init__(self, master_data_path=None):
        if master_data_path is None:
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            full_path = os.path.join(base_dir, 'data', 'kemendagri_indonesia.json')
            sample_path = os.path.join(base_dir, 'data', 'kemendagri_sample.json')
            master_data_path = full_path if os.path.exists(full_path) else sample_path

        self.master_data = []
        if os.path.exists(master_data_path):
            with open(master_data_path, 'r', encoding='utf-8') as f:
                self.master_data = json.load(f)

        # Indexing
        self.kecamatans = {}
        self.kab_kotas = {}
        self.provinsis = {}

        for row in self.master_data:
            # Kecamatan
            kec_nama = row.get('kecamatan_nama', '').strip().lower()
            if kec_nama:
                self.kecamatans[kec_nama] = row

            # Kab/Kota
            kab_nama = row.get('kab_kota_nama', '').strip().lower()
            if kab_nama:
                self.kab_kotas[kab_nama] = row
                # Tambahkan nama bersih (contoh: "lamongan", "magelang", "bandung")
                clean_kab = re.sub(r'^(kabupaten|kota|kab\.?)\s+', '', kab_nama).strip()
                if clean_kab and len(clean_kab) >= 4:
                    self.kab_kotas[clean_kab] = row

            # Provinsi
            prov_nama = row.get('provinsi_nama', '').strip().lower()
            if prov_nama:
                self.provinsis[prov_nama] = row

    def match_hierarchy_from_text(self, text: str):
        """
        Menganalisis judul berita, ringkasan, atau isi teks untuk mendeteksi
        wilayah Kemendagri paling spesifik: Kecamatan -> Kabupaten/Kota -> Provinsi.
        """
        if not text:
            return None

        text_clean = text.lower()
        # Normalisasi tanda baca
        text_clean = re.sub(r'[^\w\s]', ' ', text_clean)

        # 1. Prioritas 1: Pencocokan Kecamatan (Tingkat Paling Spesifik)
        for kec_name, data in self.kecamatans.items():
            if len(kec_name) >= 4:
                pattern = r'\b' + re.escape(kec_name) + r'\b'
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
                        "keterangan": f"Ditemukan pencocokan presisi pada Kecamatan {data['kecamatan_nama']}"
                    }

        # 1b. Pencocokan Landmark Geografis / Ibu Kota Spesifik
        for landmark, kab_target in LANDMARK_TO_KAB.items():
            pattern = r'\b' + re.escape(landmark) + r'\b'
            if re.search(pattern, text_clean):
                kab_key = kab_target.lower()
                clean_target = re.sub(r'^(kabupaten|kota|kab\.?)\s+', '', kab_key).strip()
                data = self.kab_kotas.get(kab_key) or self.kab_kotas.get(clean_target)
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
                        "keterangan": f"Ditemukan pencocokan landmark '{landmark}' -> {data['kab_kota_nama']}"
                    }

        # 2. Prioritas 2: Pencocokan Kabupaten / Kota
        # Urutkan berdasarkan panjang nama terpanjang untuk mencocokkan nama majemuk terlebih dahulu
        sorted_kabs = sorted(self.kab_kotas.keys(), key=lambda x: len(x), reverse=True)
        for kab_name in sorted_kabs:
            if len(kab_name) >= 4:
                pattern = r'\b' + re.escape(kab_name) + r'\b'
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
                        "keterangan": f"Ditemukan pencocokan pada {data['kab_kota_nama']}"
                    }

        # 3. Prioritas 3: Pencocokan Singkatan / Alias Provinsi (Jatim, Jabar, Jateng, dll.)
        for alias, prov_full in PROVINSI_ALIASES.items():
            pattern = r'\b' + re.escape(alias) + r'\b'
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
                        "keterangan": f"Teridentifikasi via alias Provinsi {data['provinsi_nama']}"
                    }

        # 4. Prioritas 4: Pencocokan Nama Provinsi Lengkap (Urutkan dari yang terpanjang: Papua Selatan sebelum Papua)
        sorted_provs = sorted(self.provinsis.keys(), key=lambda x: len(x), reverse=True)
        for prov_name in sorted_provs:
            if len(prov_name) >= 4:
                pattern = r'\b' + re.escape(prov_name) + r'\b'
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
                        "keterangan": f"Teridentifikasi tingkat Provinsi {data['provinsi_nama']}"
                    }

        return None
