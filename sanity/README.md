# Skema Database Sanity CMS — Pusdalops BNPB

Folder ini disiapkan untuk definisi skema dan konfigurasi **Sanity CMS** yang akan menjadi penyimpanan data utama aplikasi Django (di-deploy ke Vercel).

Mengacu pada [REVISI_ERD_DAN_CLASS_DIAGRAM.md](../docs/specs/REVISI_ERD_DAN_CLASS_DIAGRAM.md), terdapat 9 tipe dokumen Sanity:

1. `pengguna` (`PENGGUNA`)
2. `pengaturanSistem` (`PENGATURAN_SISTEM`)
3. `masterWilayah` (`MASTER_WILAYAH`)
4. `kategoriBencana` (`KATEGORI_BENCANA`)
5. `siklusLaporan` (`SIKLUS_LAPORAN`)
6. `kejadianBencana` (`KEJADIAN_BENCANA`)
7. `beritaBencana` (`BERITA_BENCANA`)
8. `logAuditVerifikasi` (`LOG_AUDIT_VERIFIKASI`)
9. `laporanHarian` (`LAPORAN_HARIAN`)
