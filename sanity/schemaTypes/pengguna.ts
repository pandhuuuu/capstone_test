import { defineField, defineType } from 'sanity'

export const pengguna = defineType({
  name: 'pengguna',
  title: 'Pengguna (Aktor Sistem)',
  type: 'document',
  fields: [
    defineField({
      name: 'nama',
      title: 'Nama Lengkap',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'username',
      title: 'Username',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'email',
      title: 'Email Kedinasan',
      type: 'string',
    }),
    defineField({
      name: 'password',
      title: 'Hash Kata Sandi',
      type: 'string',
      description: 'Disimpan dalam format hash PBKDF2 dari backend Django.',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'password_display',
      title: 'Kata Sandi Tampil (Referensi Admin)',
      type: 'string',
      description: 'Disimpan untuk memudahkan Administrator menginformasikan kredensial awal ke petugas.',
    }),
    defineField({
      name: 'role',
      title: 'Peran (Role)',
      type: 'string',
      options: {
        list: [
          { title: 'Petugas Verifikasi', value: 'PETUGAS_VERIFIKASI' },
          { title: 'Petugas Penyusun Laporan', value: 'PETUGAS_PENYUSUN_LAPORAN' },
          { title: 'Administrator', value: 'ADMIN' },
        ],
      },
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'no_hp',
      title: 'Nomor HP / WhatsApp',
      type: 'string',
    }),
    defineField({
      name: 'shift',
      title: 'Shift Piket',
      type: 'string',
      options: {
        list: [
          { title: 'Shift 1 (Pagi: 07.00–15.00 WIB)', value: 'PAGI' },
          { title: 'Shift 2 (Sore: 15.00–23.00 WIB)', value: 'SORE' },
          { title: 'Shift 3 (Malam: 23.00–07.00 WIB)', value: 'MALAM' },
        ],
      },
      initialValue: 'PAGI',
    }),
    defineField({
      name: 'is_active',
      title: 'Status Aktif',
      type: 'boolean',
      initialValue: true,
    }),
  ],
  preview: {
    select: {
      title: 'nama',
      subtitle: 'role',
    },
  },
})
