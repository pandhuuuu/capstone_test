import { defineField, defineType } from 'sanity'

export const kejadianBencana = defineType({
  name: 'kejadianBencana',
  title: 'Kejadian Bencana',
  type: 'document',
  fields: [
    defineField({
      name: 'kode_kejadian',
      title: 'Kode Kejadian',
      type: 'string',
      description: 'Nomor registrasi resmi, contoh: BNPB-20261215-001',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'siklus',
      title: 'Siklus Laporan (24 Jam)',
      type: 'reference',
      to: [{ type: 'siklusLaporan' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'wilayah',
      title: 'Lokasi Wilayah (Kemendagri)',
      type: 'reference',
      to: [{ type: 'masterWilayah' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'kab_kota_text',
      title: 'Kabupaten / Kota (Teks)',
      type: 'string',
      description: 'Nama kabupaten/kota hasil ekstraksi berita atau input manual petugas.',
    }),
    defineField({
      name: 'kecamatan_text',
      title: 'Kecamatan (Teks)',
      type: 'string',
      description: 'Nama kecamatan hasil ekstraksi berita atau input manual petugas (opsional).',
    }),
    defineField({
      name: 'kategori',
      title: 'Kategori Bencana',
      type: 'reference',
      to: [{ type: 'kategoriBencana' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'created_by',
      title: 'Dicatat Oleh (Manual Entry)',
      type: 'reference',
      to: [{ type: 'pengguna' }],
      description: 'Opsional; kosong jika berasal dari scraping otomatis.',
    }),
    defineField({
      name: 'waktu_kejadian_riil',
      title: 'Waktu Kejadian Riil',
      type: 'datetime',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'waktu_kejadian_text',
      title: 'Keterangan Waktu Dinas',
      type: 'string',
    }),
    defineField({
      name: 'dampak_korban',
      title: 'Dampak Korban Jiwa',
      type: 'object',
      fields: [
        defineField({
          name: 'status_pelaporan',
          title: 'Status Kepastian Data Korban',
          type: 'string',
          options: {
            list: [
              { title: 'Ada Angka (Terdata)', value: 'TERDATA' },
              { title: 'Nihil Pasti', value: 'NIHIL' },
              { title: 'Masih Dalam Pendataan', value: 'DALAM_PENDATAAN' },
            ],
          },
          initialValue: 'DALAM_PENDATAAN',
        }),
        defineField({
          name: 'sebagian_dalam_pendataan',
          title: 'Sebagian Masih Dalam Pendataan',
          type: 'boolean',
          initialValue: false,
        }),
        defineField({ name: 'meninggal', title: 'Meninggal Dunia', type: 'number', initialValue: 0 }),
        defineField({ name: 'luka_berat', title: 'Luka Berat', type: 'number', initialValue: 0 }),
        defineField({ name: 'luka_ringan', title: 'Luka Ringan', type: 'number', initialValue: 0 }),
        defineField({ name: 'hilang', title: 'Hilang', type: 'number', initialValue: 0 }),
        defineField({ name: 'mengungsi', title: 'Mengungsi (Jiwa)', type: 'number', initialValue: 0 }),
        defineField({ name: 'lokasi_pengungsi', title: 'Lokasi Pengungsian', type: 'string' }),
      ],
    }),
    defineField({
      name: 'dampak_kerusakan',
      title: 'Dampak Kerusakan Fisik',
      type: 'object',
      fields: [
        defineField({
          name: 'status_pelaporan',
          title: 'Status Kepastian Data Kerusakan',
          type: 'string',
          options: {
            list: [
              { title: 'Ada Angka (Terdata)', value: 'TERDATA' },
              { title: 'Nihil Pasti', value: 'NIHIL' },
              { title: 'Masih Dalam Pendataan', value: 'DALAM_PENDATAAN' },
            ],
          },
          initialValue: 'DALAM_PENDATAAN',
        }),
        defineField({
          name: 'sebagian_dalam_pendataan',
          title: 'Sebagian Masih Dalam Pendataan',
          type: 'boolean',
          initialValue: false,
        }),
        defineField({ name: 'rumah_rb', title: 'Rumah Rusak Berat', type: 'number', initialValue: 0 }),
        defineField({ name: 'rumah_rs', title: 'Rumah Rusak Sedang', type: 'number', initialValue: 0 }),
        defineField({ name: 'rumah_rr', title: 'Rumah Rusak Ringan', type: 'number', initialValue: 0 }),
        defineField({ name: 'rumah_terendam', title: 'Rumah Terendam', type: 'number', initialValue: 0 }),
        defineField({ name: 'fasum', title: 'Fasilitas Umum Terdampak', type: 'number', initialValue: 0 }),
        defineField({ name: 'luas_ha', title: 'Luas Terdampak / Terbakar (Ha)', type: 'number', initialValue: 0 }),
        defineField({ name: 'sarpras_keterangan', title: 'Keterangan Sarpras & Infrastruktur', type: 'string' }),
      ],
    }),
    defineField({
      name: 'upaya',
      title: 'Upaya Penanganan BPBD / TRC',
      type: 'text',
      rows: 3,
    }),
    defineField({
      name: 'kondisi_mutakhir',
      title: 'Kondisi Mutakhir Lapangan',
      type: 'text',
      rows: 3,
    }),
    defineField({
      name: 'ada_update_baru',
      title: 'Ada Pembaruan Berita Susulan Lintas Siklus',
      type: 'boolean',
      initialValue: false,
    }),
    defineField({
      name: 'last_article_added_at',
      title: 'Waktu Berita Susulan Terakhir',
      type: 'datetime',
    }),
    defineField({
      name: 'status_verifikasi',
      title: 'Status Verifikasi',
      type: 'string',
      options: {
        list: [
          { title: 'Belum Terverifikasi (Pending)', value: 'PENDING' },
          { title: 'Terverifikasi', value: 'TERVERIFIKASI' },
          { title: 'Hoaks / Ditolak', value: 'HOAKS' },
        ],
      },
      initialValue: 'PENDING',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'is_manual_entry',
      title: 'Input Manual (Telepon / Radio BPBD)',
      type: 'boolean',
      initialValue: false,
    }),
    defineField({
      name: 'is_isu_bantuan',
      title: 'Tanda Isu Keluhan Bantuan Logistik',
      type: 'boolean',
      initialValue: false,
    }),
  ],
  preview: {
    select: {
      title: 'kode_kejadian',
      kategori: 'kategori.nama_kategori',
      wilayah: 'wilayah.nama_wilayah',
      status: 'status_verifikasi',
    },
    prepare({ title, kategori, wilayah, status }) {
      return {
        title: `${title} — ${kategori || 'Bencana'}`,
        subtitle: `${wilayah || '-'} [${status || 'PENDING'}]`,
      }
    },
  },
})
