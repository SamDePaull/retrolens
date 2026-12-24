// Dasar kendali jurus yang dipakai kedua game: memilih tangan, mencari sasaran, dan menjalankan jurus yang sedang berlangsung.
import { V, jepit, tinggi } from './permainan.js';

export class Kendali {
  constructor(G) { this.G = G; this.m = G.mesin; this.E = G.mesin.efek; this.K = G.mesin.kota; this.S = G.suara; this.P = G.pemain; this.hitungan = {}; this.izin = null; this.aktif = []; }
  tampilBidik(h) { return this.P.sumber === 'tikus' ? h.sisi === 'kanan' : h.ada && !(h.datang && h.rendah); }
  utama() { const { kanan: a, kiri: b } = this.P.tangan; if (this.P.sumber === 'tikus') return a; if (b.ada && b.isi > a.isi) return b; const siaga = h => h.ada && !h.datang; return siaga(a) ? a : siaga(b) ? b : a.ada || !b.ada ? a : b; }

  // titik sasaran: bangunan terkunci di arah bidik, atau tanah
  sasaran(h) {
    const s = this.m.sinar(h.bidik.x, h.bidik.y), b = this.K.bidik(s.asal, s.arah, this.m.jauhBidik || 170); if (!b) return { b: null, p: this.m.titikTanah(s.asal, s.arah), arah: s.arah };
    const menara = b.tinggi > 30, d = menara ? Math.hypot(b.x - s.asal.x, b.z - s.asal.z) / Math.max(0.2, Math.hypot(s.arah.x, s.arah.z)) : V().subVectors(b.pusat, s.asal).dot(s.arah), p = s.asal.clone().addScaledVector(s.arah, d), y0 = b.melayang ? b.pos.y - 2 : tinggi(b.x, b.z) + 1.6;
    if (this.m.jauhBidik) { const u = V().subVectors(s.asal, b.pusat).setY(0); if (u.lengthSq() < 1) u.copy(s.arah).negate().setY(0); u.normalize(); const sisi = jepit((p.x - b.pusat.x) * -u.z + (p.z - b.pusat.z) * u.x, -b.jari * 0.5, b.jari * 0.5); p.x = b.pusat.x + u.x * b.jari * 0.35 - u.z * sisi; p.z = b.pusat.z + u.z * b.jari * 0.35 + u.x * sisi; }   // pemain bisa berada di sisi mana pun: titiknya di sisi yang menghadap pemain
    else { p.x = jepit(p.x, b.pusat.x - b.jari * 0.5, b.pusat.x + b.jari * 0.5); p.z = b.pusat.z + b.jari * 0.35; }
    p.y = jepit(p.y, y0, b.pos.y + b.tinggi * (menara ? 0.93 : 0.8)); return { b, p, arah: s.arah };
  }

  // jurus yang sedang berlangsung: { langkah(dt, umur) -> false bila selesai, selesai(dibatalkan) }
  tambahAktif(a) { a.umur = 0; this.aktif.push(a); return a; }
  jalankanAktif(dt) { for (const x of [...this.aktif]) { x.umur += dt; if (x.langkah(dt, x.umur) === false) { x.selesai?.(false); this.aktif.splice(this.aktif.indexOf(x), 1); } } }
  hentikanAktif() { for (const a of this.aktif) a.selesai?.(true); this.aktif = []; }
}
