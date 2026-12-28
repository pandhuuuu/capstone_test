import { defineField, defineType } from 'sanity'

export const laporanHarian = defineType({
  name: 'laporanHarian',
  title: 'Laporan Harian Situasi Bencana (Lapsit)',
  type: 'document',
  fields: [
    defineField({
      name: 'siklus',
      title: 'Siklus Pelaporan 24 Jam',
      type: 'reference',
      to: [{ type: 'siklusLaporan' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'disusun_oleh',
      title: 'Disusun Oleh (Petugas Penyusun Laporan)',
      type: 'reference',
      to: [{ type: 'pengguna' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'daftar_kejadian',
      title: 'Daftar Kejadian Terpilih (M:N)',
      type: 'array',
      of: [{ type: 'reference', to: [{ type: 'kejadianBencana' }] }],
    }),
    defineField({
      name: 'nomor_laporan',
      title: 'Nomor Laporan',
      type: 'string',
      description: 'Contoh: LAPSIT-20261215-01',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'judul_laporan',
      title: 'Judul Laporan Resmi',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'kriteria_penyaringan',
      title: 'Kriteria Penyaringan Kejadian',
      type: 'object',
      fields: [
        defineField({ name: 'hanya_terverifikasi', title: 'Hanya Kejadian Terverifikasi', type: 'boolean', initialValue: true }),
        defineField({ name: 'kategori_ids', title: 'Filter ID Kategori', type: 'array', of: [{ type: 'string' }] }),
        defineField({ name: 'provinsi_nama', title: 'Filter Provinsi', type: 'string' }),
        defineField({ name: 'minimal_korban', title: 'Minimal Korban Jiwa / Mengungsi', type: 'number', initialValue: 0 }),
        defineField({ name: 'minimal_rumah_rusak', title: 'Minimal Rumah Terdampak', type: 'number', initialValue: 0 }),
        defineField({ name: 'hanya_isu_bantuan', title: 'Prioritaskan Isu Bantuan', type: 'boolean', initialValue: false }),
      ],
    }),
    defineField({
      name: 'narasi_draft',
      title: 'Narasi Draft Laporan Harian',
      type: 'text',
      rows: 8,
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'isi_laporan_custom',
      title: 'Suntingan Langsung Isi Laporan (JSON)',
      type: 'text',
      rows: 8,
    }),
    defineField({
      name: 'bagian_tambahan',
      title: 'Bagian Tambahan Laporan (C, D, E, ...)',
      type: 'array',
      of: [
        {
          type: 'object',
          fields: [
            defineField({ name: 'kode_bagian', title: 'Kode Bagian (C, D, ...)', type: 'string' }),
            defineField({ name: 'judul', title: 'Judul Bagian', type: 'string' }),
            defineField({ name: 'isi', title: 'Isi Bagian', type: 'text', rows: 4 }),
          ],
        },
      ],
    }),
    defineField({
      name: 'status_laporan',
      title: 'Status Laporan',
      type: 'string',
      options: {
        list: [
          { title: 'Draft', value: 'DRAFT' },
          { title: 'Final / Published', value: 'FINAL' },
        ],
      },
      initialValue: 'DRAFT',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'file_docx_url',
      title: 'Tautan Keluaran DOCX',
      type: 'string',
    }),
    defineField({
      name: 'file_pdf_url',
      title: 'Tautan Keluaran PDF',
      type: 'string',
    }),
    defineField({
      name: 'exported_at',
      title: 'Waktu Ekspor Terakhir',
      type: 'datetime',
    }),
  ],
  preview: {
    select: {
      title: 'nomor_laporan',
      judul: 'judul_laporan',
      status: 'status_laporan',
    },
    prepare({ title, judul, status }) {
      return {
        title: `${title} [${status || 'DRAFT'}]`,
        subtitle: judul,
      }
    },
  },
})
