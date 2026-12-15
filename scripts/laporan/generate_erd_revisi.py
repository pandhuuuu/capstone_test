import math
import os
import shutil
import subprocess
import sys

# ==============================================================================
# GENERATOR ERD NOTASI CHEN (REVISI BIMBINGAN CAPSTONE PUSDALOPS BNPB)
# ==============================================================================
# Selaras 100% dengan:
# - USECASE BNPB_revisian.png (3 Aktor + Generalisasi Admin, 9 Use Case)
# - BPMN TO-BE BNPB REVISI.png
# - Revisi Dashboard Grafik Kategorisasi (entitas KATEGORI_BENCANA)
# - Revisi Deployment Vercel + Database Sanity CMS
# - Siap sinkronisasi 1:1 dengan Class Diagram (9 kelas entitas identik)
# ==============================================================================

W, H = 3520, 2280

# Entitas: id -> (cx, cy, width, height, label, is_central)
ENTITIES = {
    "MASTER_WILAYAH":       (560,  450,  268, 72, "MASTER_WILAYAH", False),
    "KATEGORI_BENCANA":     (560,  1090, 280, 72, "KATEGORI_BENCANA", False),
    "BERITA_BENCANA":       (560,  1730, 268, 72, "BERITA_BENCANA", False),
    "KEJADIAN_BENCANA":     (1355, 1090, 310, 80, "KEJADIAN_BENCANA", True),
    "LAPORAN_HARIAN":       (2145, 450,  268, 72, "LAPORAN_HARIAN", False),
    "SIKLUS_LAPORAN":       (2145, 1090, 268, 72, "SIKLUS_LAPORAN", False),
    "LOG_AUDIT_VERIFIKASI": (2145, 1810, 316, 72, "LOG_AUDIT_VERIFIKASI", False),
    "PENGATURAN_SISTEM":    (2915, 450,  288, 72, "PENGATURAN_SISTEM", False),
    "PENGGUNA":             (2915, 1090, 245, 72, "PENGGUNA", False),
}

# Atribut per entitas: (name, is_pk, ox, oy)
# Notasi Chen Konseptual Murni: Foreign Key tidak digambar sebagai oval atribut
# karena sudah direpresentasikan secara eksplisit oleh relasi (diamond).
ATTRIBUTES = {
    "MASTER_WILAYAH": [
        ("id_wilayah",   True,  195, 370),
        ("nama_wilayah", False, 195, 450),
        ("level",        False, 195, 530),
    ],
    "KATEGORI_BENCANA": [
        ("id_kategori",      True,  190, 920),
        ("nama_kategori",    False, 190, 1005),
        ("kelompok_bencana", False, 190, 1090),
        ("warna_grafik",     False, 190, 1175),
        ("kata_kunci",       False, 190, 1260),
    ],
    "BERITA_BENCANA": [
        ("id_berita",        True,  190, 1585),
        ("judul",            False, 190, 1665),
        ("url_artikel",      False, 190, 1745),
        ("nama_portal",      False, 190, 1825),
        ("isi_ringkas",      False, 225, 1955),
        ("waktu_terbit",     False, 440, 1955),
        ("similarity_score", False, 675, 1955),
        ("is_master_source", False, 925, 1955),
    ],
    "KEJADIAN_BENCANA": [
        # 6 atribut di V-wedge atas (piramida terbalik 3 -> 2 -> 1 agar bebas dari garis diagonal!)
        ("id_kejadian",         True,  1135, 625),
        ("kode_kejadian",       False, 1355, 605),
        ("waktu_kejadian_riil", False, 1585, 625),
        ("waktu_kejadian_text", False, 1225, 725),
        ("is_manual_entry",     False, 1485, 725),
        ("status_verifikasi",   False, 1355, 825),
        # 5 atribut di V-wedge bawah (piramida 1 -> 2 -> 2 agar bebas dari garis diagonal!)
        ("upaya",               False, 1340, 1300),
        ("dampak_korban",       False, 1205, 1395),
        ("dampak_kerusakan",    False, 1455, 1395),
        ("kondisi_mutakhir",    False, 1200, 1495),
        ("is_isu_bantuan",      False, 1445, 1495),
    ],
    "LAPORAN_HARIAN": [
        # 9 atribut rapi di atas (5 baris atas + 4 baris bawah)
        ("id_laporan",           True,  1715, 190),
        ("nomor_laporan",        False, 1925, 190),
        ("judul_laporan",        False, 2145, 190),
        ("status_laporan",       False, 2365, 190),
        ("exported_at",          False, 2565, 190),
        ("kriteria_penyaringan", False, 1785, 285),
        ("narasi_draft",         False, 2035, 285),
        ("file_docx_url",        False, 2255, 285),
        ("file_pdf_url",         False, 2475, 285),
    ],
    "SIKLUS_LAPORAN": [
        # 5 atribut rapi di diagonal & bawah yang lapang
        ("kode_siklus", True,  1945, 935),
        ("waktu_buka",  False, 2345, 935),
        ("waktu_tutup", False, 1935, 1225),
        ("is_locked",   False, 2145, 1260),
        ("locked_at",   False, 2355, 1225),
    ],
    "LOG_AUDIT_VERIFIKASI": [
        # 8 atribut rapi di bawah (2 baris x 4 kolom)
        ("id_log",                True,  1730, 1965),
        ("jenis_aksi",            False, 1965, 1965),
        ("shift",                 False, 2195, 1965),
        ("waktu_aksi",            False, 2430, 1965),
        ("status_sebelum",        False, 1735, 2060),
        ("status_sesudah",        False, 1985, 2060),
        ("kontak_bpbd_dihubungi", False, 2275, 2060),
        ("catatan",               False, 2545, 2060),
    ],
    "PENGATURAN_SISTEM": [
        # 6 atribut rapi di atas dan kanan
        ("id_pengaturan",       True,  2795, 240),
        ("kunci_pengaturan",    False, 3055, 240),
        ("nilai_pengaturan",    False, 3290, 355),
        ("kategori_pengaturan", False, 3295, 450),
        ("deskripsi",           False, 3290, 545),
        ("updated_at",          False, 3255, 635),
    ],
    "PENGGUNA": [
        # 9 atribut rapi di sisi kanan (2 kolom terstruktur)
        ("id_user",   True,  3200, 785),
        ("nama",      False, 3365, 855),
        ("username",  False, 3220, 930),
        ("email",     False, 3375, 1005),
        ("password",  False, 3220, 1080),
        ("role",      False, 3375, 1155),
        ("no_hp",     False, 3220, 1230),
        ("shift",     False, 3375, 1305),
        ("is_active", False, 3210, 1375),
    ],
}

# Relasi biner: (ent1, ent2, diamond_x, diamond_y, label, card1, card2, t1, t2, is_mn)
RELATIONS = [
    ("MASTER_WILAYAH",   "KEJADIAN_BENCANA",     940,  755,  "lokasi_kejadian",      "1", "N", 0.36, 0.44, False),
    ("KATEGORI_BENCANA", "KEJADIAN_BENCANA",     940,  1090, "mengkategorikan",      "1", "N", 0.48, 0.48, False),
    ("KEJADIAN_BENCANA", "BERITA_BENCANA",       940,  1425, "merujuk_artikel",      "1", "N", 0.44, 0.36, False),
    ("LAPORAN_HARIAN",   "KEJADIAN_BENCANA",     1755, 760,  "memuat_kejadian",      "M", "N", 0.36, 0.44, True),
    ("SIKLUS_LAPORAN",   "KEJADIAN_BENCANA",     1755, 1090, "periode_siklus",       "1", "N", 0.46, 0.48, False),
    ("SIKLUS_LAPORAN",   "LAPORAN_HARIAN",       2145, 755,  "memiliki_laporan",     "1", "N", 0.36, 0.34, False),
    ("PENGGUNA",         "PENGATURAN_SISTEM",    2915, 755,  "mengelola_pengaturan", "1", "N", 0.34, 0.34, False),
    ("PENGGUNA",         "LAPORAN_HARIAN",       2545, 760,  "menyusun_laporan",     "1", "N", 0.36, 0.36, False),
    ("PENGGUNA",         "SIKLUS_LAPORAN",       2545, 1090, "mengelola_siklus",     "1", "N", 0.46, 0.46, False),
    ("PENGGUNA",         "KEJADIAN_BENCANA",     2145, 1455, "mencatat_kejadian",    "1", "N", 0.25, 0.42, False),
    ("KEJADIAN_BENCANA", "LOG_AUDIT_VERIFIKASI", 1705, 1550, "merekam_jejak",        "1", "N", 0.56, 0.36, False),
    ("PENGGUNA",         "LOG_AUDIT_VERIFIKASI", 2585, 1545, "melakukan_audit",      "1", "N", 0.36, 0.36, False),
]


def oval_rx(text: str) -> float:
    return max(62.0, len(text) * 5.2 + 24.0)


def diamond_rx(text: str) -> float:
    return max(82.0, len(text) * 5.0 + 30.0)


def point_to_segment_dist(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / (dx * dx + dy * dy)))
    proj_x, proj_y = x1 + t * dx, y1 + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def ellipse_segment_min_clearance(cx, cy, rx, ry, x1, y1, x2, y2, steps=40):
    """Returns min normalized ellipse distance (<= 1.0 means line enters ellipse)."""
    best = 999.0
    for k in range(steps + 1):
        t = k / steps
        px = x1 + t * (x2 - x1)
        py = y1 + t * (y2 - y1)
        d = math.hypot((px - cx) / rx, (py - cy) / ry)
        if d < best:
            best = d
    return best


def rect_overlap(a, b, pad=6.0):
    return not (
        a[2] + pad <= b[0] or b[2] + pad <= a[0] or
        a[3] + pad <= b[1] or b[3] + pad <= a[1]
    )


def build_svg():
    boxes = []

    for eid, (cx, cy, w, h, lbl, _) in ENTITIES.items():
        boxes.append((f"ENT:{eid}", (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)))

    # Unary diamond for MASTER_WILAYAH
    mw_cx, mw_cy, mw_w, mw_h, _, _ = ENTITIES["MASTER_WILAYAH"]
    u_dx, u_dy = mw_cx, 235
    u_rx, u_ry = diamond_rx("parent_of"), 35
    boxes.append(("DIA:parent_of", (u_dx - u_rx, u_dy - u_ry, u_dx + u_rx, u_dy + u_ry)))

    rel_segments = []
    badges = []
    for e1, e2, dx, dy, lbl, c1, c2, t1, t2, is_mn in RELATIONS:
        drx, dry = diamond_rx(lbl), 35
        boxes.append((f"DIA:{lbl}", (dx - drx, dy - dry, dx + drx, dy + dry)))
        x1, y1 = ENTITIES[e1][0], ENTITIES[e1][1]
        x2, y2 = ENTITIES[e2][0], ENTITIES[e2][1]
        rel_segments.append((f"REL:{lbl}_1", x1, y1, dx, dy))
        rel_segments.append((f"REL:{lbl}_2", x2, y2, dx, dy))

        bx1 = x1 + (dx - x1) * t1
        by1 = y1 + (dy - y1) * t1
        bx2 = x2 + (dx - x2) * t2
        by2 = y2 + (dy - y2) * t2
        badges.append((f"BADGE:{lbl}_{c1}", bx1, by1, c1, is_mn))
        badges.append((f"BADGE:{lbl}_{c2}", bx2, by2, c2, is_mn))
        boxes.append((f"BADGE:{lbl}_{c1}", (bx1 - 16, by1 - 16, bx1 + 16, by1 + 16)))
        boxes.append((f"BADGE:{lbl}_{c2}", (bx2 - 16, by2 - 16, bx2 + 16, by2 + 16)))

    oval_list = []
    for eid, attrs in ATTRIBUTES.items():
        for name, is_pk, ox, oy in attrs:
            rx, ry = oval_rx(name), 23.0
            oval_list.append((eid, name, is_pk, ox, oy, rx, ry))
            boxes.append((f"OVAL:{eid}.{name}", (ox - rx, oy - ry, ox + rx, oy + ry)))

    # 1. Box-to-box overlap audit (with 6px minimum padding!)
    collisions = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            n1, b1 = boxes[i]
            n2, b2 = boxes[j]
            if rect_overlap(b1, b2, pad=6.0):
                collisions.append((n1, n2))

    # 2. Exact ellipse-vs-relationship-line clearance audit (1.18 = 18% halo buffer!)
    line_hits = []
    for eid, name, _, ox, oy, rx, ry in oval_list:
        for seg_name, x1, y1, x2, y2 in rel_segments:
            c = ellipse_segment_min_clearance(ox, oy, rx, ry, x1, y1, x2, y2)
            if c < 1.18:
                line_hits.append((f"{eid}.{name}", seg_name, round(c, 2)))

    # 3. Canvas bounds check
    out_of_bounds = []
    for n, (x1, y1, x2, y2) in boxes:
        if x1 < 25 or x2 > W - 25 or y1 < 120 or y2 > H - 105:
            out_of_bounds.append((n, (round(x1), round(y1), round(x2), round(y2))))

    print(f"Geometry Check -> Box collisions: {len(collisions)}, Line hits: {len(line_hits)}, Out of bounds: {len(out_of_bounds)}")
    for c in collisions:
        print("  COLLISION:", c[0], "<->", c[1])
    for lh in line_hits:
        print("  LINE HIT:", lh)
    for oob in out_of_bounds:
        print("  OOB:", oob)

    # ==========================================================================
    # RENDER SVG LAYERS (Back -> Front)
    # ==========================================================================
    parts = []
    parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">')
    parts.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    parts.append("""<defs>
  <filter id="shadow" x="-6%" y="-6%" width="114%" height="118%" filterUnits="userSpaceOnUse">
    <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#0f172a" flood-opacity="0.07"/>
  </filter>
  <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
    <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#f8fafc" stroke-width="1"/>
  </pattern>
</defs>""")
    parts.append(f'<rect width="{W}" height="{H}" fill="url(#grid)"/>')

    # Header Title & Subtitle
    parts.append(
        f'<text x="{W/2}" y="60" text-anchor="middle" font-family="Segoe UI, Helvetica, Arial, sans-serif" '
        f'font-size="30" font-weight="bold" fill="#0f172a">'
        f'ENTITY RELATIONSHIP DIAGRAM (ERD) — SISTEM PEMANTAUAN DAN PELAPORAN KEBENCANAAN BNPB</text>'
    )
    parts.append(
        f'<text x="{W/2}" y="95" text-anchor="middle" font-family="Segoe UI, Helvetica, Arial, sans-serif" '
        f'font-size="16.5" fill="#475569">'
        f'Model Konseptual Notasi Chen — Pusdalops BNPB | 9 Entitas &amp; 13 Relasi</text>'
    )

    # Layer 1: Attribute connector lines
    for eid, attrs in ATTRIBUTES.items():
        ecx, ecy = ENTITIES[eid][0], ENTITIES[eid][1]
        for _, _, ox, oy in attrs:
            parts.append(
                f'<line x1="{ecx}" y1="{ecy}" x2="{ox}" y2="{oy}" '
                f'stroke="#94a3b8" stroke-width="1.5"/>'
            )

    # Layer 2: Unary relationship connector for MASTER_WILAYAH (parent_of)
    mw_top = mw_cy - mw_h / 2
    parts.append(
        f'<path d="M {mw_cx - 72} {mw_top} Q {mw_cx - 96} {u_dy} {u_dx - u_rx} {u_dy}" '
        f'fill="none" stroke="#0f766e" stroke-width="2.8"/>'
    )
    parts.append(
        f'<path d="M {u_dx + u_rx} {u_dy} Q {mw_cx + 96} {u_dy} {mw_cx + 72} {mw_top}" '
        f'fill="none" stroke="#0f766e" stroke-width="2.8"/>'
    )

    # Layer 3: Binary relationship connector lines
    for e1, e2, dx, dy, lbl, c1, c2, t1, t2, is_mn in RELATIONS:
        x1, y1 = ENTITIES[e1][0], ENTITIES[e1][1]
        x2, y2 = ENTITIES[e2][0], ENTITIES[e2][1]
        line_color = "#6d28d9" if is_mn else "#0f766e"
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{dx}" y2="{dy}" stroke="{line_color}" stroke-width="2.8"/>')
        parts.append(f'<line x1="{dx}" y1="{dy}" x2="{x2}" y2="{y2}" stroke="{line_color}" stroke-width="2.8"/>')

    # Layer 4: Attribute Ovals
    for eid, name, is_pk, ox, oy, rx, ry in oval_list:
        if is_pk:
            parts.append(
                f'<ellipse cx="{ox}" cy="{oy}" rx="{rx:.1f}" ry="{ry:.1f}" '
                f'fill="#fef3c7" stroke="#d97706" stroke-width="2.2" filter="url(#shadow)"/>'
            )
            parts.append(
                f'<text x="{ox}" y="{oy + 5.2}" text-anchor="middle" '
                f'font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="14.5" '
                f'font-weight="bold" fill="#92400e" text-decoration="underline">{name}</text>'
            )
        else:
            parts.append(
                f'<ellipse cx="{ox}" cy="{oy}" rx="{rx:.1f}" ry="{ry:.1f}" '
                f'fill="#ffffff" stroke="#64748b" stroke-width="1.45" filter="url(#shadow)"/>'
            )
            parts.append(
                f'<text x="{ox}" y="{oy + 5.2}" text-anchor="middle" '
                f'font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="14.5" '
                f'font-weight="normal" fill="#1e293b">{name}</text>'
            )

    # Layer 5: Relationship Diamonds (Unary + Binary)
    parts.append(
        f'<polygon points="{u_dx},{u_dy - u_ry} {u_dx + u_rx},{u_dy} {u_dx},{u_dy + u_ry} {u_dx - u_rx},{u_dy}" '
        f'fill="#f0f9ff" stroke="#0284c7" stroke-width="2.4" filter="url(#shadow)"/>'
    )
    parts.append(
        f'<text x="{u_dx}" y="{u_dy + 5.5}" text-anchor="middle" '
        f'font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="15" '
        f'font-weight="bold" fill="#0369a1">parent_of</text>'
    )

    for e1, e2, dx, dy, lbl, c1, c2, t1, t2, is_mn in RELATIONS:
        drx, dry = diamond_rx(lbl), 35
        d_fill = "#f5f3ff" if is_mn else "#f0f9ff"
        d_stroke = "#7c3aed" if is_mn else "#0284c7"
        d_txt = "#5b21b6" if is_mn else "#0369a1"
        parts.append(
            f'<polygon points="{dx},{dy - dry} {dx + drx},{dy} {dx},{dy + dry} {dx - drx},{dy}" '
            f'fill="{d_fill}" stroke="{d_stroke}" stroke-width="2.4" filter="url(#shadow)"/>'
        )
        parts.append(
            f'<text x="{dx}" y="{dy + 5.5}" text-anchor="middle" '
            f'font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="15" '
            f'font-weight="bold" fill="{d_txt}">{lbl}</text>'
        )

    # Layer 6: Entity Rectangles
    for eid, (cx, cy, w, h, lbl, is_central) in ENTITIES.items():
        sw = "3.8" if is_central else "2.8"
        fs = "18" if is_central else "16.5"
        fill = "#f0fdfa" if is_central else "#ffffff"
        parts.append(
            f'<rect x="{cx - w/2:.1f}" y="{cy - h/2:.1f}" width="{w}" height="{h}" rx="8" '
            f'fill="{fill}" stroke="#0f766e" stroke-width="{sw}" filter="url(#shadow)"/>'
        )
        parts.append(
            f'<text x="{cx}" y="{cy + 6}" text-anchor="middle" '
            f'font-family="Segoe UI, Helvetica, Arial, sans-serif" font-size="{fs}" '
            f'font-weight="bold" fill="#0f766e">{lbl}</text>'
        )

    # Layer 7: Cardinality Badges (ALWAYS ON TOP)
    ub1_x, ub1_y = mw_cx - 95, mw_top - 28
    ub2_x, ub2_y = mw_cx + 95, mw_top - 28
    for bx, by, card in [(ub1_x, ub1_y, "1"), (ub2_x, ub2_y, "N")]:
        parts.append(
            f'<rect x="{bx - 16:.1f}" y="{by - 16:.1f}" width="32" height="32" rx="6" '
            f'fill="#0f766e" stroke="#ffffff" stroke-width="2.2"/>'
        )
        parts.append(
            f'<text x="{bx:.1f}" y="{by + 6:.1f}" text-anchor="middle" '
            f'font-family="Segoe UI, sans-serif" font-size="15.5" font-weight="bold" fill="#ffffff">{card}</text>'
        )

    for _, bx, by, card, is_mn in badges:
        badge_fill = "#7c3aed" if is_mn else "#0f766e"
        parts.append(
            f'<rect x="{bx - 16:.1f}" y="{by - 16:.1f}" width="32" height="32" rx="6" '
            f'fill="{badge_fill}" stroke="#ffffff" stroke-width="2.2"/>'
        )
        parts.append(
            f'<text x="{bx:.1f}" y="{by + 6:.1f}" text-anchor="middle" '
            f'font-family="Segoe UI, sans-serif" font-size="15.5" font-weight="bold" fill="#ffffff">{card}</text>'
        )

    # Layer 8: Legend Bar at Bottom
    leg_w, leg_h = 1220, 56
    leg_x = (W - leg_w) / 2
    leg_y = H - 76
    parts.append(
        f'<rect x="{leg_x:.1f}" y="{leg_y}" width="{leg_w}" height="{leg_h}" rx="9" '
        f'fill="#f8fafc" stroke="#cbd5e1" stroke-width="1.5"/>'
    )
    ly_text = leg_y + 34
    ly_mid = leg_y + 28
    x = leg_x + 26
    parts.append(f'<text x="{x}" y="{ly_text}" font-family="Segoe UI, sans-serif" font-size="15" font-weight="bold" fill="#334155">Keterangan:</text>')

    x += 118
    parts.append(f'<rect x="{x}" y="{ly_mid - 11}" width="30" height="22" rx="3" fill="#ffffff" stroke="#0f766e" stroke-width="2.2"/>')
    parts.append(f'<text x="{x + 38}" y="{ly_text}" font-family="Segoe UI, sans-serif" font-size="15" fill="#1e293b">Entitas (9)</text>')

    x += 144
    parts.append(f'<polygon points="{x + 16},{ly_mid - 11} {x + 32},{ly_mid} {x + 16},{ly_mid + 11} {x},{ly_mid}" fill="#f0f9ff" stroke="#0284c7" stroke-width="2"/>')
    parts.append(f'<text x="{x + 40}" y="{ly_text}" font-family="Segoe UI, sans-serif" font-size="15" fill="#1e293b">Relasi (13)</text>')

    x += 150
    parts.append(f'<ellipse cx="{x + 20}" cy="{ly_mid}" rx="20" ry="12" fill="#fef3c7" stroke="#d97706" stroke-width="2"/>')
    parts.append(f'<text x="{x + 48}" y="{ly_text}" font-family="Segoe UI, sans-serif" font-size="15" font-weight="bold" fill="#92400e" text-decoration="underline">Primary Key</text>')

    x += 165
    parts.append(f'<ellipse cx="{x + 20}" cy="{ly_mid}" rx="20" ry="12" fill="#ffffff" stroke="#64748b" stroke-width="1.4"/>')
    parts.append(f'<text x="{x + 48}" y="{ly_text}" font-family="Segoe UI, sans-serif" font-size="15" fill="#1e293b">Atribut</text>')

    x += 126
    parts.append(f'<rect x="{x}" y="{ly_mid - 12}" width="26" height="24" rx="4" fill="#0f766e"/>')
    parts.append(f'<text x="{x + 13}" y="{ly_mid + 5}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12.5" font-weight="bold" fill="#ffffff">1/N</text>')
    parts.append(f'<text x="{x + 34}" y="{ly_text}" font-family="Segoe UI, sans-serif" font-size="15" fill="#1e293b">Relasi 1:N (12)</text>')

    x += 172
    parts.append(f'<rect x="{x}" y="{ly_mid - 12}" width="28" height="24" rx="4" fill="#7c3aed"/>')
    parts.append(f'<text x="{x + 14}" y="{ly_mid + 5}" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" font-weight="bold" fill="#ffffff">M/N</text>')
    parts.append(f'<text x="{x + 36}" y="{ly_text}" font-family="Segoe UI, sans-serif" font-size="15" fill="#1e293b">Relasi M:N (1)</text>')

    parts.append("</svg>")
    return "\n".join(parts), len(collisions), len(line_hits), len(out_of_bounds)


def render_png_with_edge(svg_path: str, png_path: str):
    edge_exe = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    if not os.path.exists(edge_exe):
        raise FileNotFoundError(f"Edge not found at {edge_exe}")

    html_path = svg_path + ".tmp.html"
    with open(svg_path, "r", encoding="utf-8") as f:
        svg_content = f.read()

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body {{
    margin: 0;
    padding: 0;
    width: {W}px;
    height: {H}px;
    overflow: hidden;
    background: #ffffff;
  }}
  svg {{
    display: block;
    width: {W}px;
    height: {H}px;
  }}
</style>
</head>
<body>{svg_content}</body>
</html>"""
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)

    file_url = "file:///" + html_path.replace("\\", "/")
    cmd = [
        edge_exe,
        "--headless=new",
        "--disable-gpu",
        "--hide-scrollbars",
        f"--window-size={W},{H}",
        "--force-device-scale-factor=1",
        f"--screenshot={png_path}",
        file_url,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if os.path.exists(html_path):
        os.remove(html_path)
    if res.returncode != 0 or not os.path.exists(png_path):
        print("Edge stderr:", res.stderr)
        raise RuntimeError(f"Failed to render PNG (exit {res.returncode})")


def main():
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    diagrams_dir = os.path.join(base_dir, "docs", "diagrams")
    root_dir = os.path.dirname(base_dir)
    os.makedirs(diagrams_dir, exist_ok=True)

    svg_content, n_col, n_lh, n_oob = build_svg()

    svg_diag = os.path.join(diagrams_dir, "erd_chen_revisi.svg")
    png_diag = os.path.join(diagrams_dir, "erd_chen_revisi.png")
    svg_root = os.path.join(root_dir, "ERD_BNPB_revisian.svg")
    png_root = os.path.join(root_dir, "ERD_BNPB_revisian.png")

    with open(svg_diag, "w", encoding="utf-8") as f:
        f.write(svg_content)
    shutil.copy2(svg_diag, svg_root)
    print(f"Saved SVG: {svg_diag}")
    print(f"Saved SVG: {svg_root}")

    render_png_with_edge(svg_diag, png_diag)
    shutil.copy2(png_diag, png_root)
    print(f"Saved PNG: {png_diag} ({os.path.getsize(png_diag):,} bytes)")
    print(f"Saved PNG: {png_root} ({os.path.getsize(png_root):,} bytes)")

    if n_col > 0 or n_lh > 0 or n_oob > 0:
        sys.exit(2)


if __name__ == "__main__":
    main()
