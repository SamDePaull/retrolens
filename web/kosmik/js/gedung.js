// Gedung khusus Tangan Kosmik: Gedung DPR/MPR, dapur gizi (SPPG), Koperasi Merah Putih, dan empat jenis gedung tinggi di belakangnya.
// Bentuk dan warna tiga yang pertama mengikuti foto, gedung tingginya karangan sendiri. rapuh = saat runtuh lepas dalam gumpalan kecil: bangunan serendah dan selebar ini kalau tidak begitu hanya duduk utuh di tempat.
// Papannya hanya tulisan: tanpa lambang negara, logo resmi, atau bendera.
import * as THREE from 'three';
import { RANCANGAN, NAMA_BANGUNAN, POLA } from 'jurus/rancangan.js';

// ------------------------------------------------------------------ papan nama: satu lembar 8 x 12 petak, baris 0 paling bawah, sela satu baris di antara papan
const PETAK = 128, HURUF = '"Zen Kaku Gothic New","Helvetica Neue",Arial,sans-serif';
const PAPAN = { bgn: [0, 0, 4, 2], koperasi: [0, 3, 4, 2], sppg: [0, 6, 8, 1], dpr: [0, 8, 8, 1], nusantara: [0, 10, 8, 1] };   // kolom, baris, lebar, tinggi
export function lembarPapan() {
  const c = document.createElement('canvas'); c.width = PETAK * 8; c.height = PETAK * 12; const x = c.getContext('2d'), tekstur = new THREE.CanvasTexture(c); tekstur.colorSpace = THREE.SRGBColorSpace; tekstur.anisotropy = 8;
  const bidang = (n, dasar, isi) => { const [k, b, l, t] = PAPAN[n]; x.save(); x.translate(k * PETAK, (12 - b - t) * PETAK); x.fillStyle = dasar; x.fillRect(0, -12, l * PETAK + 12, t * PETAK + 24); isi(l * PETAK, t * PETAK); x.restore(); };
  const tulis = (teks, px, py, tinggi, lebar, warna, rata = 'center') => { x.font = `700 ${tinggi}px ${HURUF}`; x.textBaseline = 'middle'; x.textAlign = 'left'; const potong = Array.isArray(teks) ? teks : [[teks, warna]], L = potong.reduce((a, [s]) => a + x.measureText(s).width, 0), k = Math.min(1, lebar / L); x.save(); x.translate(rata === 'center' ? px - L * k / 2 : px, py); x.scale(k, 1); let g = 0; for (const [s, w] of potong) { x.fillStyle = x.strokeStyle = w; x.lineWidth = tinggi * 0.035; x.lineJoin = 'round'; x.fillText(s, g, 0); x.strokeText(s, g, 0); g += x.measureText(s).width; } x.restore(); };
  const gambar = () => {
    x.fillStyle = '#777'; x.fillRect(0, 0, c.width, c.height);
    bidang('bgn', '#15171c', (l, t) => { ['BADAN', 'GIZI', 'NASIONAL'].forEach((s, i) => tulis(s, l * 0.09, t * (0.235 + i * 0.275), t * 0.27, l * 0.82, '#eef1f4', 'kiri')); });
    bidang('koperasi', '#a3a4a6', (l, t) => { tulis('KOPERASI', l / 2, t * 0.30, t * 0.28, l * 0.86, '#101113'); tulis([['MERAH ', '#d9142a'], ['PUTIH', '#ffffff']], l / 2, t * 0.68, t * 0.36, l * 0.92); });
    bidang('sppg', '#8fcfe6', (l, t) => tulis('SATUAN PELAYANAN PEMENUHAN GIZI', l / 2, t * 0.54, t * 0.62, l * 0.95, '#15324a'));
    bidang('dpr', '#20262a', (l, t) => tulis('GEDUNG DPR/MPR', l / 2, t * 0.54, t * 0.86, l * 0.94, '#f3cf78'));
    bidang('nusantara', '#20262a', (l, t) => tulis('GEDUNG NUSANTARA', l / 2, t * 0.54, t * 0.86, l * 0.94, '#f3cf78')); tekstur.needsUpdate = true;
  };
  gambar(); document.fonts?.load(`700 40px "Zen Kaku Gothic New"`, 'GEDUNG').then(gambar).catch(() => { /* memakai huruf bawaan */ }); return tekstur;
}
const papan = (S, n, x, y, z, w, h, d = 0.26) => { const [k, b, l, t] = PAPAN[n]; for (let r = 0; r < t; r++) for (let i = 0; i < l; i++) S.k(x - w / 2 + w / l * (i + 0.5), y - h / 2 + h / t * (r + 0.5), z, w / l * 1.075, h / t * 1.075, d, '#3a3d40', POLA.papan, { tanda: (b + r) * 8 + k + i }); };

// ------------------------------------------------------------------ alat bantu: ubin miring dan batang di antara dua titik
const putihTiang = '#dfe3e4', T = (x, y, z) => new THREE.Vector3(x, y, z), _m = new THREE.Matrix4(), _e = new THREE.Euler();
const pasang = (S, p, ex, n, ez, w, h, d, warna, pola, o) => { _e.setFromRotationMatrix(_m.makeBasis(ex, n, ez), 'YXZ'); S.k(p.x, p.y, p.z, w, h, d, warna, pola, { rx: _e.x, ry: _e.y, rz: _e.z, ...o }); };
// a, b = sisi luar (kiri, kanan); d, c = sisi dalam. Alur seng mengikuti arah luar-dalam
const ubin = (S, a, b, c, d, tebal, warna, pola, lebih = 1.04) => { const ex = b.clone().sub(a).add(c).sub(d).normalize(), ez = a.clone().sub(d).add(b).sub(c).normalize(), n = ez.clone().cross(ex).normalize(); ez.copy(ex).cross(n); const p = a.clone().add(b).add(c).add(d).multiplyScalar(0.25); pasang(S, p, ex, n, ez, (a.distanceTo(b) + c.distanceTo(d)) / 2 * lebih, tebal, (a.distanceTo(d) + b.distanceTo(c)) / 2 * lebih, warna, pola); };
const batang = (S, a, b, w, h, warna, pola = 0) => { const ez = b.clone().sub(a), L = ez.length(); ez.normalize(); const ex = T(0, 1, 0).cross(ez); if (ex.lengthSq() < 1e-4) ex.set(1, 0, 0); ex.normalize(); pasang(S, a.clone().add(b).multiplyScalar(0.5), ex, ez.clone().cross(ex), ez, w, h, L * 1.05, warna, pola); };
const geser = (S, dari, x, z) => { for (let i = dari; i < S.isi.length; i++) { S.isi[i].x += x; S.isi[i].z += z; } };

Object.assign(RANCANGAN, {
  // panggung putih beratap gelap, ruang sidang di tengah, dua belah tempurung hijau, dan sepasang lengkung beton yang melintasinya
  gedungDPR(S) {
    S.rapuh = true;
    const putih = '#eceee8', beton = '#c9c9c0', gelap = '#3a4248', hijau = ['#6cc3a0', '#63b896', '#75caa8'], X = 29, Z = 17;
    S.cangkang(X - 2, Z - 2, -1.7, 1.9, 6, 3, 1.0, beton, () => POLA.batu); S.cangkang(X - 3, Z - 3, 0.2, 2.5, 8, 4, 0.55, putih, () => POLA.kaca);
    for (let i = 0; i < 8; i++) if (i !== 3 && i !== 4) S.k(-X / 2 + 1.2 + i * (X - 2.4) / 7, 0.9, Z / 2 - 0.75, 0.6, 3.6, 0.6, putih);
    S.cangkang(X, Z, 2.7, 1.15, 8, 4, 1.3, putih, () => POLA.polos); for (let i = 0; i < 7; i++) for (let j = 0; j < 4; j++) S.k(-X / 2 + 1.3 + (X - 2.6) / 7 * (i + 0.5), 2.95, -Z / 2 + 1.3 + (Z - 2.6) / 4 * (j + 0.5), (X - 2.6) / 7, 0.4, (Z - 2.6) / 4, gelap);
    for (const [x, z, w] of [[-10.4, 4.6, 3.6], [10.4, 4.6, 3.6], [-6.4, 6.3, 2.6], [6.4, 6.3, 2.6]]) S.k(x, 3.5, z, w, 0.9, 1.5, '#5f8a3a', POLA.daun);
    const A = 14.6, B = 9.6, BIBIR = 6.4, H = 4.9, C = 0.5, lengkung = (u, v, s) => T(s * (C + (A - C) * u), BIBIR + H * Math.pow(Math.max(0, (1 - u * u) * (1 - v * v)), 0.72), B * Math.sqrt(1 - u * u) * v);   // u: dari belahan ke ujung sayap, v: depan-belakang
    const elips = (rx, rz, y, a) => T(rx * Math.cos(a), y, rz * Math.sin(a)), N = 18;
    for (let i = 0; i < N; i++) { const a = i / N * Math.PI * 2, b = (i + 1) / N * Math.PI * 2, p = elips(8.2, 5.5, 3.1, a), q = elips(8.2, 5.5, 3.1, b), m = p.clone().add(q).multiplyScalar(0.5); S.k(m.x, 4.5, m.z, p.distanceTo(q) * 1.06, 2.8, 0.5, i % 3 ? '#8b5f3f' : putih, i % 3 ? POLA.kayu : POLA.kaca, { ry: Math.atan2(q.z - p.z, p.x - q.x) + Math.PI });
      ubin(S, elips(A * 0.975, B * 0.975, BIBIR - 0.10, b), elips(A * 0.975, B * 0.975, BIBIR - 0.10, a), elips(8.0, 5.3, 5.85, a), elips(8.0, 5.3, 5.85, b), 0.3, '#d8d5c8', POLA.polos); }
    for (const s of [-1, 1]) [[0.27, 0, 8], [0.52, 0.27, 8], [0.74, 0.52, 7], [0.90, 0.74, 5], [0.995, 0.90, 3]].forEach(([u1, u0, n], k) => { for (let i = 0; i < n; i++) { const e = j => Math.sin((j / n - 0.5) * Math.PI * 0.985), w = s > 0 ? [e(i + 1), e(i)] : [e(i), e(i + 1)]; ubin(S, lengkung(u1, w[0], s), lengkung(u1, w[1], s), lengkung(u0, w[1], s), lengkung(u0, w[0], s), 0.42, hijau[(i + k) % 3], POLA.seng, k === 4 ? 1.12 : 1.07); } });
    const busur = (u, s) => T(s * (0.70 + 4.3 * Math.pow(Math.abs(u), 1.7)), -0.9 + 14.3 * (1 - Math.pow(Math.abs(u), 2.6)), 12.4 * u); for (const s of [-1, 1]) for (let i = 0; i < 13; i++) batang(S, busur(-1 + 2 / 13 * i, s), busur(-1 + 2 / 13 * (i + 1), s), 0.95, 0.85, beton);
    for (let i = 0; i < 7; i++) for (let j = -1; j <= 1; j++) { const h = 1.7 + (i + 1) * 0.5; S.k(j * 2.1, -1.4 + h / 2, 15.9 - i * 1.1, 2.1, h, 1.1, i % 2 ? '#d9ccb6' : '#cfc1aa'); } for (const s of [-1, 1]) for (let i = 0; i < 3; i++) batang(S, T(s * 3.35, 0.35 + i * 1.18, 16.6 - i * 2.7), T(s * 3.35, 1.53 + i * 1.18, 13.9 - i * 2.7), 0.5, 1.2, putih);
    papan(S, 'dpr', -9.4, 3.28, Z / 2 + 0.12, 8.6, 1.08); papan(S, 'nusantara', 9.4, 3.28, Z / 2 + 0.12, 8.6, 1.08);
  },
  // dapur gizi: dinding seng putih di atas pagar biru, papan hitam, pagar jeruji, mobil antar, dan tanaman gantung
  sppg(S) {
    S.rapuh = true;
    const putih = '#eef1f2', biru = '#3aa3e6', muda = '#a5dcf0', abu = '#8d9497', hitam = '#26292c'; let n0 = S.isi.length;
    S.cangkang(10, 7.5, -1.4, 2.3, 4, 3, 0.55, putih, () => POLA.polos); S.cangkang(10, 7.5, 0.9, 1.2, 4, 3, 0.55, biru, () => POLA.seng); S.cangkang(10, 7.5, 2.1, 1.5, 4, 3, 0.5, putih, () => POLA.seng); S.cangkang(10, 7.5, 3.6, 1.5, 4, 3, 0.5, putih, () => POLA.seng);
    for (let i = 0; i < 4; i++) S.k(-3.75 + i * 2.5, 5.45, 3.5, 2.5, 0.75, 0.45, putih, POLA.seng); for (const s of [-1, 1]) for (let j = 0; j < 2; j++) S.k(s * 4.75, 5.28 + j * 0.12, -0.2 + j * 2.4, 0.45, 0.4 + j * 0.25, 2.4, putih, POLA.seng);
    const at = (x, k) => T(x, 5.05 + k * 1.05, -4.6 + k * 9.8); for (let i = 0; i < 5; i++) for (let j = 0; j < 3; j++) { const a = -5.7 + i * 2.28; ubin(S, at(a, (j + 1) / 3), at(a + 2.28, (j + 1) / 3), at(a + 2.28, j / 3), at(a, j / 3), 0.24, abu, POLA.seng); }
    for (let i = 0; i < 4; i++) batang(S, T(-4.2 + i * 2.8, 4.7, 3.7), T(-4.2 + i * 2.8, 5.85, 4.95), 0.16, 0.16, hitam);
    papan(S, 'bgn', 2.1, 3.62, 3.86, 5.0, 2.5); S.k(-3.0, 1.35, 3.88, 1.5, 2.7, 0.3, '#2f6f9c', POLA.pintu);
    for (let i = 0; i < 3; i++) S.k(-4.4 + i * 1.45, 4.55 - (i % 2) * 0.2, 4.35, 1.4, 1.5 + (i % 2) * 0.5, 0.5, i % 2 ? '#8fae3c' : '#5e9440', POLA.daun); for (let i = 0; i < 4; i++) S.k(-0.6 + i * 1.5, 0.25, 4.35, 1.5, 0.75, 0.6, '#4f8a3c', POLA.daun);
    for (let i = 0; i < 3; i++) S.k(5.5 + (i % 2) * 0.35, 1.7, 4.3 + i * 0.22, 0.16, 4.2, 0.16, '#8a8a3c', POLA.polos, { geo: 'silinder', rz: (i - 1) * 0.06 }); for (let i = 0; i < 4; i++) S.k(5.6 + (i % 2) * 0.3, 1.9 + i * 0.75, 4.4, 1.7 - i * 0.16, 1.0, 1.4 - i * 0.12, '#5f9e34', POLA.daun, { ry: i * 0.7 });
    geser(S, n0, 2.7, 0); n0 = S.isi.length;
    // garasi di sebelah kiri
    for (let i = 0; i < 3; i++) S.k(-2.2 + i * 2.2, 0.95, -2.6, 2.2, 4.7, 0.4, i % 2 ? muda : biru, POLA.polos); for (const s of [-1, 1]) S.k(s * 3.1, 0.95, 2.3, 0.3, 4.7, 0.3, abu, POLA.polos, { geo: 'silinder' });
    for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) S.k(-2.3 + i * 2.3, 3.42, -1.55 + j * 2.7, 2.3, 0.24, 2.7, '#5b6266', POLA.seng); papan(S, 'sppg', 0, 3.42, 2.62, 6.9, 0.86);
    S.k(0.5, 1.35, -0.6, 2.0, 1.7, 3.2, '#f4f5f5'); S.k(0.5, 1.05, 1.35, 1.9, 1.0, 0.8, '#f4f5f5', POLA.kaca); for (const a of [-1, 1]) for (const b of [-1, 1]) S.k(0.5 + a * 0.92, 0.38, -0.5 + b * 1.35, 0.72, 0.3, 0.72, '#17191b', POLA.polos, { geo: 'silinder', rz: Math.PI / 2 });
    for (const s of [-1, 1]) S.k(s * 1.72, 1.0, 4.4, 3.2, 1.9, 0.16, biru, POLA.jeruji); for (const s of [-1, 0, 1]) S.k(s * 3.4, 0.7, 4.4, 0.26, 2.9, 0.26, '#4bb2ee', POLA.polos, { geo: 'silinder' });
    geser(S, n0, -5.9, 0);
  },
  // toko panjang beratap pelana merah marun: etalase kaca bertirai (atau pintu gulung), dinding abu bertulisan, dan satu pintu gulung besar
  koperasi(S) {
    S.rapuh = true;
    const putih = '#f1f1ee', marun = '#b32c48', abu = '#a3a4a6', gelap = '#232326', buka = S.acak() < 0.6;
    for (let i = 0; i < 6; i++) for (let j = 0; j < 2; j++) S.k(-7.1 + i * 2.84, -0.55, -1.75 + j * 4.4, 2.84, 1.6, 4.4, '#dcdcd6');
    for (let i = 0; i < 6; i++) S.k(-8.35 + i * 2.0, 1.95, 3.3, 0.36, 3.4, 0.5, putih);
    for (let i = 0; i < 5; i++) { const x = -7.35 + i * 2.0;
      if (buka) { S.k(x, 1.5, 3.2, 1.64, 2.5, 0.26, putih, POLA.kaca); for (const s of [-1, 1]) S.k(x + s * 0.68, 1.55, 3.42, 0.24, 2.4, 0.18, marun, POLA.seng); S.k(x, 2.98, 3.36, 1.64, 0.5, 0.3, '#c3283a', POLA.seng); S.k(x, 3.42, 3.25, 1.64, 0.4, 0.4, putih); } else S.k(x, 1.95, 3.2, 1.64, 3.35, 0.26, marun, POLA.seng);
      ubin(S, T(x - 1, 3.52, 5.1), T(x + 1, 3.52, 5.1), T(x + 1, 3.98, 3.4), T(x - 1, 3.98, 3.4), 0.22, buka ? putih : marun, buka ? POLA.polos : POLA.seng); S.k(x, 4.3, 3.25, 2.0, 1.25, 0.45, putih); }
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) S.k(2.7 + i * 2.0, 1.35 + j * 2.4, 3.25, 2.0, 2.4, 0.5, abu); papan(S, 'koperasi', 3.7, 3.05, 3.62, 3.8, 1.95);
    for (const x of [5.85, 8.35]) S.k(x, 2.4, 3.3, 0.36, 4.3, 0.6, putih); S.k(7.1, 1.75, 3.2, 2.14, 3.0, 0.26, marun, POLA.seng); S.k(7.1, 4.05, 3.25, 2.14, 1.6, 0.45, putih);
    for (const s of [-1, 1]) for (let i = 0; i < 3; i++) for (let j = 0; j < 2; j++) S.k(s * 8.3, 1.3 + j * 2.3, -2.4 + i * 2.13, 0.45, 2.3, 2.13, putih, j && i === 1 ? POLA.jendela : POLA.polos); for (let i = 0; i < 6; i++) for (let j = 0; j < 2; j++) S.k(-7.0 + i * 2.8, 1.3 + j * 2.3, -3.3, 2.8, 2.3, 0.45, putih);
    for (const s of [-1, 1]) for (let i = 0; i < 6; i++) S.k(-7.1 + i * 2.84, 4.95, s * 3.2, 2.84, 0.5, 0.4, gelap);
    const at = (x, k, s) => T(x, 5.0 + k * 2.3, s * 4.5 * (1 - k)); for (const s of [-1, 1]) for (let i = 0; i < 6; i++) { for (let j = 0; j < 2; j++) { const a = -9.0 + i * 3.0, u = s > 0 ? [a, a + 3] : [a + 3, a]; ubin(S, at(u[0], j / 2, s), at(u[1], j / 2, s), at(u[1], (j + 1) / 2, s), at(u[0], (j + 1) / 2, s), 0.24, marun, POLA.seng); } S.k(-7.5 + i * 3.0, 4.98, s * 4.6, 3.0, 0.32, 0.22, putih); }
    for (const s of [-1, 1]) { S.k(s * 8.3, 5.42, 0, 0.4, 0.75, 5.0, putih); S.k(s * 8.3, 6.12, 0, 0.4, 0.75, 2.5, putih); S.k(s * 8.3, 6.65, 0, 0.4, 0.4, 0.9, putih); } S.k(0, 7.35, 0, 18.1 / 3, 0.26, 0.5, marun); for (const s of [-1, 1]) S.k(s * 6.03, 7.35, 0, 18.1 / 3, 0.26, 0.5, marun);
    for (let i = 0; i < 6; i++) batang(S, T(-8.2 + i * 3.3, 4.5, 3.4), T(-8.2 + i * 3.3, 5.0, 4.45), 0.14, 0.14, abu);
  },
  // ---------------------------------------------------------------- gedung tinggi
  // menara kaca: lobi terang, badan persegi, dua undakan di puncak, garis lampu di keempat sudut, dan antena
  menaraKaca(S) {
    const rangka = S.pilih(['#5b8ba1', '#5f8f8c', '#7389ad']), lampu = S.pilih(['#59c8ff', '#7fffd9', '#ffb45c']), putih = '#dde1e2', beton = '#aeaca4', tua = '#2a3137', H = 4.2; let y = 5.5;
    S.cangkang(15, 15, -1.8, 2.0, 4, 3, 1.2, beton, () => POLA.batu); S.cangkang(13.2, 13.2, 0.2, 4.6, 4, 3, 0.5, putih, () => POLA.kaca); S.lantai(15, 15, 4.8, 0.7, 3, putih, POLA.polos);
    S.k(0, 3.5, 8.6, 7, 0.35, 3.6, tua); for (const s of [-1, 1]) S.k(s * 2.9, 1.5, 9.9, 0.45, 3.8, 0.45, putih, POLA.polos, { geo: 'silinder' });
    for (let i = 0; i < 9; i++, y += H) { S.cangkang(12.4, 12.4, y, H, 4, 3, 0.6, rangka, () => POLA.menara); if (i % 2) S.lantai(11.2, 11.2, y - 0.15, 0.3, 2, beton, POLA.polos); if (i % 2 === 0) for (const a of [-1, 1]) for (const b of [-1, 1]) S.k(a * 6.28, y + (i === 8 ? H / 2 : H), b * 6.28, 0.3, i === 8 ? H : H * 2, 0.3, lampu, POLA.kristal); }
    for (const [s, n, nz, k] of [[9.2, 3, 2, 2], [6, 2, 2, 1]]) { S.lantai(s + 3.4, s + 3.4, y, 0.6, 2, putih, POLA.polos); y += 0.6; for (let i = 0; i < k; i++, y += H) S.cangkang(s, s, y, H, n, nz, 0.6, rangka, () => POLA.menara); }
    S.lantai(6.6, 6.6, y, 0.6, 2, putih, POLA.polos); S.k(0, y + 1.9, 0, 2.4, 2.8, 2.4, tua); S.k(0, y + 5.6, 0, 0.75, 4.8, 0.75, putih, POLA.polos, { geo: 'silinder' }); S.k(0, y + 10, 0, 0.36, 4.4, 0.36, putih, POLA.polos, { geo: 'silinder' }); S.k(0, y + 12.4, 0, 0.6, 0.6, 0.6, '#ff3b2e', POLA.kristal);
  },
  // menara bundar: cincin kaca bertumpuk dan ruang pandang yang melebar di puncaknya
  menaraBundar(S) {
    const rangka = S.pilih(['#a08a6c', '#7f94a3', '#8f9a8a']), putih = '#e6e3da', tua = '#30363b', N = 12, H = 3.9; let y = 4.6;
    S.cincin(7.6, -1.8, 2.0, N, 1.3, '#a9a69c', POLA.batu); S.cincin(6.9, 0.2, 4.0, N, 0.5, putih, POLA.kaca); S.cincin(7.0, 4.2, 0.4, N, 1.5, putih, POLA.polos);
    for (let i = 0; i < 10; i++, y += H) { S.cincin(6.4, y, H, N, 0.6, rangka, POLA.menara, i % 2 ? Math.PI / N : 0); if (i % 2) S.k(0, y, 0, 11.9, 0.3, 11.9, '#8d8b84', POLA.polos, { geo: 'silinder' }); if (i === 4) { S.cincin(6.6, y + H, 0.5, N, 1.3, putih, POLA.polos); y += 0.5; } }
    S.k(0, y + 0.2, 0, 13.4, 0.4, 13.4, putih, POLA.polos, { geo: 'silinder' }); S.cincin(6.6, y + 0.4, 1.5, N, 0.6, putih, POLA.polos, 0, 8.6); S.cincin(8.6, y + 1.9, 3.0, N, 0.5, tua, POLA.kaca); S.cincin(8.6, y + 4.9, 1.1, N, 0.6, putih, POLA.polos, 0, 7.0); S.k(0, y + 5.9, 0, 14.6, 0.4, 14.6, putih, POLA.polos, { geo: 'silinder' });
    S.cincin(2.6, y + 6.1, 2.2, 6, 0.5, rangka, POLA.menara); S.k(0, y + 8.5, 0, 6, 0.4, 6, putih, POLA.polos, { geo: 'silinder' }); S.k(0, y + 11.1, 0, 0.5, 4.8, 0.5, putih, POLA.polos, { geo: 'silinder' }); S.k(0, y + 13.8, 0, 0.6, 0.6, 0.6, '#ff3b2e', POLA.kristal);
  },
  // gedung perkantoran: beton berjendela dengan sirip tegak, landasan helikopter di atapnya
  menaraKantor(S) {
    const dinding = S.pilih(['#c4bcab', '#aeb1ad', '#c9b295']), sirip = '#e2dccf', tua = '#343a3e', H = 3.9; let y = 5.4;
    S.cangkang(18.4, 12.4, -1.8, 2.0, 5, 3, 1.2, '#9b988f', () => POLA.batu); S.cangkang(16.8, 10.8, 0.2, 4.4, 5, 2, 0.6, sirip, (i, n, s) => s === 0 && i === 2 ? POLA.pintu : POLA.kaca); S.lantai(18.2, 12.2, 4.6, 0.8, 3, sirip, POLA.polos);
    for (let i = 0; i < 10; i++, y += H) { S.cangkang(16, 10, y, H, 5, 2, 0.6, dinding, () => POLA.kisi); if (i % 2) S.lantai(14.8, 8.8, y - 0.15, 0.3, 2, '#8f8d86', POLA.polos); }
    for (const s of [-1, 1]) for (let i = 0; i < 6; i++) for (let j = 0; j < 4; j++) S.k(-8 + i * 3.2, 5.4 + H * 2.5 * (j + 0.5), s * 5.16, 0.42, H * 2.5, 0.72, sirip);
    S.lantai(16.8, 11, y, 0.6, 2, sirip, POLA.polos); S.cangkang(16.8, 11, y + 0.6, 1.1, 4, 2, 0.4, sirip, () => POLA.polos); S.k(-4.6, y + 2.2, -0.8, 5.6, 3.2, 5.4, dinding, POLA.kisi); S.k(-4.6, y + 4.0, -0.8, 6.1, 0.4, 5.9, sirip);
    for (const a of [-1, 1]) for (const b of [-1, 1]) S.k(4.2 + a * 2, y + 1.6, b * 2, 0.4, 2.0, 0.4, tua); S.k(4.2, y + 2.8, 0, 8.6, 0.4, 8.6, '#4b5257', POLA.polos, { geo: 'silinder' }); S.k(4.2, y + 3.05, 0, 6.2, 0.12, 6.2, '#e9d25a', POLA.polos, { geo: 'silinder' }); S.k(4.2, y + 3.12, 0, 5.2, 0.12, 5.2, '#4b5257', POLA.polos, { geo: 'silinder' }); for (const a of [-1, 1]) S.k(4.2 + a * 0.95, y + 3.2, 0, 0.45, 0.1, 2.9, '#f2f2ee'); S.k(4.2, y + 3.2, 0, 1.5, 0.1, 0.45, '#f2f2ee');
    S.k(-6.2, y + 7.2, -2.4, 0.3, 6.2, 0.3, putihTiang, POLA.polos, { geo: 'silinder' }); S.k(-6.2, y + 10.5, -2.4, 0.5, 0.5, 0.5, '#ff3b2e', POLA.kristal);
  },
  // apartemen: balkon di muka depan, kotak pendingin udara di samping, dan tangki air oranye di atap
  apartemen(S) {
    const dinding = S.pilih(['#d9cdb8', '#cfd4cf', '#dcbfa6']), aksen = S.pilih(['#b5694a', '#4f8a86', '#c99a3e']), beton = '#a5a29a', H = 3.8; let y = 3.6;
    S.cangkang(15.4, 10.4, -1.8, 2.0, 4, 3, 1.1, beton, () => POLA.batu); S.cangkang(14, 9, 0.2, 3.4, 4, 2, 0.55, aksen, (i, n, s) => s === 0 && (i === 1 || i === 2) ? POLA.kaca : POLA.polos);
    for (let i = 0; i < 10; i++, y += H) {
      S.cangkang(14, 9, y, H, 4, 2, 0.55, dinding, () => POLA.kisi); if (i % 2) S.lantai(12.9, 7.9, y - 0.15, 0.3, 2, beton, POLA.polos);
      for (const s of [-1, 1]) S.k(s * 5.25, y + 0.55, 5.05, 3.0, 1.1, 1.25, (i + (s > 0)) % 2 ? aksen : '#eae4d8'); if (i % 3 === 1) S.k(0, y + 0.55, 5.05, 5.4, 1.1, 1.25, '#eae4d8'); if (i % 2) for (const s of [-1, 1]) S.k(s * 7.25, y + 1.2 + S.acak() * 1.4, (S.acak() - 0.5) * 6, 0.6, 0.7, 1.0, '#e9ebea', POLA.seng);
    }
    S.lantai(14.8, 9.8, y, 0.6, 2, '#eae4d8', POLA.polos); S.cangkang(14.8, 9.8, y + 0.6, 1.0, 4, 2, 0.35, aksen, () => POLA.polos); S.k(0, y + 2.1, -1.6, 4.4, 3.0, 4.2, dinding, POLA.kisi); S.k(0, y + 3.8, -1.6, 4.9, 0.4, 4.7, '#eae4d8');
    for (const [x, z] of [[-5, -1.8], [5, -1.8], [-5, 1.6]]) { S.k(x, y + 1.1, z, 1.7, 1.0, 1.7, beton); S.k(x, y + 2.75, z, 2.1, 2.3, 2.1, '#e8752a', POLA.polos, { geo: 'silinder' }); S.k(x, y + 4.0, z, 1.5, 0.3, 1.5, '#c95f1e', POLA.polos, { geo: 'silinder' }); }
    S.k(4.6, y + 2.0, 2.4, 0.18, 2.8, 0.18, putihTiang, POLA.polos, { geo: 'silinder' }); S.k(4.6, y + 3.3, 2.7, 1.9, 0.25, 1.9, '#dfe3e4', POLA.polos, { geo: 'silinder', rx: 0.95 });
  },
});
Object.assign(NAMA_BANGUNAN, { gedungDPR: 'Gedung DPR/MPR', sppg: 'SPPG Badan Gizi Nasional', koperasi: 'Koperasi Merah Putih', menaraKaca: 'Menara Kaca', menaraBundar: 'Menara Bundar', menaraKantor: 'Gedung Perkantoran', apartemen: 'Apartemen' });
