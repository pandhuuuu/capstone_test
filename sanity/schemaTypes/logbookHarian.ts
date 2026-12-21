import { defineField, defineType } from 'sanity'

export const logbookHarian = defineType({
  name: 'logbookHarian',
  title: 'Catatan Harian / Log Book Bencana Pusdalops',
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
      title: 'Disusun Oleh (Petugas Penyusun)',
      type: 'reference',
      to: [{ type: 'pengguna' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'daftar_kejadian',
      title: 'Daftar Kejadian Rujukan',
      type: 'array',
      of: [{ type: 'reference', to: [{ type: 'kejadianBencana' }] }],
    }),
    defineField({
      name: 'nomor_logbook',
      title: 'Nomor Logbook',
      type: 'string',
      description: 'Contoh: LOGBOOK-20261221-01',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'judul_logbook',
      title: 'Judul Logbook',
      type: 'string',
      initialValue: 'CATATAN HARIAN / LOG BOOK BENCANA PUSDALOPS BNPB',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'hari_periode',
      title: 'Hari Periode Siklus',
      type: 'string',
    }),
    defineField({
      name: 'tanggal_periode',
      title: 'Tanggal Periode Siklus',
      type: 'string',
    }),
    defineField({
      name: 'petugas_piket',
      title: 'Daftar Petugas Piket Pusdalops',
      type: 'text',
      rows: 5,
    }),
    defineField({
      name: 'catatan_shift',
      title: 'Catatan Umum Shift',
      type: 'text',
      rows: 3,
    }),
    defineField({
      name: 'entries_json',
      title: 'Isi Tabel Logbook (JSON)',
      type: 'text',
      rows: 10,
    }),
    defineField({
      name: 'status_logbook',
      title: 'Status Logbook',
      type: 'string',
      options: {
        list: [
          { title: 'Draft', value: 'DRAFT' },
          { title: 'Published', value: 'PUBLISHED' },
        ],
      },
      initialValue: 'DRAFT',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'exported_at',
      title: 'Waktu Ekspor / Publish Terakhir',
      type: 'datetime',
    }),
  ],
  preview: {
    select: {
      title: 'nomor_logbook',
      tanggal: 'tanggal_periode',
      status: 'status_logbook',
    },
    prepare({ title, tanggal, status }) {
      return {
        title: `${title} [${status || 'DRAFT'}]`,
        subtitle: tanggal || 'Logbook Harian Pusdalops',
      }
    },
  },
})
