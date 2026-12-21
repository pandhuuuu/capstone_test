import { defineField, defineType } from 'sanity'

export const pengaturanSistem = defineType({
  name: 'pengaturanSistem',
  title: 'Pengaturan Sistem',
  type: 'document',
  fields: [
    defineField({
      name: 'kunci_pengaturan',
      title: 'Kunci Pengaturan',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'nilai_pengaturan',
      title: 'Nilai Pengaturan',
      type: 'text',
      rows: 2,
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'kategori_pengaturan',
      title: 'Kategori Pengaturan',
      type: 'string',
      options: {
        list: [
          { title: 'Siklus 24 Jam', value: 'SIKLUS' },
          { title: 'Kriteria Laporan', value: 'KRITERIA_LAPORAN' },
          { title: 'Scraping & Deduplikasi', value: 'SCRAPING' },
          { title: 'Umum', value: 'UMUM' },
        ],
      },
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'deskripsi',
      title: 'Deskripsi',
      type: 'text',
      rows: 3,
    }),
    defineField({
      name: 'updated_at',
      title: 'Diperbarui Pada',
      type: 'datetime',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'updated_by',
      title: 'Diperbarui Oleh (Admin)',
      type: 'reference',
      to: [{ type: 'pengguna' }],
      validation: (rule) => rule.required(),
    }),
  ],
  preview: {
    select: {
      title: 'kunci_pengaturan',
      subtitle: 'nilai_pengaturan',
    },
  },
})
