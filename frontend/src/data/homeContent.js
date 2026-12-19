import { House, MessageCircle, Network } from 'lucide-react'

export const navigation = [
  { label: 'Beranda', to: '/' },
  { label: 'Ranji', to: '/ranji' },
  { label: 'Harato Saya', to: '/harato' },
  { label: 'Ruang Musyawarah', to: '/musyawarah' },
  { label: 'Kamus Adat', to: '/kamus' },
  { label: 'Arsip', to: '/arsip' },
]

export const homeFeatures = [
  {
    title: 'Susun Ranji',
    description: 'Dokumentasikan silsilah keluarga melalui cerita atau rekaman suara.',
    to: '/ranji',
    icon: Network,
    number: '01',
  },
  {
    title: 'Cek Harato',
    description: 'Pahami klasifikasi dan asal-usul harta pusaka kaum.',
    to: '/harato',
    icon: House,
    number: '02',
  },
  {
    title: 'Ruang Musyawarah',
    description: 'Simulasikan diskusi adat sebelum bermusyawarah dengan kaum.',
    to: '/musyawarah',
    icon: MessageCircle,
    number: '03',
  },
]

export const inheritanceTypes = [
  {
    title: 'Pusako Tinggi',
    description: 'Pusaka kaum yang diwariskan antargenerasi menurut garis ibu.',
    example: 'Contoh: sawah kaum atau rumah gadang.',
  },
  {
    title: 'Pusako Rendah',
    description: 'Harta perolehan yang asal-usul dan pewarisannya perlu ditelusuri dalam keluarga.',
    example: 'Contoh: hasil usaha atau harta pencaharian.',
  },
]
