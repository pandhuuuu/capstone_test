import { defineField, defineType } from 'sanity'

export const masterWilayah = defineType({
  name: 'masterWilayah',
  title: 'Master Wilayah Kemendagri',
  type: 'document',
  fields: [
    defineField({
      name: 'id_wilayah',
      title: 'Kode Wilayah Kemendagri',
      type: 'string',
      description: 'Contoh: 32, 32.04, 32.04.11',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'nama_wilayah',
      title: 'Nama Wilayah',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'level',
      title: 'Jenjang Wilayah',
      type: 'string',
      options: {
        list: [
          { title: 'Provinsi', value: 'PROVINSI' },
          { title: 'Kabupaten / Kota', value: 'KAB_KOTA' },
          { title: 'Kecamatan', value: 'KECAMATAN' },
        ],
      },
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'parent',
      title: 'Wilayah Induk',
      type: 'reference',
      to: [{ type: 'masterWilayah' }],
    }),
  ],
  preview: {
    select: {
      title: 'nama_wilayah',
      code: 'id_wilayah',
      level: 'level',
    },
    prepare({ title, code, level }) {
      return {
        title: `${title} (${code})`,
        subtitle: level,
      }
    },
  },
})
