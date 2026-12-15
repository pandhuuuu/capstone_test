# Sanity Studio & 9 Skema Database — Pusdalops BNPB

Folder ini berisi konfigurasi **Sanity Studio v3** dan **9 skema dokumen** yang selaras 1:1 dengan [REVISI_ERD_DAN_CLASS_DIAGRAM.md](../docs/specs/REVISI_ERD_DAN_CLASS_DIAGRAM.md):

1. `pengguna` (`PENGGUNA`)
2. `pengaturanSistem` (`PENGATURAN_SISTEM`)
3. `masterWilayah` (`MASTER_WILAYAH`)
4. `kategoriBencana` (`KATEGORI_BENCANA`)
5. `siklusLaporan` (`SIKLUS_LAPORAN`)
6. `kejadianBencana` (`KEJADIAN_BENCANA`)
7. `beritaBencana` (`BERITA_BENCANA`)
8. `logAuditVerifikasi` (`LOG_AUDIT_VERIFIKASI`)
9. `laporanHarian` (`LAPORAN_HARIAN`)

## Menjalankan Sanity Studio secara Lokal (Opsional untuk melihat isi database)

```bash
cd sanity
npm install
npm run dev
```

Buka `http://localhost:3333` setelah menambahkan `http://localhost:3333` pada menu **API → CORS origins** di dashboard Sanity (`n5iw5yjl`).

## Deploy Sanity Studio ke Sanity Hosting (Opsional)

```bash
cd sanity
npx sanity login
npm run deploy
```
