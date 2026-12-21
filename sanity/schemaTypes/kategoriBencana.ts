import { defineField, defineType } from 'sanity'

export const kategoriBencana = defineType({
  name: 'kategoriBencana',
  title: 'Kategori Bencana',
  type: 'document',
  fields: [
    defineField({
      name: 'nama_kategori',
      title: 'Nama Kategori Bencana',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'kelompok_bencana',
      title: 'Kelompok / Rumpun Ancaman',
      type: 'string',
      options: {
        list: [
          { title: 'Hidrometeorologi', value: 'HIDROMETEOROLOGI' },
          { title: 'Geologi', value: 'GEOLOGI' },
          { title: 'Non-Alam', value: 'NON_ALAM' },
        ],
      },
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'warna_grafik',
      title: 'Warna Grafik (Hex)',
      type: 'string',
      description: 'Kode warna hex untuk grafik kategorisasi dashboard, contoh: #1D4ED8',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'kata_kunci',
      title: 'Kata Kunci Klasifikasi Otomatis',
      type: 'array',
      of: [{ type: 'string' }],
    }),
  ],
  preview: {
    select: {
      title: 'nama_kategori',
      subtitle: 'kelompok_bencana',
    },
  },
})
