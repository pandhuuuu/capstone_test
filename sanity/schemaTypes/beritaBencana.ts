import { defineField, defineType } from 'sanity'

export const beritaBencana = defineType({
  name: 'beritaBencana',
  title: 'Berita Rujukan Bencana',
  type: 'document',
  fields: [
    defineField({
      name: 'kejadian',
      title: 'Kejadian Bencana Induk',
      type: 'reference',
      to: [{ type: 'kejadianBencana' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'judul',
      title: 'Judul Berita',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'url_artikel',
      title: 'URL Artikel Asli',
      type: 'url',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'nama_portal',
      title: 'Nama Portal Media / Sumber',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'isi_ringkas',
      title: 'Ringkasan Berita',
      type: 'text',
      rows: 3,
    }),
    defineField({
      name: 'waktu_terbit',
      title: 'Waktu Terbit Media',
      type: 'datetime',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'similarity_score',
      title: 'Skor Kemiripan Deduplikasi (0–1)',
      type: 'number',
      initialValue: 0,
    }),
    defineField({
      name: 'is_master_source',
      title: 'Rujukan Utama (Lead Media)',
      type: 'boolean',
      initialValue: false,
    }),
  ],
  preview: {
    select: {
      title: 'judul',
      subtitle: 'nama_portal',
    },
  },
})
