import { defineField, defineType } from 'sanity'

export const logAuditVerifikasi = defineType({
  name: 'logAuditVerifikasi',
  title: 'Log Audit Verifikasi',
  type: 'document',
  fields: [
    defineField({
      name: 'kejadian',
      title: 'Kejadian Bencana',
      type: 'reference',
      to: [{ type: 'kejadianBencana' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'pengguna',
      title: 'Petugas Pelaksana',
      type: 'reference',
      to: [{ type: 'pengguna' }],
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'jenis_aksi',
      title: 'Jenis Aksi',
      type: 'string',
      options: {
        list: [
          { title: 'Verifikasi', value: 'VERIFIKASI' },
          { title: 'Koreksi Data', value: 'KOREKSI_DATA' },
          { title: 'Entri Manual', value: 'ENTRI_MANUAL' },
          { title: 'Gabung Berita (Merge)', value: 'MERGE_BERITA' },
        ],
      },
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'shift',
      title: 'Shift Piket',
      type: 'string',
      options: {
        list: [
          { title: 'Pagi', value: 'PAGI' },
          { title: 'Sore', value: 'SORE' },
          { title: 'Malam', value: 'MALAM' },
        ],
      },
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'status_sebelum',
      title: 'Status Sebelumnya',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'status_sesudah',
      title: 'Status Sesudah',
      type: 'string',
      validation: (rule) => rule.required(),
    }),
    defineField({
      name: 'kontak_bpbd_dihubungi',
      title: 'Personel / Kontak BPBD',
      type: 'string',
    }),
    defineField({
      name: 'catatan',
      title: 'Catatan Verifikasi / Koreksi',
      type: 'text',
      rows: 3,
    }),
    defineField({
      name: 'waktu_aksi',
      title: 'Waktu Eksekusi Aksi',
      type: 'datetime',
      validation: (rule) => rule.required(),
    }),
  ],
  preview: {
    select: {
      aksi: 'jenis_aksi',
      sebelum: 'status_sebelum',
      sesudah: 'status_sesudah',
      petugas: 'pengguna.nama',
    },
    prepare({ aksi, sebelum, sesudah, petugas }) {
      return {
        title: `${aksi}: ${sebelum} → ${sesudah}`,
        subtitle: petugas || '-',
      }
    },
  },
})
