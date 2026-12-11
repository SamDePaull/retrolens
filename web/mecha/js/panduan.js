// Petunjuk bergambar MECHA RAKSASA: piktogram SVG (orang lidi), kartu CARA MAIN, baris panduan saat main, dan teks langkah latihan.
// Piktogram tampak depan digambar seperti cermin (sama dengan kotak kamera): geser ke kanan = panah ke kanan.

const PUTIH = '#ffffff', KUNING = '#ffd23a', CYAN = '#4fe3ff', ORANYE = '#ff7a5a';

const titik = pts => pts.map(p => p.join(',')).join(' ');
const garis = (pts, w = PUTIH, t = 5, extra = '') => `<polyline points="${titik(pts)}" fill="none" stroke="${w}" stroke-width="${t}" stroke-linecap="round" stroke-linejoin="round" ${extra}/>`;
const bulat = (x, y, r, w = PUTIH, extra = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${w}" ${extra}/>`;
const cincin = (x, y, r, w = KUNING, t = 3, extra = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="none" stroke="${w}" stroke-width="${t}" ${extra}/>`;
function panah(x1, y1, x2, y2, w = KUNING, t = 4) {
  const a = Math.atan2(y2 - y1, x2 - x1), u = 9;
  const p1 = [x2 - u * Math.cos(a - 0.5), y2 - u * Math.sin(a - 0.5)], p2 = [x2 - u * Math.cos(a + 0.5), y2 - u * Math.sin(a + 0.5)];
  return garis([[x1, y1], [x2, y2]], w, t) + `<polygon points="${titik([[x2 + Math.cos(a) * 3, y2 + Math.sin(a) * 3], p1, p2])}" fill="${w}"/>`;
}
const label = (x, y, s, w = KUNING, size = 15) => `<text x="${x}" y="${y}" fill="${w}" font-size="${size}" font-weight="700" text-anchor="middle" font-family="Fredoka, system-ui, sans-serif">${s}</text>`;
const grup = (dx, isi, extra = '') => `<g transform="translate(${dx},0)" ${extra}>${isi}</g>`;

// orang tampak depan (seperti cermin). lengan: [[siku], [tangan]] per sisi, L = sisi kiri gambar.
function depan(o = {}) {
  const L = o.L || [[43, 54], [42, 71]], R = o.R || [[77, 54], [78, 71]];
  let s = bulat(60, 20, 9);
  s += garis([[47, 36], [73, 36]]) + garis([[60, 30], [60, 68]]) + garis([[52, 68], [68, 68]]);
  s += garis([[53, 68], [50, 104]]) + garis([[67, 68], [70, 104]]);
  s += garis([[47, 36], ...L]) + garis([[73, 36], ...R]);
  if (o.kepalL) s += bulat(L[1][0], L[1][1], 4.5);
  if (o.kepalR) s += bulat(R[1][0], R[1][1], 4.5);
  return s;
}

// orang tampak samping menghadap kanan (ke arah kamera). depanL/belakang: [[siku], [tangan]]
function samping(o = {}) {
  const A = o.lengan || [[60, 54], [64, 70]], B = o.lengan2 || null;
  const kaki = o.kaki || [[[52, 86], [50, 104]], [[58, 86], [62, 104]]];
  let s = bulat(56, 20, 9);
  s += garis([[56, 30], [55, 68]]);
  s += garis([[55, 68], ...kaki[0]]) + garis([[55, 68], ...kaki[1]]);
  if (B) s += garis([[56, 37], ...B], 'rgba(255,255,255,.55)');
  s += garis([[56, 37], ...A]);
  if (o.kepal) s += bulat(A[1][0], A[1][1], 5);
  if (o.telapak) s += garis([[A[1][0] + 1, A[1][1] - 6], [A[1][0] + 1, A[1][1] + 6]], PUTIH, 4);
  return s;
}

const kamera = (x, y) => `<rect x="${x}" y="${y}" width="16" height="12" rx="3" fill="none" stroke="${KUNING}" stroke-width="3"/>` + bulat(x + 8, y + 6, 2.5, KUNING);
const mobil = (x, y, w = PUTIH) => `<rect x="${x}" y="${y}" width="34" height="10" rx="3" fill="${w}" opacity=".9"/><rect x="${x + 8}" y="${y - 7}" width="16" height="8" rx="2" fill="${w}" opacity=".9"/>`
  + bulat(x + 8, y + 11, 3.5, '#1b2740') + bulat(x + 26, y + 11, 3.5, '#1b2740');
const sudutBingkai = (x0, y0, x1, y1, w = KUNING) => {
  const u = 12;
  return [[[x0, y0 + u], [x0, y0], [x0 + u, y0]], [[x1 - u, y0], [x1, y0], [x1, y0 + u]], [[x0, y1 - u], [x0, y1], [x0 + u, y1]], [[x1 - u, y1], [x1, y1], [x1, y1 - u]]]
    .map(p => garis(p, w, 4)).join('');
};

const PIKTO = {
  posisi: () => [120, depan() + sudutBingkai(26, 4, 94, 80)],
  tinju: () => [120, samping({ lengan: [[76, 37], [96, 37]], lengan2: [[47, 50], [58, 45]], kepal: true })
    + garis([[103, 28], [110, 22]], KUNING, 3) + garis([[106, 37], [115, 37]], KUNING, 3) + garis([[103, 46], [110, 52]], KUNING, 3)
    + panah(64, 18, 92, 18)],
  geser: () => [120, depan() + panah(36, 88, 10, 88) + panah(84, 88, 110, 88)],
  kanan: () => [120, grup(-14, depan(), 'opacity=".28"') + grup(10, depan()) + panah(30, 112, 92, 112)],
  kiri: () => [120, grup(14, depan(), 'opacity=".28"') + grup(-10, depan()) + panah(90, 112, 28, 112)],
  majumundur: () => [120, grup(-12, samping()) + kamera(100, 30) + panah(46, 112, 92, 112) + panah(76, 112, 22, 112, 'rgba(255,210,58,.6)')],
  maju: () => [120, grup(-22, samping(), 'opacity=".28"') + grup(2, samping()) + kamera(100, 30) + panah(30, 112, 90, 112)],
  mundur: () => [120, grup(6, samping(), 'opacity=".28"') + grup(-18, samping()) + kamera(100, 30) + panah(86, 112, 24, 112)],
  sinar: () => [120, `<rect x="94" y="29" width="26" height="18" rx="9" fill="${CYAN}" opacity=".35"/><rect x="94" y="33" width="26" height="10" rx="5" fill="${CYAN}"/>`
    + samping({ lengan: [[74, 40], [90, 40]], lengan2: [[74, 36], [90, 36]], telapak: true })],
  perisai: () => [120, `<path d="M28 26 Q60 8 92 26 L92 58 Q60 78 28 58 Z" fill="${CYAN}" opacity=".22" stroke="${CYAN}" stroke-width="3"/>`
    + depan({ L: [[40, 56], [75, 42]], R: [[80, 56], [45, 42]], kepalL: true, kepalR: true })],
  roket: () => [240, samping({ lengan: [[38, 50], [52, 50]], lengan2: [[66, 52], [62, 66]], kepal: true })
    + cincin(52, 50, 11, KUNING, 3.5, 'stroke-dasharray="52 18"') + label(56, 117, '1. TARIK, TAHAN')
    + panah(104, 50, 128, 50)
    + grup(120, samping({ lengan: [[76, 37], [92, 37]], lengan2: [[47, 50], [58, 45]] })
      + `<polygon points="100,31 100,43 112,37" fill="${ORANYE}"/>` + bulat(106, 37, 6) + garis([[88, 33], [96, 33]], ORANYE, 3) + garis([[88, 41], [96, 41]], ORANYE, 3)
      + label(60, 117, '2. TINJU!'))],
  angkat: () => [240, samping({ lengan: [[66, 54], [76, 72]], telapak: true }) + mobil(70, 86) + label(56, 117, '1. KE MOBIL')
    + panah(104, 50, 128, 50)
    + grup(120, samping({ lengan: [[70, 30], [84, 18]], kepal: true }) + mobil(70, 2) + label(60, 117, '2. KEPALKAN'))],
  lempar: () => [240, samping({ lengan: [[44, 24], [40, 10]], kepal: true }) + mobil(20, 0) + label(56, 117, '1. AYUN')
    + panah(100, 50, 124, 50)
    + grup(120, samping({ lengan: [[76, 34], [94, 30]], telapak: true }) + mobil(86, 8) + garis([[70, 6], [80, 6]], KUNING, 3) + garis([[66, 14], [80, 14]], KUNING, 3)
      + label(60, 117, '2. BUKA TANGAN'))],
  roketMini: () => [120, samping({ lengan: [[38, 50], [52, 50]], lengan2: [[66, 52], [62, 66]], kepal: true })
    + cincin(52, 50, 11, KUNING, 3.5, 'stroke-dasharray="52 18"') + panah(74, 24, 110, 24, ORANYE, 5)],
  angkatMini: () => [120, samping({ lengan: [[70, 30], [84, 18]], kepal: true }) + mobil(70, 2)],
  tendang: () => [120, samping({ lengan: [[48, 52], [60, 46]], kaki: [[[74, 64], [96, 60]], [[54, 86], [52, 104]]] })
    + garis([[102, 52], [108, 46]], KUNING, 3) + garis([[104, 60], [113, 60]], KUNING, 3) + garis([[102, 68], [108, 74]], KUNING, 3)],
};

// SVG piktogram sebagai string (konten statis milik sendiri, aman untuk innerHTML)
export function pikto(nama, kelas = '') {
  const f = PIKTO[nama]; if (!f) return '';
  const [w, isi] = f();
  return `<svg class="pikto ${kelas}" viewBox="0 0 ${w} 120" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">${isi}</svg>`;
}
export const LEBAR_PIKTO = nama => (PIKTO[nama] ? PIKTO[nama]()[0] : 120);

// tombol keyboard: ['W','A'] → <span class="kc">W</span>...
export function tombol(keys, tahan = false) {
  const kc = keys.map(k => `<span class="kc${k.length > 2 ? ' lebar' : ''}">${k}</span>`).join('');
  return (tahan ? '<span class="kc-ket">tahan</span>' : '') + kc;
}

// ------------------------------------------------------------------ kartu CARA MAIN
export const KARTU_KAMERA = [
  { ikon: 'posisi', judul: 'POSISI', teks: 'Berdiri 2-3 langkah dari kamera. Kepala sampai pinggang harus terlihat di kotak kamera.' },
  { ikon: 'tinju', judul: 'TINJU', teks: 'Ayunkan lengan ke depan dengan cepat. Lenganmu = lengan mecha.' },
  { ikon: 'geser', judul: 'GESER', teks: 'Geser badan ke kiri atau kanan, mecha ikut melangkah.' },
  { ikon: 'majumundur', judul: 'MAJU / MUNDUR', teks: 'Melangkah mendekati kamera = maju. Menjauh = mundur.' },
  { ikon: 'sinar', judul: 'SINAR', teks: 'Dorong dua telapak terbuka lurus ke depan, rapatkan, tahan. Memakai energi.' },
  { ikon: 'perisai', judul: 'PERISAI', teks: 'Silangkan lengan di depan dada. Tembakan musuh memantul balik!' },
  { ikon: 'roket', judul: 'TINJU ROKET', teks: 'Tarik kepalan ke samping dada, tahan sampai lingkaran kuning penuh, lalu tinju.', lebar: true },
  { ikon: 'angkat', judul: 'ANGKAT', teks: 'Turunkan tangan ke dekat mobil atau musuh, lalu kepalkan.', lebar: true },
  { ikon: 'lempar', judul: 'LEMPAR', teks: 'Sambil memegang, ayunkan lengan lalu buka tangan.', lebar: true },
  { ikon: 'tendang', judul: 'TENDANG (BONUS)', teks: 'Kalau kakimu terlihat kamera, angkat kaki ke depan untuk menendang.' },
];

export const KARTU_KEYBOARD = [
  { judul: 'GERAK', p1: ['W', 'A', 'S', 'D'], p2: ['↑', '←', '↓', '→'], teks: 'W maju, S mundur, A kiri, D kanan.' },
  { judul: 'TINJU', p1: ['J', 'K'], p2: ['N', 'M'], teks: 'Tinju kiri / kanan. Mecha membidik musuh terdekat.' },
  { judul: 'SINAR', p1: ['L'], p2: ['V'], tahan: true, teks: 'Tahan untuk menembakkan sinar. Memakai energi.' },
  { judul: 'PERISAI', p1: ['I'], p2: ['B'], tahan: true, teks: 'Tahan saat tembakan datang. Tembakan memantul balik.' },
  { judul: 'TINJU ROKET', p1: ['U'], p2: ['H'], teks: 'Luncurkan kepalan ke musuh. Terisi lagi setelah beberapa detik.' },
  { judul: 'ANGKAT / LEMPAR', p1: ['G'], p2: ['Y'], teks: 'Angkat mobil atau musuh terdekat. Tekan lagi untuk melempar.' },
  { judul: 'LAINNYA', daftar: [['F', 'ambil foto'], ['P', 'panduan di layar'], ['Enter', 'ulang'], ['Esc', 'kembali ke menu']] },
];

export const TUJUAN = [
  ['KAMPANYE', 'Lindungi kota dari robot penyerang. Kalah kalau kota tinggal di bawah 45% atau mecha tumbang.'],
  ['VERSUS', 'Jatuhkan mecha lawan. Menang 2 ronde lebih dulu.'],
];

// ------------------------------------------------------------------ panduan saat main (pojok kiri)
export const BARIS_PANDUAN = [
  { id: 'gerak', ikon: 'geser', judul: 'GERAK', kamera: 'geser badan, maju/mundur', p1: ['W', 'A', 'S', 'D'], p2: ['↑', '←', '↓', '→'] },
  { id: 'tinju', ikon: 'tinju', judul: 'TINJU', kamera: 'ayunkan lengan', p1: ['J', 'K'], p2: ['N', 'M'] },
  { id: 'sinar', ikon: 'sinar', judul: 'SINAR', kamera: 'dua telapak ke depan', p1: ['L'], p2: ['V'], tahan: true },
  { id: 'perisai', ikon: 'perisai', judul: 'PERISAI', kamera: 'silangkan lengan', p1: ['I'], p2: ['B'], tahan: true },
  { id: 'roket', ikon: 'roket', ikonMini: 'roketMini', judul: 'ROKET', kamera: 'tarik kepalan, tahan, tinju', p1: ['U'], p2: ['H'] },
  { id: 'angkat', ikon: 'angkat', ikonMini: 'angkatMini', judul: 'ANGKAT', kamera: 'kepalkan di dekat mobil', p1: ['G'], p2: ['Y'] },
];

// ------------------------------------------------------------------ langkah LATIHAN
// tiap langkah: teks kamera (k), teks keyboard (b), tombol keyboard, ikon kamera.
export const TEKS_LATIHAN = {
  posisi: { judul: 'POSISI BADAN', ikon: 'posisi',
    k: 'Berdiri 2-3 langkah dari kamera, lengan di samping badan. Kepala sampai pinggang harus terlihat di kotak kamera (kanan bawah). Diam sebentar...' },
  tinju: { judul: 'TINJU', ikon: 'tinju', kunci: ['J', 'K'],
    k: 'Ayunkan lengan ke depan dengan cepat untuk meninju boneka. Kiri atau kanan sama saja.',
    b: 'Tekan J (tinju kiri) atau K (tinju kanan) untuk meninju boneka.' },
  kiri: { judul: 'GESER KE KIRI', ikon: 'kiri', kunci: ['A'],
    k: 'Geser badanmu ke KIRI (seperti bercermin). Mecha melangkah ke lingkaran kuning. Kembali ke tengah untuk berhenti.',
    b: 'Tahan A untuk melangkah ke kiri sampai lingkaran kuning.' },
  kanan: { judul: 'GESER KE KANAN', ikon: 'kanan', kunci: ['D'],
    k: 'Sekarang geser badan ke KANAN sampai mecha masuk lingkaran kuning.',
    b: 'Tahan D untuk melangkah ke kanan sampai lingkaran kuning.' },
  maju: { judul: 'MAJU', ikon: 'maju', kunci: ['W'],
    k: 'Melangkah MENDEKATI kamera, mecha berjalan maju. Kembali ke tempat semula untuk berhenti.',
    b: 'Tahan W untuk maju sampai lingkaran kuning.' },
  mundur: { judul: 'MUNDUR', ikon: 'mundur', kunci: ['S'],
    k: 'Melangkah MENJAUHI kamera, mecha berjalan mundur.',
    b: 'Tahan S untuk mundur sampai lingkaran kuning.' },
  sinar: { judul: 'SINAR', ikon: 'sinar', kunci: ['L'], tahan: true,
    k: 'Dorong dua telapak tangan TERBUKA lurus ke depan, rapatkan, lalu tahan. Arahkan ke boneka!',
    b: 'Tahan L untuk menembakkan sinar ke boneka.' },
  perisai: { judul: 'PERISAI', ikon: 'perisai', kunci: ['I'], tahan: true,
    k: 'Boneka mulai menembak! Silangkan lengan di depan dada saat peluru datang. Peluru akan memantul balik.',
    b: 'Boneka mulai menembak! Tahan I saat peluru datang. Peluru akan memantul balik.' },
  roket: { judul: 'TINJU ROKET', ikon: 'roket', kunci: ['U'],
    k: 'Tarik kepalan ke samping dada (siku ke belakang). Tahan sampai lingkaran kuning di tanganmu penuh, lalu tinju ke depan!',
    b: 'Tekan U untuk meluncurkan tinju roket ke boneka.' },
  angkat: { judul: 'ANGKAT', ikon: 'angkat', kunci: ['G'],
    k: 'Ada mobil di samping KANAN mecha (lingkaran kuning). Turunkan tangan KANAN ke dekat mobil, lalu KEPALKAN tangan.',
    b: 'Tekan G untuk mengangkat mobil di dekat mecha.' },
  lempar: { judul: 'LEMPAR', ikon: 'lempar', kunci: ['G'],
    k: 'Ayunkan lengan ke arah boneka, lalu BUKA tangan untuk melempar.',
    b: 'Tekan G lagi untuk melempar mobil.' },
};
