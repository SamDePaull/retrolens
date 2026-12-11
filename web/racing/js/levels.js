// Level RACING TEAM. Lintasan memanjang ke +x, pulau selebar 2*lebar (sumbu z), laut di y = 0.
// tanah: potongan berurutan mulai x = -30:
//   datar {L, h?}  naik {L, h}  bukit {L, a}  gelombang {L, a, n}  jurang {L}  (jurang = laut)
// objek:
//   ramp {x, z, L, w, h}               papan miring naik ke +x mulai dari x
//   kotak {x, z, y?, sx, sy, sz, mat}  balok diam (mat: batu/kayu/besi). y = tinggi dari tanah (bawah balok)
//   tumpuk {x, z, nx, ny, nz, s}       tumpukan peti kayu yang bisa roboh/meledak
//   atap {x0, x1, z, w, y, mat}        langit-langit (y = tinggi mutlak bagian bawah)
//   pantul {x, z, w, L}                trampolin
// bintang {x, z, y?, dy?}: y mutlak, atau dy di atas tanah
export const LEVELS = [
  {
    nama: 'PANTAI PERTAMA', ket: 'Pasang 4 roda, KURSI untuk ROBO, dan MESIN. Telapak terbuka = gas!',
    grid: [5, 2, 3], waktu: 18, start: 0, lebar: 9, h0: 2,
    bagian: { kayu: 8, roda: 4, kursi: 1, mesin: 1 },
    tanah: [{ p: 'datar', L: 35 }, { p: 'gelombang', L: 30, a: 0.25, n: 4 }, { p: 'datar', L: 25 }, { p: 'naik', L: 10, h: 2.6 },
            { p: 'datar', L: 40 }],
    objek: [],
    bintang: { x: 38, z: 0, dy: 0.7 }, finis: { x: 72, z: 0 },
    contoh: [[0, 0, 0, 'roda'], [0, 0, 2, 'roda'], [4, 0, 0, 'roda'], [4, 0, 2, 'roda'], [0, 0, 1, 'kayu'], [1, 0, 1, 'kayu'],
             [2, 0, 1, 'kayu'], [3, 0, 1, 'kayu'], [4, 0, 1, 'kayu'], [2, 1, 1, 'kursi'], [1, 1, 1, 'mesin']],
  },
  {
    nama: 'BUKIT PASIR', ket: 'RODA BESAR melewati bukit lebih mudah. Rangka BESI lebih kuat tapi berat.',
    grid: [6, 3, 3], waktu: 18, start: 0, lebar: 9, h0: 2,
    bagian: { kayu: 10, besi: 4, roda: 4, rodaB: 4, kursi: 1, mesin: 2 },
    tanah: [{ p: 'datar', L: 33 }, { p: 'bukit', L: 16, a: 2.0 }, { p: 'datar', L: 6 }, { p: 'bukit', L: 22, a: 3.0 },
            { p: 'datar', L: 6 }, { p: 'naik', L: 14, h: 5 }, { p: 'datar', L: 45 }],
    objek: [{ o: 'kotak', x: 58, z: 4, sx: 2, sy: 1.2, sz: 2, mat: 'batu' }],
    bintang: { x: 36, z: 0, dy: 0.9 }, finis: { x: 80, z: 0 },
    contoh: [[0, 0, 0, 'rodaB'], [0, 0, 2, 'rodaB'], [5, 0, 0, 'rodaB'], [5, 0, 2, 'rodaB'], [0, 0, 1, 'kayu'], [1, 0, 1, 'kayu'],
             [2, 0, 1, 'besi'], [3, 0, 1, 'besi'], [4, 0, 1, 'kayu'], [5, 0, 1, 'kayu'], [3, 1, 1, 'kursi'], [2, 1, 1, 'mesin'],
             [1, 1, 1, 'mesin']],
  },
  {
    nama: 'LOMPAT JURANG', ket: 'Ngebut di papan miring, lalu nyalakan ROKET (TELUNJUK) saat melayang.',
    grid: [6, 3, 3], waktu: 12, start: 0, lebar: 9, h0: 2,
    bagian: { kayu: 10, besi: 4, roda: 4, rodaB: 4, kursi: 1, mesin: 2, roket: 2 },
    tanah: [{ p: 'datar', L: 50 }, { p: 'jurang', L: 10 }, { p: 'datar', L: 50 }],
    objek: [{ o: 'ramp', x: 13, z: 0, L: 7, w: 5, h: 2.4 }],
    bintang: { x: 25, z: 0, y: 5.2 }, finis: { x: 52, z: 0 },
    // roket & mesin sejajar rangka: dorongan roket lewat dekat titik berat, jadi mobil tidak menukik di udara
    contoh: [[0, 0, 0, 'roda'], [0, 0, 2, 'roda'], [5, 0, 0, 'roda'], [5, 0, 2, 'roda'], [0, 0, 1, 'kayu'], [1, 0, 1, 'kayu'],
             [2, 0, 1, 'mesin'], [3, 0, 1, 'mesin'], [4, 0, 1, 'kayu'], [5, 0, 1, 'kayu'], [3, 1, 1, 'kursi'],
             [1, 0, 0, 'roket'], [1, 0, 2, 'roket']],
  },
  {
    nama: 'TEBING TINGGI', ket: 'BALON mengangkat terus. Di atas tebing, CUBIT untuk melepas balon satu per satu.',
    grid: [6, 4, 3], waktu: 20, start: -12, lebar: 9, h0: 2,
    bagian: { kayu: 12, roda: 4, rodaB: 4, kursi: 1, mesin: 1, balon: 8, baling: 2, roket: 1 },
    tanah: [{ p: 'datar', L: 40 }, { p: 'naik', L: 0.8, h: 8 }, { p: 'datar', L: 50 }],
    objek: [],
    bintang: { x: 8.5, z: 0, y: 10.5 }, finis: { x: 30, z: 0 },
    contoh: [[0, 0, 0, 'roda'], [0, 0, 2, 'roda'], [4, 0, 0, 'roda'], [4, 0, 2, 'roda'], [0, 0, 1, 'kayu'], [1, 0, 1, 'kayu'],
             [2, 0, 1, 'kayu'], [3, 0, 1, 'kayu'], [4, 0, 1, 'kayu'], [2, 1, 1, 'kursi'], [3, 1, 1, 'mesin'],
             [1, 1, 1, 'kayu'], [1, 2, 1, 'balon'], [0, 1, 1, 'balon'], [4, 1, 1, 'balon'], [1, 1, 0, 'balon'], [1, 1, 2, 'balon'],
             [3, 1, 0, 'balon'], [3, 1, 2, 'balon'], [5, 0, 1, 'baling', 0]],   // baling menghadap depan: maju saat melayang
  },
  {
    nama: 'TEBING ANGIN', ket: 'SAYAP membuatmu melayang saat cepat. Buka PAYUNG (CUBIT) sebelum mendarat!',
    grid: [7, 3, 3], waktu: 14, start: -14, lebar: 9, h0: 14,
    bagian: { kayu: 12, besi: 2, roda: 4, rodaB: 4, kursi: 1, mesin: 1, sayap: 6, payung: 2, kipas: 2 },
    tanah: [{ p: 'datar', L: 22 }, { p: 'naik', L: 16, h: 11.5 }, { p: 'jurang', L: 36 }, { p: 'datar', L: 50, h: 2 }],
    objek: [],
    bintang: { x: 28, z: 0, y: 8.5 }, finis: { x: 66, z: 0 },
    contoh: [[0, 0, 0, 'roda'], [0, 0, 2, 'roda'], [6, 0, 0, 'roda'], [6, 0, 2, 'roda'], [0, 0, 1, 'kayu'], [1, 0, 1, 'kayu'],
             [2, 0, 1, 'kayu'], [3, 0, 1, 'kayu'], [4, 0, 1, 'kayu'], [5, 0, 1, 'kayu'], [6, 0, 1, 'kayu'], [3, 1, 1, 'kursi'],
             [2, 1, 1, 'mesin'], [3, 1, 0, 'sayap'], [3, 1, 2, 'sayap'], [4, 1, 0, 'sayap'], [4, 1, 2, 'sayap'], [2, 1, 0, 'sayap'],
             [2, 1, 2, 'sayap'], [1, 1, 1, 'kipas'], [4, 1, 1, 'payung'], [5, 1, 1, 'payung']],
  },
  {
    nama: 'GUA BERBATU', ket: 'Jalan bergelombang! PEGAS meredam guncangan supaya kendaraan tidak patah.',
    grid: [6, 3, 3], waktu: 22, start: 0, lebar: 9, h0: 2,
    bagian: { kayu: 10, besi: 6, roda: 4, rodaB: 4, kursi: 1, mesin: 2, pegas: 4, engsel: 2 },
    tanah: [{ p: 'datar', L: 36 }, { p: 'gelombang', L: 44, a: 0.75, n: 8 }, { p: 'datar', L: 40 }],
    objek: [{ o: 'atap', x0: 6, x1: 51, z: 0, w: 19, y: 6.2, mat: 'batu' }],
    bintang: { x: 30, z: 0, dy: 0.8 }, finis: { x: 64, z: 0 },
    // hanya dudukan roda di bawah; pegas mengangkat dek (kursi & mesin) tinggi-tinggi supaya perut tidak tersangkut gelombang
    contoh: [[0, 0, 0, 'rodaB'], [0, 0, 2, 'rodaB'], [5, 0, 0, 'rodaB'], [5, 0, 2, 'rodaB'], [0, 0, 1, 'besi'], [5, 0, 1, 'besi'],
             [0, 1, 1, 'pegas'], [5, 1, 1, 'pegas'], [0, 2, 1, 'kayu'], [1, 2, 1, 'mesin'], [2, 2, 1, 'mesin'], [3, 2, 1, 'kursi'],
             [4, 2, 1, 'kayu'], [5, 2, 1, 'kayu']],
  },
  {
    nama: 'GUDANG BESI', ket: 'MAGNET menempel ke atap besi (CUBIT = nyala/mati). KIPAS mendorongmu menyeberang.',
    grid: [6, 3, 3], waktu: 10, start: 0, lebar: 9, h0: 2,
    bagian: { kayu: 10, besi: 4, roda: 4, kursi: 1, mesin: 1, magnet: 2, kipas: 3, soda: 2, baling: 1 },
    tanah: [{ p: 'datar', L: 40 }, { p: 'jurang', L: 24 }, { p: 'datar', L: 50 }],
    objek: [{ o: 'atap', x0: 3, x1: 41, z: 0, w: 6, y: 5.0, mat: 'besi' },
            { o: 'kotak', x: 3, z: 3.6, sx: 0.8, sy: 3.0, sz: 0.8, mat: 'besi' },
            { o: 'kotak', x: 3, z: -3.6, sx: 0.8, sy: 3.0, sz: 0.8, mat: 'besi' },
            { o: 'kotak', x: 41, z: 3.6, sx: 0.8, sy: 3.0, sz: 0.8, mat: 'besi' },
            { o: 'kotak', x: 41, z: -3.6, sx: 0.8, sy: 3.0, sz: 0.8, mat: 'besi' }],
    bintang: { x: 22, z: 0, y: 3.7 }, finis: { x: 54, z: 0 },
    contoh: [[0, 0, 0, 'roda'], [0, 0, 2, 'roda'], [4, 0, 0, 'roda'], [4, 0, 2, 'roda'], [0, 0, 1, 'kayu'], [1, 0, 1, 'kayu'],
             [2, 0, 1, 'kayu'], [3, 0, 1, 'kayu'], [4, 0, 1, 'kayu'], [2, 1, 1, 'kursi'], [3, 1, 1, 'mesin'],
             [1, 1, 1, 'kayu'], [1, 2, 1, 'magnet'], [3, 2, 1, 'kayu'], [3, 2, 0, 'magnet'], [0, 1, 1, 'kipas'], [0, 1, 0, 'kipas'],
             [0, 1, 2, 'kipas']],
  },
  {
    nama: 'BENTENG KAYU', ket: 'Peti menghalangi jalan. Dekatkan TNT ke peti lalu CUBIT DUA TANGAN, atau terbang melewatinya!',
    grid: [7, 4, 3], waktu: 18, start: 0, lebar: 9, h0: 2,
    bagian: { kayu: 12, besi: 6, roda: 4, rodaB: 4, kursi: 1, mesin: 2, roket: 2, tnt: 2, balon: 2, payung: 1, sayap: 4,
              pegas: 4 },
    tanah: [{ p: 'datar', L: 70 }, { p: 'jurang', L: 9 }, { p: 'datar', L: 50 }],
    objek: [{ o: 'kotak', x: 12, z: 3.9, sx: 20, sy: 4.5, sz: 1.6, mat: 'batu' },
            { o: 'kotak', x: 12, z: -3.9, sx: 20, sy: 4.5, sz: 1.6, mat: 'batu' },
            { o: 'tumpuk', x: 18, z: 0, nx: 1, ny: 4, nz: 6, s: 0.88 },
            { o: 'ramp', x: 33, z: 0, L: 7, w: 5, h: 2 }],
    bintang: { x: 44.5, z: 0, y: 5.5 }, finis: { x: 66, z: 0 },
    // TNT di ujung batang (roda depan menempel di blok sebelumnya, jadi tidak ikut lepas); roket sejajar rangka
    contoh: [[0, 0, 0, 'roda'], [0, 0, 2, 'roda'], [4, 0, 0, 'roda'], [4, 0, 2, 'roda'], [0, 0, 1, 'kayu'], [1, 0, 1, 'besi'],
             [2, 0, 1, 'besi'], [3, 0, 1, 'kayu'], [4, 0, 1, 'kayu'], [5, 0, 1, 'kayu'], [6, 0, 1, 'tnt'], [2, 1, 1, 'kursi'],
             [1, 1, 1, 'mesin'], [3, 1, 1, 'mesin'], [1, 0, 0, 'roket'], [1, 0, 2, 'roket']],
  },
];

export const BEBAS = {
  nama: 'PULAU BEBAS', ket: 'Semua bagian tanpa batas. Coba papan miring, trampolin, dan atap besi!', bebas: true,
  grid: [9, 5, 5], waktu: 0, start: 0, lebar: 26, h0: 2,
  bagian: null,
  tanah: [{ p: 'datar', L: 50 }, { p: 'bukit', L: 26, a: 3.5 }, { p: 'datar', L: 14 }, { p: 'naik', L: 16, h: 7 },
          { p: 'datar', L: 18 }, { p: 'jurang', L: 14 }, { p: 'datar', L: 30, h: 3 }, { p: 'gelombang', L: 30, a: 0.6, n: 6 },
          { p: 'datar', L: 60 }],
  objek: [{ o: 'ramp', x: 8, z: -10, L: 8, w: 6, h: 2.6 }, { o: 'ramp', x: 30, z: 12, L: 6, w: 5, h: 1.6 },
          { o: 'pantul', x: 12, z: 10, w: 5, L: 5 }, { o: 'tumpuk', x: 26, z: -12, nx: 3, ny: 5, nz: 3, s: 0.88 },
          { o: 'tumpuk', x: 150, z: 6, nx: 2, ny: 6, nz: 4, s: 0.88 },
          { o: 'atap', x0: 122, x1: 140, z: -12, w: 6, y: 10.5, mat: 'besi' },
          { o: 'ramp', x: 115, z: 0, L: 9, w: 6, h: 2.2 }, { o: 'pantul', x: 180, z: 0, w: 6, L: 6 }],
  bintang: null, finis: { x: 200, z: 0 },
  contoh: null,
};
