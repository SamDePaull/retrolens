// Level kampanye MECHA RAKSASA: 8 level, suasana berganti (siang, senja, malam, badai), 2 bos.
// gelombang: daftar [jenis, jumlah]; bintang: [kota minimal untuk bintang 2, kota minimal untuk bintang 3].
// tips: petunjuk gerak badan (kamera); tipsKb: versi keyboard (kalau tidak ada, tips dipakai).
export const LEVELS = [
  { nama: 'PAGI DI KOTA', suasana: 'siang', seed: 11, kepadatan: 0.75, tinggi: [2, 6], bintang: [0.75, 0.9],
    gelombang: [[['drone', 3]], [['drone', 5]]],
    tips: 'Ayunkan lenganmu ke depan untuk MENINJU drone!', tipsKb: 'Tekan J atau K untuk MENINJU drone!' },
  { nama: 'LABA-LABA BESI', suasana: 'siang', seed: 23, kepadatan: 0.8, tinggi: [2, 6], bintang: [0.75, 0.9],
    gelombang: [[['laba', 2]], [['drone', 3], ['laba', 2]], [['laba', 4]]],
    tips: 'Kepalkan tangan di dekat mobil untuk MENGANGKAT, lalu buka tangan untuk MELEMPAR ke musuh.',
    tipsKb: 'Tekan G di dekat mobil untuk MENGANGKAT, lalu G lagi untuk MELEMPAR ke musuh.' },
  { nama: 'SENJA MERAH', suasana: 'senja', seed: 37, kepadatan: 0.8, tinggi: [2, 7], bintang: [0.72, 0.88],
    gelombang: [[['penghancur', 2]], [['drone', 3], ['penghancur', 2]], [['laba', 2], ['penghancur', 2]]],
    tips: 'Silangkan lengan di depan dada untuk PERISAI. Tembakan musuh akan memantul balik!',
    tipsKb: 'Tahan I untuk PERISAI. Tembakan musuh akan memantul balik!' },
  { nama: 'KEPITING BAJA', suasana: 'senja', seed: 41, kepadatan: 0.75, tinggi: [2, 6], bintang: [0.7, 0.85], bos: 'kepiting',
    gelombang: [[['drone', 4]], [['laba', 2], ['drone', 2]]],
    tips: 'Tarik kepalan ke samping dada, tahan sampai terisi, lalu tinju: TINJU ROKET!',
    tipsKb: 'Tekan U untuk TINJU ROKET!' },
  { nama: 'MALAM NEON', suasana: 'malam', seed: 53, kepadatan: 0.85, tinggi: [3, 8], bintang: [0.7, 0.86],
    gelombang: [[['drone', 6]], [['laba', 3], ['penghancur', 2]], [['drone', 4], ['laba', 3], ['penghancur', 2]]],
    tips: 'Dorong dua telapak ke depan untuk SINAR. Awas, sinar juga bisa merusak gedung!',
    tipsKb: 'Tahan L untuk SINAR. Awas, sinar juga bisa merusak gedung!' },
  { nama: 'HUJAN BADAI', suasana: 'badai', seed: 67, kepadatan: 0.8, tinggi: [2, 7], bintang: [0.68, 0.84],
    gelombang: [[['penghancur', 4]], [['drone', 6], ['laba', 3]], [['raksasa', 1], ['drone', 3]]],
    tips: 'Penghancur Raksasa datang! Gabungkan tinju, tinju roket, dan sinar.' },
  { nama: 'SERBUAN MALAM', suasana: 'malam', seed: 79, kepadatan: 0.85, tinggi: [3, 8], bintang: [0.65, 0.82],
    gelombang: [[['laba', 5]], [['drone', 8]], [['penghancur', 4], ['laba', 3]], [['raksasa', 2]]],
    tips: 'Lindungi kota! Lempar mobil atau bangkai robot ke musuh yang jauh.' },
  { nama: 'RAJA BESI', suasana: 'badai', seed: 97, kepadatan: 0.8, tinggi: [3, 8], bintang: [0.62, 0.8], bos: 'raja',
    gelombang: [[['drone', 5], ['laba', 3]], [['penghancur', 3], ['drone', 3]]],
    tips: 'Bos terakhir! Tahan PERISAI saat sinar dan gelombang kejutnya datang.',
    tipsKb: 'Bos terakhir! Tahan I (PERISAI) saat sinar dan gelombang kejutnya datang.' },
];

export const ARENA = { nama: 'ARENA VERSUS', suasana: 'senja', seed: 5, kepadatan: 0.8, tinggi: [2, 6] };
// LATIHAN: plaza siang tanpa gelombang musuh, hanya boneka latihan (lihat latihan.js)
export const LATIHAN = { nama: 'LATIHAN', suasana: 'siang', seed: 11, kepadatan: 0.7, tinggi: [2, 6], gelombang: [] };
export const MENU = { nama: 'MENU', suasana: 'senja', seed: 3, kepadatan: 0.85, tinggi: [2, 7] };
