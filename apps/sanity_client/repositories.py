import datetime
import html as html_lib
import re
import zoneinfo
from typing import Any, Optional

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from .client import get_sanity_client, keyed_ref, make_id, ref

WIB = zoneinfo.ZoneInfo("Asia/Jakarta")

DEFAULT_DAMPAK_KORBAN = {
    "status_pelaporan": "",
    "sebagian_dalam_pendataan": False,
    "meninggal": 0,
    "luka_berat": 0,
    "luka_ringan": 0,
    "hilang": 0,
    "mengungsi": 0,
    "lokasi_pengungsi": "",
}

DEFAULT_DAMPAK_KERUSAKAN = {
    "status_pelaporan": "",
    "sebagian_dalam_pendataan": False,
    "rumah_rb": 0,
    "rumah_rs": 0,
    "rumah_rr": 0,
    "rumah_terendam": 0,
    "fasum": 0,
    "luas_ha": 0,
    "sarpras_keterangan": "",
}

DEFAULT_KOP_CONFIG = {
    "singkatan": "",
    "instansi": "BADAN NASIONAL PENANGGULANGAN BENCANA",
    "alamat": "Gedung Graha BNPB Jl. Pramuka Kav. 38 Jakarta Timur 13120",
    "kontak": "Dit. Koordalops BNPB: 117, Whatsapp: 0812-123-7575",
    "email_web": "E-mail: pusdalops@bnpb.go.id, WEBSITE: www.bnpb.go.id",
    "logo_url": "",
}

_SYSTEM_PLACEHOLDER_PATTERNS = (
    re.compile(r"hasil\s+penarikan\s+otomatis\s+multi-sumber", re.IGNORECASE),
    re.compile(r"menunggu\s+verifikasi\s+meja\s+piket", re.IGNORECASE),
    re.compile(r"menunggu\s+konfirmasi\s+dan\s+penanganan\s+awal\s+bpbd\s+setempat", re.IGNORECASE),
)


def is_system_placeholder_text(text: Optional[str]) -> bool:
    raw = (text or "").strip()
    if not raw:
        return True
    return any(p.search(raw) for p in _SYSTEM_PLACEHOLDER_PATTERNS)


def sanitize_operational_text(text: Optional[str], default: str = "") -> str:
    """Membersihkan teks placeholder internal sistem agar tidak bocor ke dokumen resmi."""
    raw = (text or "").strip()
    if not raw or is_system_placeholder_text(raw):
        return default
    return raw


def resolve_impact_status(
    block: dict[str, Any],
    *,
    has_numbers: bool,
    default_when_zero: str = "DALAM_PENDATAAN",
) -> str:
    """Menentukan status kepastian dampak: TERDATA, NIHIL, atau DALAM_PENDATAAN."""
    if has_numbers:
        return "TERDATA"
    raw = str(block.get("status_pelaporan") or "").strip().upper()
    if raw in ("NIHIL", "DALAM_PENDATAAN"):
        return raw
    if raw == "TERDATA":
        return "NIHIL"
    return default_when_zero


def format_korban_text(ev: dict[str, Any], *, bullet: str = "•") -> str:
    parts: list[str] = []
    md = int(ev.get("korban_meninggal") or 0)
    lb = int(ev.get("korban_luka_berat") or 0)
    lr = int(ev.get("korban_luka_ringan") or 0)
    luka = int(ev.get("korban_luka") or (lb + lr))
    hl = int(ev.get("korban_hilang") or 0)
    mg = int(ev.get("korban_mengungsi") or 0)

    if md > 0:
        parts.append(f"{bullet} {md} Jiwa Meninggal Dunia")
    if luka > 0:
        if lb > 0 and lr > 0:
            parts.append(f"{bullet} {luka} Jiwa Luka-Luka ({lb} Luka Berat, {lr} Luka Ringan)")
        elif lb > 0:
            parts.append(f"{bullet} {lb} Jiwa Luka Berat")
        else:
            parts.append(f"{bullet} {luka} Jiwa Luka-Luka")
    if hl > 0:
        parts.append(f"{bullet} {hl} Jiwa Hilang")
    if mg > 0:
        parts.append(f"{bullet} {mg} Jiwa Mengungsi")

    if parts:
        if ev.get("korban_sebagian_pendataan"):
            parts.append(f"{bullet} Sebagian data korban masih dalam pendataan")
        return "\n".join(parts)

    status = ev.get("korban_status") or "DALAM_PENDATAAN"
    if status == "NIHIL":
        return f"{bullet} Nihil"
    return f"{bullet} Dalam pendataan"


def format_kerusakan_text(ev: dict[str, Any], *, bullet: str = "•") -> str:
    parts: list[str] = []
    rb = int(ev.get("rumah_rusak_berat") or 0)
    rs = int(ev.get("rumah_rusak_sedang") or 0)
    rr = int(ev.get("rumah_rusak_ringan") or 0)
    tr = int(ev.get("rumah_terendam") or 0)
    fasum = int(ev.get("fasum") or 0)
    luas = float(ev.get("luas_ha") or 0)

    if rb > 0:
        parts.append(f"{bullet} {rb} unit rumah rusak berat (RB)")
    if rs > 0:
        parts.append(f"{bullet} {rs} unit rumah rusak sedang (RS)")
    if rr > 0:
        parts.append(f"{bullet} {rr} unit rumah rusak ringan (RR)")
    if tr > 0:
        parts.append(f"{bullet} {tr} unit rumah terendam")
    if fasum > 0:
        parts.append(f"{bullet} {fasum} unit fasilitas umum terdampak")
    if luas > 0:
        parts.append(f"{bullet} ± {luas:g} Ha lahan terdampak")

    if parts:
        if ev.get("kerusakan_sebagian_pendataan"):
            parts.append(f"{bullet} Sebagian dampak kerusakan masih dalam pendataan")
        return "\n".join(parts)

    status = ev.get("kerusakan_status") or "DALAM_PENDATAAN"
    if status == "NIHIL":
        return f"{bullet} Nihil"
    return f"{bullet} Dalam pendataan"


def has_pending_impact_data(events: list[dict[str, Any]]) -> bool:
    for ev in events or []:
        if (
            ev.get("korban_status") == "DALAM_PENDATAAN"
            or ev.get("kerusakan_status") == "DALAM_PENDATAAN"
            or ev.get("korban_sebagian_pendataan")
            or ev.get("kerusakan_sebagian_pendataan")
        ):
            return True
    return False


def now_wib() -> datetime.datetime:
    return timezone.now().astimezone(WIB)


def parse_iso_wib(iso_str: Optional[str]) -> Optional[datetime.datetime]:
    if not iso_str:
        return None
    try:
        dt = datetime.datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=WIB)
        return dt.astimezone(WIB)
    except ValueError:
        return None


def format_cycle_range(waktu_buka: Optional[str], waktu_tutup: Optional[str]) -> str:
    buka = parse_iso_wib(waktu_buka)
    tutup = parse_iso_wib(waktu_tutup)
    if not buka or not tutup:
        return "-"
    return f"{buka.strftime('%d/%m/%Y %H:%M')} WIB - {tutup.strftime('%d/%m/%Y %H:%M')} WIB"


def extract_wilayah_parts(
    wilayah: Optional[dict[str, Any]],
    *,
    kab_kota_text: Optional[str] = None,
    kecamatan_text: Optional[str] = None,
) -> dict[str, str]:
    """
    Mengekstrak komponen lokasi (provinsi, kab/kota, kecamatan) dari referensi masterWilayah,
    dengan prioritas nilai teks manual bila sudah tersimpan eksplisit (termasuk string kosong).
    """
    w = wilayah or {}
    parent = w.get("parent") or {}
    grandparent = parent.get("parent") or {}
    level = w.get("level")

    prov_id = ""
    prov_nama = ""
    wil_kab_id = ""
    wil_kab_nama = ""
    wil_kec_id = ""
    wil_kec_nama = ""

    if level == "KECAMATAN":
        wil_kec_id = w.get("_id", "")
        wil_kec_nama = (w.get("nama_wilayah") or "").strip()
        wil_kab_id = parent.get("_id", "")
        wil_kab_nama = (parent.get("nama_wilayah") or "").strip()
        prov_id = grandparent.get("_id", "")
        prov_nama = (grandparent.get("nama_wilayah") or "").strip()
    elif level == "KAB_KOTA":
        wil_kab_id = w.get("_id", "")
        wil_kab_nama = (w.get("nama_wilayah") or "").strip()
        prov_id = parent.get("_id", "")
        prov_nama = (parent.get("nama_wilayah") or "").strip()
    elif level == "PROVINSI":
        prov_id = w.get("_id", "")
        prov_nama = (w.get("nama_wilayah") or "").strip()
    else:
        prov_nama = (w.get("nama_wilayah") or "").strip()

    kab_nama = kab_kota_text.strip() if kab_kota_text is not None else wil_kab_nama
    kec_nama = kecamatan_text.strip() if kecamatan_text is not None else wil_kec_nama

    return {
        "provinsi_id": prov_id,
        "provinsi_nama": prov_nama,
        "kab_kota_id": wil_kab_id,
        "kab_kota_nama": kab_nama,
        "kecamatan_id": wil_kec_id,
        "kecamatan_nama": kec_nama,
    }


def format_wilayah_hierarchy(
    wilayah: Optional[dict[str, Any]],
    *,
    kab_kota_text: Optional[str] = None,
    kecamatan_text: Optional[str] = None,
) -> str:
    if not wilayah and not kab_kota_text and not kecamatan_text:
        return "Wilayah Nasional"
    parts_dict = extract_wilayah_parts(
        wilayah,
        kab_kota_text=kab_kota_text,
        kecamatan_text=kecamatan_text,
    )
    parts = [
        p
        for p in (
            parts_dict["provinsi_nama"],
            parts_dict["kab_kota_nama"],
            parts_dict["kecamatan_nama"],
        )
        if p
    ]
    return " > ".join(parts) if parts else "Wilayah Nasional"


def extract_provinsi_nama(wilayah: Optional[dict[str, Any]]) -> str:
    if not wilayah:
        return "Nasional"
    level = wilayah.get("level")
    if level == "PROVINSI":
        return wilayah.get("nama_wilayah") or "Nasional"
    parent = wilayah.get("parent") or {}
    if level == "KAB_KOTA":
        return parent.get("nama_wilayah") or wilayah.get("nama_wilayah") or "Nasional"
    grandparent = parent.get("parent") or {}
    return grandparent.get("nama_wilayah") or parent.get("nama_wilayah") or wilayah.get("nama_wilayah") or "Nasional"


def enrich_cycle(cycle: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not cycle:
        return None
    if "_id" in cycle and "id" not in cycle:
        cycle["id"] = cycle["_id"]
    buka_dt = parse_iso_wib(cycle.get("waktu_buka"))
    tutup_dt = parse_iso_wib(cycle.get("waktu_tutup"))
    locked_dt = parse_iso_wib(cycle.get("locked_at"))
    cycle["waktu_buka_dt"] = buka_dt
    cycle["waktu_tutup_dt"] = tutup_dt
    cycle["locked_at_dt"] = locked_dt
    cycle["range_display"] = format_cycle_range(cycle.get("waktu_buka"), cycle.get("waktu_tutup"))
    locked_by_obj = cycle.get("locked_by")
    cycle["locked_by_name"] = (
        locked_by_obj.get("nama") if isinstance(locked_by_obj, dict) else (locked_by_obj or "")
    )
    return cycle


def enrich_event(ev: dict[str, Any]) -> dict[str, Any]:
    korban = {**DEFAULT_DAMPAK_KORBAN, **(ev.get("dampak_korban") or {})}
    kerusakan = {**DEFAULT_DAMPAK_KERUSAKAN, **(ev.get("dampak_kerusakan") or {})}
    ev["dampak_korban"] = korban
    ev["dampak_kerusakan"] = kerusakan

    ev["korban_meninggal"] = int(korban.get("meninggal") or 0)
    ev["korban_luka_berat"] = int(korban.get("luka_berat") or 0)
    ev["korban_luka_ringan"] = int(korban.get("luka_ringan") or 0)
    ev["korban_luka"] = ev["korban_luka_berat"] + ev["korban_luka_ringan"]
    ev["korban_hilang"] = int(korban.get("hilang") or 0)
    ev["korban_mengungsi"] = int(korban.get("mengungsi") or 0)

    ev["rumah_rusak_berat"] = int(kerusakan.get("rumah_rb") or 0)
    ev["rumah_rusak_sedang"] = int(kerusakan.get("rumah_rs") or 0)
    ev["rumah_rusak_ringan"] = int(kerusakan.get("rumah_rr") or 0)
    ev["rumah_terendam"] = int(kerusakan.get("rumah_terendam") or 0)
    ev["fasum"] = int(kerusakan.get("fasum") or 0)
    ev["luas_ha"] = float(kerusakan.get("luas_ha") or 0)

    has_korban_num = (
        ev["korban_meninggal"] + ev["korban_luka"] + ev["korban_hilang"] + ev["korban_mengungsi"]
    ) > 0
    has_kerusakan_num = (
        ev["rumah_rusak_berat"]
        + ev["rumah_rusak_sedang"]
        + ev["rumah_rusak_ringan"]
        + ev["rumah_terendam"]
        + ev["fasum"]
    ) > 0 or ev["luas_ha"] > 0

    default_korban_zero = "DALAM_PENDATAAN" if ev.get("status_verifikasi") == "PENDING" else "NIHIL"
    ev["korban_status"] = resolve_impact_status(
        korban, has_numbers=has_korban_num, default_when_zero=default_korban_zero
    )
    ev["kerusakan_status"] = resolve_impact_status(
        kerusakan, has_numbers=has_kerusakan_num, default_when_zero="DALAM_PENDATAAN"
    )
    ev["korban_sebagian_pendataan"] = bool(korban.get("sebagian_dalam_pendataan"))
    ev["kerusakan_sebagian_pendataan"] = bool(kerusakan.get("sebagian_dalam_pendataan"))
    korban["status_pelaporan"] = ev["korban_status"]
    korban["sebagian_dalam_pendataan"] = ev["korban_sebagian_pendataan"]
    kerusakan["status_pelaporan"] = ev["kerusakan_status"]
    kerusakan["sebagian_dalam_pendataan"] = ev["kerusakan_sebagian_pendataan"]

    wilayah = ev.get("wilayah") or {}
    wil_parts = extract_wilayah_parts(
        wilayah,
        kab_kota_text=ev.get("kab_kota_text"),
        kecamatan_text=ev.get("kecamatan_text"),
    )
    ev["wilayah_hierarchy"] = format_wilayah_hierarchy(
        wilayah,
        kab_kota_text=ev.get("kab_kota_text"),
        kecamatan_text=ev.get("kecamatan_text"),
    )
    ev["provinsi_nama"] = wil_parts["provinsi_nama"] or "Nasional"
    ev["kab_kota_nama"] = wil_parts["kab_kota_nama"]
    ev["kecamatan_nama"] = wil_parts["kecamatan_nama"]

    kategori = ev.get("kategori") or {}
    ev["jenis_bencana"] = kategori.get("nama_kategori") or ev.get("jenis_bencana") or "Lainnya"
    ev["kategori_warna"] = kategori.get("warna_grafik") or "#475569"
    ev["kelompok_bencana"] = kategori.get("kelompok_bencana") or "HIDROMETEOROLOGI"
    ev["rumpun_bencana"] = ev["kelompok_bencana"]

    ev["ada_update_baru"] = bool(ev.get("ada_update_baru"))
    ev["last_article_added_dt"] = parse_iso_wib(ev.get("last_article_added_at"))

    ev["waktu_riil_dt"] = parse_iso_wib(ev.get("waktu_kejadian_riil"))

    berita_list = ev.get("berita_list") or []
    for b in berita_list:
        b["waktu_terbit_dt"] = parse_iso_wib(b.get("waktu_terbit"))
        if b.get("isi_ringkas"):
            b["isi_ringkas"] = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", b["isi_ringkas"]))).strip()
    lead = next((b for b in berita_list if b.get("is_master_source")), None)
    if not lead and berita_list:
        lead = berita_list[0]
    ev["lead_article"] = lead
    ev["extra_sources"] = [b for b in berita_list if b is not lead]
    ev["source_count"] = len(berita_list)

    for log in ev.get("audit_logs") or []:
        log["waktu_aksi_dt"] = parse_iso_wib(log.get("waktu_aksi"))

    return ev


# ==============================================================================
# 1. PENGGUNA REPOSITORY (3 Aktor: PETUGAS_VERIFIKASI, PETUGAS_PENYUSUN_LAPORAN, ADMIN)
# ==============================================================================
class PenggunaRepo:
    PROJECTION = """{
        _id,
        nama,
        username,
        email,
        password_display,
        role,
        no_hp,
        shift,
        is_active
    }"""

    @classmethod
    def list_all(cls) -> list[dict[str, Any]]:
        client = get_sanity_client()
        return client.query(f'*[_type == "pengguna"] | order(role asc, nama asc) {cls.PROJECTION}') or []

    @classmethod
    def get_by_id(cls, doc_id: str) -> Optional[dict[str, Any]]:
        client = get_sanity_client()
        return client.query(
            f'*[_type == "pengguna" && _id == $id][0] {cls.PROJECTION}',
            {"id": doc_id},
        )

    @classmethod
    def get_by_username(cls, username: str, include_password: bool = False) -> Optional[dict[str, Any]]:
        client = get_sanity_client()
        fields = (
            "{_id, nama, username, email, password, role, no_hp, shift, is_active}"
            if include_password
            else cls.PROJECTION
        )
        return client.query(
            f'*[_type == "pengguna" && lower(username) == lower($username)][0] {fields}',
            {"username": username.strip()},
        )

    @classmethod
    def verify_login(cls, username: str, raw_password: str) -> Optional[dict[str, Any]]:
        user = cls.get_by_username(username, include_password=True)
        if not user or not user.get("is_active", True):
            return None
        stored_hash = user.get("password", "")
        if not stored_hash or not check_password(raw_password, stored_hash):
            return None
        user.pop("password", None)
        return user

    @classmethod
    def create_user(
        cls,
        *,
        nama: str,
        username: str,
        password: str,
        role: str,
        email: str = "",
        no_hp: str = "",
        shift: str = "PAGI",
        is_active: bool = True,
        doc_id: Optional[str] = None,
    ) -> dict[str, Any]:
        client = get_sanity_client()
        new_id = doc_id or make_id("user", username)
        doc = {
            "_id": new_id,
            "_type": "pengguna",
            "nama": nama.strip(),
            "username": username.strip().lower(),
            "email": email.strip(),
            "password": make_password(password),
            "password_display": password,
            "role": role,
            "no_hp": no_hp.strip(),
            "shift": shift,
            "is_active": is_active,
        }
        client.create_or_replace(doc)
        doc.pop("password", None)
        return doc

    @classmethod
    def update_user(
        cls,
        doc_id: str,
        *,
        nama: Optional[str] = None,
        email: Optional[str] = None,
        role: Optional[str] = None,
        no_hp: Optional[str] = None,
        shift: Optional[str] = None,
        is_active: Optional[bool] = None,
        new_password: Optional[str] = None,
    ) -> None:
        fields: dict[str, Any] = {}
        if nama is not None:
            fields["nama"] = nama.strip()
        if email is not None:
            fields["email"] = email.strip()
        if role is not None:
            fields["role"] = role
        if no_hp is not None:
            fields["no_hp"] = no_hp.strip()
        if shift is not None:
            fields["shift"] = shift
        if is_active is not None:
            fields["is_active"] = bool(is_active)
        if new_password:
            fields["password"] = make_password(new_password)
            fields["password_display"] = new_password
        if fields:
            get_sanity_client().patch(doc_id, set_fields=fields)

    @classmethod
    def delete_user(cls, doc_id: str) -> None:
        """
        Menghapus dokumen pengguna beserta pelepasan seluruh strong reference di Sanity
        (kejadianBencana, siklusLaporan, pengaturanSistem, laporanHarian, logbookHarian, logAuditVerifikasi)
        secara atomik agar tidak gagal karena 409 reference constraint.
        """
        client = get_sanity_client()
        refs = (
            client.query(
                """{
                    "kejadian_ids": *[_type == "kejadianBencana" && created_by._ref == $id]._id,
                    "siklus_ids": *[_type == "siklusLaporan" && locked_by._ref == $id]._id,
                    "pengaturan_ids": *[_type == "pengaturanSistem" && updated_by._ref == $id]._id,
                    "laporan_ids": *[_type == "laporanHarian" && disusun_oleh._ref == $id]._id,
                    "logbook_ids": *[_type == "logbookHarian" && disusun_oleh._ref == $id]._id,
                    "audit_ids": *[_type == "logAuditVerifikasi" && pengguna._ref == $id]._id
                }""",
                {"id": doc_id},
            )
            or {}
        )
        mutations: list[dict[str, Any]] = []
        for field_key, attr_name in (
            ("kejadian_ids", "created_by"),
            ("siklus_ids", "locked_by"),
            ("pengaturan_ids", "updated_by"),
            ("laporan_ids", "disusun_oleh"),
            ("logbook_ids", "disusun_oleh"),
            ("audit_ids", "pengguna"),
        ):
            for ref_doc_id in refs.get(field_key) or []:
                mutations.append({"patch": {"id": ref_doc_id, "unset": [attr_name]}})
        mutations.append({"delete": {"id": doc_id}})
        client.mutate(mutations)


# ==============================================================================
# 2. PENGATURAN SISTEM REPOSITORY
# ==============================================================================
class PengaturanRepo:
    @classmethod
    def list_all(cls) -> list[dict[str, Any]]:
        client = get_sanity_client()
        rows = (
            client.query(
                """*[_type == "pengaturanSistem"] | order(kategori_pengaturan asc, kunci_pengaturan asc) {
                    _id,
                    kunci_pengaturan,
                    nilai_pengaturan,
                    kategori_pengaturan,
                    deskripsi,
                    updated_at,
                    "updated_by": updated_by->{_id, nama, username}
                }"""
            )
            or []
        )
        for r in rows:
            r["updated_at_dt"] = parse_iso_wib(r.get("updated_at"))
        return rows

    @classmethod
    def get_by_key(cls, kunci: str, default: str = "") -> str:
        client = get_sanity_client()
        val = client.query(
            '*[_type == "pengaturanSistem" && kunci_pengaturan == $kunci][0].nilai_pengaturan',
            {"kunci": kunci},
        )
        return val if val is not None else default

    @classmethod
    def upsert(
        cls,
        *,
        kunci_pengaturan: str,
        nilai_pengaturan: str,
        kategori_pengaturan: str,
        deskripsi: str,
        admin_user_id: Optional[str] = None,
    ) -> dict[str, Any]:
        doc_id = make_id("setting", kunci_pengaturan)
        doc: dict[str, Any] = {
            "_id": doc_id,
            "_type": "pengaturanSistem",
            "kunci_pengaturan": kunci_pengaturan.strip(),
            "nilai_pengaturan": str(nilai_pengaturan).strip(),
            "kategori_pengaturan": kategori_pengaturan,
            "deskripsi": deskripsi.strip(),
            "updated_at": now_wib().isoformat(),
        }
        if admin_user_id:
            doc["updated_by"] = ref(admin_user_id)
        get_sanity_client().create_or_replace(doc)
        return doc

    @classmethod
    def get_map(cls, keys: list[str]) -> dict[str, str]:
        rows = (
            get_sanity_client().query(
                '*[_type == "pengaturanSistem" && kunci_pengaturan in $keys]{kunci_pengaturan, nilai_pengaturan}',
                {"keys": keys},
            )
            or []
        )
        return {r["kunci_pengaturan"]: str(r.get("nilai_pengaturan") or "") for r in rows if r.get("kunci_pengaturan")}

    @classmethod
    def get_kop_config(cls) -> dict[str, str]:
        keys = ["kop_singkatan", "kop_instansi", "kop_alamat", "kop_kontak", "kop_email_web", "kop_logo_url"]
        stored = cls.get_map(keys)
        return {
            "singkatan": stored.get("kop_singkatan") or DEFAULT_KOP_CONFIG["singkatan"],
            "instansi": stored.get("kop_instansi") or DEFAULT_KOP_CONFIG["instansi"],
            "alamat": stored.get("kop_alamat") or DEFAULT_KOP_CONFIG["alamat"],
            "kontak": stored.get("kop_kontak") or DEFAULT_KOP_CONFIG["kontak"],
            "email_web": stored.get("kop_email_web") or DEFAULT_KOP_CONFIG["email_web"],
            "logo_url": stored.get("kop_logo_url") or DEFAULT_KOP_CONFIG["logo_url"],
        }

    @classmethod
    def get_last_sync_info(cls) -> dict[str, Any]:
        stored = cls.get_map(["last_sync_at", "last_sync_summary"])
        dt = parse_iso_wib(stored.get("last_sync_at"))
        return {
            "last_sync_at": stored.get("last_sync_at", ""),
            "last_sync_dt": dt,
            "last_sync_display": dt.strftime("%d/%m/%Y %H:%M WIB") if dt else "",
            "last_sync_summary": stored.get("last_sync_summary", ""),
        }


# ==============================================================================
# 3. MASTER WILAYAH REPOSITORY
# ==============================================================================
class MasterWilayahRepo:
    PROJECTION = """{
        _id,
        id_wilayah,
        nama_wilayah,
        level,
        "parent": parent->{
            _id,
            id_wilayah,
            nama_wilayah,
            level,
            "parent": parent->{
                _id,
                id_wilayah,
                nama_wilayah,
                level
            }
        }
    }"""

    @classmethod
    def list_all(cls) -> list[dict[str, Any]]:
        rows = (
            get_sanity_client().query(
                f'*[_type == "masterWilayah"] | order(level asc, nama_wilayah asc) {cls.PROJECTION}'
            )
            or []
        )
        for r in rows:
            r["hierarchy_display"] = format_wilayah_hierarchy(r)
        return rows

    @classmethod
    def list_by_level(cls, level: str) -> list[dict[str, Any]]:
        rows = (
            get_sanity_client().query(
                f'*[_type == "masterWilayah" && level == $level] | order(nama_wilayah asc) {cls.PROJECTION}',
                {"level": level},
            )
            or []
        )
        for r in rows:
            r["hierarchy_display"] = format_wilayah_hierarchy(r)
        return rows

    @classmethod
    def get_by_id(cls, doc_id: str) -> Optional[dict[str, Any]]:
        row = get_sanity_client().query(
            f'*[_type == "masterWilayah" && (_id == $id || id_wilayah == $id)][0] {cls.PROJECTION}',
            {"id": doc_id},
        )
        if row:
            row["hierarchy_display"] = format_wilayah_hierarchy(row)
        return row

    @classmethod
    def upsert(
        cls,
        *,
        id_wilayah: str,
        nama_wilayah: str,
        level: str,
        parent_doc_id: Optional[str] = None,
    ) -> dict[str, Any]:
        doc_id = make_id("wilayah", id_wilayah)
        doc: dict[str, Any] = {
            "_id": doc_id,
            "_type": "masterWilayah",
            "id_wilayah": id_wilayah.strip(),
            "nama_wilayah": nama_wilayah.strip(),
            "level": level,
        }
        if parent_doc_id:
            doc["parent"] = ref(parent_doc_id)
        get_sanity_client().create_or_replace(doc)
        return doc

    @classmethod
    def ensure_from_kemendagri_row(cls, row: dict[str, Any], level: str) -> Optional[str]:
        """
        Memastikan hierarki dokumen masterWilayah (Provinsi -> Kab/Kota -> Kecamatan)
        tersedia di Sanity CMS menggunakan createIfNotExists, lalu mengembalikan _id target.
        """
        if not row:
            return None
        mutations: list[dict[str, Any]] = []

        prov_code = (row.get("provinsi_kode") or "").strip()
        prov_name = (row.get("provinsi_nama") or "").strip()
        prov_id = make_id("wilayah", prov_code) if prov_code else None
        if prov_id and prov_name:
            mutations.append(
                {
                    "createIfNotExists": {
                        "_id": prov_id,
                        "_type": "masterWilayah",
                        "id_wilayah": prov_code,
                        "nama_wilayah": prov_name,
                        "level": "PROVINSI",
                    }
                }
            )

        kab_code = (row.get("kab_kota_kode") or "").strip()
        kab_name = (row.get("kab_kota_nama") or "").strip()
        kab_id = make_id("wilayah", kab_code) if kab_code else None
        if level in ("KAB_KOTA", "KECAMATAN") and kab_id and kab_name:
            kab_doc: dict[str, Any] = {
                "_id": kab_id,
                "_type": "masterWilayah",
                "id_wilayah": kab_code,
                "nama_wilayah": kab_name,
                "level": "KAB_KOTA",
            }
            if prov_id:
                kab_doc["parent"] = ref(prov_id)
            mutations.append({"createIfNotExists": kab_doc})

        kec_code = (row.get("kecamatan_kode") or "").strip()
        kec_name = (row.get("kecamatan_nama") or "").strip()
        kec_id = make_id("wilayah", kec_code) if kec_code else None
        if level == "KECAMATAN" and kec_id and kec_name:
            kec_doc: dict[str, Any] = {
                "_id": kec_id,
                "_type": "masterWilayah",
                "id_wilayah": kec_code,
                "nama_wilayah": kec_name,
                "level": "KECAMATAN",
            }
            if kab_id:
                kec_doc["parent"] = ref(kab_id)
            mutations.append({"createIfNotExists": kec_doc})

        if mutations:
            get_sanity_client().mutate(mutations)

        if level == "KECAMATAN" and kec_id:
            return kec_id
        if level == "KAB_KOTA" and kab_id:
            return kab_id
        return prov_id


# ==============================================================================
# 4. KATEGORI BENCANA REPOSITORY
# ==============================================================================
class KategoriBencanaRepo:
    @classmethod
    def list_all(cls) -> list[dict[str, Any]]:
        return (
            get_sanity_client().query(
                """*[_type == "kategoriBencana"] | order(nama_kategori asc) {
                    _id,
                    nama_kategori,
                    kelompok_bencana,
                    warna_grafik,
                    kata_kunci
                }"""
            )
            or []
        )

    @classmethod
    def get_by_id(cls, doc_id: str) -> Optional[dict[str, Any]]:
        return get_sanity_client().query(
            """*[_type == "kategoriBencana" && (_id == $id || lower(nama_kategori) == lower($id))][0] {
                _id, nama_kategori, kelompok_bencana, warna_grafik, kata_kunci
            }""",
            {"id": doc_id},
        )

    # Sinyal kebakaran permukiman/perkotaan vs kebakaran hutan/lahan (Karhutla)
    _URBAN_FIRE_SIGNAL_RE = re.compile(
        r"\b(?:damkar|pemadam\s+kebakaran|permukiman|pemukiman|perumahan|rumah|"
        r"lapak|kios|pasar|ruko|gudang|apartemen|kos|kontrakan|pabrik|toko|warung|"
        r"bangunan|sekolah|gedung|rt|rw|warga)\b",
        re.IGNORECASE,
    )
    _FOREST_FIRE_SIGNAL_RE = re.compile(
        r"\b(?:karhutla|hutan|lahan|gambut|kebun|perkebunan|semak|belukar|savana|sabana|"
        r"manggala\s+agni|hotspot|ilalang)\b",
        re.IGNORECASE,
    )
    _FIRE_EVIDENCE_RE = re.compile(
        r"\b(?:kebakaran|terbakar|api|hangus(?:kan)?|menghanguskan|ludes|si\s+jago\s+merah|"
        r"kobaran|memadamkan|padamkan|padam)\b",
        re.IGNORECASE,
    )
    _URBAN_FIRE_EXPLICIT_RE = re.compile(
        r"\b(?:kebakaran\s+(?:rumah|permukiman|pemukiman|lapak|pasar|kios|ruko|gudang|apartemen|pabrik|bangunan)|"
        r"(?:rumah|permukiman|pemukiman|lapak|pasar|kios|ruko|gudang|apartemen)\s+(?:padat\s+)?(?:terbakar|hangus|ludes)|"
        r"(?:hanguskan|menghanguskan|melalap|dilahap\s+api)\s+(?:rumah|permukiman|pemukiman|lapak|pasar|kios|ruko|gudang)|"
        r"lapak\s+terbakar|permukiman\s+padat|ludes\s+dilahap\s+api|si\s+jago\s+merah)\b",
        re.IGNORECASE,
    )

    _URBAN_FIRE_SAFE_FILTER_SYNONYMS = (
        "kebakaran",
        "kebakaran rumah",
        "kebakaran permukiman",
        "kebakaran pemukiman",
        "lapak terbakar",
        "rumah terbakar",
        "hanguskan permukiman",
        "hanguskan pemukiman",
        "hanguskan rumah",
        "ludes dilahap api",
        "dilahap api",
        "si jago merah",
    )

    @classmethod
    def _is_karhutla_category(cls, cat: dict[str, Any]) -> bool:
        cat_name = (cat.get("nama_kategori") or "").strip().lower()
        return "karhutla" in cat_name or "kebakaran hutan" in cat_name

    @classmethod
    def _is_urban_fire_category(cls, cat: dict[str, Any]) -> bool:
        cat_name = (cat.get("nama_kategori") or "").strip().lower()
        cat_kelompok = (cat.get("kelompok_bencana") or "").strip().upper()
        return (
            "kebakaran" in cat_name
            and not cls._is_karhutla_category(cat)
            and (
                cat_kelompok == "NON_ALAM"
                or any(w in cat_name for w in ("pemukiman", "permukiman", "rumah", "gedung", "pasar", "perkotaan"))
            )
        )

    @classmethod
    def expand_categories_for_filter(cls, categories: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Memperkaya salinan kategori dengan sinonim aman (tanpa kata ambigu seperti 'damkar'
        lepas) agar penyaringan awal tetap meloloskan berita kebakaran permukiman walau
        daftar kata kunci di Sanity minimal.
        """
        expanded: list[dict[str, Any]] = []
        for cat in categories or []:
            c_copy = dict(cat)
            kws = [str(k).strip().lower() for k in (cat.get("kata_kunci") or []) if str(k).strip()]
            if cls._is_urban_fire_category(cat):
                kws.extend(cls._URBAN_FIRE_SAFE_FILTER_SYNONYMS)
            c_copy["kata_kunci"] = list(dict.fromkeys(kws))
            expanded.append(c_copy)
        return expanded

    @classmethod
    def _keyword_matches(
        cls,
        keyword: str,
        haystack: str,
        *,
        cat_name: str = "",
        full_context: str = "",
    ) -> bool:
        kw = (keyword or "").strip().lower()
        if not kw:
            return False
        ctx = (full_context or haystack).lower()
        cat_low = (cat_name or "").strip().lower()

        # Cegah false-positive kata 'rob' (misal Robert, Probolinggo)
        if kw == "rob":
            return bool(
                re.search(
                    r"\b(?:banjir\s+rob|air\s+rob|pasang\s+rob|gelombang\s+rob|"
                    r"rob\s+(?:melanda|rendam|merendam|menerjang|menggenangi))\b",
                    haystack,
                )
            )
        # Abaikan penyebutan 'tsunami' yang dinegasikan BMKG ('tidak berpotensi tsunami')
        if kw == "tsunami" and re.search(r"\btidak\s+berpotensi\s+tsunami\b", haystack):
            cleaned = re.sub(r"\btidak\s+berpotensi\s+tsunami\b", " ", haystack)
            return bool(re.search(r"\btsunami\b", cleaned))

        # Cegah 'titik api' / 'kebakaran' memicu Karhutla saat konteks jelas kebakaran permukiman/perkotaan
        is_karhutla_cat = "karhutla" in cat_low or "kebakaran hutan" in cat_low
        if kw == "titik api" or (kw == "kebakaran" and is_karhutla_cat):
            if cls._URBAN_FIRE_SIGNAL_RE.search(ctx) and not cls._FOREST_FIRE_SIGNAL_RE.search(ctx):
                return False

        # Cegah kata umum 'damkar' / 'permukiman padat' memicu kebakaran Non-Alam tanpa bukti api/kebakaran
        if kw in ("damkar", "permukiman padat") and not cls._FIRE_EVIDENCE_RE.search(ctx):
            return False

        return bool(re.search(r"\b" + re.escape(kw) + r"\b", haystack))

    @classmethod
    def match_from_text(
        cls,
        text: str,
        categories: Optional[list[dict[str, Any]]] = None,
        *,
        title: str = "",
    ) -> Optional[dict[str, Any]]:
        """
        Mencocokkan teks berita ke kategori bencana resmi dengan batas kata (\b...\b)
        dan pembobotan judul > ringkasan. Mengembalikan None jika tidak cocok (TIDAK fallback ke Banjir).
        """
        cats = categories if categories is not None else cls.list_all()
        if not cats:
            return None

        title_haystack = (title or "").lower()
        full_haystack = (text or "").lower()
        if not full_haystack.strip():
            return None

        has_forest_signal = bool(cls._FOREST_FIRE_SIGNAL_RE.search(full_haystack))
        has_explicit_urban_fire = bool(cls._URBAN_FIRE_EXPLICIT_RE.search(full_haystack))

        # Prioritas tie-break saat dua kategori skornya sama (dampak utama > pemicu cuaca)
        priority_order = {
            "erupsi gunung api": 6,
            "gempa bumi / tsunami": 5,
            "tanah longsor": 4,
            "karhutla": 3,
            "banjir": 2,
            "cuaca ekstrem": 1,
        }

        best_cat = None
        best_score = 0
        best_priority = -1

        for cat in cats:
            cat_name = (cat.get("nama_kategori") or "").strip().lower()
            is_karhutla_cat = cls._is_karhutla_category(cat)
            is_urban_fire_cat = cls._is_urban_fire_category(cat)

            # Jika berita jelas tentang hutan/lahan/gambut tanpa sinyal kebakaran struktur urban eksplisit,
            # kategori kebakaran permukiman (Non-Alam) tidak boleh merebut berita Karhutla.
            if is_urban_fire_cat and has_forest_signal and not has_explicit_urban_fire:
                continue

            keywords = [k.strip().lower() for k in (cat.get("kata_kunci") or []) if k and k.strip()]
            # Tambahkan sinonim aman yang konsisten per kategori
            if "erupsi" in cat_name:
                keywords.extend(["lava pijar", "guguran lava", "gunung meletus", "letusan gunung"])
            elif is_karhutla_cat:
                keywords.extend(["kebakaran lahan", "hutan terbakar"])
            elif "cuaca ekstrem" in cat_name:
                keywords.extend(["gelombang tinggi", "gelombang pasang", "abrasi", "cuaca buruk"])
            elif is_urban_fire_cat:
                keywords.extend(cls._URBAN_FIRE_SAFE_FILTER_SYNONYMS)
                keywords.extend(["permukiman padat", "damkar"])

            terms = list(dict.fromkeys(([cat_name] if cat_name else []) + keywords))

            score = 0
            for term in terms:
                if title_haystack and cls._keyword_matches(
                    term,
                    title_haystack,
                    cat_name=cat_name,
                    full_context=full_haystack,
                ):
                    score += 4
                elif cls._keyword_matches(
                    term,
                    full_haystack,
                    cat_name=cat_name,
                    full_context=full_haystack,
                ):
                    score += 1

            if score > 0:
                prio = priority_order.get(cat_name, 0)
                if score > best_score or (score == best_score and prio > best_priority):
                    best_score = score
                    best_priority = prio
                    best_cat = cat

        return best_cat

    @classmethod
    def upsert(
        cls,
        *,
        nama_kategori: str,
        kelompok_bencana: str,
        warna_grafik: str,
        kata_kunci: list[str],
        doc_id: Optional[str] = None,
    ) -> dict[str, Any]:
        target_id = doc_id or make_id("kategori", nama_kategori)
        doc = {
            "_id": target_id,
            "_type": "kategoriBencana",
            "nama_kategori": nama_kategori.strip(),
            "kelompok_bencana": kelompok_bencana,
            "warna_grafik": warna_grafik.strip() or "#1D4ED8",
            "kata_kunci": [k.strip().lower() for k in kata_kunci if k.strip()],
        }
        get_sanity_client().create_or_replace(doc)
        return doc


# ==============================================================================
# 5. SIKLUS LAPORAN 24 JAM REPOSITORY (07.00 - 07.00 WIB)
# ==============================================================================
class SiklusLaporanRepo:
    PROJECTION = """{
        _id,
        kode_siklus,
        waktu_buka,
        waktu_tutup,
        is_locked,
        locked_at,
        "locked_by": locked_by->{_id, nama, username, role}
    }"""

    @classmethod
    def current_cycle_spec(cls, dt: Optional[datetime.datetime] = None) -> tuple[str, str, datetime.datetime, datetime.datetime]:
        ref_dt = (dt or now_wib()).astimezone(WIB)
        cycle_date = ref_dt.date() - datetime.timedelta(days=1) if ref_dt.hour < 7 else ref_dt.date()
        kode_siklus = f"SIKLUS-{cycle_date.strftime('%Y%m%d')}"
        doc_id = make_id("siklus", cycle_date.strftime("%Y%m%d"))
        waktu_buka = datetime.datetime.combine(cycle_date, datetime.time(7, 0, 0), tzinfo=WIB)
        waktu_tutup = waktu_buka + datetime.timedelta(days=1)
        return doc_id, kode_siklus, waktu_buka, waktu_tutup

    @classmethod
    def get_or_create_current_cycle(cls, dt: Optional[datetime.datetime] = None) -> dict[str, Any]:
        doc_id, kode_siklus, waktu_buka, waktu_tutup = cls.current_cycle_spec(dt)
        existing = cls.get_by_id(doc_id)
        if existing:
            return existing
        doc = {
            "_id": doc_id,
            "_type": "siklusLaporan",
            "kode_siklus": kode_siklus,
            "waktu_buka": waktu_buka.isoformat(),
            "waktu_tutup": waktu_tutup.isoformat(),
            "is_locked": False,
        }
        get_sanity_client().create_if_not_exists(doc)
        return enrich_cycle(doc)

    @classmethod
    def get_by_id(cls, cycle_id_or_kode: str) -> Optional[dict[str, Any]]:
        row = get_sanity_client().query(
            f'*[_type == "siklusLaporan" && (_id == $val || kode_siklus == $val)][0] {cls.PROJECTION}',
            {"val": cycle_id_or_kode},
        )
        return enrich_cycle(row)

    @classmethod
    def list_all(cls) -> list[dict[str, Any]]:
        rows = (
            get_sanity_client().query(
                f'*[_type == "siklusLaporan"] | order(waktu_buka desc) {cls.PROJECTION}'
            )
            or []
        )
        return [enrich_cycle(r) for r in rows]

    @classmethod
    def create_cycle_for_date(cls, cycle_date: datetime.date) -> dict[str, Any]:
        kode_siklus = f"SIKLUS-{cycle_date.strftime('%Y%m%d')}"
        doc_id = make_id("siklus", cycle_date.strftime("%Y%m%d"))
        waktu_buka = datetime.datetime.combine(cycle_date, datetime.time(7, 0, 0), tzinfo=WIB)
        waktu_tutup = waktu_buka + datetime.timedelta(days=1)
        doc = {
            "_id": doc_id,
            "_type": "siklusLaporan",
            "kode_siklus": kode_siklus,
            "waktu_buka": waktu_buka.isoformat(),
            "waktu_tutup": waktu_tutup.isoformat(),
            "is_locked": False,
        }
        get_sanity_client().create_if_not_exists(doc)
        return cls.get_by_id(doc_id) or enrich_cycle(doc)

    @classmethod
    def lock_cycle(cls, cycle_id: str, admin_user_id: str) -> None:
        get_sanity_client().patch(
            cycle_id,
            set_fields={
                "is_locked": True,
                "locked_at": now_wib().isoformat(),
                "locked_by": ref(admin_user_id),
            },
        )

    @classmethod
    def unlock_cycle(cls, cycle_id: str) -> None:
        get_sanity_client().patch(
            cycle_id,
            set_fields={"is_locked": False},
            unset_fields=["locked_at", "locked_by"],
        )


# ==============================================================================
# 6. KEJADIAN BENCANA REPOSITORY
# ==============================================================================
class KejadianBencanaRepo:
    PROJECTION = """{
        _id,
        _createdAt,
        kode_kejadian,
        waktu_kejadian_riil,
        waktu_kejadian_text,
        kab_kota_text,
        kecamatan_text,
        dampak_korban,
        dampak_kerusakan,
        upaya,
        kondisi_mutakhir,
        ada_update_baru,
        last_article_added_at,
        status_verifikasi,
        is_manual_entry,
        is_isu_bantuan,
        "siklus": siklus->{_id, kode_siklus, waktu_buka, waktu_tutup, is_locked},
        "wilayah": wilayah->{
            _id, id_wilayah, nama_wilayah, level,
            "parent": parent->{
                _id, id_wilayah, nama_wilayah, level,
                "parent": parent->{_id, id_wilayah, nama_wilayah, level}
            }
        },
        "kategori": kategori->{_id, nama_kategori, kelompok_bencana, warna_grafik},
        "created_by": created_by->{_id, nama, username, role},
        "berita_list": *[_type == "beritaBencana" && kejadian._ref == ^._id] | order(is_master_source desc, waktu_terbit desc) {
            _id, judul, url_artikel, nama_portal, isi_ringkas, waktu_terbit, similarity_score, is_master_source
        },
        "audit_logs": *[_type == "logAuditVerifikasi" && kejadian._ref == ^._id] | order(waktu_aksi desc) {
            _id, jenis_aksi, shift, status_sebelum, status_sesudah, kontak_bpbd_dihubungi, catatan, waktu_aksi,
            "pengguna": pengguna->{_id, nama, username, role}
        }
    }"""

    @classmethod
    def list_by_cycle(cls, cycle_id: str) -> list[dict[str, Any]]:
        rows = (
            get_sanity_client().query(
                f'*[_type == "kejadianBencana" && siklus._ref == $cycleId] | order(waktu_kejadian_riil desc) {cls.PROJECTION}',
                {"cycleId": cycle_id},
            )
            or []
        )
        return [enrich_event(r) for r in rows]

    @classmethod
    def list_all(cls, status: Optional[str] = None) -> list[dict[str, Any]]:
        if status:
            rows = (
                get_sanity_client().query(
                    f'*[_type == "kejadianBencana" && status_verifikasi == $status] | order(waktu_kejadian_riil desc) {cls.PROJECTION}',
                    {"status": status},
                )
                or []
            )
        else:
            rows = (
                get_sanity_client().query(
                    f'*[_type == "kejadianBencana"] | order(waktu_kejadian_riil desc) {cls.PROJECTION}'
                )
                or []
            )
        return [enrich_event(r) for r in rows]

    @classmethod
    def get_by_id(cls, event_id: str) -> Optional[dict[str, Any]]:
        row = get_sanity_client().query(
            f'*[_type == "kejadianBencana" && (_id == $id || kode_kejadian == $id)][0] {cls.PROJECTION}',
            {"id": event_id},
        )
        return enrich_event(row) if row else None

    @classmethod
    def list_recent_events(cls, hours: int = 72) -> list[dict[str, Any]]:
        cutoff = (now_wib() - datetime.timedelta(hours=hours)).isoformat()
        rows = (
            get_sanity_client().query(
                f'*[_type == "kejadianBencana" && waktu_kejadian_riil >= $cutoff] | order(waktu_kejadian_riil desc) {cls.PROJECTION}',
                {"cutoff": cutoff},
            )
            or []
        )
        return [enrich_event(r) for r in rows]

    @classmethod
    def list_updated_prior_events(cls, exclude_cycle_id: str, hours: int = 72) -> list[dict[str, Any]]:
        cutoff = (now_wib() - datetime.timedelta(hours=hours)).isoformat()
        rows = (
            get_sanity_client().query(
                f'*[_type == "kejadianBencana" && siklus._ref != $cycleId && ada_update_baru == true && waktu_kejadian_riil >= $cutoff] | order(last_article_added_at desc) {cls.PROJECTION}',
                {"cycleId": exclude_cycle_id, "cutoff": cutoff},
            )
            or []
        )
        return [enrich_event(r) for r in rows]

    @classmethod
    def exists_kode_kejadian(cls, kode_kejadian: str, exclude_id: str = "") -> bool:
        code = (kode_kejadian or "").strip()
        if not code:
            return False
        hit = get_sanity_client().query(
            '*[_type == "kejadianBencana" && kode_kejadian == $code && _id != $excludeId][0]._id',
            {"code": code, "excludeId": exclude_id or ""},
        )
        return bool(hit)

    @classmethod
    def next_kode_kejadian(
        cls,
        kode_siklus: str,
        *,
        wilayah_code: str = "",
        kategori_code: str = "",
        pattern: Optional[str] = None,
    ) -> str:
        """
        Menghasilkan kode kejadian baru berdasarkan pola terkonfigurasi di pengaturanSistem
        (default: BNPB-{YYYY}{MM}{DD}-{SEQ3}) dengan perhitungan max_seq + 1 agar anti-tabrakan.
        Placeholder didukung: {YYYY}, {YY}, {MM}, {DD}, {KODE_WILAYAH}, {KODE_KATEGORI}, {SEQ3}, {SEQ4}.
        """
        date_part = re.sub(r"[^0-9]", "", kode_siklus or "")
        if len(date_part) < 8:
            date_part = now_wib().strftime("%Y%m%d")
        yyyy, mm, dd = date_part[:4], date_part[4:6], date_part[6:8]

        fmt = (pattern or PengaturanRepo.get_by_key("format_kode_kejadian", "") or "BNPB-{YYYY}{MM}{DD}-{SEQ3}").strip()
        if "{SEQ" not in fmt:
            fmt = f"{fmt}-{{SEQ3}}"

        wil_clean = re.sub(r"[^A-Za-z0-9]+", "", (wilayah_code or "00").upper()) or "00"
        kat_clean = re.sub(r"[^A-Za-z0-9]+", "", (kategori_code or "GEN").upper())[:6] or "GEN"

        rendered = (
            fmt.replace("{YYYY}", yyyy)
            .replace("{YY}", yyyy[2:])
            .replace("{MM}", mm)
            .replace("{DD}", dd)
            .replace("{KODE_WILAYAH}", wil_clean)
            .replace("{KODE_KATEGORI}", kat_clean)
        )

        seq_match = re.search(r"\{SEQ(\d)?\}", rendered)
        seq_width = int(seq_match.group(1) or 3) if seq_match else 3
        prefix = rendered[: seq_match.start()] if seq_match else f"{rendered}-"
        suffix = rendered[seq_match.end() :] if seq_match else ""

        existing_codes = (
            get_sanity_client().query(
                '*[_type == "kejadianBencana" && string::startsWith(kode_kejadian, $prefix)].kode_kejadian',
                {"prefix": prefix},
            )
            or []
        )
        max_seq = 0
        for code in existing_codes:
            s = str(code or "")
            if not s.startswith(prefix):
                continue
            tail = s[len(prefix) :]
            if suffix and tail.endswith(suffix):
                tail = tail[: -len(suffix)]
            m_num = re.search(r"(\d+)$", tail)
            if m_num:
                max_seq = max(max_seq, int(m_num.group(1)))

        seq_str = f"{max_seq + 1:0{seq_width}d}"
        return f"{prefix}{seq_str}{suffix}"

    @classmethod
    def create_event(
        cls,
        *,
        kode_kejadian: str,
        siklus_id: str,
        wilayah_id: str,
        kategori_id: str,
        waktu_kejadian_riil: str,
        waktu_kejadian_text: str,
        kab_kota_text: Optional[str] = None,
        kecamatan_text: Optional[str] = None,
        dampak_korban: Optional[dict[str, Any]] = None,
        dampak_kerusakan: Optional[dict[str, Any]] = None,
        upaya: str = "",
        kondisi_mutakhir: str = "",
        ada_update_baru: bool = False,
        status_verifikasi: str = "PENDING",
        is_manual_entry: bool = False,
        is_isu_bantuan: bool = False,
        created_by_id: Optional[str] = None,
        doc_id: Optional[str] = None,
    ) -> dict[str, Any]:
        # Gunakan _id berbasis UUID secara default agar perubahan kode_kejadian tidak menimpa dokumen lain
        target_id = doc_id or make_id("kejadian")
        doc: dict[str, Any] = {
            "_id": target_id,
            "_type": "kejadianBencana",
            "kode_kejadian": kode_kejadian,
            "siklus": ref(siklus_id),
            "wilayah": ref(wilayah_id),
            "kategori": ref(kategori_id),
            "waktu_kejadian_riil": waktu_kejadian_riil,
            "waktu_kejadian_text": waktu_kejadian_text,
            "dampak_korban": {**DEFAULT_DAMPAK_KORBAN, **(dampak_korban or {})},
            "dampak_kerusakan": {**DEFAULT_DAMPAK_KERUSAKAN, **(dampak_kerusakan or {})},
            "upaya": upaya,
            "kondisi_mutakhir": kondisi_mutakhir,
            "ada_update_baru": bool(ada_update_baru),
            "status_verifikasi": status_verifikasi,
            "is_manual_entry": is_manual_entry,
            "is_isu_bantuan": is_isu_bantuan,
        }
        if kab_kota_text is not None:
            doc["kab_kota_text"] = kab_kota_text.strip()
        if kecamatan_text is not None:
            doc["kecamatan_text"] = kecamatan_text.strip()
        if created_by_id:
            doc["created_by"] = ref(created_by_id)
        get_sanity_client().create_or_replace(doc)
        return doc

    @classmethod
    def update_event(cls, event_id: str, fields: dict[str, Any]) -> None:
        get_sanity_client().patch(event_id, set_fields=fields)

    @classmethod
    def delete_event(cls, event_id: str) -> None:
        """
        Menghapus kejadianBencana beserta beritaBencana & logAuditVerifikasi turunannya,
        serta mencabut referensi kejadian tersebut dari daftar_kejadian pada laporanHarian & logbookHarian
        dalam satu transaksi atomik Sanity.
        """
        client = get_sanity_client()
        refs = (
            client.query(
                """{
                    "berita_ids": *[_type == "beritaBencana" && kejadian._ref == $id]._id,
                    "audit_ids": *[_type == "logAuditVerifikasi" && kejadian._ref == $id]._id,
                    "laporan_docs": *[_type == "laporanHarian" && references($id)]{_id, daftar_kejadian},
                    "logbook_docs": *[_type == "logbookHarian" && references($id)]{_id, daftar_kejadian}
                }""",
                {"id": event_id},
            )
            or {}
        )
        mutations: list[dict[str, Any]] = []
        for bid in refs.get("berita_ids") or []:
            mutations.append({"delete": {"id": bid}})
        for aid in refs.get("audit_ids") or []:
            mutations.append({"delete": {"id": aid}})
        for doc_list_key in ("laporan_docs", "logbook_docs"):
            for ref_doc in refs.get(doc_list_key) or []:
                filtered_refs = [
                    r for r in (ref_doc.get("daftar_kejadian") or [])
                    if isinstance(r, dict) and r.get("_ref") != event_id
                ]
                mutations.append(
                    {"patch": {"id": ref_doc["_id"], "set": {"daftar_kejadian": filtered_refs}}}
                )
        mutations.append({"delete": {"id": event_id}})
        client.mutate(mutations)

    @classmethod
    def compute_dashboard_charts(
        cls,
        events: list[dict[str, Any]],
        categories: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Menghitung data grafik kategorisasi untuk Dashboard (Chart.js)."""
        # 1. Distribusi per Kategori Bencana (termasuk kategori bernilai 0 agar legenda konsisten)
        cat_counts: dict[str, dict[str, Any]] = {}
        for cat in categories:
            name = cat["nama_kategori"]
            cat_counts[name] = {
                "id": cat["_id"],
                "label": name,
                "kelompok": cat.get("kelompok_bencana", "HIDROMETEOROLOGI"),
                "color": cat.get("warna_grafik", "#1D4ED8"),
                "total": 0,
                "terverifikasi": 0,
                "pending": 0,
                "hoaks": 0,
            }
        for ev in events:
            name = ev["jenis_bencana"]
            if name not in cat_counts:
                cat_counts[name] = {
                    "id": "",
                    "label": name,
                    "kelompok": ev.get("kelompok_bencana", "HIDROMETEOROLOGI"),
                    "color": ev.get("kategori_warna", "#475569"),
                    "total": 0,
                    "terverifikasi": 0,
                    "pending": 0,
                    "hoaks": 0,
                }
            bucket = cat_counts[name]
            bucket["total"] += 1
            st = ev.get("status_verifikasi", "PENDING")
            if st == "TERVERIFIKASI":
                bucket["terverifikasi"] += 1
            elif st == "HOAKS":
                bucket["hoaks"] += 1
            else:
                bucket["pending"] += 1

        by_category = sorted(cat_counts.values(), key=lambda x: (-x["total"], x["label"]))

        # 2. Distribusi per Rumpun / Kelompok Ancaman
        rumpun_map = {
            "HIDROMETEOROLOGI": {"label": "Hidrometeorologi", "count": 0, "color": "#0284C7"},
            "GEOLOGI": {"label": "Geologi", "count": 0, "color": "#C2410C"},
            "NON_ALAM": {"label": "Non-Alam", "count": 0, "color": "#64748B"},
        }
        for ev in events:
            key = ev.get("kelompok_bencana", "HIDROMETEOROLOGI")
            if key in rumpun_map:
                rumpun_map[key]["count"] += 1

        # 3. Distribusi per Provinsi (Top 8)
        prov_counts: dict[str, int] = {}
        for ev in events:
            prov = ev.get("provinsi_nama") or "Lainnya"
            prov_counts[prov] = prov_counts.get(prov, 0) + 1
        by_province = sorted(
            [{"label": k, "count": v} for k, v in prov_counts.items()],
            key=lambda x: (-x["count"], x["label"]),
        )[:8]

        # 4. Distribusi Status Verifikasi
        status_counts = {
            "PENDING": sum(1 for e in events if e.get("status_verifikasi") == "PENDING"),
            "TERVERIFIKASI": sum(1 for e in events if e.get("status_verifikasi") == "TERVERIFIKASI"),
            "HOAKS": sum(1 for e in events if e.get("status_verifikasi") == "HOAKS"),
        }

        # 5. Persentase Pie Kategorisasi (hanya kategori yang memiliki kejadian > 0)
        total_events = len(events)
        pie_categories = []
        for cat in by_category:
            if cat["total"] > 0:
                pct = round((cat["total"] / total_events) * 100, 1) if total_events else 0.0
                pie_categories.append(
                    {
                        "label": cat["label"],
                        "total": cat["total"],
                        "pct": pct,
                        "color": cat["color"],
                    }
                )

        # 6. Distribusi Kejadian Masuk per Shift 24 Jam (07-15 Pagi, 15-23 Sore, 23-07 Malam)
        shift_counts = {"PAGI": 0, "SORE": 0, "MALAM": 0}
        for ev in events:
            dt = ev.get("waktu_riil_dt")
            if dt:
                h = dt.hour
                if 7 <= h < 15:
                    shift_counts["PAGI"] += 1
                elif 15 <= h < 23:
                    shift_counts["SORE"] += 1
                else:
                    shift_counts["MALAM"] += 1

        # 7. Ringkasan Sumber Media & Rasio Otomatis vs Manual
        portal_counts: dict[str, int] = {}
        total_articles = 0
        manual_count = 0
        for ev in events:
            if ev.get("is_manual_entry"):
                manual_count += 1
            for b in ev.get("berita_list") or []:
                total_articles += 1
                p = (b.get("nama_portal") or "Lainnya").strip()
                portal_counts[p] = portal_counts.get(p, 0) + 1
        top_portals = sorted(
            [{"label": k, "count": v} for k, v in portal_counts.items()],
            key=lambda x: (-x["count"], x["label"]),
        )[:5]

        return {
            "by_category": by_category,
            "pie_categories": pie_categories,
            "by_rumpun": list(rumpun_map.values()),
            "by_province": by_province,
            "by_status": status_counts,
            "by_shift": [
                {"key": "PAGI", "label": "Shift 1 (07:00-15:00)", "count": shift_counts["PAGI"]},
                {"key": "SORE", "label": "Shift 2 (15:00-23:00)", "count": shift_counts["SORE"]},
                {"key": "MALAM", "label": "Shift 3 (23:00-07:00)", "count": shift_counts["MALAM"]},
            ],
            "sources": {
                "top_portals": top_portals,
                "total_articles": total_articles,
                "manual_count": manual_count,
                "auto_count": max(0, total_events - manual_count),
                "merged_extra": max(0, total_articles - total_events),
            },
        }


# ==============================================================================
# 7. BERITA BENCANA REPOSITORY
# ==============================================================================
class BeritaBencanaRepo:
    @classmethod
    def create(
        cls,
        *,
        kejadian_id: str,
        judul: str,
        url_artikel: str,
        nama_portal: str,
        isi_ringkas: str,
        waktu_terbit: str,
        similarity_score: float = 1.0,
        is_master_source: bool = False,
        doc_id: Optional[str] = None,
    ) -> dict[str, Any]:
        target_id = doc_id or make_id("berita")
        doc = {
            "_id": target_id,
            "_type": "beritaBencana",
            "kejadian": ref(kejadian_id),
            "judul": judul.strip(),
            "url_artikel": url_artikel.strip(),
            "nama_portal": nama_portal.strip(),
            "isi_ringkas": isi_ringkas.strip(),
            "waktu_terbit": waktu_terbit,
            "similarity_score": float(similarity_score),
            "is_master_source": bool(is_master_source),
        }
        get_sanity_client().create_or_replace(doc)
        return doc

    @classmethod
    def reassign_to_event(cls, berita_ids: list[str], target_kejadian_id: str) -> None:
        if not berita_ids:
            return
        mutations = [
            {
                "patch": {
                    "id": bid,
                    "set": {
                        "kejadian": ref(target_kejadian_id),
                        "is_master_source": False,
                    },
                }
            }
            for bid in berita_ids
        ]
        get_sanity_client().mutate(mutations)


# ==============================================================================
# 8. LOG AUDIT VERIFIKASI REPOSITORY
# ==============================================================================
class LogAuditRepo:
    @classmethod
    def record(
        cls,
        *,
        kejadian_id: str,
        pengguna_id: str,
        jenis_aksi: str,
        shift: str,
        status_sebelum: str,
        status_sesudah: str,
        kontak_bpbd_dihubungi: str = "",
        catatan: str = "",
        waktu_aksi: Optional[str] = None,
        doc_id: Optional[str] = None,
    ) -> dict[str, Any]:
        target_id = doc_id or make_id("audit")
        doc = {
            "_id": target_id,
            "_type": "logAuditVerifikasi",
            "kejadian": ref(kejadian_id),
            "pengguna": ref(pengguna_id),
            "jenis_aksi": jenis_aksi,
            "shift": shift or "PAGI",
            "status_sebelum": status_sebelum,
            "status_sesudah": status_sesudah,
            "kontak_bpbd_dihubungi": kontak_bpbd_dihubungi.strip(),
            "catatan": catatan.strip(),
            "waktu_aksi": waktu_aksi or now_wib().isoformat(),
        }
        get_sanity_client().create_or_replace(doc)
        return doc

    @classmethod
    def list_recent(cls, limit: int = 25) -> list[dict[str, Any]]:
        rows = (
            get_sanity_client().query(
                f"""*[_type == "logAuditVerifikasi"] | order(waktu_aksi desc) [0...{int(limit)}] {{
                    _id, jenis_aksi, shift, status_sebelum, status_sesudah,
                    kontak_bpbd_dihubungi, catatan, waktu_aksi,
                    "pengguna": pengguna->{{_id, nama, username, role}},
                    "kejadian": kejadian->{{_id, kode_kejadian, status_verifikasi}}
                }}"""
            )
            or []
        )
        for r in rows:
            r["waktu_aksi_dt"] = parse_iso_wib(r.get("waktu_aksi"))
        return rows


# ==============================================================================
# 9. LAPORAN HARIAN REPOSITORY (Petugas Penyusun Laporan)
# ==============================================================================
class LaporanHarianRepo:
    PROJECTION = """{
        _id,
        nomor_laporan,
        judul_laporan,
        kriteria_penyaringan,
        narasi_draft,
        isi_laporan_custom,
        bagian_tambahan,
        status_laporan,
        file_docx_url,
        file_pdf_url,
        exported_at,
        "siklus": siklus->{_id, kode_siklus, waktu_buka, waktu_tutup, is_locked},
        "disusun_oleh": disusun_oleh->{_id, nama, username, role},
        "daftar_kejadian_ids": daftar_kejadian[]._ref
    }"""

    @classmethod
    def list_by_cycle(cls, cycle_id: str) -> list[dict[str, Any]]:
        rows = (
            get_sanity_client().query(
                f'*[_type == "laporanHarian" && siklus._ref == $cycleId] | order(nomor_laporan desc) {cls.PROJECTION}',
                {"cycleId": cycle_id},
            )
            or []
        )
        for r in rows:
            r["exported_at_dt"] = parse_iso_wib(r.get("exported_at"))
        return rows

    @classmethod
    def get_by_id(cls, laporan_id: str) -> Optional[dict[str, Any]]:
        row = get_sanity_client().query(
            f'*[_type == "laporanHarian" && (_id == $id || nomor_laporan == $id)][0] {cls.PROJECTION}',
            {"id": laporan_id},
        )
        if row:
            row["exported_at_dt"] = parse_iso_wib(row.get("exported_at"))
        return row

    @classmethod
    def filter_events_by_criteria(
        cls,
        events: list[dict[str, Any]],
        criteria: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """Menyaring kejadian bencana sesuai kriteria laporan (<<Include>> Use Case)."""
        hanya_terverifikasi = criteria.get("hanya_terverifikasi", True)
        kategori_ids = set(criteria.get("kategori_ids") or [])
        provinsi_nama = (criteria.get("provinsi_nama") or "").strip().lower()
        minimal_korban = int(criteria.get("minimal_korban") or 0)
        minimal_rumah_rusak = int(criteria.get("minimal_rumah_rusak") or 0)
        hanya_isu_bantuan = bool(criteria.get("hanya_isu_bantuan", False))

        filtered = []
        for ev in events:
            if hanya_terverifikasi and ev.get("status_verifikasi") != "TERVERIFIKASI":
                continue
            if kategori_ids:
                ev_cat_id = (ev.get("kategori") or {}).get("_id", "")
                if ev_cat_id not in kategori_ids:
                    continue
            if provinsi_nama and provinsi_nama not in (ev.get("provinsi_nama") or "").lower():
                continue
            total_korban = (
                ev.get("korban_meninggal", 0)
                + ev.get("korban_luka", 0)
                + ev.get("korban_hilang", 0)
                + ev.get("korban_mengungsi", 0)
            )
            if total_korban < minimal_korban:
                continue
            total_rumah = (
                ev.get("rumah_rusak_berat", 0)
                + ev.get("rumah_rusak_sedang", 0)
                + ev.get("rumah_rusak_ringan", 0)
                + ev.get("rumah_terendam", 0)
            )
            if total_rumah < minimal_rumah_rusak:
                continue
            if hanya_isu_bantuan and not ev.get("is_isu_bantuan"):
                continue
            filtered.append(ev)
        return filtered

    @classmethod
    def save_draft(
        cls,
        *,
        siklus_id: str,
        disusun_oleh_id: str,
        daftar_kejadian_ids: list[str],
        nomor_laporan: str,
        judul_laporan: str,
        kriteria_penyaringan: dict[str, Any],
        narasi_draft: str,
        isi_laporan_custom: str = "",
        bagian_tambahan: Optional[list[dict[str, Any]]] = None,
        status_laporan: str = "DRAFT",
        file_docx_url: str = "",
        file_pdf_url: str = "",
        doc_id: Optional[str] = None,
    ) -> dict[str, Any]:
        target_id = doc_id or make_id("laporan", nomor_laporan)
        doc: dict[str, Any] = {
            "_id": target_id,
            "_type": "laporanHarian",
            "siklus": ref(siklus_id),
            "disusun_oleh": ref(disusun_oleh_id),
            "daftar_kejadian": [keyed_ref(kid) for kid in daftar_kejadian_ids],
            "nomor_laporan": nomor_laporan.strip(),
            "judul_laporan": judul_laporan.strip(),
            "kriteria_penyaringan": kriteria_penyaringan,
            "narasi_draft": narasi_draft,
            "isi_laporan_custom": isi_laporan_custom or "",
            "bagian_tambahan": bagian_tambahan or [],
            "status_laporan": status_laporan,
            "file_docx_url": file_docx_url,
            "file_pdf_url": file_pdf_url,
        }
        if status_laporan == "FINAL":
            doc["exported_at"] = now_wib().isoformat()
        get_sanity_client().create_or_replace(doc)
        return doc

    @classmethod
    def mark_exported(cls, laporan_id: str, *, docx_url: Optional[str] = None, pdf_url: Optional[str] = None) -> None:
        fields: dict[str, Any] = {
            "exported_at": now_wib().isoformat(),
            "status_laporan": "FINAL",
        }
        if docx_url:
            fields["file_docx_url"] = docx_url
        if pdf_url:
            fields["file_pdf_url"] = pdf_url
        get_sanity_client().patch(laporan_id, set_fields=fields)


# ==============================================================================
# 10. LOGBOOK HARIAN REPOSITORY (Catatan Harian / Log Book Pusdalops BNPB)
# ==============================================================================
class LogbookHarianRepo:
    PROJECTION = """{
        _id,
        nomor_logbook,
        judul_logbook,
        hari_periode,
        tanggal_periode,
        petugas_piket,
        catatan_shift,
        entries_json,
        status_logbook,
        exported_at,
        "siklus": siklus->{_id, kode_siklus, waktu_buka, waktu_tutup, is_locked},
        "disusun_oleh": disusun_oleh->{_id, nama, username, role},
        "daftar_kejadian_ids": daftar_kejadian[]._ref
    }"""

    @classmethod
    def list_by_cycle(cls, cycle_id: str) -> list[dict[str, Any]]:
        rows = (
            get_sanity_client().query(
                f'*[_type == "logbookHarian" && siklus._ref == $cycleId] | order(nomor_logbook desc) {cls.PROJECTION}',
                {"cycleId": cycle_id},
            )
            or []
        )
        for r in rows:
            r["id"] = r["_id"]
            r["exported_at_dt"] = parse_iso_wib(r.get("exported_at"))
        return rows

    @classmethod
    def get_by_id(cls, logbook_id: str) -> Optional[dict[str, Any]]:
        row = get_sanity_client().query(
            f'*[_type == "logbookHarian" && (_id == $id || nomor_logbook == $id)][0] {cls.PROJECTION}',
            {"id": logbook_id},
        )
        if row:
            row["id"] = row["_id"]
            row["exported_at_dt"] = parse_iso_wib(row.get("exported_at"))
        return row

    @classmethod
    def save_logbook(
        cls,
        *,
        siklus_id: str,
        disusun_oleh_id: str,
        daftar_kejadian_ids: list[str],
        nomor_logbook: str,
        judul_logbook: str,
        hari_periode: str,
        tanggal_periode: str,
        petugas_piket: str,
        catatan_shift: str,
        entries_json: str,
        status_logbook: str = "DRAFT",
        doc_id: Optional[str] = None,
    ) -> dict[str, Any]:
        target_id = doc_id or make_id("logbook", nomor_logbook)
        doc: dict[str, Any] = {
            "_id": target_id,
            "_type": "logbookHarian",
            "siklus": ref(siklus_id),
            "disusun_oleh": ref(disusun_oleh_id),
            "daftar_kejadian": [keyed_ref(kid) for kid in daftar_kejadian_ids],
            "nomor_logbook": nomor_logbook.strip(),
            "judul_logbook": judul_logbook.strip(),
            "hari_periode": hari_periode.strip(),
            "tanggal_periode": tanggal_periode.strip(),
            "petugas_piket": petugas_piket.strip(),
            "catatan_shift": catatan_shift.strip(),
            "entries_json": entries_json or "[]",
            "status_logbook": status_logbook,
        }
        if status_logbook == "PUBLISHED":
            doc["exported_at"] = now_wib().isoformat()
        get_sanity_client().create_or_replace(doc)
        doc["id"] = doc["_id"]
        return doc

    @classmethod
    def mark_exported(cls, logbook_id: str) -> None:
        get_sanity_client().patch(
            logbook_id,
            set_fields={"exported_at": now_wib().isoformat()},
        )
