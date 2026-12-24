// Gerak pemain: berjalan maju mundur, naik sampai menembus awan, melayang, dan mendarat. Hanya untuk game yang memintanya (game.jelajah).
import { V, jepit, halus } from './pemain.js';
import { tinggi } from './dunia.js';
import { pegas } from './pose.js';

export const TOMBOL = { KeyW: 'maju', KeyS: 'mundur', ArrowUp: 'maju', ArrowDown: 'mundur', Space: 'naik', ShiftLeft: 'turun', ShiftRight: 'turun', KeyC: 'turun' };
const MATA = 1.72, BADAN = 0.72, BATAS = { x: 112, z0: -172, z1: 46, y: 138 }, JALAN = 9, TERBANG = 25, GEDUNG = (4 << 16) | 2;   // GEDUNG: hanya potongan bangunan yang masih berdiri

export class Gerak {
  constructor(G) { this.G = G; this.m = G.mesin; this.tekan = new Set(); this.v = V(); this.langkahKaki = 0; this.awal(); this.m.sebelum.push(dt => this.langkah(dt)); this.m.sumbat = (a, b) => this._sumbat(a, b); }
  awal() {
    const m = this.m, P = m.pihak, jauh = Math.hypot(P.x, P.z - 2) > 3 || P.y > tinggi(0, 2) + MATA + 3, s = m.sudut; P.set(0, tinggi(0, 2) + MATA, 2); s.yaw = jauh ? 0 : Math.atan2(Math.sin(s.yaw), Math.cos(s.yaw)); m.fovGerak = 0; m.ayun.x = m.ayun.y = m.ayun.roll = 0; this.v.set(0, 0, 0); this._vy = 0;
     this.terbang = this.jatuh = false; this.lamaNaik = this.miring = this.laju = this.atasTanah = this.condong = this.udara = this.kelir = 0; this.pernah = { jalan: false, terbang: false }; this.tekan.clear();
  }
  tombol(kode, turun) { const n = TOMBOL[kode]; if (!n) return false; if (turun) this.tekan.add(n); else this.tekan.delete(n); return true; }
  get bergerak() { return this.laju > 0.6 || Math.abs(this.v.y) > 0.6; }

  // pijakan di bawah kaki: tanah, atau atap dan lantai bangunan yang masih berdiri
  lantai(x, y, z) {
    let l = tinggi(x, z); const K = this.m.kota; if (!K.bangunan.some(b => Math.hypot(b.x - x, b.z - z) < b.jari + 1.5 && b.pos.y + b.tinggi > l)) return l;
    const atas = y - MATA + 0.65, h = K.w.castRay(new K.R.Ray({ x, y: atas, z }, { x: 0, y: -1, z: 0 }), Math.max(0.1, atas - l), true, undefined, GEDUNG); return h ? Math.max(l, atas - h.timeOfImpact) : l;
  }
  // badan tidak menembus dinding: didorong keluar dari potongan bangunan terdekat, jadi menyusuri dinding tetap lancar
  _dinding(dt) {
    const P = this.m.pihak, K = this.m.kota; if (!K.bangunan.some(b => b.pusat.distanceTo(P) < b.radius + 3)) return;
    for (const dy of [0.25, 0.95]) for (let i = 0; i < 2; i++) { const q = { x: P.x, y: P.y - dy, z: P.z }, h = K.w.projectPoint(q, true, undefined, GEDUNG); if (!h) return; if (h.isInside) { const b = K.bangunan.reduce((a, c) => c.pusat.distanceToSquared(P) < a.pusat.distanceToSquared(P) ? c : a), x = P.x - b.x, z = P.z - b.z, L = Math.hypot(x, z) || 1; P.x += x / L * dt * 14; P.z += (z / L || 1) * dt * 14; if (this.terbang) P.y += dt * 8; break; }
      const x = q.x - h.point.x, y = q.y - h.point.y, z = q.z - h.point.z, d = Math.hypot(x, y, z); if (d >= BADAN || d < 1e-5) break; const k = (BADAN - d) / d, tegak = this.terbang ? 1 : 0; P.x += x * k; P.z += z * k; P.y += y * k * tegak; const n = V(x, y * tegak, z).normalize(), masuk = this.v.dot(n); if (masuk < 0) this.v.addScaledVector(n, -masuk); }
  }
  // kamera orang ketiga tidak masuk ke dalam dinding di belakang pemain. Hasil: bagian jarak yang masih lega (0..1)
  _sumbat(a, b) { const K = this.m.kota; if (!K.bangunan.some(c => c.pusat.distanceTo(b) < c.radius + 1)) return 1; const d = V().subVectors(b, a), L = d.length(); if (L < 0.2) return 1; d.divideScalar(L); const h = K.w.castRay(new K.R.Ray(a, d), L + 0.35, true, undefined, GEDUNG); return h ? jepit((h.timeOfImpact - 0.35) / L, 0.12, 1) : 1; }

  langkah(dt) {
    const m = this.m, P = m.pihak, v = this.v, T = this.tekan, main = this.G.keadaan === 'main'; if (!main || dt <= 0) { this.laju = 0; return; } const boleh = !this.G._akhir;
    const maju = boleh ? T.has('maju') - T.has('mundur') : 0, naik = boleh ? T.has('naik') - T.has('turun') : 0, yaw = m.sudut.yaw, laju = (this.terbang ? TERBANG : JALAN) * (maju < 0 ? 0.7 : 1) * maju, a = 1 - Math.exp(-dt * (this.terbang ? maju ? 2.6 : 2.2 : 9));
    v.x += (-Math.sin(yaw) * laju - v.x) * a; v.z += (-Math.cos(yaw) * laju - v.z) * a; if (naik > 0 && !this.terbang) this._lepasLandas(); this.lamaNaik = naik ? this.lamaNaik + dt : 0;
    if (this.terbang) { const mau = naik * (naik > 0 ? 9 + 15 * halus(0, 1.6, this.lamaNaik) : 11 + 17 * halus(0, 1.4, this.lamaNaik)); v.y += (mau - v.y) * (1 - Math.exp(-dt * (naik ? 3.2 : 2.6))); } else if (this.jatuh) v.y -= 24 * dt;
    P.x += v.x * dt; P.z += v.z * dt; P.y += v.y * dt; this._dinding(dt); const x = jepit(P.x, -BATAS.x, BATAS.x), z = jepit(P.z, BATAS.z0, BATAS.z1); if (x !== P.x) { P.x = x; v.x = 0; } if (z !== P.z) { P.z = z; v.z = 0; }
    const l = this.lantai(P.x, P.y, P.z), kaki = P.y - MATA; this.atasTanah = Math.max(0, kaki - l);
    if (this.terbang || this.jatuh) { if (P.y > BATAS.y) { P.y = BATAS.y; v.y = Math.min(0, v.y); } if (kaki <= l + 0.04 && v.y <= 0.5) this._mendarat(l); else if (this.terbang && naik < 0 && kaki < l + 9) v.y = Math.max(v.y, -8 - (kaki - l) * 2.6); }   // mendekati tanah: turunnya melambat sendiri
    else if (kaki > l + 1.1) { this.jatuh = true; v.y = Math.min(v.y, 0); } else { P.y = pegas(this, '_vy', P.y, l + MATA, 16, dt); v.y = 0; }
    this.laju = Math.hypot(v.x, v.z); if (this.laju > 2 && !this.terbang) this.pernah.jalan = true; if (this.atasTanah > 6) this.pernah.terbang = true;
    if (!this.terbang && !this.jatuh && this.laju > 1) { const f = this.langkahKaki; this.langkahKaki += dt * (2.2 + this.laju * 0.72); if (Math.floor(f / Math.PI) !== Math.floor(this.langkahKaki / Math.PI)) this.G.suara.main('langkah'); }
    this._angin(dt); this._rasa(dt, maju, naik);
  }
  // yang terlihat dari gerak itu: pandangan sedikit menunduk ke kota saat melayang tinggi, badan condong, dan ayunan langkah
  _rasa(dt, maju, naik) {
    { const P = this.m.pihak, y = this.m.sudut.yaw, x = P.x - Math.sin(y) * 54, z = P.z - Math.cos(y) * 54 + 52, L = Math.hypot(x, z), k = L > 62 ? 62 / L : 1; this.m.dunia.pusatkanBayang(x * k, z * k); }
    const m = this.m, ke = (k, v, r) => { this[k] += (v - this[k]) * (1 - Math.exp(-dt * r)); }, T = this.terbang; ke('miring', T ? -0.20 * halus(14, 95, this.atasTanah) * (naik > 0 ? 0.2 : 1) : 0, 1.3); ke('udara', T || this.jatuh ? 1 : 0, 6); ke('condong', maju * this.laju * (T ? 0.026 : 0.012), 4.5);
    const belok = (m.sudut.yaw - (this._yawL ?? m.sudut.yaw)) / dt; this._yawL = m.sudut.yaw; ke('kelir', T ? jepit(belok, -1.6, 1.6) * 0.07 * Math.min(1, this.laju / 12) : 0, 5); m.fovGerak += ((T ? 9 * halus(9, 26, this.v.length()) : 2 * halus(4, 9, this.laju)) - m.fovGerak) * (1 - Math.exp(-dt * 3));
    const g = m.kurangiGerak ? 0 : (1 - this.udara) * jepit(this.laju / JALAN, 0, 1), f = this.langkahKaki; m.ayun.y = -Math.abs(Math.cos(f)) * 0.055 * g + 0.03 * g; m.ayun.x = Math.sin(f) * 0.030 * g; m.ayun.roll = Math.sin(f) * 0.0035 * g + (m.kurangiGerak ? 0 : this.kelir);
  }
  _lepasLandas() { const m = this.m, E = m.efek, P = m.pihak, p = V(P.x, P.y - MATA + 0.1, P.z); this.terbang = true; this.jatuh = false; this.v.y = Math.max(this.v.y, 7); this.lamaNaik = 0; E.cincinTanah(p, 15, '#e8f0ff', 0.7, 0.10, 1.3); E.debu(p, 16, 1.6, '#b9a380', { ukuran: 2.2, laju: 9, umur: 1.6, atas: 0.25 }); m.dunia.kejut(P.x, P.z, 1.2, 34, 26); m.fovDorong = Math.max(m.fovDorong, 9); m.getar(0.28); this.G.suara.main('lepasLandas'); }
  _mendarat(l) {
    const m = this.m, E = m.efek, P = m.pihak, laju = -this.v.y, p = V(P.x, l + 0.1, P.z), k = jepit(laju / 24, 0, 1); this.terbang = this.jatuh = false; P.y = l + MATA; this._vy = 0; this.v.y = 0; if (laju < 4) return;
    E.cincinTanah(p, 8 + 16 * k, '#ffe9c8', 0.6, 0.12, 0.9 + k); E.debu(p, 8 + 22 * k, 1 + k, '#b9a380', { ukuran: 1.8 + 1.6 * k, laju: 5 + 9 * k, umur: 1.7, atas: 0.25 }); m.dunia.kejut(P.x, P.z, 0.7 + k * 0.8, 30, 14 + 22 * k); m.getar(0.2 + 0.5 * k); this.G.suara.main('mendarat', { vol: 0.4 + 0.6 * k });
  }
  // rasa cepat: guratan angin yang lewat di sekitar pemain, dan suaranya
  _angin(dt) {
    const m = this.m, v = this.v, L = v.length(), k = halus(7, 26, L); this.G.suara.setAngin?.(this.terbang ? 0.35 + 0.95 * k + 0.4 * halus(30, 90, this.atasTanah) : k * 0.5); if (k < 0.05 || m.kurangiGerak) return; const n = dt * 70 * k; if (Math.random() > n && n < 1) return;
    for (let i = 0; i < Math.max(1, Math.round(n)); i++) { const u = v.clone().divideScalar(L), a = Math.random() * 6.283, r = 2.6 + Math.random() * 6, s = V(-u.z, 0, u.x); if (s.lengthSq() < 0.01) s.set(1, 0, 0); s.normalize(); const t = V().crossVectors(u, s), p = m.kamera.position.clone().addScaledVector(u, 16 + Math.random() * 10).addScaledVector(s, Math.cos(a) * r).addScaledVector(t, Math.sin(a) * r); m.efek.sinar.tambah(p, u.multiplyScalar(-14), 0.5, 0.030, 0.014, 0, PUTIH, 0.42 * k, 0.4, 0, 0, 0.7, m.efek.t); }
  }
}
const PUTIH = { r: 0.92, g: 0.95, b: 1, isColor: true };
