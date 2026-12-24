// Rancangan bangunan: tiap fungsi menyusun balok-balok (potongan) dalam koordinat lokal bangunan (y = 0 di tanah).
const R90 = Math.PI / 2;
export const POLA = { polos: 0, bata: 1, kayu: 2, genteng: 3, jendela: 4, batu: 5, emas: 6, kristal: 7, pintu: 8, jam: 9, papan: 10, seng: 11, kaca: 12, jeruji: 13, daun: 14, menara: 15, kisi: 16 };

export const PALET = {
  senja: { dinding: ['#e6cfa4', '#d8b98a', '#c9d0bd', '#e0b79a'], atap: ['#b4532f', '#2f6d68', '#8a3f2c', '#3f5c62'], kayu: '#54392a', batu: ['#a5a294', '#8f9188', '#b3aa93'], emas: '#e0ac4a', kristal: '#7af0c4' },
  pagi: { dinding: ['#f3efe2', '#e9e2cc', '#dfe7e2'], atap: ['#37474f', '#2f5d56', '#7c3b34', '#40506b'], kayu: '#6b4630', batu: ['#a9aca3', '#8d948f', '#b9b5a4'], emas: '#d9a63c', kristal: '#ff9a4a', gerbang: '#c4412a' },
};

class Susun {
  constructor(palet, acak) { this.p = palet; this.acak = acak; this.isi = []; }
  pilih(a) { return a[Math.floor(this.acak() * a.length)]; }
  // kotak pusat (x,y,z), ukuran penuh (w,h,d), putaran opsional
  k(x, y, z, w, h, d, warna, pola = 0, o = {}) { this.isi.push({ geo: 'kotak', x, y, z, w, h, d, warna, pola, rx: 0, ry: 0, rz: 0, ...o }); return this; }
  // dinding persegi berongga
  cangkang(sx, sz, y, h, nx, nz, tebal, warna, polaDi) {
    const bx = sx / nx, bz = (sz - tebal * 2) / nz;
    for (const s of [-1, 1]) for (let i = 0; i < nx; i++) this.k(-sx / 2 + bx * (i + 0.5), y + h / 2, s * (sz - tebal) / 2, bx, h, tebal, warna, polaDi(i, nx, s > 0 ? 0 : 1));
    for (const s of [-1, 1]) for (let i = 0; i < nz; i++) this.k(s * (sx - tebal) / 2, y + h / 2, -sz / 2 + tebal + bz * (i + 0.5), tebal, h, bz, warna, polaDi(i, nz, s > 0 ? 2 : 3));
    return this;
  }
  lantai(sx, sz, y, h, n, warna, pola) { for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) this.k(-sx / 2 + sx / n * (i + 0.5), y + h / 2, -sz / 2 + sz / n * (j + 0.5), sx / n, h, sz / n, warna, pola); return this; }
  // cincin (menara bundar): n ruas melingkar
  cincin(r, y, h, n, tebal, warna, polaDi, putar = 0, atas = null) {
    const rt = atas ?? r, rm = (r + rt) / 2, miring = Math.atan2(r - rt, h);
    for (let i = 0; i < n; i++) { const a = (i + 0.5) / n * Math.PI * 2 + putar, w = 2 * Math.tan(Math.PI / n) * (rm + tebal / 2) * 1.0; this.k(Math.sin(a) * rm, y + h / 2, Math.cos(a) * rm, w, h * (miring ? 1.02 : 1), tebal, warna, typeof polaDi === 'function' ? polaDi(i, n) : polaDi, { ry: a, rx: -miring }); }
    return this;
  }
  // atap limas: bidang miring di 4 sisi, tiap sisi dibagi n
  atapLimas(sx, sz, y, tinggi, sisaX, sisaZ, n, warna, tebal = 0.34) {
    const sisi = (L, La, dalam, putar) => {
      const maju = dalam.a - dalam.b, mir = Math.atan2(tinggi, maju), pj = Math.hypot(tinggi, maju), Lm = (L + La) / 2;
      for (let i = 0; i < n; i++) { const w = Lm / n * 1.06, off = (i - (n - 1) / 2) * Lm / n, z = (dalam.a + dalam.b) / 2; const c = Math.cos(putar), s = Math.sin(putar); this.k(off * c + z * s, y + tinggi / 2, -off * s + z * c, w, tebal, pj * 1.04, warna, POLA.genteng, { ry: putar, rx: mir }); }
    };
    sisi(sx, sisaX, { a: sz / 2, b: sisaZ / 2 }, 0); sisi(sx, sisaX, { a: sz / 2, b: sisaZ / 2 }, Math.PI);
    sisi(sz, sisaZ, { a: sx / 2, b: sisaX / 2 }, R90); sisi(sz, sisaZ, { a: sx / 2, b: sisaX / 2 }, -R90);
    return this;
  }
  atapKerucut(r, y, h, n, warna, tebal = 0.36) {
    const mir = Math.atan2(h, r), pj = Math.hypot(h, r);
    for (let i = 0; i < n; i++) { const a = (i + 0.5) / n * Math.PI * 2;
      this.k(Math.sin(a) * r * 0.72, y + h * 0.28, Math.cos(a) * r * 0.72, 2 * Math.tan(Math.PI / n) * r * 0.80, tebal, pj * 0.56, warna, POLA.genteng, { ry: a, rx: mir });
      if (i % 2 === 0) { const a2 = (i + 1) / n * Math.PI * 2; this.k(Math.sin(a2) * r * 0.24, y + h * 0.76, Math.cos(a2) * r * 0.24, 4 * Math.tan(Math.PI / n) * r * 0.36, tebal, pj * 0.5, warna, POLA.genteng, { ry: a2, rx: mir }); } }
    return this;
  }
}

export const RANCANGAN = {
  rumah(S) {
    const w = S.pilih(S.p.dinding), at = S.pilih(S.p.atap), sx = 8, sz = 6.4;
    S.lantai(sx + 0.6, sz + 0.6, -0.6, 0.9, 3, S.pilih(S.p.batu), POLA.batu);
    for (let f = 0; f < 3; f++) S.cangkang(sx, sz, 0.3 + f * 1.45, 1.45, 5, 3, 0.55, w, (i, n, s) => f === 0 && s === 0 && i === 2 ? POLA.pintu : f === 1 && i % 2 === 1 ? POLA.jendela : f === 0 ? POLA.bata : POLA.polos);
    for (const a of [-1, 1]) for (const b of [-1, 1]) S.k(a * (sx / 2 + 0.05), 2.45, b * (sz / 2 + 0.05), 0.42, 4.4, 0.42, S.p.kayu, POLA.kayu);
    const y = 4.65, t = 2.7, mir = Math.atan2(t, sz / 2 + 0.6), pj = Math.hypot(t, sz / 2 + 0.6);
    for (const s of [-1, 1]) for (let i = 0; i < 5; i++) for (let j = 0; j < 2; j++) { const u = (j + 0.5) / 2; S.k(-sx / 2 - 0.5 + (sx + 1) / 5 * (i + 0.5), y + t * u + 0.12, s * (sz / 2 + 0.6) * (1 - u), (sx + 1) / 5, 0.34, pj / 2 * 1.03, at, POLA.genteng, { rx: s * mir }); }
    for (const s of [-1, 1]) { S.k(s * (sx / 2 - 0.3), y + 0.5, 0, 0.5, 1.0, sz * 0.72, w, POLA.kayu); S.k(s * (sx / 2 - 0.3), y + 1.45, 0, 0.5, 0.95, sz * 0.36, w, POLA.polos); }
    S.k(0, y + t + 0.2, 0, sx + 1.1, 0.4, 0.5, S.p.kayu, POLA.kayu);
    S.k(2.1, y + 2.0, -1.5, 0.95, 1.5, 0.95, S.p.batu[0], POLA.bata); S.k(2.1, y + 3.3, -1.5, 0.95, 1.1, 0.95, S.p.batu[0], POLA.bata);
  },
  pagoda(S) {
    const w = S.pilih(S.p.dinding), at = S.pilih(S.p.atap); let y = 0.9;
    S.lantai(9.6, 9.6, -0.6, 1.5, 4, S.pilih(S.p.batu), POLA.batu);
    [7.2, 6.0, 4.9, 3.9].forEach((s, k) => {
      const n = k < 2 ? 4 : 3, h = 2.35 - k * 0.12;
      S.cangkang(s, s, y, h, n, n - 1, 0.55, w, (i, m, sisi) => k === 0 && sisi === 0 && (i === 1 || i === 2) ? POLA.pintu : (i + k) % 2 ? POLA.jendela : POLA.kayu); y += h;
      S.lantai(s, s, y, 0.4, 2, S.p.kayu, POLA.kayu); y += 0.4;
      const luar = s + 2.7, dalam = k === 3 ? 0.9 : [6.0, 4.9, 3.9][k] - 0.3;
      S.atapLimas(luar, luar, y - 0.35, k === 3 ? 2.3 : 0.95, dalam, dalam, 3, at); if (k < 3) y += 0.12;
    });
    S.k(0, y + 0.9, 0, 0.9, 1.9, 0.9, S.p.kayu, POLA.kayu);
    S.k(0, y + 2.4, 0, 0.42, 1.5, 0.42, S.p.emas, POLA.emas); S.k(0, y + 3.45, 0, 0.8, 0.8, 0.8, S.p.emas, POLA.emas, { ry: 0.78, geo: 'kristal' }); S.k(0, y + 4.4, 0, 0.18, 1.3, 0.18, S.p.emas, POLA.emas);
  },
  menara(S) {
    const w = S.pilih(S.p.batu), at = S.pilih(S.p.atap); S.cincin(3.7, -0.6, 1.4, 10, 1.3, w, POLA.batu); let y = 0.8;
    for (let k = 0; k < 9; k++) { const r = 3.2 - k * 0.06; S.cincin(r, y, 1.5, 10, 0.8, w, i => k % 3 === 1 && (i + k) % 5 === 0 ? POLA.jendela : k === 0 && i === 0 ? POLA.pintu : POLA.batu, k % 2 ? Math.PI / 10 : 0); y += 1.5; if (k % 3 === 2) S.lantai(3.9, 3.9, y - 0.45, 0.4, 2, S.p.kayu, POLA.kayu); }
    S.cincin(3.5, y, 1.1, 10, 1.0, w, POLA.bata); y += 1.1;
    for (let i = 0; i < 10; i++) { const a = (i + 0.5) / 10 * Math.PI * 2; S.k(Math.sin(a) * 3.55, y + 1.05, Math.cos(a) * 3.55, 0.6, 2.1, 0.6, S.p.kayu, POLA.kayu, { ry: a }); }
    y += 2.1; S.cincin(3.4, y, 0.4, 10, 1.2, S.p.kayu, POLA.kayu); S.atapKerucut(4.6, y + 0.3, 3.6, 10, at); S.k(0, y + 4.2, 0, 0.8, 1.4, 0.8, S.p.emas, POLA.emas); S.k(0, y + 5.4, 0, 0.2, 1.4, 0.2, S.p.emas, POLA.emas);
  },
  menaraJam(S) {
    const w = S.pilih(S.p.dinding), at = S.pilih(S.p.atap); S.lantai(7.4, 7.4, -0.6, 1.4, 3, S.p.batu[0], POLA.batu); let y = 0.8;
    for (let k = 0; k < 11; k++) { S.cangkang(5.4, 5.4, y, 1.75, 3, 2, 0.75, w, (i, n) => k === 8 && i === 1 && n === 3 ? POLA.jam : k === 0 && i === 1 ? POLA.pintu : k % 3 === 1 && i === 1 ? POLA.jendela : k < 2 ? POLA.batu : POLA.bata); if (k === 8) for (const s of [-1, 1]) S.k(s * 2.78, y + 0.87, 0, 0.3, 1.75, 1.75, w, POLA.jam); y += 1.75; if (k === 3 || k === 7) S.lantai(3.9, 3.9, y - 0.4, 0.4, 2, S.p.kayu, POLA.kayu); }
    S.lantai(6.4, 6.4, y, 0.55, 3, S.p.batu[1], POLA.batu); y += 0.55; for (const a of [-1, 1]) for (const b of [-1, 1]) S.k(a * 2.4, y + 1, b * 2.4, 0.6, 2, 0.6, S.p.kayu, POLA.kayu);
    S.k(0, y + 0.9, 0, 1.4, 1.5, 1.4, S.p.emas, POLA.emas); y += 2; S.lantai(6, 6, y, 0.35, 2, S.p.kayu, POLA.kayu); S.atapLimas(6.8, 6.8, y + 0.3, 3.6, 0.5, 0.5, 3, at); S.k(0, y + 4.4, 0, 0.35, 1.6, 0.35, S.p.emas, POLA.emas);
  },
  kincir(S) {
    const w = S.pilih(S.p.dinding), at = S.pilih(S.p.atap); S.cincin(4.0, -0.6, 1.3, 10, 1.2, S.p.batu[1], POLA.batu); let y = 0.7;
    for (let k = 0; k < 6; k++) { const r = 3.5 - k * 0.24; S.cincin(r, y, 1.55, 10, 0.7, w, i => k === 0 && i === 0 ? POLA.pintu : (k === 2 || k === 4) && i % 5 === 0 ? POLA.jendela : k < 1 ? POLA.bata : POLA.polos, 0, r - 0.24); y += 1.55; }
    S.lantai(3.4, 3.4, y - 0.4, 0.45, 2, S.p.kayu, POLA.kayu); S.atapKerucut(2.9, y, 2.6, 10, at);
    S.k(0, y - 0.6, 2.5, 0.6, 0.6, 1.6, S.p.kayu, POLA.kayu); S.k(0, y - 0.6, 3.4, 1.0, 1.0, 0.5, S.p.emas, POLA.emas, { putar: 1 });
    const pusat = [0, y - 0.6, 3.5];
    for (let b = 0; b < 4; b++) for (let j = 0; j < 3; j++) { const a = b * R90 + 0.4, r = 1.35 + j * 1.75; S.k(pusat[0] + Math.sin(a) * r, pusat[1] + Math.cos(a) * r, pusat[2], j ? 1.35 : 0.5, 1.75, 0.18, j ? '#e9e2cf' : S.p.kayu, POLA.kayu, { rz: -a, putar: 1 }); }
    S.pusatPutar = pusat;
  },
  gerbang(S) {
    const w = S.p.gerbang || S.p.atap[0];
    for (const s of [-1, 1]) { S.k(s * 4.6, 0, 0, 2.1, 1.2, 2.1, S.p.batu[0], POLA.batu); for (let k = 0; k < 5; k++) S.k(s * (4.6 - k * 0.06), 1.35 + k * 1.5, 0, 1.15, 1.5, 1.15, w, POLA.polos, { geo: 'silinder' }); }
    for (let i = 0; i < 5; i++) S.k(-4.4 + i * 2.2, 6.3, 0, 2.2, 0.75, 0.7, w, POLA.polos);
    for (let i = 0; i < 7; i++) { const x = -6.6 + i * 2.2; S.k(x, 8.45 + Math.abs(x) ** 2 * 0.012, 0, 2.25, 0.8, 1.3, w, POLA.polos, { rz: x * 0.022 }); S.k(x, 9.1 + Math.abs(x) ** 2 * 0.012, 0, 2.3, 0.42, 1.9, '#2b3236', POLA.genteng, { rz: x * 0.022 }); }
    S.k(0, 7.35, 0, 1.3, 1.4, 0.4, S.p.emas, POLA.emas);
  },
  observatorium(S) {
    const w = S.pilih(S.p.dinding); S.cincin(5.9, -0.6, 1.3, 14, 1.3, S.p.batu[0], POLA.batu); let y = 0.7;
    for (let k = 0; k < 3; k++) { S.cincin(5.2, y, 1.6, 14, 0.8, w, i => k === 0 && i === 0 ? POLA.pintu : k === 1 && i % 2 ? POLA.jendela : POLA.bata, k % 2 ? Math.PI / 14 : 0); y += 1.6; }
    S.cincin(5.35, y, 0.5, 14, 1.0, S.p.emas, POLA.emas); y += 0.5;
    const R = 5.1; [[9, 14, 2.1], [32, 12, 2.0], [54, 8, 1.9], [74, 5, 1.6]].forEach(([el, n, h], k) => { const e = el * Math.PI / 180; for (let i = 0; i < n; i++) { if (k < 3 && i === 0) continue; const a = i / n * Math.PI * 2, r = Math.cos(e) * R; S.k(Math.sin(a) * r, y + Math.sin(e) * R, Math.cos(a) * r, 2 * Math.tan(Math.PI / n) * (r + 0.35), h, 0.5, S.p.atap[1], POLA.genteng, { ry: a, rx: -e }); } });
    S.k(0, y + R + 0.1, 0, 1.8, 0.5, 1.8, S.p.emas, POLA.emas);
    for (let j = 0; j < 4; j++) S.k(0, y + 0.9 + j * 1.35, 1.0 + j * 1.35, 1.25 - j * 0.1, 1.25 - j * 0.1, 1.95, j === 3 ? S.p.emas : '#3c4d50', j === 3 ? POLA.emas : POLA.polos, { rx: -Math.PI / 4 });
    S.k(0, y - 0.2, 0, 1.6, 1.6, 1.6, S.p.kayu, POLA.kayu); S.k(0, y - 2.6, 0, 1.8, 3.4, 1.8, S.p.batu[1], POLA.batu); S.k(0, y - 4.9, 0, 1.8, 1.4, 1.8, S.p.batu[1], POLA.batu);
  },
  benteng(S) {
    const w = S.pilih(S.p.batu), at = S.pilih(S.p.atap), L = 13;
    for (let k = 0; k < 4; k++) S.cangkang(L, L, -0.6 + k * 1.7, 1.7, 5, 4, 1.3, w, (i, n, s) => s === 0 && i === 2 && k < 2 ? POLA.pintu : k === 2 && i % 2 ? POLA.jendela : POLA.batu);
    for (let i = 0; i < 6; i++) for (const s of [-1, 1]) { const u = -L / 2 + 1.6 + i * (L - 3.2) / 5; S.k(u, 6.75, s * (L / 2 - 0.65), 1.0, 1.1, 1.0, w, POLA.batu); S.k(s * (L / 2 - 0.65), 6.75, u, 1.0, 1.1, 1.0, w, POLA.batu); }
    for (const a of [-1, 1]) for (const b of [-1, 1]) {
      const n0 = S.isi.length; for (let k = 0; k < 6; k++) S.cincin(1.75, -0.6 + k * 1.75, 1.75, 6, 0.8, w, i => k === 4 && i % 2 ? POLA.jendela : POLA.batu, k % 2 ? Math.PI / 6 : 0); S.cincin(2.0, 9.9, 0.6, 6, 1.1, S.p.kayu, POLA.kayu); S.atapKerucut(2.7, 10.4, 3.0, 6, at);
      for (let i = n0; i < S.isi.length; i++) { S.isi[i].x += a * L / 2; S.isi[i].z += b * L / 2; }
    }
  },
  kastil(S) {                                         // istana bertingkat di atas fondasi batu miring
    const at = S.p.atap[0], w = S.p.dinding[0], bt = S.pilih(S.p.batu);
    [[13, 0], [12, 1.7]].forEach(([s, y]) => { S.cangkang(s, s, y - 0.6, 1.75, 5, 4, 1.8, bt, () => POLA.batu); }); S.lantai(9.5, 9.5, 2.4, 0.5, 3, bt, POLA.batu); let y = 2.85;
    [9.4, 7.2, 5.2].forEach((s, k) => {
      const n = 4 - (k > 1 ? 1 : 0); for (let f = 0; f < 2; f++) { S.cangkang(s, s, y, 1.35, n, n - 1, 0.6, w, (i, m, sisi) => k === 0 && f === 0 && sisi === 0 && (i === 1 || i === 2) ? POLA.pintu : f === 1 && (i + k) % 2 ? POLA.jendela : f === 0 ? POLA.kayu : POLA.polos); y += 1.35; }
      S.lantai(s, s, y, 0.4, k < 2 ? 3 : 2, S.p.kayu, POLA.kayu); y += 0.4; const next = [7.2, 5.2, 0.9][k];
      S.atapLimas(s + 2.8, s + 2.8, y - 0.35, k === 2 ? 2.6 : 1.1, next - 0.2, next - 0.2, 4 - (k > 1 ? 1 : 0), at); if (k < 2) y += 0.15;
    });
    S.k(0, y + 1.1, 0, 0.9, 2.2, 0.9, S.p.kayu, POLA.kayu); S.k(0, y + 2.5, 0, 3.4, 0.55, 0.8, at, POLA.genteng); for (const s of [-1, 1]) S.k(s * 1.75, y + 3.1, 0, 0.35, 1.1, 0.5, S.p.emas, POLA.emas, { rz: -s * 0.4 });
  },
  menaraKayu(S) {                                     // pos jaga berkaki empat
    for (const a of [-1, 1]) for (const b of [-1, 1]) for (let k = 0; k < 4; k++) { const m = 2.6 - k * 0.22; S.k(a * m, 1.1 + k * 2.2, b * m, 0.52, 2.25, 0.52, S.p.kayu, POLA.kayu, { geo: 'silinder', rz: a * 0.1, rx: -b * 0.1 }); }
    for (let k = 0; k < 3; k++) { const m = 2.5 - k * 0.22, y = 2.3 + k * 2.2; for (const s of [-1, 1]) { S.k(0, y, s * m, m * 2 + 0.6, 0.36, 0.36, S.p.kayu, POLA.kayu); S.k(s * m, y, 0, 0.36, 0.36, m * 2 - 0.4, S.p.kayu, POLA.kayu); } }
    S.lantai(5.6, 5.6, 8.8, 0.4, 3, S.p.kayu, POLA.kayu); S.cangkang(5.4, 5.4, 9.2, 1.1, 3, 2, 0.35, S.p.dinding[1], () => POLA.kayu);
    for (const a of [-1, 1]) for (const b of [-1, 1]) S.k(a * 2.3, 11.2, b * 2.3, 0.4, 1.9, 0.4, S.p.kayu, POLA.kayu); S.lantai(5.2, 5.2, 12.1, 0.3, 2, S.p.kayu, POLA.kayu); S.atapLimas(7.4, 7.4, 12.2, 2.2, 0.6, 0.6, 3, S.pilih(S.p.atap)); S.k(0, 10.6, 0, 1.0, 1.3, 1.0, S.p.emas, POLA.emas, { geo: 'silinder' }); S.k(0, 11.7, 0, 0.3, 0.95, 0.3, S.p.kayu, POLA.kayu);
  },
  pulau(S) {                                          // pulau melayang: hancurkan kristalnya, semuanya jatuh
    const bt = S.p.batu, H = 0; S.melayang = 15;
    S.k(0, H - 1.6, 0, 3.0, 4.2, 3.0, S.p.kristal, POLA.kristal, { geo: 'kristal', akar: true });
    S.cincin(3.0, H - 1.5, 1.5, 8, 2.6, bt[0], POLA.batu); S.cincin(2.4, H - 3.0, 1.5, 7, 1.6, bt[1], POLA.batu, 0.3); S.cincin(1.7, H - 4.4, 1.4, 5, 1.2, bt[2], POLA.batu, 0.1); S.cincin(4.9, H - 0.9, 0.9, 12, 1.4, '#6f7d3c', POLA.polos, 0.2); S.lantai(4, 4, H, 0.4, 2, '#7f8d42', POLA.polos);
    const n0 = S.isi.length, w = S.p.dinding[0], at = S.p.atap[1]; S.lantai(4.8, 4.8, H + 0.1, 0.5, 2, bt[1], POLA.batu); for (let f = 0; f < 2; f++) S.cangkang(4, 4, H + 0.6 + f * 1.3, 1.3, 3, 2, 0.5, w, (i, n, s) => f === 0 && s === 0 && i === 1 ? POLA.pintu : f === 1 && i === 1 ? POLA.jendela : POLA.polos);
    S.lantai(4, 4, H + 3.2, 0.3, 2, S.p.kayu, POLA.kayu); S.atapLimas(5.8, 5.8, H + 3.3, 2.2, 0.5, 0.5, 2, at); S.k(0, H + 6.1, 0, 0.5, 1.4, 0.5, S.p.emas, POLA.emas); void n0;
  },
};
export const NAMA_BANGUNAN = { rumah: 'Rumah', pagoda: 'Pagoda', menara: 'Menara Batu', menaraJam: 'Menara Jam', kincir: 'Kincir Angin', gerbang: 'Gerbang', observatorium: 'Observatorium', benteng: 'Benteng', kastil: 'Kastil', menaraKayu: 'Pos Jaga', pulau: 'Pulau Melayang' };
export function susun(jenis, palet, acak) { const S = new Susun(PALET[palet], acak); RANCANGAN[jenis](S); return S; }
