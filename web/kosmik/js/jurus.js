// Kendali TANGAN KOSMIK: segel mengisi tenaga, wujudnya muncul di ujung jari, dan dorongan melepaskannya. Akibat tiap jurus ada di jurus_gojo.js dan jurus_baru.js, tulisannya di tulisan.js.
import { V, jepit, tinggi, THREE } from 'jurus/permainan.js';
import { Partikel, DERAU3 } from 'jurus/efek.js';
import { Kendali } from 'jurus/kendali.js';
import { BERDUA } from 'jurus/pemain.js';
import { JURUS, MANTRA, NO, rnd, AO, AKA, UNGU, HAMPA, EMAS, SAKURA, cakram, VERT_KELOPAK, FRAG_KELOPAK } from './wujud.js';
import { GOJO } from './jurus_gojo.js';
import { BARU } from './jurus_baru.js';
import { Kaca } from './pecah.js';
import { Tulisan } from './tulisan.js';

const JEDA_METEOR = 6;

export class Kosmik extends Kendali {
  constructor(G) {
    super(G); this.tulisan = new Tulisan(this); this.kaca = new Kaca(this.m); this.pilih = NO.aka; this.daya = 1; this.dingin = this.dinginMeteor = 0; this.wil = null; this.nyata = []; this.dongak = this.dongakMau = 0;
    this.muatan = {}; for (const s of ['kanan', 'kiri']) { const a = {}; JURUS.forEach((j, i) => { const o = cakram(this.m, i, j.warna); o.visible = false; this.m.scene.add(o); a[j.id] = o; }); const orb = [cakram(this.m, NO.ao, AO), cakram(this.m, NO.aka, AKA)]; orb.forEach(o => { o.visible = false; this.m.scene.add(o); }); this.muatan[s] = { ...a, orb }; }
    this.E.u.uSorot.value = 1; this.K.lunak = 0.72; this._kubahEmas(); this._bilah(); this.P.izinLepas = h => { const j = JURUS.find(q => q.segel === h.segel); return !j || !!this.gabung || h.isi >= Math.max(j.min, this.P.batasIsi); }; this.P.batasIsi = 0.5; this.P.cubitMudah = true; this.P.betah = h => h.gores?.mulai ? 0.4 : h.gores && h.segel === 'dua' ? 0.22 : 0;   // lewat kamera: jurus baru bisa lepas setelah lingkarannya terisi setengah; selagi garis digambar, salah baca sebentar tidak membatalkannya
  }
  siapkan() { return this.tulisan.siapkan(JURUS); }
  // jurus yang memakai waktu nyata: tetap berjalan walau dunianya melambat. { langkah(dtN, umur) -> false bila selesai, selesai(dibatalkan) }
  tambahNyata(a) { a.umur = 0; this.nyata.push(a); return a; }
  hentikanAktif() { super.hentikanAktif(); for (const a of this.nyata) a.selesai?.(true); this.nyata = []; this.tulisan.bersih(); }
  // garis Ratio yang digambar dengan tetikus tidak boleh ikut memutar pandangan
  get diamPandang() { return this.P.tangan.kanan.segel === 'dua'; }
  // kubah garis cahaya di sekeliling pemain, dan kelopak yang mengitarinya
  _kubahEmas() {
    const E = this.E; this.kelopak = new Partikel(1800, FRAG_KELOPAK, THREE.NormalBlending, { uT: E.u.uT }, 8, VERT_KELOPAK); this.m.scene.add(this.kelopak.m);
    const mt = E.mat(/* glsl */`uniform vec3 c; uniform float tr, kn; void main() {
      vec3 d = normalize(vP); float w = 0.; for (int i = 0; i < 8; i++) { float f = float(i), th = f * 2.399 + uT * (.10 + .03 * f) * (mod(f, 2.) * 2. - 1.), ph = acos(1. - 2. * (f + .5) / 8.); vec3 n = vec3(sin(ph) * cos(th), cos(ph), sin(ph) * sin(th)), e = normalize(cross(n, vec3(.31, .92, .23))); float s = abs(dot(d, n) - (.34 + .065 * f) * (mod(f, 2.) * 2. - 1.)), ar = atan(dot(d, cross(n, e)), dot(d, e)); w += (exp(-s * 330.) * 1.5 + exp(-s * 40.) * .13) * (.22 + .78 * pow(.5 + .5 * cos(ar - uT * (1.1 + f * .2)), 3.)); }
      float tinggiD = d.y * .5 + .5, naik = k * 1.15 - tinggiD, tepi = pow(max(0., 1. - abs(dot(normalize(vN), normalize(vVw)))), 3.); w = (w + tepi * .16) * smoothstep(0., .04, naik) + exp(-pow(naik / .012, 2.)) * 2.2 * step(k, .97); gl_FragColor = vec4((c * w * 1.5 + vec3(1., .96, .84) * w * w * .22 + c * kn * (.16 + tepi * .7)) * tr, 1.); }`, { c: { value: new THREE.Color(EMAS) }, tr: { value: 0 }, kn: { value: 0 } });
    const o = this.kubah = new THREE.Mesh(E.gHalus, mt); o.renderOrder = 7; o.frustumCulled = false; o.visible = false; this.m.scene.add(o); this.kb = { k: 0, tr: 0, kn: 0, tahan: 0 };
  }
  taburKelopak(p, n, laju, { ukuran = 0.12, umur = 2.2, seret = 1.6, grav = 0.9, sebar = 0.3, arah = null, goyang = 0.25 } = {}) { n = Math.ceil(n * this.E.kali); for (let i = 0; i < n; i++) { const d = V(rnd(-1, 1), rnd(-0.7, 1), rnd(-1, 1)).normalize(); if (arah) d.multiplyScalar(0.55).add(arah); d.multiplyScalar(laju * rnd(0.3, 1.1)); this.kelopak.tambah(V(p.x + rnd(-sebar, sebar), p.y + rnd(-sebar, sebar), p.z + rnd(-sebar, sebar)), d, umur * rnd(0.6, 1.3), ukuran * rnd(0.7, 1.4), ukuran, 0, new THREE.Color(SAKURA[Math.floor(Math.random() * 4)]), 0.95, seret, grav, 0, goyang, this.E.t); } }
  _kelopakKitar(p, r) { this.kelopak.tambah(p, V(r * rnd(0.55, 0.98), rnd(-0.7, 1.5) * r * 0.42, 0), rnd(2.2, 4.2), rnd(0.07, 0.17), rnd(0.07, 0.17), 1, new THREE.Color(SAKURA[Math.floor(Math.random() * 4)]), 0.95, 0, rnd(0.5, 1.3), rnd(0, 6.283), 0, this.E.t); }
  // selama kubah menyala: kelopak mengitari pemain dan puing yang mendekat ditangkis
  _kubahLangkah(dt) {
    const B = this.kb, P = this.P.tangan, h = P.kanan.segel === 'mekar' && P.kanan.jurusLalu === 'rakka' ? P.kanan : P.kiri.segel === 'mekar' && P.kiri.jurusLalu === 'rakka' ? P.kiri : null, m = this.m, o = this.kubah; B.tahan = Math.max(0, B.tahan - dt); const nyala = h || B.tahan > 0;
    if (h) B.k = Math.min(1, h.isi * 1.5); B.tr += ((nyala ? 1 : 0) - B.tr) * (1 - Math.exp(-dt * (nyala ? 9 : 3))); B.kn *= Math.exp(-dt * 6); o.visible = B.tr > 0.01; this.kelopak.kirim(); if (!o.visible) return;
    const r = 4.6 - 2.15 * m._campur, pus = V().copy(m.pihak); pus.y -= 0.35; o.position.copy(pus).addScaledVector(V(0, 0, -1).applyQuaternion(m.kamera.quaternion).setY(0), 1.9 * (1 - m._campur)); o.scale.setScalar(r * (1 + (1 - B.tr) * (h ? -0.2 : 0.5))); o.material.uniforms.k.value = B.k; o.material.uniforms.tr.value = B.tr * 0.62; o.material.uniforms.kn.value = B.kn;
    if (!nyala) return; if (Math.random() < dt * 55 * this.E.kali) for (let i = 0; i < 1 + B.k * 2.6; i++) this._kelopakKitar(pus, r); if (Math.random() < dt * 9) this.E.bara(pus, 1, r * 0.7, EMAS, { ukuran: 0.035, umur: 1.4, naik: 0.5 });
    for (const p of this.K.puing) { if (p.mati || p.ditahan) continue; const a = V().subVectors(p.pos, pus), L = a.length(); if (L > 11) continue; const v = p.rb.linvel(); a.multiplyScalar(1 / (L || 1)); if (v.x * a.x + v.y * a.y + v.z * a.z > 6) continue; p.rb.setLinvel({ x: a.x * 20, y: Math.abs(a.y) * 12 + 7, z: a.z * 20 }, true); p.diam = 0; const q = pus.clone().addScaledVector(a, Math.min(L, r)); this.E.percik(q, 12, 5, EMAS, { ukuran: 0.03, umur: 0.4, grav: 2 }); this.taburKelopak(q, 4, 2.5, { ukuran: 0.09, umur: 1.2 }); this.S.main('kelopak'); B.kn = Math.min(0.5, B.kn + 0.2); }
  }
  _bilah() {
    const b = document.getElementById('bilah'); this.tombolEl = null; this.G.bilah = isi => { if (!isi.length) return; }; b.innerHTML = JURUS.map((j, i) => `<button data-i="${i}" style="--w:${j.tanda || j.warna}" aria-label="${j.nama}"><kbd>${(i + 1) % 10}</kbd>${this.G.game.gambar(j.segel)}<span>${j.inggris}<small>${j.jepang}</small></span><i style="transform:scaleX(0)"></i></button>`).join('');
    this.tombolEl = [...b.children]; b.onpointerdown = e => { const t = e.target.closest('[data-i]'); if (!t) return; const i = +t.dataset.i; if (this.bolehJurus(JURUS[i])) { this.pilih = i; this.G.suara.mulai(); this.S.main('klik'); this.G.petunjuk(`${JURUS[i].nama}: tahan untuk mengisi, lepas untuk menembak`, 2.5); } };
  }
  daftarHangat() { const h = this.P.tangan.kanan, T = this.P.tikus; return [[() => this.kaca.retak(0.3), () => this.kaca.pecah(), 0.4]].concat([[0, 1.2], [2, 1.6], [7, 1.2], [3, 3.2], [1, 4.2], [5, 1.8], [6, 1.5], [4, 4], [9, 3.4], [8, 3.4]].map(([i, lama]) => [() => { T.tahan = JURUS[i].segel; h.hadir = 1; h.isi = 0.7; }, () => { T.tahan = null; h.segel = null; h.isi = 0; this._lepas(JURUS[i], h, 1, 1); }, lama])); }   // di laptop yang sangat lambat pemanasannya terpotong, jadi yang murah dan yang paling sering dipakai lebih dulu
  mulai(izin) { this.izin = izin; this.hitungan = {}; this.daya = this.G.permainanMode === 'bebas' || this.G.babak?.latihan ? 1 : 0; this.dingin = this.dinginMeteor = 0; if (izin && !izin.includes(JURUS[this.pilih].id)) this.pilih = NO[izin[0]]; }
  bolehJurus(j) { return (!this.izin || this.izin.includes(j.id)) && (!j.domain || (this.daya >= 1 && !this.wil && this.dingin <= 0)) && (j.id !== 'meteor' || this.dinginMeteor <= 0); }
  alasan(j) { return this.izin && !this.izin.includes(j.id) ? 'Jurus ini tidak dipakai di babak ini' : j.id === 'meteor' ? `Meteor siap lagi dalam ${Math.ceil(this.dinginMeteor)} detik` : this.wil ? 'Domain sedang berlangsung' : this.dingin > 0 ? `Domain siap lagi dalam ${Math.ceil(this.dingin)} detik` : 'Tenaga domain belum penuh, runtuhkan bangunan dulu'; }
  tenaga(n) { if (this.G.permainanMode === 'tantangan' && !this.wil) { const d = this.daya; this.daya = Math.min(1, this.daya + n / 170); if (d < 1 && this.daya >= 1 && (!this.izin || this.izin.includes('muryo'))) { this.S.main('penuh'); this.G.petunjuk(this.izin && !this.izin.includes('kuil') ? 'Unlimited Void siap: silangkan telunjuk dan jari tengah' : 'Domain siap: Unlimited Void atau Malevolent Shrine', 4); } } }
  tombol(i, turun) { if (i >= JURUS.length) return; if (turun) { if (!this.bolehJurus(JURUS[i])) { this.S.main('batal'); this.G.petunjuk(this.alasan(JURUS[i]), 1.6); return; } this.pilih = i; this.P.tikus.tahan = JURUS[i].segel; } else if (this.P.tikus.tahan === JURUS[i].segel) this.P.tikus.tahan = null; }
  tekan(turun) { const j = JURUS[this.pilih]; if (turun) { if (this.bolehJurus(j)) this.P.tikus.tahan = j.segel; else { this.S.main('batal'); this.G.petunjuk(this.alasan(j), 1.6); } } else this.P.tikus.tahan = null; }
  batal() { this.P.tikus.tahan = null; for (const h of Object.values(this.P.tangan)) { h.segel = null; h.gores = null; h.tunda = 0.3; } this.S.main('batal'); }

  bersih() { this.baruLepas = false; this.S.diam(); this.redup = null; this.m.dunia.terangkan(); Object.assign(this.kb, { k: 0, tr: 0, kn: 0, tahan: 0 }); this.kubah.visible = false; this.kelopak.kosongkan(); this.kelopak.kirim(); this.P.poseKiri = null; for (const m of Object.values(this.muatan)) { for (const j of JURUS) m[j.id].visible = false; m.orb.forEach(o => { o.visible = false; }); } this.hentikanAktif(); this.m.belah(1, 0, 0, 0, 0); this.dongak = this.dongakMau = 0; this.m.lensa = []; this.wil?.usai?.(); this.wil = null; this.kaca.batal(); this.m.dunia.u.uWilayah.value = this.m.dunia.u.uNeraka.value = 0; this.K.w.gravity = { x: 0, y: -15, z: 0 }; for (const s of this.m.dunia.u.uSedot.value) s.w = 0; for (const h of Object.values(this.P.tangan)) { h.isi = 0; h.gores = null; } this.P.tikus.tahan = null; this.G.kunciHal = null; this.tangkapan = null; }

  langkah(dt, dtN) {
    const { kanan, kiri } = this.P.tangan, boleh = this.boleh; this.P.sembunyiKiri = false; this.angkatLain = false; this.kaca.langkah(dtN); this.tulisan.langkah(dtN); this.tulisan.gores = null; this.dingin = Math.max(0, this.dingin - dt); this.dinginMeteor = Math.max(0, this.dinginMeteor - dt); this.dongak += (this.dongakMau - this.dongak) * (1 - Math.exp(-dtN * 4.5)); this.m.lensa = this.m.lensa.filter(l => !l.tangan); if (!boleh) { this.P.tikus.tahan = null; }
    // dua tangan: Blue di satu tangan + Red di tangan lain, didekatkan = Hollow Purple
    const a = kanan.segel, b = kiri.segel, dua = boleh && kanan.ada && kiri.ada && ((a === 'kepal' && b === 'telunjuk') || (a === 'telunjuk' && b === 'kepal')) && (!this.izin || this.izin.includes('murasaki')); const jarak = Math.hypot((kanan.px - kiri.px) * 1.4, kanan.py - kiri.py); if (dua && Math.min(kanan.isi, kiri.isi) > 0.3 && jarak < 0.42) { if (!this.gabung) { this.gabung = { t: 0 }; this.S.main('penuh'); this._rapal(JURUS[NO.murasaki]); } this.gabung.t += dt; } else if (!dua && !(kanan.lepas || kiri.lepas)) { if (this.gabung) this._hentiRapal(); this.gabung = null; }
    let kunci = null; for (const h of [kiri, kanan]) this._tangan(h, dt, dtN, boleh); const u = this.utama(); if (boleh && (u.ada || this.P.sumber === 'tikus')) kunci = this.sasaran(u).b; this.G.kunciHal = kunci;
    this.jalankanAktif(dt); for (const x of [...this.nyata]) { x.umur += dtN; if (x.langkah(dtN, x.umur) === false) { x.selesai?.(false); this.nyata.splice(this.nyata.indexOf(x), 1); } } this._wilayahLangkah(dt); this._kubahLangkah(dt); this._langitJurus(dt, boleh); this.S.setGemuruh(this.gemuruh || 0); this.gemuruh = Math.max(0, (this.gemuruh || 0) - dtN * 1.5);
    this.tombolEl.forEach((e, i) => { const j = JURUS[i], ny = kanan.segel === j.segel || kiri.segel === j.segel; e.classList.toggle('nyala', !!ny && boleh); e.classList.toggle('pilih', !ny && this.P.sumber === 'tikus' && i === this.pilih); e.classList.toggle('tutup', !this.bolehJurus(j)); e.lastElementChild.style.transform = `scaleX(${j.domain ? (this.dingin > 0 ? 1 - this.dingin / 14 : this.daya) : j.id === 'meteor' && this.dinginMeteor > 0 ? 1 - this.dinginMeteor / JEDA_METEOR : 0})`; });
  }

  // langit menggelap dan mengambil warna jurus: makin penuh isinya makin gelap, dan bertahan selama jurusnya bekerja
  _langitJurus(dt, boleh) {
    let k = 0, w = null; if (boleh) for (const h of Object.values(this.P.tangan)) { const j = JURUS.find(q => q.segel === h.segel && q.id === h.jurusLalu); if (j && h.isi > 0.06) { const n = 0.30 + 0.68 * h.isi; if (n > k) { k = n; w = j.langit || j.warna; } } }
    if (this.gabung) { k = 0.98; w = UNGU; } const R = this.redup; if (R) { R.t -= dt; if (R.t <= 0) this.redup = null; else if (R.k >= k) { k = R.k; w = R.warna; } } if (this.wil) { k = 0.98; w = this.wil.jenis === 'kuil' ? JURUS[NO.kuil].langit : HAMPA; } this.m.dunia.gelapkan(k, w);
    this.P.poseKiri = this.P.sumber === 'tikus' && this.kb.tahan > 0.9 && !this.P.tangan.kanan.segel ? 'telapak' : null;
  }

  _tangan(h, dt, dtN, boleh) {
    const M = this.muatan[h.sisi], j0 = JURUS.find(j => j.segel === h.segel), G2 = this.gabung, l = h.sisi === 'kanan' ? this.P.tangan.kiri : this.P.tangan.kanan; let j = j0 && boleh && this.bolehJurus(j0) ? j0 : null;
    if (j && j.id === 'rasio') { this._goresLangkah(h, j, dtN); if (h.lepas) j = null; } else if (!h.lepas) h.gores = null; if (j0 && !j && boleh && h.segel && this.P.sumber !== 'tikus') { if (h.sejak > 0.35 && !h.diberitahu) { h.diberitahu = true; this.G.petunjuk(this.alasan(j0), 1.8); } } else h.diberitahu = false;
    if (h.lepas) { const x = JURUS.find(q => q.segel === h.segelLepas), dua = x && BERDUA.has(x.segel), isi = Math.max(h.isi, dua && l.segel === x.segel ? l.isi : 0); h.isi = 0; if (x && boleh && this.bolehJurus(x) && isi >= x.min) { if (G2 && G2.t > 0.25) { l.segel = null; l.tunda = 0.8; l.isi = 0; this.gabung = null; this._lepas(JURUS[NO.murasaki], h, Math.min(1, 0.55 + G2.t * 0.5), 1.2); } else { if (dua) this._pasangan(h, l, x.id === 'kokusen' ? 0.5 : 0.9, 7); this._lepas(x, h, isi, 1); } } else { h.gores = null; if (x && x.id === 'mugen') this._jatuhkan(); } }
    const lama = h.isi; if (j) { h.isi = Math.min(1, h.isi === 0 ? 0.02 : h.isi + dt / j.penuh); h.warna.set(j.warna); if (j.rapal && !G2 && lama * j.penuh < 0.22 && h.isi * j.penuh >= 0.22) this._rapal(j, h); if (lama < 1 && h.isi >= 1) { this.S.main('penuh'); h.model.u.uKilap.value = 1; if (j.domain) { h.isi = 0; h.segel = null; h.tunda = 1; this.P.tikus.tahan = null; h.vUlur = 5; if (BERDUA.has(j.segel)) this._pasangan(h, l, 1, 5); this._lepas(j, h, 1, 1); } } } else if (!h.segel) h.isi = Math.max(0, h.isi - dtN * 4);
    if (h.jurusLalu !== (j && j.id)) { if (h.jurusLalu === 'mugen') this._jatuhkan(); if (this.sisiRapal === h.sisi) this._hentiRapal(); h.jurusLalu = j && j.id; if (j) { h.isi = 0.02; if (j.id === 'mugen') this.S.main('tabir'); } }
    this.S.setIsi(h.sisi, j ? 0.12 + h.isi * 0.88 : 0, j ? j.dasar : 60, j ? j.desis : 0); if (!j && h.sisi === 'kiri' && this.P.sumber === 'tikus' && l.isi > 0 && BERDUA.has(l.segel)) { j = JURUS.find(q => q.segel === l.segel); h.isi = l.isi; h.warna.copy(l.warna); }   // dengan tetikus, tangan kiri mencerminkan segel dua tangan
    const mn = M.muncul ||= {}, il = M.isiLalu ||= {}; for (const q of JURUS) { const n = j === q; mn[q.id] = n ? Math.min(1, (mn[q.id] || 0) + dtN / 0.24) : h.lepas ? 0 : Math.max(0, (mn[q.id] || 0) - dtN / 0.20); if (n) il[q.id] = h.isi; if (mn[q.id] > 0) this._wujud(M[q.id], q, h, M, dt, il[q.id] || 0, mn[q.id]); else { M[q.id].visible = false; if (q.id === 'murasaki') M.orb.forEach(o => { o.visible = false; }); } }   // muncul dan padam berangsur
    if (j && j.id !== 'mugen') { const n = h.isi * 60 * dtN; this._pijar(h, j, dtN); if (Math.random() < n) this.E.serap(h.ujung, 1, j.id === 'rakka' ? 0.16 : 0.22 + h.isi * 0.35, j.id === 'murasaki' ? (Math.random() < 0.5 ? AO : AKA) : j.warna, { ukuran: 0.0045, umur: 0.5, ekor: 1.6, terang: 2.4 }); this.m.getar(h.isi * h.isi * 0.16); if (this.m._campur < 0.5) this.m.lensa.push({ p: h.ujung.clone(), r: 0.10 + h.isi * 0.16, kuat: j.id === 'aka' || j.id === 'rakka' ? 0 : 0.5 * h.isi, tangan: true }); }
    if (j && j.id === 'mugen') this._angkat(h, dt);
  }
  // segel dua tangan lepas bersamaan: tangan satunya ikut terdorong dan tidak menembak sendiri
  _pasangan(h, l, tunda, dorong) { l.lepas = false; l.segel = l.kandidat = null; l.tunda = h.tunda = tunda; l.isi = 0; l.vUlur = dorong; }
  // tanda tenaga terkumpul: kerikil terangkat dari tanah, petir kecil melompat di sekitar jari, bara naik di sekeliling pemain
  _pijar(h, j, dtN) {
    const E = this.E, P = this.m.pihak, k = h.isi; if (P.y - tinggi(P.x, P.z) < 9) E.angkat(k * 0.8, P, 16); if (k > 0.45 && Math.random() < dtN * (4 + 26 * k)) { const a = V(rnd(-1, 1), rnd(-0.6, 1), rnd(-1, 1)).normalize(), z = (0.10 + k * 0.17) * (1 + this.m._campur * 0.8); E.petir(h.ujung.clone().addScaledVector(a, z * 0.35), h.ujung.clone().addScaledVector(a, z).add(V(rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)).multiplyScalar(z * 0.45)), { warna: j.tanda || j.warna, lebar: 0.0035 + k * 0.004, acak: 0.22, umur: 0.10, cabang: 1, gelap: j.id === 'kokusen' }); }
    if (k > 0.3 && Math.random() < dtN * 24 * k) E.bara(V(P.x + rnd(-7, 7), P.y - 1.2, P.z + rnd(-9, 2)), 1, 0.6, j.warna, { ukuran: 0.05, umur: 1.8, naik: 2.6 });
  }
  _wujud(o, j, h, M, dt, isi = h.isi, ada = 1) {
    const cam = this.m.kamera, am = ada * ada * (3 - 2 * ada), i = isi, e = 1 - Math.pow(1 - i, 2), tpv = 1 + this.m._campur * 0.9; o.visible = h.hadir > 0.3; o.u.k.value = i; o.u.uA.value = Math.min(1, i * 6) * am; o.quaternion.copy(cam.quaternion);
    if (j.id === 'mugen') { const a = V(0, 0, -1).applyQuaternion(cam.quaternion); o.position.copy(this.m.pihak).addScaledVector(a, 3.4); o.position.y += 0.1; o.scale.setScalar((1.7 + e * 0.9) * (0.7 + 0.3 * am)); o.u.uA.value *= 0.85; return; }
    o.position.copy(h.ujung); const s = { ao: 0.065 + e * 0.140, aka: 0.065 + e * 0.150, murasaki: 0.055 + e * 0.195, muryo: 0.075 + e * 0.175, rakka: 0.055 + e * 0.085, rasio: 0.055 + e * 0.085, kokusen: 0.075 + e * 0.170, meteor: 0.065 + e * 0.170, kuil: 0.065 + e * 0.150 }[j.id]; o.scale.setScalar(s * tpv * (0.45 + 0.55 * am) * (1 + Math.sin(this.m.nyata * 24) * 0.03 * i));
    if (j.id === 'murasaki') { const g = jepit((i - 0.55) / 0.2, 0, 1), r = (0.16 - 0.15 * jepit(i / 0.62, 0, 1)) * tpv, a = this.m.nyata * (5 + i * 16); o.u.uA.value = g * am; o.visible = g > 0; M.orb.forEach((b, k) => { const x = a + k * Math.PI; b.visible = g < 1; b.position.copy(h.ujung).add(V(Math.cos(x) * r, Math.sin(x) * r * 0.8, 0).applyQuaternion(cam.quaternion)); b.quaternion.copy(cam.quaternion); b.scale.setScalar(0.075 * tpv * (1 - g)); b.u.uA.value = (1 - g) * Math.min(1, i * 5) * am; }); }
  }

  // ------------------------------------------------------------------ pelepasan
  _nanti(tunda, f) { this.tambahAktif({ langkah: (dt, t) => { if (t < tunda) return; f(); return false; } }); }
  // tulisan Jepang di layar. Hasil: lamanya bila selayar penuh (detik nyata). #spanduk tetap diisi untuk pembaca layar
  _tulis(j, sub = j.inggris) { this.G.spanduk(j, `${j.baca} · ${sub}`, j.warna); if (j.hentak) return this.tulisan.besar(j); this.S.main('kuas'); return this.tulisan.kilat(j, sub === j.inggris ? '' : sub); }
  // Seruan dibagi dua: bagian depan diucapkan selagi tenaga diisi, namanya saat dilepas
  _rapal(j, h) { this.sisiRapal = h ? h.sisi : null; this.S.ucap(j.rapal, true); if (j.rapal === 'mantra') { this.G.petunjuk(MANTRA, 4.2); this.mantra = true; } }
  _hentiRapal() { this.S.hentiRapal(); this.sisiRapal = null; if (this.mantra) { this.mantra = false; this.G._tP = Math.min(this.G._tP, 0.01); } }
  _lepas(j, h, isi, kali) {
    this.baruLepas = true; this.hitungan[j.id] = (this.hitungan[j.id] || 0) + 1; const T = this.sasaran(h), sebab = { n: 0, id: j.id }; h.model.u.uKilap.value = 1; let lama = 0; if (j.id !== 'mugen') { this.S.ucap(j.seru, false, j.redam); if (j.id !== 'rasio') lama = this._tulis(j); if (j.rapal === 'mantra') { this.mantra = false; this.G._tP = 0.01; } } this.redup = { k: 0.45 + 0.53 * isi, warna: j.langit || j.warna, t: j.gelap * (0.5 + 0.5 * isi) }; this.m.fovDorong = j.id === 'murasaki' ? 14 : 6; this.m.getar(0.3); this['_' + j.id](h, T, isi, kali, sebab); if (lama) this.m.lambat(0.045, lama);   // dunia menunggu sampai kanjinya selesai menghantam layar
  }

  // Infinity: puing melayang dan berkumpul di depan telapak
  _angkat(h, dt) {
    const m = this.m, T = (this.tangkapan ||= { isi: [], n: 0 }), maks = Math.round(6 + h.isi * 26); T.isi = T.isi.filter(p => !p.mati); if (T.isi.length < maks) { let baik = null, d = 1e9; for (const p of this.K.puing) { if (p.ditahan || p.isi.length > 6 || p.hilang >= 0 || p.umur < 0.35) continue; const q = m.layar(p.pos), j = p.pos.distanceTo(m.pihak); if (!q.depan || j > 95) continue; const s = Math.hypot(q.x - h.bidik.x, (1 - q.y) - h.bidik.y) * 60 + j * 0.35; if (s < d) { d = s; baik = p; } } if (baik && Math.random() < dt * 34) { baik.ditahan = true; T.isi.push(baik); this.S.main('tangkap'); this.E.cahaya(baik.pos, 1.4, '#eef7ff', 0.35, 1.2); } }
    const a = V(0, 0, -1).applyQuaternion(m.kamera.quaternion), kn = V(1, 0, 0).applyQuaternion(m.kamera.quaternion), at = V(0, 1, 0).applyQuaternion(m.kamera.quaternion), pus = m.pihak.clone().addScaledVector(a, 15); pus.y = Math.max(pus.y, tinggi(pus.x, pus.z) + 4.5);
    T.isi.forEach((p, i) => { const s = i * 2.39996 + m.waktu * 0.45, r = 1.5 + Math.sqrt(i) * 1.42, mau = pus.clone().addScaledVector(kn, Math.cos(s) * r * 1.35).addScaledVector(at, Math.sin(s) * r * 0.72); const v = mau.sub(p.pos).multiplyScalar(3.4); const L = v.length(); if (L > 34) v.multiplyScalar(34 / L); p.rb.setLinvel({ x: v.x, y: v.y + 0.25, z: v.z }, true); const w = p.rb.angvel(); p.rb.setAngvel({ x: w.x * 0.95 + 0.02, y: w.y * 0.95 + 0.04, z: w.z * 0.95 }, true); p.diam = 0; p.tahan = 0.3; p.umur = Math.min(p.umur, 3); p.hilang = -1; if (Math.random() < dt * 1.5) this.E.bara(p.pos, 1, 0.8, '#dcefff', { ukuran: 0.07, umur: 0.9, naik: 0.6 }); });
  }
  _jatuhkan() { if (!this.tangkapan) return; for (const p of this.tangkapan.isi) p.ditahan = false; this.tangkapan = null; }

  // layar menu: tangan memperagakan segel satu per satu
  demo(dt, dtN, keadaan) {
    const D = Object.values(this.P.tangan).sort((a, b) => b.isi - a.isi)[0], jd = keadaan === 'menu' && JURUS.find(q => q.segel === D.segel); if (dt) this.m.dunia.gelapkan(jd ? 0.55 * D.isi : 0, jd ? jd.langit || jd.warna : null); this.kb.tahan = 0; this._kubahLangkah(dt); this.P.poseKiri = null; this.S.setIsi('kanan', 0); this.S.setIsi('kiri', 0); const P = this.P, K = P.tikus; P.sembunyiKiri = keadaan === 'menu' && P.sumber !== 'kamera'; if (keadaan === 'menu') { this._dm = (this._dm || 0) + dtN; const i = [NO.aka, NO.ao, NO.meteor, NO.murasaki, NO.muryo][Math.floor(this._dm / 3.4) % 5], s = this._dm % 3.4; if (P.sumber !== 'kamera') { K.tahan = s < 2.9 ? JURUS[i].segel : null; K.x = 0.66 + Math.sin(this._dm * 0.7) * 0.05; K.y = 0.42 + Math.sin(this._dm * 0.9) * 0.04; if (s >= 2.9) { P.tangan.kanan.segel = null; } } } else K.tahan = null;
    for (const h of Object.values(P.tangan)) { const j = keadaan === 'menu' ? JURUS.find(q => q.segel === h.segel) : null, M = this.muatan[h.sisi]; h.isi = j && j.id !== 'mugen' ? Math.min(0.92, h.isi + dtN / 2) : Math.max(0, h.isi - dtN * 3); if (j) h.warna.set(j.warna); for (const q of JURUS) { if (q === j && q.id !== 'mugen') this._wujud(M[q.id], q, h, M, dt); else M[q.id].visible = false; } if (!j || j.id !== 'murasaki') M.orb.forEach(o => { o.visible = false; }); if (j && h.isi > 0.05 && Math.random() < h.isi * 40 * dtN && j.id !== 'mugen') this.E.serap(h.ujung, 1, 0.3, j.warna, { ukuran: 0.0045, umur: 0.5, ekor: 1.6 }); }
  }
}
Object.assign(Kosmik.prototype, GOJO, BARU);
export { JURUS };
