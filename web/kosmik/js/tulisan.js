// Tulisan di layar bergaya anime: nama jurus dengan kuas tegak di sisi layar, kanji raksasa selayar penuh, dan hitungan Ratio yang ikut terbelah.
// Semuanya digambar di satu kanvas 2D di atas permainan. Selama tidak ada yang ditulis, kanvasnya disembunyikan dan tidak memakan tenaga apa pun.
import { jepit, halus } from 'jurus/permainan.js';

const KUAS = '"Yuji Boku","Shippori Mincho B1","Hiragino Mincho ProN",serif', MINCHO = '"Shippori Mincho B1","Hiragino Mincho ProN",serif', LATIN = '"M PLUS 1p","Zen Kaku Gothic New","Hiragino Sans",sans-serif';
const LANGKA = '茈';                                               // tidak ada di Yuji Boku: memakai Shippori Mincho yang ditebalkan
const kanvas = (w, h = w) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }, benih = n => () => { n = (n * 16807) % 2147483647; return n / 2147483647; };
const keluar = t => 1 - Math.pow(1 - jepit(t, 0, 1), 3), koma = (v, d = 1) => v.toFixed(d).replace('.', ','), rgba = (w, a) => { const n = parseInt(w.slice(1), 16); return `rgba(${n >> 16},${n >> 8 & 255},${n & 255},${a})`; };

export class Tulisan {
  constructor(kendali) {
    this.J = kendali; this.m = kendali.m; this.uk = matchMedia('(pointer:coarse)').matches ? [320, 512] : [512, 768]; this.tenang = this.m.kurangiGerak; const k = this.k = document.createElement('canvas'); k.id = 'tulisan'; k.setAttribute('aria-hidden', 'true'); k.hidden = true; document.getElementById('menu').before(k); this.x = k.getContext('2d');
    this.cap = {}; this.jadi = {}; this.kata = null; this.raksasa = null; this.hitung = null; this.gores = null; this.m.sesudah.push(() => this.gambar());
  }
  bersih() { this.kata = this.raksasa = this.hitung = this.gores = null; }
  // semua kanji disiapkan selagi permainan dimuat, supaya jurus pertama tidak tersendat
  async siapkan(daftar) {
    const huruf = [...new Set(daftar.flatMap(j => [...(j.tulis || []), ...(j.hentak || [])]).join(''))]; try { await Promise.race([Promise.all([document.fonts.load(`60px "Yuji Boku"`, huruf.join('')), document.fonts.load(`800 60px "Shippori Mincho B1"`, huruf.join('') + '0123456789'), document.fonts.load(`700 20px "M PLUS 1p"`, 'ōū:7')]), new Promise(r => setTimeout(r, 2500))]); } catch (e) { /* memakai huruf bawaan */ }
    this.jadi = {}; for (const j of daftar) { for (const c of j.tulis?.[1] || '') this._warna(c, j.warna); for (const t of j.hentak || []) { const n = this.uk[+(t.length === 1)]; for (const c of t) this._warna(c, j.warna, n); this._warna(t[0], null, n); } } this.cap = {}; this._sapuan();
  }

  // ------------------------------------------------------------------ kuas
  // satu kanji: tepinya kasar, ada serat kuas kering, dan cipratan tinta (tidak lebih kecil dari setengah garis tepinya, supaya garis tepi itu menutup rapat). Putih di atas bening
  _cap(c, n) {
    const kunci = c + n; if (this.cap[kunci]) return this.cap[kunci]; const acak = benih(c.codePointAt(0) * 7 + 13), a = kanvas(n), x = a.getContext('2d'), b = kanvas(n), y = b.getContext('2d'), langka = LANGKA.includes(c); x.fillStyle = x.strokeStyle = '#fff'; x.lineJoin = 'round';
    x.font = langka ? `800 ${n * 0.75}px ${MINCHO}` : `${n * 0.79}px ${KUAS}`; const u = x.measureText(c), px = n / 2 - (u.actualBoundingBoxRight - u.actualBoundingBoxLeft) / 2, py = n / 2 + (u.actualBoundingBoxAscent - u.actualBoundingBoxDescent) / 2; x.fillText(c, px, py); x.lineWidth = n * (langka ? 0.024 : 0.013); x.strokeText(c, px, py);
    const s = Math.max(1, Math.round(n / 512)); let g = 0; for (let i = 0; i < n; i += s) { g = g * 0.92 + (acak() - 0.5) * n * 0.0068; y.drawImage(a, 0, i, n, s, g, i, n, s); } x.clearRect(0, 0, n, n); g = 0; for (let i = 0; i < n; i += s) { g = g * 0.92 + (acak() - 0.5) * n * 0.0068; x.drawImage(b, i, 0, s, n, i, g, s, n); }
    x.globalCompositeOperation = 'destination-out'; x.lineCap = 'round'; for (let i = 0; i < 64; i++) { const r = -0.16 + (acak() - 0.5) * 0.30 + (acak() < 0.25 ? 1.45 : 0), p = n * (0.10 + acak() * 0.36), sx = acak() * n, sy = acak() * n; x.globalAlpha = 0.25 + acak() * 0.65; x.lineWidth = n * (0.0010 + acak() * acak() * 0.0062); x.setLineDash([n * (0.02 + acak() * 0.10), n * (0.004 + acak() * 0.03)]); x.beginPath(); x.moveTo(sx, sy); x.quadraticCurveTo(sx + Math.cos(r) * p * 0.5, sy + Math.sin(r) * p * 0.5 + (acak() - 0.5) * n * 0.02, sx + Math.cos(r) * p, sy + Math.sin(r) * p); x.stroke(); }
    x.globalCompositeOperation = 'source-over'; x.globalAlpha = 1; x.setLineDash([]); for (let i = 0; i < 20; i++) { const r = acak() * 6.283, j = n * (0.30 + acak() * 0.17), d = n * (0.0054 + Math.pow(acak(), 5) * 0.019); x.beginPath(); x.ellipse(n / 2 + Math.cos(r) * j, n / 2 + Math.sin(r) * j, d * (1 + acak()), d, r, 0, 6.283); x.fill(); } return this.cap[kunci] = a;
  }
  // kanji putih berpendar warna jurus; warna null = hitam pekat
  _warna(c, warna, n = this.uk[0]) {
    const kunci = c + (warna || 'hitam') + n; if (this.jadi[kunci]) return this.jadi[kunci]; const a = this._cap(c, n), k = kanvas(n), x = k.getContext('2d'); if (!warna) { x.drawImage(a, 0, 0); x.globalCompositeOperation = 'source-in'; x.fillStyle = '#050406'; x.fillRect(0, 0, n, n); return this.jadi[kunci] = k; }
    const h = kanvas(n), y = h.getContext('2d'); y.drawImage(a, 0, 0); y.globalCompositeOperation = 'source-in'; y.fillStyle = '#07050a'; y.fillRect(0, 0, n, n); x.shadowColor = warna; x.shadowBlur = n * 0.085; x.drawImage(a, 0, 0); x.shadowBlur = n * 0.035; x.drawImage(a, 0, 0); x.shadowBlur = 0; x.shadowColor = 'transparent'; const t = n * 0.010; for (let i = 0; i < 10; i++) x.drawImage(h, Math.cos(i * 0.6283) * t, Math.sin(i * 0.6283) * t); x.drawImage(a, 0, 0); return this.jadi[kunci] = k;
  }
  // sapuan tinta tegak di belakang tulisan
  _sapuan() {
    if (this.sapuan) return this.sapuan; const acak = benih(77), w = 256, h = 1024, k = kanvas(w, h), x = k.getContext('2d'); x.strokeStyle = '#08070b'; x.lineCap = 'round'; for (let i = 0; i < 88; i++) { const u = i / 87, px = 26 + u * 204, tepi = Math.abs(u - 0.5) * 2, y0 = 12 + acak() * 46 + tepi * 34, y1 = h - 20 - acak() * (90 + tepi * 260); x.globalAlpha = 0.55 + acak() * 0.45; x.lineWidth = 2.5 + acak() * 6 * (1.1 - tepi * 0.6); x.beginPath(); x.moveTo(px + (acak() - 0.5) * 8, y0); x.bezierCurveTo(px + 9 * Math.sin(u * 5), h * 0.33, px - 9 * Math.sin(u * 4 + 1), h * 0.66, px + (acak() - 0.5) * 22, y1); x.stroke(); }
    x.globalCompositeOperation = 'destination-out'; for (let i = 0; i < 40; i++) { const px = 30 + acak() * 196, y0 = h * (0.45 + acak() * 0.45); x.globalAlpha = 0.3 + acak() * 0.6; x.lineWidth = 0.8 + acak() * 2.6; x.beginPath(); x.moveTo(px, y0); x.lineTo(px + (acak() - 0.5) * 16, y0 + 90 + acak() * 260); x.stroke(); } return this.sapuan = k;
  }

  // ------------------------------------------------------------------ memulai
  // jurus cepat: kuas tegak di sisi kiri, sasaran di tengah tetap terlihat
  kilat(j, catatan = '') { if (this.raksasa) return; this.kata = { j, catatan, t: 0, lama: 1.45 }; }
  // jurus besar: kanji selayar penuh. Hasil: lamanya (detik nyata)
  besar(j) { const n = j.hentak.length, tahap = j.hentak.map((teks, i) => ({ teks: [...teks], lama: i === n - 1 ? 0.60 + 0.045 * teks.length : 0.24 + 0.065 * teks.length, dentum: 0 })); this.kata = null; this.raksasa = { j, tahap, no: 0, t: 0 }; return tahap.reduce((a, s) => a + s.lama, 0); }
  // hitungan Ratio. A, B = ujung garis (piksel layar). Kendali mengisi `geser` dan `sela` begitu garisnya terbelah
  rasio(A, B, isi) { this.gores = null; return this.hitung = { A, B, t: 0, geser: 0, sela: 0, pudar: 1, belah: false, ...isi }; }
  langkah(dt) {
    if (this.kata && (this.kata.t += dt) > this.kata.lama) this.kata = null; if (this.hitung) this.hitung.t += dt; const R = this.raksasa; if (!R) return; R.t += dt; let s = R.tahap[R.no]; while (s && R.t >= s.lama) { R.t -= s.lama; s = R.tahap[++R.no]; } if (!s) { this.raksasa = null; return; }
    const d = this._sela(s), mendarat = Math.min(s.teks.length, Math.floor((R.t - 0.055) / d) + 1); if (mendarat > s.dentum) { s.dentum = mendarat; this.J.S.main('kanji', { i: mendarat + R.no * 4, laju: R.no ? 0.88 : 1.1, vol: R.no ? 1 : 0.75 }); if (!this.tenang) this.m.getar(0.30); }
  }
  _sela(s) { return Math.min(0.075, 0.27 / s.teks.length); }

  // ------------------------------------------------------------------ menggambar
  gambar() {
    const k = this.k, ada = this.J.G.keadaan === 'main' && (this.kata || this.raksasa || this.hitung || this.gores); if (!ada) { if (!k.hidden) k.hidden = true; return; } if (k.hidden) k.hidden = false;
    const W = this.m.lebar, H = this.m.tinggi, s = Math.min(devicePixelRatio || 1, 1.5), x = this.x, w = Math.round(W * s), h = Math.round(H * s); if (k.width !== w || k.height !== h) { k.width = w; k.height = h; } x.setTransform(s, 0, 0, s, 0, 0); x.clearRect(0, 0, W, H); x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.lineJoin = 'round'; x.lineCap = 'round';
    if (this.gores) this._gores(x, W, H); if (this.hitung) this._hitungan(x, W, H); if (this.kata) this._kilat(x, W, H); if (this.raksasa) this._raksasa(x, W, H);
  }
  _teks(x, t, px, py, ukuran, { huruf = LATIN, tebal = 700, warna = '#fff', rata = 'left', tepi = 0.22, alfa = 1 } = {}) { x.font = `${tebal} ${ukuran}px ${huruf}`; x.textAlign = rata; x.textBaseline = 'middle'; x.globalAlpha = alfa; if (tepi) { x.strokeStyle = 'rgba(4,3,8,.86)'; x.lineWidth = ukuran * tepi; x.strokeText(t, px, py); } x.fillStyle = warna; x.fillText(t, px, py); x.globalAlpha = 1; }

  _kilat(x, W, H) {
    const { j, catatan, t, lama } = this.kata, [kecil, besar] = j.tulis, C = [...besar], n = C.length, tegak = W / H < 0.9, S = tegak ? Math.min(H * 0.15, W * 0.30, H * 0.40 / n) : Math.min(H * 0.25, H * 0.56 / n), cx = tegak ? W * 0.05 + S * 0.62 : Math.max(W * 0.075, S * 0.72), lapis = S * 0.93, y0 = tegak ? H * 0.215 + S * 0.5 : H * 0.43 - lapis * (n - 1) / 2, usai = halus(lama - 0.24, lama, t), T = this.tenang;
    x.save(); x.globalAlpha = 1 - usai; if (!T) { x.translate(cx, H * 0.5); x.rotate(-0.035); x.translate(-cx, -H * 0.5); if (usai > 0) x.translate(0, usai * S * 0.35); }
    const a = y0 - S * 0.72, tg = lapis * (n - 1) + S * 1.62, buka = T ? 1 : keluar(t / 0.17); x.save(); x.beginPath(); x.rect(cx - S * 1.2, a, S * 2.4, tg * buka); x.clip(); x.globalAlpha *= 0.84; x.drawImage(this._sapuan(), cx - S * 0.80, a, S * 1.60, tg); x.restore();
    { const p = T ? 1 : keluar((t - 0.05) / 0.20), bx = cx + S * 0.80; x.globalAlpha = (1 - usai) * 0.95; x.strokeStyle = j.warna; x.lineWidth = Math.max(2, S * 0.030); x.beginPath(); x.moveTo(bx, a + S * 0.18); x.lineTo(bx - S * 0.02, a + S * 0.18 + (tg - S * 0.5) * p); x.stroke(); }
    C.forEach((c, i) => { const u = t - 0.06 - i * 0.055; if (u < 0) return; const k = T ? 1 : jepit(u / 0.10, 0, 1), z = S * (1 + Math.pow(1 - k, 2) * 1.0) * 1.10, py = y0 + i * lapis; x.save(); x.globalAlpha = (1 - usai) * Math.min(1, k * 2.6); x.translate(cx, py); x.rotate(((c.codePointAt(0) % 7) - 3) * 0.010); x.drawImage(this._warna(c, j.warna), -z / 2, -z / 2, z, z); x.restore(); });
    if (kecil) { const z = Math.min(S * 0.25, tg * 0.66 / kecil.length), kx = cx + S * 0.80 + z * 0.95; [...kecil].forEach((c, i) => { if (t > 0.10 + i * 0.022) this._teks(x, c, kx, a + S * 0.32 + i * z * 1.08, z, { huruf: KUAS, tebal: 400, rata: 'center', alfa: 1 - usai }); }); }
    const f = jepit(H * 0.024, 14, 26), ty = a + tg + f * 0.4, tx = Math.max(12, cx - S * 0.66), p = jepit((t - 0.18) / 0.12, 0, 1) * (1 - usai); this._teks(x, j.inggris, tx, ty, f * 1.15, { warna: j.tanda || j.warna, alfa: p }); this._teks(x, j.baca, tx, ty + f * 1.45, f * 0.82, { alfa: p }); if (catatan) this._teks(x, catatan, tx, ty + f * 2.75, f * 0.82, { alfa: p }); x.restore();
  }

  _raksasa(x, W, H) {
    const R = this.raksasa, j = R.j, s = R.tahap[R.no], t = R.t, C = s.teks, n = C.length, akhir = R.no === R.tahap.length - 1, d = this._sela(s), T = this.tenang, tegak = W / H < 0.9, usai = akhir ? halus(s.lama - 0.20, s.lama, t) : 0, cx = W / 2, cy = H / 2, jauh = Math.hypot(W, H) / 2, acak = benih(Math.floor(this.m.nyata * 14) * 31 + 7), putih = !T && t < 0.05;
    // latar: satu bingkai putih saat menghantam, lalu gelap dengan pendar warna jurus
    x.globalAlpha = putih ? 1 : (T ? 0.45 : 0.86 - 0.22 * halus(0.1, s.lama, t)) * (1 - usai); x.fillStyle = putih ? '#f7f4ff' : '#050308'; x.fillRect(0, 0, W, H); if (!putih) { const g = x.createRadialGradient(cx, cy, 0, cx, cy, jauh * 0.95); g.addColorStop(0, rgba(j.warna, 0.62)); g.addColorStop(0.45, rgba(j.warna, 0.22)); g.addColorStop(1, rgba(j.warna, 0)); x.globalAlpha = (1 - usai) * (T ? 0.6 : 1); x.fillStyle = g; x.fillRect(0, 0, W, H); }
    if (!T) { x.fillStyle = putih ? '#09070c' : '#ffffff'; x.globalAlpha = putih ? 1 : 0.30 * (1 - usai); x.beginPath(); for (let i = 0; i < 84; i++) { const a = (i + acak()) / 84 * 6.283, r = jauh * (0.62 + acak() * 0.34) * (putih ? 0.86 : 1), l = 0.003 + acak() * acak() * 0.022, e = [Math.cos(a) * 1.0, Math.sin(a) * (H / W < 1 ? 0.78 : 1.15)]; x.moveTo(cx + e[0] * r, cy + e[1] * r); x.lineTo(cx + Math.cos(a - l) * jauh * 1.3, cy + Math.sin(a - l) * jauh * 1.3); x.lineTo(cx + Math.cos(a + l) * jauh * 1.3, cy + Math.sin(a + l) * jauh * 1.3); x.closePath(); } x.fill(); }
    const Z = n === 1 ? Math.min(H * 1.02, W * 1.0) : tegak ? Math.min(W * 0.86, H * 0.80 / n) : Math.min(H * 0.78, W * 0.97 / n), langkah = Z * (tegak ? 0.92 : 0.95), goyang = !T && t < 0.30 ? (0.30 - t) * H * 0.030 : 0; x.save(); x.translate(cx + (acak() - 0.5) * goyang, cy + (acak() - 0.5) * goyang); if (!T) x.rotate(n > 1 ? -0.045 : -0.02); if (usai) { const z = 1 + usai * usai * 0.45; x.scale(z, z); }
    C.forEach((c, i) => { const u = t - i * d; if (u < 0 && !putih) return; if (putih && i) return; const k = T ? 1 : jepit(u / 0.055, 0, 1), z = Z * (1 + Math.pow(1 - k, 1.6) * 1.35) * (1 + 0.035 * t), o = (i - (n - 1) / 2) * langkah, sel = n > 1 ? (i % 2 ? 1 : -1) * Z * 0.055 : 0; x.save(); x.globalAlpha = (1 - usai) * Math.min(1, 0.25 + k); if (tegak) x.translate(sel, o); else x.translate(o, sel); x.rotate(((c.codePointAt(0) % 5) - 2) * 0.014); x.drawImage(this._warna(c, putih ? null : j.warna, this.uk[+(n === 1)]), -z / 2, -z / 2, z, z); x.restore(); }); x.restore();
    if (akhir && t > n * d + 0.03) { const p = keluar((t - n * d - 0.03) / 0.16) * (1 - usai), f = jepit(Math.min(W, H) * 0.036, 16, 40), y = tegak ? H * 0.94 : H * 0.93; this._teks(x, j.baca, cx, y - f * 1.15, f, { rata: 'center', alfa: p }); this._teks(x, j.inggris, cx, y, f * 0.72, { rata: 'center', warna: j.tanda || j.warna, alfa: p }); }
  }

  // ------------------------------------------------------------------ Ratio
  // selagi digores: garis tipis dengan tanda persepuluhan, titik 7 : 3-nya sudah terlihat
  _gores(x, W, H) {
    const { a, b, k, mulai, warna } = this.gores, u = Math.min(W, H) / 100, t = this.m.nyata, dx = b[0] - a[0], dy = b[1] - a[1], L = Math.hypot(dx, dy);
    if (!mulai || L < 6 * u) { x.globalAlpha = 0.9 * k; x.strokeStyle = warna; x.lineWidth = 0.28 * u; x.beginPath(); for (let i = 0; i < 10; i++) { const q = i * 0.6283 + t * 0.6, r = i === 0 || i === 7 ? 7.4 : 6.2; x.moveTo(b[0] + Math.cos(q) * 5.2 * u, b[1] + Math.sin(q) * 5.2 * u); x.lineTo(b[0] + Math.cos(q) * r * u, b[1] + Math.sin(q) * r * u); } x.stroke(); x.globalAlpha = 1; return; }
    const tx = dx / L, ty = dy / L, nx = ty, ny = -tx; x.strokeStyle = rgba(warna, 0.30); x.lineWidth = 2.2 * u; x.beginPath(); x.moveTo(...a); x.lineTo(...b); x.stroke(); x.strokeStyle = '#f2fffb'; x.lineWidth = 0.42 * u; x.stroke(); x.strokeStyle = warna; x.lineWidth = 0.26 * u; x.beginPath(); for (let i = 0; i <= 10; i++) { const p = i / 10 * L, h = i % 10 && i !== 7 ? 1.5 : 2.8; x.moveTo(a[0] + tx * p - nx * h * u, a[1] + ty * p - ny * h * u); x.lineTo(a[0] + tx * p + nx * h * u, a[1] + ty * p + ny * h * u); } x.stroke();
    const q = [a[0] + dx * 0.7, a[1] + dy * 0.7]; x.beginPath(); x.arc(q[0], q[1], (2.2 + 0.5 * Math.sin(t * 14)) * u, 0, 6.283); x.strokeStyle = '#fff'; x.lineWidth = 0.4 * u; x.stroke(); this._teks(x, '7 : 3', q[0] + nx * 5 * u, q[1] + ny * 5 * u, Math.max(13, 2.6 * u), { rata: 'center' });
  }
  _hitungan(x, W, H) {
    const R = this.hitung, { A, B } = R, L = Math.hypot(B[0] - A[0], B[1] - A[1]) || 1, tx = (B[0] - A[0]) / L, ty = (B[1] - A[1]) / L; if (!R.belah) { x.save(); this._ukuran(x, W, H, R, L, tx, ty); x.restore(); return; }
    // terbelah: tiap sisi digambar ulang di dalam setengah layarnya sendiri, bergeser sama persis dengan dunia di bawahnya
    const nx = -ty, ny = tx, D = W + H; for (const s of [-1, 1]) { const gx = (s * tx * R.geser + s * nx * R.sela) * H, gy = (s * ty * R.geser + s * ny * R.sela) * H; x.save(); x.beginPath(); x.moveTo(A[0] - tx * D + gx, A[1] - ty * D + gy); x.lineTo(A[0] + tx * D + gx, A[1] + ty * D + gy); x.lineTo(A[0] + tx * D + s * nx * D + gx, A[1] + ty * D + s * ny * D + gy); x.lineTo(A[0] - tx * D + s * nx * D + gx, A[1] - ty * D + s * ny * D + gy); x.closePath(); x.clip(); x.translate(gx, gy); this._ukuran(x, W, H, R, L, tx, ty); x.restore(); }
  }
  // tempat rumus dan tulisan titik lemah dipilih bersama: sudut layar yang paling lega, dan sisi garis yang tidak tertimpa rumus maupun terpotong tepi layar
  _tempatRumus(W, H, u, f, baris, turun, di) {
    const l = f * 14.2, t = f * (1.42 * (baris - 1) + 2.3), A = di(0), s = Math.sign(A[0] - di(1)[0]) || 1, titik = [di(0.35, -12), di(0.85, -11), [A[0] + s * 8 * u, A[1]], [A[0] + s * 14 * u, A[1]], ...Array.from({ length: 11 }, (_, i) => di(i / 10))], jarak = (x0, y0, [x, y]) => Math.hypot(Math.max(x0 - x, 0, x - x0 - l), Math.max(y0 - y, 0, y - y0 - t)); let hasil = null;
    for (const sisi of [21, -22.5]) for (const [kiri, v] of turun ? [[false, 0.19], [true, 0.58], [true, 0.22], [false, 0.56]] : [[true, 0.22], [false, 0.56], [false, 0.19], [true, 0.58]]) {
      const fx = kiri ? W * (W / H < 0.9 ? 0.36 : 0.22) : W * 0.955, fy = H * v, x0 = kiri ? fx - f * 0.7 : fx - f * 13.5, y0 = fy - f * 1.15, q = di(0.7, sisi), nilai = Math.min(q[0] - 9 * u, W - 9 * u - q[0], q[1] - 4 * u, H - 4 * u - q[1], jarak(x0, y0, q) - 8 * u, ...titik.map(p => jarak(x0, y0, p) - 2 * u)); if (!hasil || hasil.nilai < 2 * u && nilai > hasil.nilai) hasil = { nilai, sisi, kiri, fx, fy };
    } return hasil;
  }
  _ukuran(x, W, H, R, L, tx, ty) {
    const { A, B, warna, pudar } = R, u = Math.min(W, H) / 100, k = this.tenang ? 1 : jepit(R.t / 0.50, 0, 1), maju = keluar(k / 0.62), balik = tx < 0, nx = balik ? -ty : ty, ny = balik ? tx : -tx, di = (p, o = 0) => [A[0] + tx * p * L + nx * o * u, A[1] + ty * p * L + ny * o * u], sudut = Math.atan2(balik ? -ty : ty, balik ? -tx : tx), garis = (p, q, w, c, al = 1) => { x.globalAlpha = al * pudar; x.strokeStyle = c; x.lineWidth = w * u; x.beginPath(); x.moveTo(...p); x.lineTo(...q); x.stroke(); };
    const tulis = (t, p, o, ukuran, opsi = {}) => { x.save(); x.translate(...di(p, o)); x.rotate(sudut); this._teks(x, t, 0, 0, ukuran * u, { rata: 'center', ...opsi, alfa: (opsi.alfa ?? 1) * pudar }); x.restore(); };
    const f = jepit(3.4 * u, 14, 34), { sisi, kiri, fx, fy } = this._tempatRumus(W, H, u, f, R.rumus.length, tx * ty > 0, di);
    // kisi gambar teknik yang memudar menjauhi garis, dan sambungan garisnya sampai ke tepi layar
    const sel = L / 10 / u; for (let i = -3; i <= 13; i++) { const al = 0.26 * maju * (i < 0 || i > 10 ? 0.45 : 1); garis(di(i / 10, -sel * 3.2), di(i / 10, sel * 3.2), 0.12, warna, al); } for (let i = -3; i <= 3; i++) if (i) garis(di(-0.32, i * sel), di(1.32, i * sel), 0.12, warna, 0.26 * maju * (1.15 - Math.abs(i) * 0.24));
    x.setLineDash([1.4 * u, 1.1 * u]); garis(di(-4), di(5), 0.20, '#ffffff', 0.40 * maju); x.setLineDash([]);
    // penggaris: garis utama, seratus tanda, dan angka 0 sampai 10
    garis(A, di(maju), 3.2, warna, 0.34); garis(A, di(maju), 0.62, '#ffffff', 1); x.strokeStyle = '#eafff8'; for (const [langkah, h, w] of [[2, 1.2, 0.14], [10, 3.3, 0.34]]) { x.globalAlpha = 0.95 * pudar; x.lineWidth = w * u; x.beginPath(); for (let i = 0; i <= 100; i += langkah) if (i / 100 <= maju) { x.moveTo(...di(i / 100, 0)); x.lineTo(...di(i / 100, h)); } x.stroke(); } for (let i = 0; i <= 10; i++) if (i / 10 <= maju && L > 34 * u) tulis(String(i), i / 10, 5.1, i === 7 ? 3.1 : 2.2, { warna: i === 7 ? '#ffffff' : '#d5fff1' });
    // 7 : 3 di sisi seberangnya
    for (const [a, b, angka, tunda, z] of [[0, 0.7, '7', 0.34, 13], [0.7, 1, '3', 0.48, 10]]) { const q = jepit((k - tunda) / 0.16, 0, 1); if (!q) continue; const m = (a + b) / 2, r = (b - a) / 2 * keluar(q); x.globalAlpha = 0.95 * pudar; x.strokeStyle = warna; x.lineWidth = 0.42 * u; x.beginPath(); x.moveTo(...di(m - r + 0.006, -2)); x.lineTo(...di(m - r + 0.006, -4.2)); x.lineTo(...di(m + r - 0.006, -4.2)); x.lineTo(...di(m + r - 0.006, -2)); x.stroke(); tulis(angka, m, -4.2 - z * 0.62, z * (1 + (1 - keluar(q)) * 0.9), { huruf: MINCHO, tebal: 800, alfa: q, tepi: 0.10 }); }
    // titik lemahnya: lingkaran bidik yang berputar
    { const q = jepit((k - 0.56) / 0.18, 0, 1), P = di(0.7); if (q) { const e = keluar(q), t = R.t; x.globalAlpha = q * pudar; x.strokeStyle = '#ffffff'; x.lineWidth = 0.5 * u; x.beginPath(); x.arc(P[0], P[1], (3.4 + (1 - e) * 9) * u, 0, 6.283); x.stroke(); x.strokeStyle = warna; x.lineWidth = 0.75 * u; x.setLineDash([2.4 * u, 1.5 * u]); x.beginPath(); x.arc(P[0], P[1], (5.7 + (1 - e) * 16) * u, t * 5, t * 5 + 6.283); x.stroke(); x.setLineDash([]); x.fillStyle = '#fff'; x.beginPath(); x.arc(P[0], P[1], (1.1 + 0.5 * Math.sin(t * 40)) * u, 0, 6.283); x.fill(); for (const s of [-1, 1]) garis(di(0.7, s * 6.8), di(0.7, s * (6.8 + 12 * e)), 0.24, '#ffffff', q); tulis('弱点  7 : 3', 0.7, sisi, 4.0, { huruf: MINCHO, tebal: 800, alfa: q, warna: '#ffffff' }); } }
    // sudut garis terhadap datar
    if (k > 0.2 && L > 26 * u) { const r = 11 * u, a1 = Math.atan2(ty, tx), dari = Math.abs(a1) > Math.PI / 2 ? Math.PI * Math.sign(a1 || 1) : 0; x.globalAlpha = 0.85 * pudar; x.strokeStyle = '#ffffff'; x.lineWidth = 0.22 * u; x.beginPath(); x.arc(A[0], A[1], r, Math.min(dari, a1), Math.max(dari, a1)); x.stroke(); garis(A, [A[0] + (dari ? -1 : 1) * r * 1.35, A[1]], 0.2, '#ffffff', 0.6);
      // angkanya di luar ujung penggaris, di antara garis putus-putus dan angka 0. Kalau pangkalnya mepet tepi layar: sejajar garis di atas penggaris, atau di bawah pangkalnya
      const teks = `θ = ${koma(R.sudut)}°`, z = Math.max(12, 2.3 * u), e = Math.PI / 4 - Math.asin(Math.min(1, Math.abs(ty))), s = dari ? -1 : 1, px = A[0] - s * Math.cos(e) * 4.5 * u, c = di(0, 9.2), taruh = (X, Y, rata) => this._teks(x, teks, X, jepit(Y, z, H - z), z, { rata, alfa: pudar });
      if ((dari ? W - px : px) > z * 5.4) taruh(px, A[1] + Math.sign(ty) * Math.sin(e) * 4.5 * u, dari ? 'left' : 'right'); else if (c[0] > z && c[0] < W - z && c[1] > z) tulis(teks, z * 2.9 / L, 9.2, z / u); else taruh(A[0] + s * u, A[1] + 6 * u, dari ? 'right' : 'left'); }
    // rumusnya diketik baris demi baris
    { const a = jepit((k - 0.06) / 0.12, 0, 1) * pudar, w = f * 13.5, y0 = fy - f * 1.15, t = f * (1.42 * (R.rumus.length - 1) + 2.3), g = x.createLinearGradient(fx, 0, fx + (kiri ? w : -w), 0); g.addColorStop(0, `rgba(3,14,14,${0.62 * a})`); g.addColorStop(0.7, `rgba(3,14,14,${0.40 * a})`); g.addColorStop(1, 'rgba(3,14,14,0)'); x.fillStyle = g; x.fillRect(kiri ? fx - f * 0.7 : fx - w, y0, w + f * 0.7, t); x.globalAlpha = a; x.fillStyle = warna; x.fillRect(kiri ? fx - f * 0.7 : fx + f * 0.55, y0, f * 0.14, t); x.globalAlpha = 1; }   // latar gelap tipis, supaya tetap terbaca di depan lampu kota
    R.rumus.forEach((r, i) => { const n = Math.floor((k - 0.10 - i * 0.12) * 70); if (n <= 0) return; this._teks(x, r.slice(0, n), fx, fy + i * f * 1.42, i === R.rumus.length - 1 ? f * 1.25 : f, { huruf: MINCHO, tebal: 800, rata: kiri ? 'left' : 'right', warna: i === R.rumus.length - 1 ? warna : '#f4fffb', alfa: pudar }); });
  }
}
