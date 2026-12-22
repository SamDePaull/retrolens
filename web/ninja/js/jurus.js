// Enam segel dan enam jurus ENAM SEGEL: rangkaian segel -> jurus siap -> buka telapak untuk melepas.
import { jepit } from 'jurus/permainan.js';
import { Kendali } from 'jurus/kendali.js';
import { cakram, kilatan, lidah, sabit, ombak, tinjuBatu, dudaBatu, kembaran, V, tinggi, THREE, rnd } from './wujud.js';

export const SEGEL = [
  { id: 'kepal', nama: 'Batu', cara: 'Kepalkan tangan' }, { id: 'telunjuk', nama: 'Jarum', cara: 'Telunjuk saja' }, { id: 'dua', nama: 'Bilah', cara: 'Telunjuk dan jari tengah renggang' },
  { id: 'tanduk', nama: 'Tanduk', cara: 'Telunjuk dan kelingking' }, { id: 'silang', nama: 'Simpul', cara: 'Telunjuk dan jari tengah disilangkan' }, { id: 'jentik', nama: 'Tetes', cara: 'Ujung jempol bertemu telunjuk' },
];
export const JURUS = [
  { id: 'api', nama: 'Lidah Bara', arti: 'semburan api mengikuti arah tanganmu', urut: ['telunjuk', 'dua'], warna: '#ff8a3a', dasar: 62, desis: 0.9 },
  { id: 'petir', nama: 'Palu Petir', arti: 'langit menghantam lalu merambat', urut: ['dua', 'telunjuk'], warna: '#ffd83a', dasar: 96, desis: 1 },
  { id: 'angin', nama: 'Sabit Angin', arti: 'satu tebasan membelah semuanya', urut: ['tanduk', 'dua'], warna: '#5fd8b4', dasar: 120, desis: 0.8 },
  { id: 'air', nama: 'Ombak Mengamuk', arti: 'laut datang ke padang rumput', urut: ['jentik', 'silang', 'dua'], warna: '#4db4ee', dasar: 54, desis: 0.7 },
  { id: 'tanah', nama: 'Tinju Bumi', arti: 'bumi mengepalkan tangannya', urut: ['kepal', 'tanduk', 'kepal'], warna: '#d99a58', dasar: 40, desis: 0.3 },
  { id: 'bayangan', nama: 'Kembar Bayangan', arti: 'mereka menirukan jurusmu berikutnya', urut: ['silang', 'kepal', 'silang'], warna: '#a48cf0', dasar: 74, desis: 0.4 },
];
const NS = Object.fromEntries(SEGEL.map((s, i) => [s.id, i])), MIRIP = { silang: 'dua', dua: 'silang' }, KERTAS = '#f3ead6', MERAH = '#d8432b', $ = id => document.getElementById(id);

export class Ninja extends Kendali {
  constructor(G) {
    super(G); this.urut = []; this.siap = null; this.tSegel = 0; this.tMulai = 0; this.kembar = []; this.dingin = 0; this.nyalaApi = []; this.buka = { kanan: 0, kiri: 0 }; this.lalu = { kanan: null, kiri: null }; this.dipakai = new Set();
    this.P.izinLepas = () => !!this.siap; this.P.tunggu = { ganti: 0.14, baru: 0.09 };
    this.bola = JURUS.map((j, i) => { const o = cakram(this.m, i, j.warna); o.visible = false; this.m.scene.add(o); return o; }); this._dom();
  }
  _dom() {
    const g = s => this.G.game.gambar(s); this.G.bilah = () => {}; const b = $('bilah'); b.setAttribute('aria-label', 'Segel'); b.innerHTML = SEGEL.map((s, i) => `<button data-i="${i}" aria-label="Segel ${s.nama}: ${s.cara}"><kbd>${i + 1}</kbd>${g(s.id)}<span>${s.nama}</span></button>`).join(''); this.tombolEl = [...b.children];
    b.onpointerdown = e => { const t = e.target.closest('[data-i]'); if (!t || this.G.keadaan !== 'main') return; e.preventDefault(); this.S.mulai(); if (this.P.sumber !== 'tikus') this.P.sumber = 'tikus'; this.tombol(+t.dataset.i, true); };
    const L = document.createElement('ol'); L.id = 'gulungan'; L.setAttribute('aria-label', 'Daftar jurus dan urutan segelnya'); L.innerHTML = JURUS.map(j => `<li style="--w:${j.warna}"><b>${j.nama}</b><span>${j.urut.map(s => `<i>${g(s)}</i>`).join('')}</span></li>`).join(''); $('antar').insertBefore(L, $('bilah')); this.barisEl = [...L.children];
    const R = document.createElement('div'); R.id = 'rangkai'; R.setAttribute('aria-live', 'polite'); $('antar').insertBefore(R, $('bilah')); this.rangkaiEl = R;
  }

  daftarHangat() { const h = this.P.tangan.kanan; return [5, 0, 1, 2, 3, 4].map(i => [() => { this.dingin = 0; this.siap = { j: JURUS[i], h, t: 0, isi: 1, cepat: false }; h.isi = 1; h.hadir = 1; }, () => this._lepas(h), i === 5 ? 0.7 : 2.6]); }

  // ------------------------------------------------------------------ alur permainan
  mulai(izin) { this.izin = izin; this.hitungan = {}; this.dingin = 0; this.bareng = 0; this.dipakai = new Set(); this.kosong(); this.barisEl.forEach((e, i) => e.classList.toggle('tutup', !!izin && !izin.includes(JURUS[i].id))); }
  boleh1(j) { return (!this.izin || this.izin.includes(j.id)) && (j.id !== 'bayangan' || this.dingin <= 0); }
  kosong() { this.urut = []; this.siap = null; this.tSegel = 0; this.P.tikus.tahan = null; for (const h of Object.values(this.P.tangan)) { h.isi = 0; } this._gambarRangkai(); }
  batal() { if (!this.urut.length && !this.siap) return; this.kosong(); for (const h of Object.values(this.P.tangan)) h.segel = null; this.S.main('batal'); }
  bersih() { this.S.diam(); this.hentikanAktif(); this.kosong(); for (const o of this.bola) o.visible = false; for (const k of this.kembar) { this.m.scene.remove(k.o); k.o.mt.dispose(); } this.kembar = []; this.nyalaApi = []; this.m.lensa = []; this.m.gelapMau = 0; for (const s of this.m.dunia.u.uSedot.value) s.w = 0; this.G.kunciHal = null; }
  lupaLatih() { this.kosong(); }
  tombol(i, turun) { if (!turun || i >= SEGEL.length || !this.boleh) return; const h = this.P.tangan.kanan, s = SEGEL[i].id; this.P.tikus.tahan = s; h.segel = s; h.sejak = 0; h.tunda = 0; this.tambahSegel(s, h); }
  tekan(turun) { if (!turun || !this.boleh) return; if (this.siap) return this._lepas(this.P.tangan.kanan); this.S.main('batal'); this.G.petunjuk(this.urut.length ? 'Segelnya belum lengkap' : 'Rangkai segelnya dulu, lihat daftar jurus di kiri', 2); }

  // cocokkan ekor rangkaian dengan awal jurus; bentuk yang mirip (silang dan dua) boleh saling menggantikan bila hanya itu yang cocok
  _cocok(u) { for (let n = Math.min(3, u.length); n > 0; n--) { const e = u.slice(-n), J = JURUS.filter(j => this.boleh1(j) && e.every((s, i) => j.urut[i] === s)); if (J.length) return { e, penuh: J.find(j => j.urut.length === n) || null }; } return { e: [], penuh: null }; }
  tambahSegel(s, h) {
    const akhir = this.urut[this.urut.length - 1]; if (this.urut.length && (s === akhir || (this.P.sumber !== 'tikus' && MIRIP[s] === akhir && this.siap))) return;
    let c = this._cocok([...this.urut, s]); if (MIRIP[s] && this.urut.length && c.e.length <= this.urut.length && this.P.sumber !== 'tikus') { const d = this._cocok([...this.urut, MIRIP[s]]); if (d.e.length > c.e.length) c = d; }
    if (!this.urut.length || c.e.length <= 1) this.tMulai = this.m.nyata; const i = NS[s]; this.S.main('segel', { i }); h.model.u.uKilap.value = 1; h.vUlur = 1.6; this._cap(h); this.tSegel = 0;
    const lama = this.urut.length; this.urut = c.e; this.siap = null; if (c.penuh) { const cepat = this.m.nyata - this.tMulai < (c.penuh.urut.length === 3 ? 2.1 : 1.2); this.siap = { j: c.penuh, h, t: 0, isi: cepat ? 1 : 0.5, cepat }; h.isi = this.siap.isi; h.warna.set(c.penuh.warna); this.S.main('jurusSiap'); this.m.getar(0.12); this.G.petunjuk(`${c.penuh.nama} siap: ${this.P.sumber === 'tikus' ? 'klik sasaran untuk melepas' : 'buka telapak ke arah sasaran'}`, 3); }
    else { h.warna.set(KERTAS); h.isi = 0.16 * this.urut.length; if (!c.e.length || (lama && c.e.length <= 1 && lama >= 2)) this.S.main('gagal'); } this._gambarRangkai();
  }
  _cap(h) { const o = cakram(this.m, 6, MERAH); o.renderOrder = 10; const cam = this.m.kamera, tpv = 1 + this.m._campur * 0.9; this.E.putar(o, 0.5, k => { o.u.k.value = k; o.position.copy(h.telapak); o.quaternion.copy(cam.quaternion).multiply(_q.setFromAxisAngle(_z, k * 1.4)); o.scale.setScalar((0.10 + 0.13 * (1 - Math.pow(1 - k, 3))) * tpv); }); this.E.percik(h.telapak, 7, 0.7, '#ffb37a', { ukuran: 0.007, umur: 0.35, grav: 0 }); }
  _gambarRangkai() {
    const g = s => this.G.game.gambar(s), n = this.siap ? this.siap.j.urut : this.urut; this.rangkaiEl.innerHTML = n.map((s, i) => `<i class="${this.siap ? 'jadi' : ''}" style="--p:${i}">${g(s)}</i>`).join('') + (this.siap ? `<b>${this.siap.j.nama}</b>` : ''); this.rangkaiEl.style.setProperty('--w', this.siap ? this.siap.j.warna : KERTAS); this.rangkaiEl.classList.toggle('ada', n.length > 0);
    this.barisEl.forEach((e, i) => { const j = JURUS[i], cocok = this.siap ? this.siap.j === j : this.urut.length && this.boleh1(j) && this.urut.every((s, k) => j.urut[k] === s); e.classList.toggle('jalan', !!cocok); e.classList.toggle('redup', (this.urut.length > 0 || !!this.siap) && !cocok); [...e.lastElementChild.children].forEach((x, k) => x.classList.toggle('sudah', !!cocok && (this.siap || k < this.urut.length))); });
    const lanjut = new Set(); if (!this.siap && this.urut.length) for (const j of JURUS) if (this.boleh1(j) && this.urut.every((s, k) => j.urut[k] === s)) lanjut.add(j.urut[this.urut.length]); this.tombolEl.forEach((e, i) => e.classList.toggle('berikut', lanjut.has(SEGEL[i].id)));
  }

  langkah(dt, dtN) {
    const { kanan, kiri } = this.P.tangan, boleh = this.boleh; this.dingin = Math.max(0, this.dingin - dt); if (!boleh && (this.urut.length || this.siap)) this.kosong();
    if (boleh && this.P.sumber !== 'tikus') for (const h of [kiri, kanan]) {
      if (h.segel && h.segel !== this.lalu[h.sisi]) this.tambahSegel(h.segel, h); this.lalu[h.sisi] = h.segel;
      this.buka[h.sisi] = h.ada && h.mentah === 'telapak' ? this.buka[h.sisi] + dtN : 0; if (this.siap && (h.lepas || (this.buka[h.sisi] > 0.13 && this.siap.t > 0.10))) { this.buka[h.sisi] = 0; this._lepas(h); }
    } else if (boleh && kanan.lepas && this.siap) this._lepas(kanan);
    this.tSegel += dtN; if (this.siap) { const s = this.siap; s.t += dtN; s.isi = Math.min(1, s.isi + dtN / 1.8); s.h.isi = s.isi; if (s.t > 9) { this.G.petunjuk('Tenaganya padam. Ulangi segelnya.', 2); this.batal(); } } else if (this.urut.length && this.tSegel > 6) this.kosong(); if (!this.siap && !this.urut.length) for (const h of [kanan, kiri]) h.isi = Math.max(0, h.isi - dtN * 4);
    this._bola(this.siap, dtN); const u = this.utama(); this.G.kunciHal = boleh && (u.ada || this.P.sumber === 'tikus') ? this.sasaran(u).b : null; this.jalankanAktif(dt); this._kembar(dt); this._bara(dt); this.S.setGemuruh(this.gemuruh || 0); this.gemuruh = Math.max(0, (this.gemuruh || 0) - dtN * 1.5);
    this.tombolEl.forEach((e, i) => e.classList.toggle('nyala', boleh && (kanan.segel === SEGEL[i].id || kiri.segel === SEGEL[i].id))); const d = this.barisEl[5]; d.classList.toggle('tunggu', this.dingin > 0); d.style.setProperty('--d', this.dingin / 12);
  }
  // bola tenaga di telapak saat jurus siap
  _bola(s, dtN) {
    for (const h of Object.values(this.P.tangan)) this.S.setIsi(h.sisi, s && s.h === h ? 0.2 + s.isi * 0.6 : 0, s ? s.j.dasar : 60, s ? s.j.desis : 0); this.bola.forEach((o, i) => { o.visible = !!s && JURUS[i] === s.j && s.h.hadir > 0.3; }); if (!s) return;
    const o = this.bola[JURUS.indexOf(s.j)], cam = this.m.kamera, tpv = 1 + this.m._campur * 0.8, m = Math.min(1, s.t * 5), p = o.position.copy(s.h.telapak).add(_v.set(0, 0.115 * tpv, -0.03).applyQuaternion(cam.quaternion)); o.quaternion.copy(cam.quaternion); o.scale.setScalar((0.07 + 0.075 * s.isi) * tpv * (1 + (1 - m) * 1.4) * (1 + Math.sin(this.m.nyata * 21) * 0.03)); o.u.uA.value = m;
    if (Math.random() < 34 * dtN) this.E.serap(p, 1, 0.24, s.j.id === 'bayangan' ? '#8a6cf0' : s.j.warna, { ukuran: 0.005, umur: 0.5, ekor: 1.4 }); if (s.j.id === 'petir' && Math.random() < 9 * dtN) this.S.main('kicau'); if (s.isi > 0.9) this.m.getar(0.10);
  }

  // ------------------------------------------------------------------ pelepasan
  _lepas(h) {
    const s = this.siap; if (!s) return; const j = s.j, T = this.sasaran(h), asal = h.telapak.clone(), sebab = { n: 0, id: j.id }; this.hitungan[j.id] = (this.hitungan[j.id] || 0) + 1; this.dipakai.add(j.id); if (j.id !== 'bayangan' && this.kembar.length) this.bareng++; h.segelLepas = h.segel || 'telapak'; h.segel = null; h.vUlur = 7; h.tunda = 0.3; h.model.u.uKilap.value = 1; this.lalu.kanan = this.lalu.kiri = null; this.kosong(); h.isi = s.isi;
    this.G._tP = 0.01;   // petunjuk 'siap' langsung hilang begitu dilepas
    this.S.ucap(j.nama); this.G.spanduk(j.nama, s.cepat ? 'segel kilat, tenaga penuh' : j.arti, j.warna); if (s.cepat) this.G.skor += 150; this.m.fovDorong = 7; this.m.getar(0.3); this['_' + j.id]({ asal, T, isi: s.isi, sebab, h, kali: 1 });
    if (j.id !== 'bayangan') this.kembar.forEach((k, i) => { if (k.pergi) return; this.tambahAktif({ langkah: (dt, t) => { if (t < 0.22 + i * 0.17) return; if (k.pergi || !this.boleh) return false; const B = this.K.bangunan.filter(b => !b.runtuh && !b.lindungi && b !== T.b).sort((a, b) => Math.hypot(a.x - k.o.position.x * 3, a.z - T.p.z) - Math.hypot(b.x - k.o.position.x * 3, b.z - T.p.z)); const b = B[i % Math.max(1, Math.min(B.length, this.kembar.length))], a = k.o.position.clone().add(V(0, 1.5, -0.6)); k.tinju = 1; const p = b ? V(b.pusat.x, Math.min(b.pusat.y, tinggi(b.x, b.z) + b.tinggi * 0.4), b.pusat.z + b.jari * 0.35) : V(T.p.x + (i - 1) * 9, T.p.y, T.p.z); const ar = V().subVectors(p, a).normalize(); k.o.rotation.y = Math.atan2(-ar.x, -ar.z); this['_' + j.id]({ asal: a, T: { b, p, arah: ar }, isi: s.isi * 0.55, sebab, h: null, kali: 0.62 }); return false; } }); });
  }

  // ---- API: semburan yang bisa disapukan
  _api({ asal, T, isi, sebab, h, kali }) {
    const E = this.E, m = this.m, K = this.K, lama = (0.9 + isi * 1.0) * (h ? 1 : 0.6), laju = 66, tuju = T.p.clone(), src = asal.clone(), d = V(), wr = new THREE.Color('#e8450a'); const o = lidah(m); o.visible = false; m.scene.add(o); let jeda = 0, kena = 0, jr = src.distanceTo(tuju); this.S.main('api');
    this.tambahAktif({ langkah: (dt, t) => {
      if (h && t < lama) { const q = this.sasaran(h); tuju.lerp(q.p, 1 - Math.exp(-dt * 6)); src.copy(h.telapak); } d.subVectors(tuju, src); jr = d.length() || 1; d.multiplyScalar(1 / jr); const sampai = jr / laju; o.visible = true; o.position.copy(src); o.quaternion.setFromUnitVectors(_y, d); o.u.L.value = jr; o.u.R.value = (1.7 + isi * 2.1) * (0.5 + jr / 60) * (h ? 1 : 0.55); o.u.depan.value = Math.min(1, t / sampai); o.u.ekor.value = jepit((t - lama) / sampai, 0, 1);
      if (t < lama && dt > 0) { this.gemuruh = 0.9; m.getar(0.26); for (let i = 0, n = Math.ceil((h ? 3 : 1) * E.kali); i < n; i++) { const sb = 0.05 + isi * 0.035, v = d.clone().add(V(rnd(-sb, sb), rnd(-sb, sb) * 0.7, rnd(-sb, sb))).multiplyScalar(laju * rnd(0.82, 1.1)); const mj = rnd(0.25, 0.6); E.asap.tambah(src.clone().addScaledVector(d, jr * mj).add(V(rnd(-1, 1), rnd(-0.6, 1), rnd(-1, 1)).multiplyScalar(jr * mj * 0.05)), v, Math.min(1.2, sampai * (1.1 - mj) + 0.10) * rnd(0.85, 1.1), 0.5, (1.5 + isi * 2.4) * rnd(0.6, 1.25) * Math.min(1.4, 0.4 + jr / 45), 3, wr, 0.95, 0.12, -1.2, rnd(0, 6.28), rnd(-1, 1), E.t); } if (h) E.percik(src.clone().addScaledVector(d, jr * rnd(0.15, 0.8)), 2, 9, '#ffb04a', { ukuran: 0.09, umur: 0.7, arah: d, kerucut: 0.9, grav: -2 }); if (h && Math.random() < 0.3) E.sinarKilat(src.clone().addScaledVector(d, jr * 0.5), '#ff9a4a', 200, 0.3); }
      if (t > sampai && t < lama + sampai) { jeda -= dt; if (jeda <= 0) { jeda = h ? 0.15 : 0.26; const p = tuju.clone().add(V(rnd(-1, 1), rnd(-0.5, 1), rnd(-1, 1)).multiplyScalar(1.6 + isi * 1.6)); p.y = Math.max(p.y, tinggi(p.x, p.z) + 0.6); K.ledak(p, (1.9 + isi * 2.0) * kali, 9 + isi * 5, { hangus: 1, sebab, arah: d, angkat: 0.45 }); E.bolaApi(p, (2.2 + isi * 2.4) * kali, '#ffb45a', '#f04a0c', 0.75); E.gumpalApi(p, 6, 2.6, '#f0480c', { ukuran: 4.2, laju: 8, umur: 1.3, atas: 0.9 }); m.dunia.bakar(p.x, p.z, 2.6 + isi * 2, 1, 1); if (kena++ % 2 === 0) this.S.ledak(0.35, jr); m.getar(0.36); if (Math.random() < 0.6) this.nyalaApi.push({ p: V(p.x, tinggi(p.x, p.z) + 0.3, p.z), t: rnd(3, 5.5) }); } }
      if (t < lama + sampai) return; const s = (0.55 + isi * 0.75) * kali; E.ledakan(tuju, s, '#ffe9a8', '#ff5a12', { asapGelap: '#3a3230' }); K.ledak(tuju, 2.6 + isi * 5.2 * kali, 15 + isi * 10, { hangus: 1, sebab, arah: V(d.x, 0.1, d.z).normalize() }); this.S.ledak(0.7 + isi * 1.1 * kali, jr); m.getar(0.5 + isi * 0.5); if (isi > 0.8 && h) { m.benturan(1, '#ffdcb0'); m.lambat(0.2, 0.28); E.layarKilat(0.35, '#ffe6c0'); m.garis = 0.8; } for (let i = 0; i < (h ? 4 : 1); i++) { const a = rnd(0, 6.28), r = rnd(2, 6); const x = tuju.x + Math.cos(a) * r, z = tuju.z + Math.sin(a) * r; this.nyalaApi.push({ p: V(x, tinggi(x, z) + 0.3, z), t: rnd(3, 6) }); } return false;
    }, selesai: () => { m.scene.remove(o); o.geometry.dispose(); o.material.dispose(); } });
  }
  _bara(dt) { const E = this.E; if (this.nyalaApi.length > 26) this.nyalaApi.splice(0, this.nyalaApi.length - 26); for (const n of [...this.nyalaApi]) { n.t -= dt; if (n.t <= 0) { this.nyalaApi.splice(this.nyalaApi.indexOf(n), 1); continue; } if (Math.random() < dt * 5) E.gumpalApi(n.p, 1, 0.8, '#ff6a1a', { ukuran: 1.9 * Math.min(1, n.t), laju: 1.2, umur: 0.9, atas: 2.4 }); if (Math.random() < dt * 2) E.bara(n.p, 1, 1, '#ffb45a', { ukuran: 0.10, umur: 1.8, naik: 3 }); } }

  // ---- PETIR: awan gelap, tiga hantaman, lalu merambat ke bangunan terdekat
  _petir({ T, isi, sebab, h, kali }) {
    const E = this.E, m = this.m, K = this.K, p = T.p.clone(), n = h ? 1 + Math.round(isi * 2) : 1, awan = p.y + 27; if (h) m.gelapMau = 0.6; E.debu(V(p.x, awan + 3, p.z), h ? 34 : 9, h ? 25 : 10, '#39404e', { ukuran: h ? 17 : 10, umur: 2.6, laju: 3, atas: 0.1, alfa: 0.9 }); E.cincinTanah(p, 9 * kali, '#ffe25a', 0.55, 0.12, 1.4); let i = 0, tik = 0;
    this.tambahAktif({ langkah: (dt, t) => {
      tik -= dt; if (t < 0.55 && tik <= 0) { tik = 0.09; this.S.main('kicau'); const a = V(p.x + rnd(-16, 16), awan + rnd(-3, 3), p.z + rnd(-10, 10)); kilatan(m, a, a.clone().add(V(rnd(-13, 13), rnd(-5, 2), rnd(-8, 8))), { lebar: 0.16, lama: 0.16, cabang: 2 }); kilatan(m, V(p.x + rnd(-4, 4), p.y + rnd(5, 11), p.z), p, { lebar: 0.07, lama: 0.14, cabang: 2 }); }
      if (i < n && t > 0.55 + i * 0.27) {
        const q = i === 0 ? p : p.clone().add(V(rnd(-1, 1) * 5, rnd(-1, 2), rnd(-1, 1) * 4)), a = V(q.x + rnd(-12, 12), awan, q.z + rnd(-8, 8)), y = tinggi(q.x, q.z), R = (3.0 + isi * 3.6) * kali * (i ? 0.75 : 1); kilatan(m, a, q, { lebar: (0.75 + isi * 0.75) * (h ? 1 : 0.6), lama: 0.42, cabang: h ? 7 : 3 }); if (h) kilatan(m, a, q, { lebar: 0.28, lama: 0.3, cabang: 3, goyang: 0.24 }); this.S.main('petir'); this.S.ledak(0.8 + isi * 0.7 * kali, 40); if (i === 0 && h) { m.benturan(1, '#fff3b8'); m.lambat(0.2, 0.22); } E.layarKilat(h ? 0.42 : 0.12, '#fffbe2'); E.sinarKilat(q.clone().setY(q.y + 4), '#fff0a0', 900 * kali, 0.45);
        K.ledak(q, R, 17 + isi * 9, { hangus: 1, sebab, angkat: 0.75 }); K.ledak(V(q.x, y + 2, q.z), R * 0.8, 14, { hangus: 1, sebab }); E.percik(q, 90 * kali, 30, '#ffe25a', { ukuran: 0.17, umur: 0.8, atas: 0.3 }); E.percik(q, 40 * kali, 18, '#ffffff', { ukuran: 0.13, umur: 0.5, terang: 4 }); E.kubah(q, R * 2.4, '#fff2a8', 0.4, 2); E.cincinTanah(q, R * 3.2, '#ffd83a', 0.8); E.debu(V(q.x, y + 0.4, q.z), 14 * kali, 3, '#9a8b6c', { ukuran: 4.4, laju: 13, atas: 0.3 }); E.serpihan(q, 26 * kali, 14, '#8a7a62', 0.24); m.dunia.bakar(q.x, q.z, R * 0.9, 1, 1); m.dunia.kejut(q.x, q.z, 1.1, 40, 44); E.bengkok(q, R * 3, 0.9, 0.5); m.getar(0.95 * (h ? 1 : 0.5));
        if (i === 0) { const L = K.bangunan.filter(b => !b.runtuh && !b.lindungi && b !== T.b && b.pusat.distanceTo(q) < 34).sort((a, b) => a.pusat.distanceTo(q) - b.pusat.distanceTo(q)).slice(0, h ? 1 + Math.round(isi) : 0); let dari = q.clone(); L.forEach((b, k) => { const ke = b.pusat.clone(), d0 = dari; dari = ke; this.tambahAktif({ langkah: (dt2, t2) => { if (t2 < 0.10 + k * 0.13) return; kilatan(m, d0, ke, { lebar: 0.42, lama: 0.4, cabang: 5, goyang: 0.2 }); K.ledak(ke, 2.4 + isi * 2.6, 15, { hangus: 1, sebab, angkat: 0.6 }); E.percik(ke, 50, 20, '#ffe25a', { ukuran: 0.14, umur: 0.7 }); E.cahaya(ke, 7, '#fff0a0', 0.3, 2.4); this.S.main('petir'); m.getar(0.5); return false; } }); }); } i++;
      }
      if (t > 1.1 + n * 0.27) { if (h) m.gelapMau = 0; return false; }
    }, selesai: () => { if (h) m.gelapMau = 0; } });
  }

  // ---- ANGIN: bilah lebar yang memotong bangunan; bagian atas meluncur jatuh
  _angin({ asal, T, isi, sebab, h, kali }) {
    const E = this.E, m = this.m, K = this.K, y0 = tinggi(T.p.x, T.p.z), bl = h ? (isi > 0.8 ? 2 : 1) : 1; this.S.main('angin'); m.garis = 0.6;
    for (let q = 0; q < bl; q++) {
      const ting = T.b ? T.b.tinggi : 6, tj = V(T.p.x, (T.b ? T.b.pos.y : y0) + ting * (q ? 0.55 : 0.26) + 0.6, T.p.z), d = V().subVectors(tj, asal).normalize(), miring = (q ? -1 : 1) * rnd(0.10, 0.26), n = V(0, 1, 0).addScaledVector(d, -d.y).normalize().applyAxisAngle(d, miring), X = V().crossVectors(d, n).normalize(), W = (8 + isi * 10) * kali, o = sabit(m), kena = new Set(), pos = V(), lalu = asal.clone(); const Yg = d.clone().multiplyScalar(0.50).addScaledVector(n, -0.866), Zg = V().crossVectors(X, Yg); o.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(X, Yg, Zg)); o.visible = false; m.scene.add(o); let s = 0, jejak = 0;
      this.tambahAktif({ langkah: (dt, t) => {
        const u = t - q * 0.20; if (u < 0) return; o.visible = true; s += dt * (30 + 74 * Math.min(1, u * 3)); pos.copy(asal).addScaledVector(d, s); const w = W * jepit(0.10 + s / 26, 0, 1); const tg = w * 0.42; o.position.copy(pos).addScaledVector(Yg, -tg * 0.80); o.scale.set(w, tg, 1); o.u.uA.value = Math.min(1, (165 - s) / 25);
        for (const b of K.bangunan) { if (kena.has(b)) continue; const r = _v.subVectors(b.pusat, pos), a = r.dot(d), l = Math.abs(r.dot(X)); if (a > 0.6 || a < -9) continue; if (l > w + b.jari * 0.35) continue; const tt = V(b.pusat.x, 0, b.pusat.z); tt.y = pos.y - (n.x * (tt.x - pos.x) + n.z * (tt.z - pos.z)) / n.y; const rel = (tt.y - b.pos.y) / b.tinggi; if (rel > 1.05) continue; kena.add(b); if (rel < 0.10) tt.y = b.pos.y + b.tinggi * 0.14; const nb = K.tebas(b, tt, n, d, sebab); if (nb) { b.sebab = sebab; this.S.main('tebas'); this.S.main('hempas'); E.percik(tt, 46, 24, '#dffff2', { ukuran: 0.13, umur: 0.5, arah: d, kerucut: 0.8 }); E.serpihan(tt, 22, 11, '#b9a98a', 0.22, { arah: d, sebar: b.jari * 0.6 }); E.debu(tt, 9, b.jari * 0.7, '#d9d2bd', { ukuran: 3.2, laju: 7, atas: 0.2, umur: 1.8 }); E.cahaya(tt, 9, '#d8fff0', 0.22, 1.8); K.ledak(tt, 1.5 + isi * 0.8, 10, { sebab, arah: d, angkat: 0.1 }); m.getar(0.5); if (h && kena.size === 1) { m.benturan(1, '#dcfff2'); m.lambat(0.12, 0.22); } } }
        for (const p of [...K.puing]) { if (p.mati || p.umur < 0.05) continue; const r = _v.subVectors(p.pos, pos), a = r.dot(d); if (Math.abs(a) > 3.5 || Math.abs(r.dot(X)) > w || Math.abs(r.dot(n)) > 1.6 + p.jari) continue; if (p.isi.length > 2) { K._pecah(p, 1); continue; } const v = p.rb.linvel(); p.rb.setLinvel({ x: v.x * 0.5 + d.x * 24, y: v.y * 0.5 + 6, z: v.z * 0.5 + d.z * 24 }, true); p.tahan = 0.2; p.sebab = sebab; }
        jejak += dt; if (jejak > 0.05) { jejak = 0; const y = tinggi(pos.x, pos.z); m.dunia.kejut(pos.x, pos.z, 0.5, 30, 18); if (pos.y - y < 9) { m.dunia.bakar(pos.x, pos.z, w * 0.35, 0, 0.9); E.debu(V(pos.x, y + 0.3, pos.z), 2, w * 0.7, '#dfe6c8', { ukuran: 1.4, laju: 6, atas: 0.4, umur: 0.7, alfa: 0.28 }); } E.percik(pos.clone().addScaledVector(X, rnd(-w, w)), 3, 8, '#eafff6', { ukuran: 0.09, umur: 0.5, grav: 0 }); } lalu.copy(pos); return s < 165;
      }, selesai: () => { m.scene.remove(o); o.geometry.dispose(); o.material.dispose(); } });
    }
  }

  // ---- AIR: ombak setinggi rumah menyapu dari depan pemain ke arah bidikan
  _air({ asal, T, isi, sebab, h, kali }) {
    const E = this.E, m = this.m, K = this.K, d = V(T.p.x - asal.x, 0, T.p.z - asal.z).normalize(), X = V(-d.z, 0, d.x), W = (12 + isi * 11) * kali, H = (5.2 + isi * 5.2) * (h ? 1 : 0.66), o = ombak(m); o.u.H.value = H; o.u.W.value = W; o.rotation.y = Math.atan2(d.x, d.z); m.scene.add(o); const jauh = Math.max(62, Math.hypot(T.p.x - asal.x, T.p.z - asal.z) + 26); let s = h ? 9 : 4, tr = 0, jeda = 0, habis = false; const pos = V(); this.S.main('air');
    this.tambahAktif({ langkah: (dt, t) => {
      if (dt <= 0) return; if (!habis) tr = Math.min(1, tr + dt * 2.6); else { tr -= dt * 2.4; if (tr <= 0) return false; } const v = (17 + 17 * Math.min(1, t * 1.2)) * (habis ? 0.45 : 1); s += v * dt; pos.set(asal.x + d.x * s, 0, asal.z + d.z * s); pos.y = tinggi(pos.x, pos.z) - 0.6; o.position.copy(pos); o.u.tr.value = tr; if (s > jauh && !habis) { habis = true; E.debu(pos.clone().setY(pos.y + 1), 30 * kali, W * 0.8, '#eef6f6', { ukuran: 6, laju: 9, atas: 0.7, umur: 2.4 }); this.S.main('hempas'); }
      const np = h ? 3 : 1; for (let i = 0; i < np; i++) { const u = rnd(-1, 1), q = pos.clone().addScaledVector(X, u * W * 0.95).addScaledVector(d, H * 0.5); q.y = pos.y + H * tr * (0.35 + 0.65 * (1 - Math.pow(Math.abs(u), 3))); E.asap.tambah(q, V(d.x * v * 0.75 + rnd(-2, 2), rnd(1, 5), d.z * v * 0.75 + rnd(-2, 2)), rnd(0.5, 1.1), 0.5, rnd(1.2, 2.8), 2, _putih, 0.85, 0.6, 7, rnd(0, 6), rnd(-1, 1), E.t); if (i === 0) E.serpihan(q, 1, 5, '#dff2fa', 0.16, { arah: d }); } this.gemuruh = 1.0; m.getar(0.30 * (h ? 1 : 0.4)); if (Math.random() < dt * 10) { m.dunia.kejut(pos.x, pos.z, 0.7, 30, W * 1.4); m.dunia.bakar(pos.x + X.x * rnd(-0.7, 0.7) * W, pos.z + X.z * rnd(-0.7, 0.7) * W, 6, 0, 1); }
      for (const p of K.puing) { if (p.mati) continue; const r = _v.subVectors(p.pos, pos), a = r.dot(d); if (a < -5 || a > 2.5 || Math.abs(r.dot(X)) > W || r.y > H * 0.9) continue; const w = p.rb.linvel(); p.rb.setLinvel({ x: w.x + (d.x * v * 1.1 - w.x) * 0.3, y: Math.max(w.y, 2 + H * 0.35 * Math.random()), z: w.z + (d.z * v * 1.1 - w.z) * 0.3 }, true); p.diam = 0; p.tahan = 0.15; p.sebab = sebab; }
      jeda -= dt; if (jeda <= 0) { jeda = 0.10; for (const b of [...K.bangunan]) { if (b.berdiri <= 0) continue; const r = _v.subVectors(b.pusat, pos).setY(0), a = r.dot(d), l = r.dot(X); if (a > b.jari * 0.9 + 1.5 || a < -b.jari * 1.1 - 3 || Math.abs(l) > W + b.jari * 0.4) continue; const q = V(b.pusat.x - d.x * a, b.pos.y + H * rnd(0.12, 0.55), b.pusat.z - d.z * a).addScaledVector(X, rnd(-0.6, 0.6) * b.jari); const n = K.ledak(q, (2.3 + isi * 2.3) * (h ? 1 : 0.8), 12 + isi * 6, { sebab, arah: d, angkat: 0.12 }); if (n) { E.debu(q, 5, 2, '#eaf5f6', { ukuran: 3.6, laju: 11, atas: 0.7, umur: 1.5 }); E.percik(q, 14, 14, '#cfeeff', { ukuran: 0.12, umur: 0.6, atas: 0.4 }); m.getar(0.45); this.S.main('hantam', { vol: 0.7 }); } } }
    }, selesai: () => { m.scene.remove(o); o.geometry.dispose(); o.material.dispose(); } });
  }

  // ---- TANAH: barisan batu runcing menjalar, lalu tinju raksasa menghantam dari bawah
  _tanah({ asal, T, isi, sebab, h, kali }) {
    const E = this.E, m = this.m, K = this.K, d = V(T.p.x - asal.x, 0, T.p.z - asal.z), jr = d.length(); d.normalize(); const X = V(-d.z, 0, d.x), tb = 0.12 + jr / 95, sk = (0.80 + isi * 0.62) * kali; let s = h ? 9 : 3, pukul = false, kedua = false, akhir = 0; this.S.main('tanah');
    const tancap = (x, z, hh, tahan) => { const o = dudaBatu(m, hh), y = tinggi(x, z); o.position.set(x, y - hh, z); o.rotation.set(rnd(-0.28, 0.28) - d.z * 0.2, rnd(0, 6), rnd(-0.28, 0.28) + d.x * 0.2); E.putar(o, tahan, k => { const a = Math.min(1, k * tahan / 0.13), n = a < 1 ? 1 - Math.pow(1 - a, 3) : 1; o.position.y = y - hh * (1 - n) - hh * Math.max(0, (k - 0.72) / 0.28); }); E.debu(V(x, y + 0.3, z), 3, 1, '#b39a6e', { ukuran: 2.4, laju: 6, atas: 0.8, umur: 1.6 }); E.serpihan(V(x, y + 0.5, z), 5, 8, '#8a6a48', 0.2); m.dunia.bakar(x, z, 1.7, 0.4, 1); };
    this.tambahAktif({ langkah: (dt, t) => {
      while (s < Math.min(jr - 5 * sk, t * 95)) { const l = rnd(-1.2, 1.2); tancap(asal.x + d.x * s + X.x * l, asal.z + d.z * s + X.z * l, rnd(1.4, 2.8) * (0.7 + isi * 0.5) * jepit(s / 20, 0.35, 1.2), rnd(1.4, 2.0)); s += h ? 2.6 : 4.4; m.getar(0.3); this.gemuruh = 1; }
      if (!pukul && t > tb) {
        pukul = true; const x = T.b ? T.b.pusat.x : T.p.x, z = T.b ? T.b.pusat.z : T.p.z, y = tinggi(x, z), o = tinjuBatu(m), L = 3.0, TG = 19 * sk; o.scale.setScalar(sk); o.rotation.y = rnd(-0.4, 0.4); E.putar(o, L, k => { const u = k * L, a = Math.min(1, u / 0.17); const n = a < 1 ? 1 - Math.pow(1 - a, 2) : 1 + 0.10 * Math.exp(-(u - 0.17) * 9) * Math.cos((u - 0.17) * 26); const tr = Math.max(0, (u - 2.1) / 0.9); o.position.set(x + Math.sin(u * 70) * 0.05 * (tr > 0 ? 3 : 0), y - TG * (1 - n) - TG * tr * tr, z); if (tr > 0 && Math.random() < 0.5) E.debu(V(x, y + 0.4, z), 1, 4 * sk, '#b39a6e', { ukuran: 3, laju: 5, atas: 0.5, umur: 1.6 }); });
        const p = V(x, y + 2.5 * sk, z), R = (3.6 + isi * 3.4) * kali; K.ledak(p, R, 19 + isi * 9, { sebab, angkat: 1.6 }); this.S.ledak(1.1 + isi * 0.6 * kali, jr); this.S.main('hempas'); for (let i = 0; i < 9; i++) { const a = i / 9 * 6.283 + rnd(-0.2, 0.2), r = rnd(4.4, 6.4) * sk; tancap(x + Math.cos(a) * r, z + Math.sin(a) * r, rnd(2, 4.2) * sk, rnd(2.2, 3)); } E.debu(V(x, y + 0.5, z), 30 * kali, 5 * sk, '#b79d70', { ukuran: 5.5, laju: 17, atas: 0.35, umur: 3.4 }); E.debu(V(x, y + 6, z), 10 * kali, 3, '#a38a62', { ukuran: 5, laju: 5, atas: 1.8, umur: 3 }); E.serpihan(V(x, y + 2, z), 70 * kali, 21, '#8a6a48', 0.36, { atas: 1.3 }); E.cincinTanah(p, 26 * sk, '#ffcf8a', 0.9); E.percik(V(x, y + 1, z), 60 * kali, 22, '#ffb45a', { ukuran: 0.14, umur: 0.9, atas: 0.7 }); m.dunia.bakar(x, z, 7 * sk, 0.8, 1); m.dunia.kejut(x, z, 1.7, 44, 80); E.bengkok(V(x, y + 6, z), 22 * sk, 1.1, 0.6); E.sinarKilat(V(x, y + 3, z), '#ffd29a', 500, 0.5); m.getar(1.25 * (h ? 1 : 0.5)); if (h) { m.benturan(1, '#ffe8c4'); m.lambat(0.18, 0.34); m.garis = 0.8; } akhir = t;
      }
      if (pukul && !kedua && t > akhir + 0.09) { kedua = true; const x = T.b ? T.b.pusat.x : T.p.x, z = T.b ? T.b.pusat.z : T.p.z, y = tinggi(x, z); K.ledak(V(x, y + 11 * sk, z), (3.4 + isi * 3.0) * kali, 20 + isi * 8, { sebab, angkat: 1.4 }); return false; }
    } });
  }

  // ---- BAYANGAN: kembar tinta yang menirukan jurus berikutnya
  _bayangan({ isi }) {
    const n = isi > 0.85 ? 4 : 2, m = this.m; this.S.main('bayangan'); this.dingin = 12; for (const k of this.kembar) k.sisa = 0; const T = [[-3.3, -6.4], [3.6, -6.4], [-7.4, -9.4], [7.8, -9.4]].slice(0, n), yw = m.sudut.yaw;
    T.forEach(([x, z], i) => { const px = m.pihak.x + x * Math.cos(yw) + z * Math.sin(yw), pz = m.pihak.z - x * Math.sin(yw) + z * Math.cos(yw), o = kembaran(m, this.P.badan); o.position.set(px, tinggi(px, pz) - 0.02, pz); o.rotation.y = yw; o.visible = false; m.scene.add(o); this.kembar.push({ o, sisa: 14, t: -i * 0.10, tinju: 0, i, muncul: false }); }); m.getar(0.3);
  }
  _asap(k) { const p = k.o.position; this.E.debu(V(p.x, p.y + 0.9, p.z), 12, 0.7, '#f2eee6', { ukuran: 1.7, laju: 3.4, atas: 0.7, umur: 1.1, alfa: 0.9 }); this.E.debu(V(p.x, p.y + 0.6, p.z), 6, 0.5, '#4b4266', { ukuran: 1.3, laju: 2.4, atas: 0.9, umur: 1.3, alfa: 0.8 }); }
  _kembar(dt) {
    for (const k of [...this.kembar]) {
      k.t += dt; if (k.t < 0) continue; if (!k.muncul) { k.muncul = true; k.o.visible = true; this._asap(k); this.m.dunia.kejut(k.o.position.x, k.o.position.z, 0.7, 14, 8); } k.sisa -= dt; k.tinju = Math.max(0, k.tinju - dt * 1.5); const u = k.o.u; u.k.value = k.pergi ? (k.pergi += dt * 1.6) : Math.max(0, 1 - k.t * 3.5);
      const s = Math.sin(k.t * 2 + k.i), tj = k.tinju > 0 ? Math.sin(Math.min(1, (1 - k.tinju) * 5) * 1.571) * Math.min(1, k.tinju * 3) : 0; k.o.lengan.forEach((L, i) => { const x = i ? 1 : -1; L.rotation.set(-(1.15 + s * 0.05) - tj * 0.45 * -1 + tj * 0.0, 0, -x * (0.42 - tj * 0.36)); }); k.o.position.y = tinggi(k.o.position.x, k.o.position.z) - 0.02 - tj * 0.05; if (k.sisa <= 0 && !k.pergi) { k.pergi = 0.01; this._asap(k); } if (k.pergi > 1) { this.m.scene.remove(k.o); k.o.mt.dispose(); this.kembar.splice(this.kembar.indexOf(k), 1); }
    }
  }

  // layar menu: tangan memperagakan rangkaian segel
  demo(dt, dtN, keadaan) {
    const P = this.P, K = P.tikus; P.sembunyiKiri = keadaan === 'menu' && P.sumber !== 'kamera'; this.S.setIsi('kanan', 0); this.S.setIsi('kiri', 0); this.S.setGemuruh(0); if (keadaan !== 'menu') { K.tahan = null; return; } if (P.sumber === 'kamera') { this._bola(null, dtN); return; }
    this._dm = (this._dm || 0) + dtN; const L = [0, 2, 1, 3, 4], lama = 4.2, i = L[Math.floor(this._dm / lama) % L.length], j = JURUS[i], t = this._dm % lama, h = P.tangan.kanan, n = Math.floor(t / 0.62); K.x = 0.66 + Math.sin(this._dm * 0.7) * 0.04; K.y = 0.42 + Math.sin(this._dm * 0.9) * 0.04; if (t < 3.4) { K.tahan = j.urut[Math.min(n, j.urut.length - 1)]; if (this._dn !== i * 10 + n && n < j.urut.length) { this._dn = i * 10 + n; h.warna.set(MERAH); this._cap(h); } } else { K.tahan = null; h.segel = null; }
    const jadi = n >= j.urut.length && t < 3.4; if (jadi) h.warna.set(j.warna); h.isi += ((jadi ? 0.8 : 0) - h.isi) * (1 - Math.exp(-dtN * 6)); this._bola(jadi ? { j, h, t: t - j.urut.length * 0.62, isi: 0.8 } : null, dtN); this.S.setIsi('kanan', 0);
  }
}
const _v = V(), _y = V(0, 1, 0), _q = new THREE.Quaternion(), _z = V(0, 0, 1), _putih = new THREE.Color('#f4fbfb');
