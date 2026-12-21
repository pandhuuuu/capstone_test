import { pengguna } from './pengguna'
import { pengaturanSistem } from './pengaturanSistem'
import { masterWilayah } from './masterWilayah'
import { kategoriBencana } from './kategoriBencana'
import { siklusLaporan } from './siklusLaporan'
import { kejadianBencana } from './kejadianBencana'
import { beritaBencana } from './beritaBencana'
import { logAuditVerifikasi } from './logAuditVerifikasi'
import { laporanHarian } from './laporanHarian'
import { logbookHarian } from './logbookHarian'

export const schemaTypes = [
  pengguna,
  pengaturanSistem,
  masterWilayah,
  kategoriBencana,
  siklusLaporan,
  kejadianBencana,
  beritaBencana,
  logAuditVerifikasi,
  laporanHarian,
  logbookHarian,
]
