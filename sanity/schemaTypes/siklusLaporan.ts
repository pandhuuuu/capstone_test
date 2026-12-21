import { defineField, defineType } from 'sanity'

export const siklusLaporan = defineType({
  name: 'siklusLaporan',
  title: 'Siklus Laporan 24 Jam',
  type: 'document',
  fields: [
    defineField({
      name: 'kode_siklus',
      title: 'Kode Siklus',
      type: 'string',
      description: 'Format: SIKLUS-YYYYMMDD (07.00 - 07.00 WIB)',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'waktu_buka',
      title: 'Waktu Buka (07.00 WIB)',
      type: 'datetime',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'waktu_tutup',
      title: 'Waktu Tutup / Cut-Off (07.00 WIB H+1)',
      type: 'datetime',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'is_locked',
      title: 'Status Terkunci (Snapshot Lock)',
      type: 'boolean',
      initialValue: false,
    }),
    defineField({
      name: 'locked_at',
      title: 'Waktu Penguncian',
      type: 'datetime',
    }),
    defineField({
      name: 'locked_by',
      title: 'Dikunci Oleh (Administrator)',
      type: 'reference',
      to: [{ type: 'pengguna' }],
    }),
  ],
  preview: {
    select: {
      title: 'kode_siklus',
      locked: 'is_locked',
    },
    prepare({ title, locked }) {
      return {
        title,
        subtitle: locked ? 'TERKUNCI (Read-Only)' : 'TERBUKA (Aktif)',
      }
    },
  },
})
