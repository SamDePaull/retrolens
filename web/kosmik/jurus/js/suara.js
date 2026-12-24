// Suara: efek rekaman ditumpuk dengan suara buatan (WebAudio), ditambah musik berlapis dan seruan jurus berbahasa Jepang.
// Rekaman yang gagal dimuat tidak menghentikan apa pun: suara buatan dan pengucap bawaan browser mengambil alih.
const hz = n => 440 * Math.pow(2, (n - 69) / 12), rnd = (a, b) => a + Math.random() * (b - a);

const KERAS = { klik: 2.6, hantam: 1.7, pecah: 2.6, batal: 4, penuh: 2.2, muncul: 2, tangkap: 3, tabir: 1.4, meteor: 3.4, segel: 1.8, kicau: 3.4, angin: 3, tebas: 5, bintang: 2, waktu: 7, tembak: 1.7, pusaran: 1.4, hempas: 1.5, gores: 3, detak: 3.2, kuas: 3, ukur: 1.5, langkah: 1.6, belah: 1.3, kanji: 1.2 };
// Rekaman: vol = kerasnya, lapis = sisa suara buatan di bawahnya, gema = kiriman ke gema lembah, maks = berapa yang boleh berbunyi bersamaan
const REKAMAN = {
  ledak: { gema: 0.28, maks: 7 }, runtuh: { vol: 0.85, lapis: 0.35, gema: 0.25, maks: 4 }, hantam: { vol: 0.95, lapis: 0.45, gema: 0.12, maks: 7 }, hempas: { vol: 0.85, lapis: 0.4, gema: 0.3, maks: 4 },
  tembak: { vol: 0.9, lapis: 0.5, gema: 0.3 }, menciut: { vol: 0.9, lapis: 0.45, gema: 0.2 }, gerhana: { vol: 1.25, lapis: 0.5, gema: 0.35 }, wilayah: { vol: 1.1, lapis: 0.5, gema: 0.4 }, meteor: { vol: 0.5, lapis: 0.5, gema: 0.15, maks: 5 },
  api: { vol: 0.9, lapis: 0.4, gema: 0.2, maks: 3 }, petir: { vol: 1.7, lapis: 0.5, gema: 0.4, maks: 5 }, angin: { vol: 1.1, lapis: 0.6, gema: 0.35, maks: 3 }, air: { vol: 1.0, lapis: 0.4, gema: 0.25, maks: 3 }, tanah: { vol: 1.0, lapis: 0.4, gema: 0.25, maks: 3 }, bayangan: { vol: 0.8, lapis: 0.7, gema: 0.3 }, bunga: { vol: 0.8, lapis: 0.5, gema: 0.35, maks: 3 },
  kokusen: { vol: 0.95, lapis: 0.8, gema: 0.3, maks: 2 }, tinju: { vol: 1.15, lapis: 0.8, gema: 0.3, maks: 2 }, meteorTurun: { vol: 0.95, lapis: 0.7, gema: 0.2, maks: 1, acak: 0 }, tumbuk: { vol: 1.2, lapis: 0.7, gema: 0.35, maks: 2 }, gong: { vol: 0.85, lapis: 0.6, gema: 0.5, maks: 2 },
  sayat: { vol: 0.62, lapis: 0.7, gema: 0.22, maks: 6, acak: 0.16 }, jaring: { vol: 1.05, lapis: 0.8, gema: 0.35, maks: 2 }, retak: { vol: 0.9, lapis: 0.8, gema: 0.4, maks: 2, acak: 0 }, pecahKaca: { vol: 1.1, lapis: 0.8, gema: 0.45, maks: 2 }, belah: { vol: 1.05, lapis: 0.8, gema: 0.35, maks: 2 }, kanji: { vol: 0.8, lapis: 0.5, gema: 0.25, maks: 3 },
  gerus: { vol: 0.95, lapis: 0.8, gema: 0.2, maks: 2 }, roboh: { vol: 1.0, lapis: 0.6, gema: 0.35, maks: 3 }, tekan: { vol: 1.0, lapis: 0.7, gema: 0.3, maks: 3 }, langkah: { vol: 0.30, lapis: 0.5, gema: 0, maks: 3, acak: 0.12 }, lepasLandas: { vol: 0.75, lapis: 0.6, gema: 0.2, maks: 2 }, mendarat: { vol: 0.85, lapis: 0.6, gema: 0.15, maks: 2 },
};
const BERSAMA = { folder: new URL('../suara/', import.meta.url).href, efek: { ledak: 3, runtuh: 2, hantam: 3, hempas: 2 } };

export class Suara {
  // isi: { folder, efek: { nama: jumlah versi }, seru: { kunci: teks cadangan } } milik tiap game
  constructor(lagu = 'kosmik', isi = null) { this.ctx = null; this.on = true; this.musikOn = true; this.ucapOn = true; this.lagu = lagu; this.tegang = 0; this._tegang = 0; this.batas = {}; this.langkah16 = 0; this.rekam = {}; this.hidup = {}; this.seru = {}; this.teksSeru = isi?.seru || {}; this._ucapan = null; this.dimuat = isi ? this._muat(isi) : Promise.resolve(); }

  // ---------------------------------------------------------------- rekaman: diunduh sejak awal, diurai sebelum pemain menyentuh apa pun
  _muat(isi) {
    const O = window.OfflineAudioContext || window.webkitOfflineAudioContext; if (!O) return Promise.resolve(); const urai = new O(1, 1, 44100);
    const ambil = async (url, taruh) => { for (let coba = 1; ; coba++) try { const r = await fetch(url); if (!r.ok) throw new Error(r.status); const d = await r.arrayBuffer(); return taruh(await new Promise((ya, tidak) => urai.decodeAudioData(d, ya, tidak))); } catch (e) { if (coba === 3 || e?.message === '404') return console.warn('Rekaman dilewati:', url, e?.message || e); await new Promise(r => setTimeout(r, coba * 700)); } };   // server kadang menolak sesaat
    const kerja = []; for (const P of [BERSAMA, isi]) for (const [n, banyak] of Object.entries(P.efek || {})) for (let i = 1; i <= banyak; i++) kerja.push(ambil(`${P.folder}${n}${i}.mp3`, b => (this.rekam[n] ||= []).push(b)));
    for (const k of Object.keys(this.teksSeru)) kerja.push(ambil(`${isi.folder}seru/${k}.mp3`, b => { this.seru[k] = b; })); return Promise.all(kerja);
  }
  // Mengembalikan false kalau rekamannya tidak ada, supaya suara buatan dipakai penuh.
  putar(nama, { vol = 1, laju = 1, kapan = 0, dari = 0, lama = 0, gema = 0.2, redup = 0, maks = 4, acak = 0.05 } = {}) {
    const L = this.rekam[nama], C = this.ctx; if (!C || !L?.length) return false; let i = Math.floor(Math.random() * L.length); if (L.length > 1 && i === L.akhir) i = (i + 1) % L.length; L.akhir = i;
    const s = C.createBufferSource(), g = C.createGain(), t = C.currentTime + kapan; s.buffer = L[i]; s.playbackRate.value = laju * rnd(1 - acak, 1 + acak); g.gain.setValueAtTime(vol, t); let u = s; if (redup) { const b = C.createBiquadFilter(); b.type = 'lowpass'; b.frequency.value = redup; b.Q.value = 0.4; s.connect(b); u = b; } u.connect(g).connect(this.bus); if (gema) { const x = C.createGain(); x.gain.value = gema; g.connect(x).connect(this.gema); }
    s.start(t, dari); if (lama) { g.gain.setValueAtTime(vol, t + lama * 0.4); g.gain.exponentialRampToValueAtTime(0.001, t + lama); s.stop(t + lama + 0.05); }
    const H = (this.hidup[nama] ||= []), a = { s, g }; H.push(a); s.onended = () => { const j = H.indexOf(a); if (j >= 0) H.splice(j, 1); g.disconnect(); }; if (H.length > maks) this._padam(H.shift(), 0.05); return true;
  }
  _padam(a, w) { const t = this.ctx.currentTime; a.g.gain.cancelScheduledValues(t); a.g.gain.setTargetAtTime(0, t, w); try { a.s.stop(t + w * 6); } catch (e) { /* sudah berhenti */ } }

  mulai() {
    if (this.ctx) { if (this.ctx.state !== 'running') this.ctx.resume(); return; }
    const A = window.AudioContext || window.webkitAudioContext; if (!A) return; const C = this.ctx = new A();
    this.utama = C.createGain(); this.utama.gain.value = this.on ? 0.85 : 0; const k = C.createDynamicsCompressor(); k.threshold.value = -14; k.ratio.value = 5; k.attack.value = 0.004; k.release.value = 0.22; const batas = C.createWaveShaper(), kb = new Float32Array(4097); for (let i = 0; i < 4097; i++) { const x = (i / 2048 - 1) * 3, a = Math.abs(x); kb[i] = Math.sign(x) * (a < 0.6 ? a : 0.6 + 0.37 * Math.tanh((a - 0.6) / 0.37)); } batas.curve = kb; const sepertiga = C.createGain(); sepertiga.gain.value = 1 / 3; this.utama.connect(k).connect(sepertiga).connect(batas).connect(C.destination);   // pembatas lembut: ledakan bertumpuk tidak pecah
    this.vokal = C.createGain(); this.vokal.gain.value = this.on ? 1 : 0; this.vokal.connect(sepertiga);   // seruan tidak ikut tertekan saat ledakan besar
    this.bus = C.createGain(); this.bus.connect(this.utama); this.mus = C.createGain(); this.mus.gain.value = this.musikOn ? 0.60 : 0; this.redam = C.createGain(); this.mus.connect(this.redam).connect(this.utama);
    const n = C.sampleRate * 2; this.derau = C.createBuffer(1, n, C.sampleRate); const d = this.derau.getChannelData(0); for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    this.coklat = C.createBuffer(1, n, C.sampleRate); const e = this.coklat.getChannelData(0); let l = 0; for (let i = 0; i < n; i++) { l = (l + 0.02 * d[i]) / 1.02; e[i] = l * 3.5; }
    // gema: lembah terbuka
    const pj = 3.2, ir = C.createBuffer(2, C.sampleRate * pj, C.sampleRate); for (let c = 0; c < 2; c++) { const x = ir.getChannelData(c); let lp = 0; for (let i = 0; i < x.length; i++) { const t = i / x.length, a = Math.random() * 2 - 1; lp += (a - lp) * (0.55 - 0.45 * t); x[i] = lp * Math.pow(1 - t, 2.6) * (i < 900 ? i / 900 : 1); } } this.gema = C.createConvolver(); this.gema.buffer = ir; const gg = C.createGain(); gg.gain.value = 0.85; this.gema.connect(gg).connect(this.utama); this.kirimG = C.createGain(); this.kirimG.gain.value = 0.32; this.kirimG.connect(this.gema);
    this.serak = C.createWaveShaper(); const kv = new Float32Array(1024); for (let i = 0; i < 1024; i++) { const x = i / 512 - 1; kv[i] = Math.tanh(x * 3.2); } this.serak.curve = kv; this.serak.connect(this.bus); this.serak.connect(this.kirimG);
    this._petik = {}; this._lingkar(); this._musik();
  }
  setOn(v) { this.on = v; if (this.ctx) { this.utama.gain.setTargetAtTime(v ? 0.85 : 0, this.ctx.currentTime, 0.05); this.vokal.gain.setTargetAtTime(v ? 1 : 0, this.ctx.currentTime, 0.05); } if (!v) try { speechSynthesis.cancel(); } catch (e) { /* tidak ada */ } }
  setMusik(v) { this.musikOn = v; if (this.ctx) this.mus.gain.setTargetAtTime(v ? 0.60 : 0, this.ctx.currentTime, 0.15); }

  // ---------------------------------------------------------------- bahan dasar
  nada(f, lama, { tipe = 'sine', vol = 0.3, kapan = 0, ke = null, geser = 0, masuk = 0.006, gema = 0, saring = 0 } = {}) {
    const C = this.ctx; if (!C) return; const t = C.currentTime + kapan, o = C.createOscillator(), g = C.createGain(); o.type = tipe; o.frequency.setValueAtTime(f, t); if (geser) o.frequency.exponentialRampToValueAtTime(Math.max(18, f * geser), t + lama);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(Math.max(0.0002, vol), t + masuk); g.gain.exponentialRampToValueAtTime(0.0001, t + lama); let u = o; if (saring) { const b = C.createBiquadFilter(); b.type = 'lowpass'; b.frequency.value = saring; o.connect(b); u = b; } u.connect(g).connect(ke || this.bus); if (gema) { const s = C.createGain(); s.gain.value = gema; g.connect(s).connect(this.gema); } o.start(t); o.stop(t + lama + 0.05);
  }
  desis(lama, f, { vol = 0.4, tipe = 'bandpass', q = 1, kapan = 0, f2 = 0, ke = null, gema = 0, masuk = 0.003, coklat = false, laju = 1 } = {}) {
    const C = this.ctx; if (!C) return; const t = C.currentTime + kapan, s = C.createBufferSource(), b = C.createBiquadFilter(), g = C.createGain(); s.buffer = coklat ? this.coklat : this.derau; s.loop = true; s.playbackRate.value = laju * rnd(0.85, 1.15); b.type = tipe; b.Q.value = q; b.frequency.setValueAtTime(f, t); if (f2) b.frequency.exponentialRampToValueAtTime(f2, t + lama);
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + masuk); g.gain.exponentialRampToValueAtTime(0.0001, t + lama); s.connect(b).connect(g).connect(ke || this.bus); if (gema) { const x = C.createGain(); x.gain.value = gema; g.connect(x).connect(this.gema); } s.start(t, Math.random()); s.stop(t + lama + 0.05);
  }
  petik(n, vol = 0.3, kapan = 0, ke = null, redup = 0.996, terang = 0.5) {   // dawai Karplus-Strong
    const C = this.ctx, kunci = n + '|' + redup + '|' + terang; let b = this._petik[kunci]; if (!b) { const sr = C.sampleRate, P = Math.round(sr / hz(n)), L = Math.round(sr * 1.6); b = C.createBuffer(1, L, sr); const x = b.getChannelData(0), y = new Float32Array(P); for (let i = 0; i < P; i++) y[i] = Math.random() * 2 - 1; for (let i = 0; i < P; i++) y[i] = y[i] * terang + y[(i + 1) % P] * (1 - terang); for (let i = 0; i < L; i++) { const k = i % P, v = y[k]; x[i] = v; y[k] = (v + y[(k + 1) % P]) * 0.5 * redup; } this._petik[kunci] = b; }
    const s = C.createBufferSource(), g = C.createGain(), t = C.currentTime + kapan; s.buffer = b; g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + 1.5); s.connect(g).connect(ke || this.bus); s.start(t);
  }
  taiko(vol = 0.7, kapan = 0, f = 78, ke = null) { this.nada(f, 0.55, { vol, kapan, geser: 0.55, ke, gema: 0.18 }); this.desis(0.09, 900, { vol: vol * 0.45, kapan, tipe: 'lowpass', ke }); }

  // ---------------------------------------------------------------- dengung pengisian tenaga (terus-menerus)
  _lingkar() {
    const C = this.ctx; const buat = () => { const g = C.createGain(); g.gain.value = 0; const lp = C.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 400; lp.Q.value = 5; lp.connect(g); g.connect(this.bus); g.connect(this.kirimG); const o = [1, 1.006, 2.01].map((r, i) => { const x = C.createOscillator(); x.type = i === 2 ? 'triangle' : 'sawtooth'; x.frequency.value = 60 * r; const y = C.createGain(); y.gain.value = i === 2 ? 0.5 : 0.35; x.connect(y).connect(lp); x.start(); return [x, r]; }); const s = C.createBufferSource(); s.buffer = this.derau; s.loop = true; const b = C.createBiquadFilter(); b.type = 'bandpass'; b.Q.value = 2.4; b.frequency.value = 600; const h = C.createGain(); h.gain.value = 0; s.connect(b).connect(h).connect(this.bus); s.start(); return { g, lp, o, b, h }; };
    this.isi = { kanan: buat(), kiri: buat() }; this.angin = (() => { const s = C.createBufferSource(); s.buffer = this.coklat; s.loop = true; const b = C.createBiquadFilter(); b.type = 'bandpass'; b.frequency.value = 420; b.Q.value = 0.5; const g = C.createGain(); g.gain.value = 0.10; s.connect(b).connect(g).connect(this.bus); s.start(); return { b, g }; })(); this.gemuruh = (() => { const s = C.createBufferSource(); s.buffer = this.coklat; s.loop = true; const b = C.createBiquadFilter(); b.type = 'lowpass'; b.frequency.value = 130; const g = C.createGain(); g.gain.value = 0; s.connect(b).connect(g).connect(this.utama); s.start(); return g; })();
  }
  setIsi(sisi, k, dasar = 60, desis = 0.4) {           // k 0..1 = tenaga
    if (!this.ctx) return; const L = this.isi[sisi], t = this.ctx.currentTime; L.g.gain.setTargetAtTime(k > 0 ? 0.05 + k * 0.17 : 0, t, 0.07); L.lp.frequency.setTargetAtTime(220 + k * k * 2600, t, 0.08); for (const [o, r] of L.o) o.frequency.setTargetAtTime(dasar * r * (1 + k * 1.0), t, 0.08); L.b.frequency.setTargetAtTime(400 + k * 3400, t, 0.08); L.h.gain.setTargetAtTime(k > 0 ? (0.03 + k * 0.12) * desis : 0, t, 0.08);
  }
  setGemuruh(k) { if (this.ctx) this.gemuruh.gain.setTargetAtTime(Math.min(1.4, k), this.ctx.currentTime, 0.12); }
  setAngin(k) {   // k 0..1,6 = kencangnya angin di telinga; rekamannya baru dipasang saat pertama kali dibutuhkan
    if (!this.ctx) return; const C = this.ctx, t = C.currentTime, b = this.rekam.desir?.[0]; if (b && k > 0.05 && !this.desir) { const s = C.createBufferSource(), g = C.createGain(), f = C.createBiquadFilter(); s.buffer = b; s.loop = true; s.loopStart = 0.05; s.loopEnd = 0.05 + b.duration - 0.35; f.type = 'lowpass'; f.Q.value = 0.3; f.frequency.value = 900; g.gain.value = 0; s.connect(f).connect(g).connect(this.bus); s.start(); this.desir = { s, f, g }; }
    if (this.desir) { const D = this.desir; D.g.gain.setTargetAtTime(Math.max(0, k - 0.05) * 0.42, t, 0.35); D.f.frequency.setTargetAtTime(700 + k * k * 5200, t, 0.35); D.s.playbackRate.setTargetAtTime(0.78 + k * 0.42, t, 0.5); }
    this.angin.g.gain.setTargetAtTime(0.05 + k * 0.16, t, 0.4); this.angin.b.frequency.setTargetAtTime(300 + k * 500, t, 0.5); }
  diam() { this.setIsi('kanan', 0); this.setIsi('kiri', 0); this.setGemuruh(0); this.hentiRapal(); }

  // ---------------------------------------------------------------- ledakan berlapis: retak, dentum, badan, gemuruh, puing
  ledak(s = 1, jauh = 40) {
    if (!this.ctx) return; const tunda = Math.min(0.28, jauh / 340), v = Math.min(1.15, 0.45 + 0.4 * s) * (1 - Math.min(0.55, jauh / 260)), k = tunda;
    if (this._ledakRekam(s, jauh, v, k)) return;
    this.desis(0.09, 3200, { vol: v * 0.9, tipe: 'highpass', kapan: k, ke: this.serak }); this.nada(120, 0.5, { vol: v * 1.0, kapan: k, geser: 0.24, ke: this.serak }); this.nada(56, 1.3 + s * 0.6, { vol: v, kapan: k + 0.015, geser: 0.42, gema: 0.25 }); this.desis(0.9 + s * 0.7, 2400, { vol: v * 0.85, tipe: 'lowpass', q: 0.6, kapan: k, f2: 90, ke: this.serak }); this.desis(2.2 + s, 380, { vol: v * 0.8, tipe: 'lowpass', q: 0.4, kapan: k + 0.05, f2: 45, coklat: true, gema: 0.8 });
    for (let i = 0; i < 5 + s * 4; i++) this.desis(rnd(0.05, 0.16), rnd(500, 2600), { vol: v * rnd(0.05, 0.16), q: 3, kapan: k + rnd(0.35, 1.7), gema: 0.3 }); this._redamMusik(0.35, 0.9);
  }
  // Rekaman memberi tekstur, suara buatan memberi hentakan di awal dan bas yang konsisten. Makin jauh makin redup, makin besar makin rendah dan panjang.
  _ledakRekam(s, jauh, v, k) {
    const redup = jauh > 25 ? Math.max(900, 17000 * Math.exp(-(jauh - 25) / 55)) : 0; if (!this.putar('ledak', { vol: v * 0.95, laju: 1.16 - 0.15 * Math.min(2, s), kapan: k, lama: 1.2 + s * 1.7, redup, ...REKAMAN.ledak })) return false;
    if (s > 1.1) this.putar('ledak', { vol: v * 0.7, laju: 0.62, kapan: k + 0.03, lama: 2.4 + s, redup: 1500, gema: 0.5, maks: REKAMAN.ledak.maks });
    this.desis(0.07, 3200, { vol: v * 0.5, tipe: 'highpass', kapan: k, ke: this.serak }); this.nada(120, 0.4, { vol: v * 0.6, kapan: k, geser: 0.24, ke: this.serak }); this.nada(54, 1.2 + s * 0.6, { vol: v * 0.85, kapan: k + 0.01, geser: 0.42, gema: 0.2 }); if (s > 0.8) this.desis(1.8 + s, 300, { vol: v * 0.5, tipe: 'lowpass', q: 0.4, kapan: k + 0.1, f2: 45, coklat: true, gema: 0.6 }); this._redamMusik(0.35, 0.9); return true;
  }
  _redamEfek(k, lama) { const g = this.bus.gain, t = this.ctx.currentTime; g.cancelScheduledValues(t); g.setTargetAtTime(k, t, 0.03); g.setTargetAtTime(1, t + lama, 0.18); }
  _redamMusik(k, lama) { const g = this.redam.gain, t = this.ctx.currentTime; g.cancelScheduledValues(t); g.setTargetAtTime(k, t, 0.02); g.setTargetAtTime(1, t + lama * 0.5, lama * 0.5); }

  main(nama, p = {}) {
    if (!this.ctx) return; const t = this.ctx.currentTime, jeda = { hantam: 0.05, pecah: 0.07, runtuh: 0.25, klik: 0.03, percik: 0.04, roboh: 0.9, sayat: 0.06, langkah: 0.12, kanji: 0.04 }[nama] ?? 0.01; if ((this.batas[nama] || 0) > t) return; this.batas[nama] = t + jeda; const v = p.vol ?? 1, R = nama === 'ledak' ? null : REKAMAN[nama], ada = R && this.putar(nama, { ...R, dari: p.puncak ? Math.max(0, 3.74 - p.puncak) : 0, vol: R.vol * v, laju: (nama === 'hantam' ? 1.25 - 0.4 * v : 1) * (p.laju || 1) }), K = (KERAS[nama] || 1) * (ada ? R.lapis : 1), B = (l, f, o = {}) => this.desis(l, f, { ...o, vol: (o.vol ?? 0.4) * K }), N = (f, l, o = {}) => this.nada(f, l, { ...o, vol: (o.vol ?? 0.3) * K });
    switch (nama) {
      case 'klik': N(620, 0.07, { tipe: 'triangle', vol: 0.16, geser: 1.4 }); B(0.03, 4000, { vol: 0.08 }); break;
      case 'hantam': N(rnd(60, 95), 0.3, { vol: 0.5 * v, geser: 0.5 }); B(0.28, rnd(300, 900), { vol: 0.42 * v, tipe: 'lowpass', gema: 0.15 }); B(0.05, 2400, { vol: 0.12 * v }); break;
      case 'pecah': B(0.4, 1100, { vol: 0.42 * v, tipe: 'lowpass', f2: 200, gema: 0.2 }); for (let i = 0; i < 4; i++) B(0.07, rnd(700, 2600), { vol: 0.16 * v, q: 4, kapan: rnd(0, 0.25) }); break;
      case 'runtuh': B(2.6, 520, { vol: 0.85 * v, tipe: 'lowpass', q: 0.4, f2: 70, coklat: true, gema: 0.6, masuk: 0.2 }); N(46, 2, { vol: 0.5 * v, kapan: 0.1, geser: 0.6 }); for (let i = 0; i < 9; i++) B(0.13, rnd(400, 1800), { vol: 0.2 * v, q: 2.5, kapan: 0.1 + i * 0.17, gema: 0.2 }); break;
      case 'penuh': N(1180, 0.6, { vol: 0.12, gema: 0.6 }); N(1770, 0.5, { vol: 0.07, kapan: 0.03, gema: 0.6 }); break;
      case 'batal': N(300, 0.25, { tipe: 'triangle', vol: 0.12, geser: 0.5 }); break;
      case 'muncul': B(1.0, 300, { vol: 0.16, tipe: 'bandpass', f2: 1600, masuk: 0.3, gema: 0.3 }); N(196, 0.9, { vol: 0.08, geser: 1.5, gema: 0.4 }); break;
      // --- kosmik
      case 'pusaran': N(420, 0.7, { tipe: 'sawtooth', vol: 0.14, geser: 0.18, saring: 1600, gema: 0.5 }); B(0.8, 3200, { vol: 0.35, q: 2, f2: 240, gema: 0.4 }); N(70, 0.8, { vol: 0.5, geser: 0.6 }); break;
      case 'menciut': N(60, 1.0, { tipe: 'sawtooth', vol: 0.2, geser: 7, saring: 2200, masuk: 0.7, gema: 0.5 }); B(1.0, 260, { vol: 0.4, q: 2.5, f2: 4200, masuk: 0.8 }); break;
      case 'tembak': B(0.35, 5200, { vol: 0.5, q: 0.9, f2: 500, gema: 0.4 }); N(880, 0.3, { tipe: 'sawtooth', vol: 0.16, geser: 0.12, saring: 3200 }); N(120, 0.4, { vol: 0.7, geser: 0.4 }); break;
      case 'gerhana': N(48, 3.0, { vol: 0.8, geser: 0.7, gema: 0.4 }); N(97, 2.4, { tipe: 'sawtooth', vol: 0.16, geser: 0.5, saring: 700, gema: 0.6 }); B(2.6, 200, { vol: 0.6, tipe: 'lowpass', f2: 3000, masuk: 1.4, coklat: true, gema: 0.5 }); for (const n of [74, 77, 81, 86]) N(hz(n), 2.2, { vol: 0.06, kapan: rnd(0, 0.15), gema: 0.9 }); break;
      case 'tabir': for (const n of [62, 69, 74]) N(hz(n), 1.3, { vol: 0.09, gema: 0.7, masuk: 0.05 }); B(0.7, 1800, { vol: 0.12, q: 5, f2: 3600, gema: 0.6 }); break;
      case 'tangkap': N(hz(86 + (Math.random() * 5 | 0)), 0.3, { vol: 0.07, gema: 0.5 }); break;
      case 'hempas': B(0.6, 400, { vol: 0.7, q: 0.8, f2: 2600, gema: 0.4 }); N(90, 0.5, { vol: 0.8, geser: 0.35 }); break;
      case 'wilayah': N(41, 5, { vol: 0.9, geser: 0.8, masuk: 0.3, gema: 0.5 }); for (const n of [50, 57, 62, 65, 69, 74]) N(hz(n), 4.6, { tipe: 'triangle', vol: 0.07, masuk: 0.6, kapan: rnd(0, 0.4), gema: 0.9 }); B(3, 120, { vol: 0.5, tipe: 'lowpass', f2: 2200, masuk: 1.6, coklat: true }); for (let i = 0; i < 3; i++) this.taiko(0.9, 0.15 + i * 0.32, 60 - i * 6); break;
      case 'bunga': for (const [i, n] of [69, 74, 78, 81, 86].entries()) N(hz(n), 1.8, { vol: 0.10, kapan: i * 0.05, gema: 0.8 }); B(1.4, 2600, { vol: 0.30, q: 1.4, f2: 6200, masuk: 0.12, gema: 0.5 }); N(84, 0.6, { vol: 0.6, geser: 0.5 }); break;
      case 'kelopak': N(hz(88 + (Math.random() * 6 | 0)), 0.35, { vol: 0.08 * v, gema: 0.5 }); B(0.16, 4200, { vol: 0.16 * v, q: 1.6, f2: 7200 }); break;
      case 'meteor': B(0.8, 2600, { vol: 0.22 * v, q: 1.6, f2: 300 }); N(rnd(700, 1100), 0.7, { vol: 0.05 * v, geser: 0.3 }); break;
      // --- ninja
      case 'segel': { const n = [57, 60, 62, 64, 67, 69][p.i || 0]; B(0.06, 1500, { vol: 0.5, q: 0.8 }); B(0.03, 5000, { vol: 0.25, tipe: 'highpass' }); this.petik(n, 0.42, 0.0, null, 0.997, 0.7); N(hz(n + 12), 0.4, { vol: 0.06, gema: 0.6 }); break; }
      case 'jurusSiap': [57, 64, 69, 76].forEach((n, i) => this.petik(n, 0.34, i * 0.045, null, 0.998, 0.8)); this.taiko(0.8, 0.02, 70); N(hz(81), 0.9, { vol: 0.07, gema: 0.8 }); break;
      case 'gagal': this.petik(50, 0.4, 0, null, 0.985, 0.5); this.petik(51, 0.4, 0.02, null, 0.985, 0.5); break;
      case 'api': B(1.8, 500, { vol: 0.85, tipe: 'lowpass', f2: 1800, masuk: 0.12, coklat: true, gema: 0.3 }); B(1.5, 1400, { vol: 0.35, q: 0.7, f2: 500 }); for (let i = 0; i < 10; i++) B(0.03, rnd(1500, 4500), { vol: 0.18, q: 3, kapan: rnd(0.1, 1.5) }); break;
      case 'petir': B(0.05, 6000, { vol: 0.9, tipe: 'highpass', ke: this.serak }); B(0.35, 3800, { vol: 0.8, q: 0.7, f2: 400, ke: this.serak }); for (let i = 0; i < 6; i++) B(0.04, rnd(2500, 7000), { vol: 0.4, q: 2, kapan: 0.03 + i * rnd(0.03, 0.06), ke: this.serak }); B(2.8, 500, { vol: 0.9, tipe: 'lowpass', kapan: 0.12, f2: 50, coklat: true, gema: 1 }); break;
      case 'kicau': for (let i = 0; i < 7; i++) N(rnd(2200, 4200), 0.05, { tipe: 'square', vol: 0.03, kapan: i * 0.03, geser: rnd(0.6, 1.6) }); B(0.25, 5000, { vol: 0.08, q: 3 }); break;
      case 'angin': B(0.5, 900, { vol: 0.7, q: 1.8, f2: 5200, gema: 0.3 }); B(0.9, 2400, { vol: 0.4, q: 3, f2: 600, kapan: 0.1 }); N(1900, 0.35, { vol: 0.07, geser: 0.5, kapan: 0.05, gema: 0.6 }); break;
      case 'air': B(2.6, 420, { vol: 0.9, tipe: 'lowpass', f2: 1500, masuk: 0.7, gema: 0.4 }); B(2.4, 2600, { vol: 0.22, q: 0.5, masuk: 0.9 }); N(60, 2, { vol: 0.5, masuk: 0.5, geser: 0.7 }); break;
      case 'tanah': N(42, 1.8, { vol: 1, geser: 0.6 }); B(1.8, 300, { vol: 1, tipe: 'lowpass', f2: 80, coklat: true, gema: 0.5 }); for (let i = 0; i < 8; i++) B(0.12, rnd(200, 900), { vol: 0.35, q: 2, kapan: i * 0.09 }); break;
      case 'bayangan': B(0.5, 700, { vol: 0.35, tipe: 'lowpass', f2: 200, gema: 0.4 }); for (let i = 0; i < 5; i++) { B(0.10, 900, { vol: 0.3, tipe: 'lowpass', kapan: i * 0.07 }); this.petik(45 + i * 2, 0.2, i * 0.07, null, 0.98, 0.5); } break;
      case 'tebas': B(0.18, 2200, { vol: 0.55, q: 1.4, f2: 7000 }); N(2400, 0.4, { vol: 0.05, gema: 0.5, geser: 0.9 }); break;
      // --- jurus tambahan
      case 'gores': B(0.42, 2600, { vol: 0.15, q: 2.4, f2: 6800, masuk: 0.05, gema: 0.3 }); N(1320, 0.6, { vol: 0.030, geser: 1.6, masuk: 0.08, gema: 0.7 }); break;
      case 'ukur': N(98, 0.8, { vol: 0.42, geser: 0.7 }); N(1976, 0.5, { tipe: 'triangle', vol: 0.07, gema: 0.6 }); B(0.6, 5200, { vol: 0.05, q: 5, f2: 8200, gema: 0.4 }); break;
      case 'detak': { const i = p.i || 1, tepat = i === 7; N(hz(81 + [0, 2, 4, 7, 9, 12, 14, 16, 19, 21][(i - 1) % 10]), tepat ? 0.7 : 0.09, { tipe: tepat ? 'triangle' : 'square', vol: tepat ? 0.15 : 0.035, gema: tepat ? 0.8 : 0.15 }); B(0.02, 5600, { vol: tepat ? 0.4 : 0.2, tipe: 'highpass' }); break; }   // titik ketujuh berbunyi lebih panjang: di situlah garisnya akan terbelah
      case 'belah': B(0.09, 6800, { vol: 0.5, tipe: 'highpass', ke: this.serak }); N(2794, 0.9, { vol: 0.045, geser: 0.985, gema: 0.9 }); N(74, 0.6, { vol: 0.7, geser: 0.4 }); B(1.1, 420, { vol: 0.4, tipe: 'lowpass', f2: 70, coklat: true, kapan: 0.05, gema: 0.4 }); break;
      case 'kokusen': N(52, 0.26, { tipe: 'sawtooth', vol: 0.22, geser: 5, masuk: 0.2, saring: 1800 }); for (let i = 0; i < 5; i++) B(0.035, rnd(3000, 7600), { vol: 0.42, q: 1.6, kapan: i * rnd(0.03, 0.05), ke: this.serak }); break;
      case 'tinju': N(150, 0.32, { vol: 0.9, geser: 0.2, ke: this.serak }); N(44, 1.7, { vol: 0.95, geser: 0.55, gema: 0.3 }); B(0.05, 3600, { vol: 0.6, tipe: 'highpass', ke: this.serak }); this._redamMusik(0.25, 0.8); break;
      case 'tekan': N(46, 1.3, { vol: 0.85, geser: 0.45, gema: 0.3 }); B(0.9, 900, { vol: 0.4, q: 0.7, f2: 140, gema: 0.4 }); break;
      case 'meteorTurun': N(34, 3.3, { vol: 0.62, geser: 1.9, masuk: 3.0 }); B(3.3, 160, { vol: 0.75, tipe: 'lowpass', q: 0.5, f2: 1500, masuk: 3.0, coklat: true }); N(1400, 2.9, { vol: 0.022, geser: 0.32, masuk: 0.5, gema: 0.6 }); break;
      case 'tumbuk': N(36, 3.2, { vol: 1.1, geser: 0.55 }); N(110, 0.5, { vol: 1, geser: 0.22, ke: this.serak }); B(4.2, 320, { vol: 1, tipe: 'lowpass', q: 0.4, f2: 40, coklat: true, gema: 0.8 }); for (let i = 0; i < 16; i++) B(0.14, rnd(240, 1500), { vol: 0.22, q: 2.5, kapan: 0.5 + i * rnd(0.10, 0.17), gema: 0.3 }); this._redamMusik(0.15, 2.2); break;
      case 'gong': N(41, 5.5, { vol: 0.7, geser: 0.93, gema: 0.5 }); for (const [i, r] of [1, 1.48, 2.09, 2.76].entries()) N(82.4 * r, 5 - i, { vol: 0.11 / (i + 1), gema: 0.9 }); break;
      case 'sayat': B(0.13, 3600, { vol: 0.42 * v, q: 1.5, f2: 9000 }); N(rnd(2900, 3700), 0.3, { vol: 0.028 * v, geser: 0.96, gema: 0.7 }); break;
      case 'jaring': for (let i = 0; i < 9; i++) B(0.12, rnd(2600, 5200), { vol: 0.34, q: 1.4, f2: 9500, kapan: i * 0.045 }); N(3136, 1.6, { vol: 0.05, geser: 0.97, kapan: 0.36, gema: 1 }); N(58, 1.2, { vol: 0.8, kapan: 0.34, geser: 0.5 }); break;
      case 'retak': for (let i = 0; i < 12; i++) B(0.022, rnd(2600, 8200), { vol: 0.34, q: 2, kapan: Math.pow(rnd(0, 1), 0.6), tipe: 'bandpass', gema: 0.3 }); N(64, 1.0, { vol: 0.35, geser: 1.6, masuk: 0.8 }); break;
      case 'pecahKaca': B(0.4, 5200, { vol: 0.6, tipe: 'highpass', gema: 0.5 }); N(62, 1.0, { vol: 0.9, geser: 0.45 }); for (let i = 0; i < 22; i++) N(rnd(2100, 6800), rnd(0.12, 0.5), { vol: rnd(0.012, 0.04), kapan: 0.06 + Math.pow(Math.random(), 1.6) * 2.4, gema: 0.8 }); this._redamMusik(0.3, 1.2); break;
      case 'kanji': this.taiko(0.6 * K, 0, 62); B(0.06, 2200, { vol: 0.3 }); break;
      case 'kuas': B(0.26, 1500, { vol: 0.2, q: 0.9, f2: 5200, masuk: 0.05 }); break;
      case 'gerus': N(33, 3.6, { vol: 0.7, masuk: 0.35, geser: 1.15 }); B(3.8, 190, { vol: 0.95, tipe: 'lowpass', q: 0.5, f2: 90, coklat: true, masuk: 0.3 }); for (let i = 0; i < 12; i++) B(0.12, rnd(220, 1300), { vol: 0.2, q: 2.2, kapan: 0.15 + i * rnd(0.2, 0.28) }); break;
      case 'roboh': N(38, 3, { vol: 0.75 * v, geser: 0.6, masuk: 0.06 }); B(4, 420, { vol: 0.85 * v, tipe: 'lowpass', q: 0.4, f2: 50, coklat: true, gema: 0.6, masuk: 0.12 }); for (let i = 0; i < 12; i++) B(0.14, rnd(300, 2000), { vol: 0.2 * v, q: 2.4, kapan: 0.1 + i * 0.21, gema: 0.25 }); break;
      // --- gerak pemain
      case 'langkah': B(0.09, 700, { vol: 0.16, tipe: 'lowpass' }); B(0.12, 3400, { vol: 0.05, q: 0.8 }); break;
      case 'lepasLandas': B(1.1, 300, { vol: 0.5, q: 0.9, f2: 2800, masuk: 0.05, gema: 0.25 }); N(78, 0.6, { vol: 0.7, geser: 0.45 }); break;
      case 'mendarat': N(66, 0.45, { vol: 0.8 * v, geser: 0.45 }); B(0.4, 520, { vol: 0.5 * v, tipe: 'lowpass', f2: 120, gema: 0.15 }); break;
      // --- permainan
      case 'hitung': this.taiko(0.7, 0, 90); N(660, 0.2, { tipe: 'triangle', vol: 0.12 }); break;
      case 'mulai': this.taiko(1, 0, 66); [62, 69, 74, 81].forEach((n, i) => N(hz(n), 0.8, { tipe: 'triangle', vol: 0.12, kapan: i * 0.05, gema: 0.6 })); break;
      case 'bintang': N(hz(81 + (p.i || 0) * 4), 0.8, { tipe: 'triangle', vol: 0.18, gema: 0.6 }); N(hz(93 + (p.i || 0) * 4), 0.5, { vol: 0.07, kapan: 0.04, gema: 0.6 }); break;
      case 'menang': [62, 66, 69, 74, 78, 81, 86].forEach((n, i) => N(hz(n), 0.9, { tipe: 'triangle', vol: 0.13, kapan: i * 0.09, gema: 0.6 })); this.taiko(0.9, 0); this.taiko(0.9, 0.36); this.taiko(1, 0.72); break;
      case 'kalah': [62, 58, 55, 50].forEach((n, i) => N(hz(n), 0.8, { tipe: 'triangle', vol: 0.15, kapan: i * 0.22, gema: 0.6 })); this.taiko(0.7, 0.9, 55); break;
      case 'waktu': N(980, 0.09, { tipe: 'square', vol: 0.05 }); break;
    }
  }

  // ---------------------------------------------------------------- seruan jurus
  // rapal = bagian awal yang diucapkan selagi tenaga diisi; berhenti sendiri begitu nama jurusnya diserukan atau tangannya dibuka
  ucap(kunci, rapal = false, redam = 0) {   // redam = sisa keras efek selagi namanya diserukan (0 = menurut panjang seruannya)
    if (!this.ucapOn || !this.on) return; this.hentiUcap(0.025); const b = this.seru[kunci], C = this.ctx; if (!b || !C) return this._ucapBrowser(kunci);
    const s = C.createBufferSource(), g = C.createGain(), x = C.createGain(), a = { s, g, rapal }; s.buffer = b; g.gain.value = rapal ? 0.9 : 1.15; x.gain.value = rapal ? 0.22 : 0.42; s.connect(g).connect(this.vokal); g.connect(x).connect(this.gema); s.onended = () => { if (this._ucapan === a) this._ucapan = null; }; s.start(); this._ucapan = a; this._redamMusik(rapal ? 0.6 : 0.35, b.duration + 0.3); if (!rapal) this._redamEfek(redam || (b.duration > 1 ? 0.4 : 0.6), b.duration * 0.9);
  }
  hentiUcap(w = 0.06) { const a = this._ucapan; if (!a) return; this._ucapan = null; this._padam(a, w); }
  hentiRapal() { if (this._ucapan?.rapal) this.hentiUcap(0.07); }
  _ucapBrowser(kunci) {   // cadangan kalau rekaman tidak termuat
    if (!window.speechSynthesis || !this.teksSeru[kunci]) return; try { const S = speechSynthesis; if (!this._v) this._v = S.getVoices().find(x => /^ja/i.test(x.lang)) || null; S.cancel(); const u = new SpeechSynthesisUtterance(this.teksSeru[kunci]); if (this._v) u.voice = this._v; u.lang = 'ja-JP'; u.rate = 0.95; u.pitch = 0.6; S.speak(u); if (this.ctx) this._redamMusik(0.45, 1.4); } catch (e) { /* suara ucapan tidak tersedia */ }
  }

  // ---------------------------------------------------------------- musik: lapisan bertambah saat aksi memanas
  _musik() {
    const L = { kosmik: { bpm: 92, akor: [[50, 57, 62, 65], [46, 53, 58, 62], [48, 55, 60, 64], [45, 52, 57, 61]], lead: [74, -1, -1, 77, -1, 76, -1, 72, 74, -1, -1, -1, 69, -1, -1, -1, 70, -1, -1, 74, -1, 72, -1, 69, 67, -1, 69, -1, 64, -1, -1, -1] },
      ninja: { bpm: 116, akor: [[45, 52, 57, 60], [45, 52, 57, 59], [41, 48, 53, 57], [40, 47, 52, 56]], lead: [69, -1, 72, 71, 69, -1, 64, -1, 65, -1, 64, -1, 60, 59, 57, -1, 57, -1, 59, 60, 64, -1, 65, 64, 69, -1, 71, -1, 72, 71, 69, -1] } }[this.lagu];
    const m = this.mus, st = 60 / L.bpm / 4; this._berikut = this.ctx.currentTime + 0.1;
    const detak = () => {
      const C = this.ctx; if (C.state !== 'running') return; this._tegang += (this.tegang - this._tegang) * 0.03; if (this._berikut < C.currentTime) this._berikut = C.currentTime + 0.05;
      while (this._berikut < C.currentTime + 0.3) {
        const k = this._berikut - C.currentTime, i = this.langkah16, b = Math.floor(i / 16) % 4, s = i % 16, ak = L.akor[b], T = this._tegang; const N = (n, d, o) => this.nada(hz(n), d, { ke: m, kapan: k, ...o });
        if (this.lagu === 'kosmik') {
          if (s === 0) { for (const n of ak) { N(n, 60 / L.bpm * 4.4, { tipe: 'sawtooth', vol: 0.045, masuk: 0.7, saring: 520 + T * 1500, gema: 0.25 }); N(n + 0.07, 60 / L.bpm * 4.4, { tipe: 'sawtooth', vol: 0.04, masuk: 0.9, saring: 480 + T * 1200 }); } N(ak[0] - 12, 2.2, { vol: 0.34 }); }
          if (s % 2 === 0) { const n = ak[[0, 2, 1, 3, 2, 1, 3, 2][s / 2]] + 24; N(n, 0.7, { vol: 0.05 + T * 0.03, gema: 0.35 }); }
          const l = L.lead[i % 32]; if (l > 0 && (Math.floor(i / 64) % 2 === 1 || T > 0.5)) N(l + 12, 0.9, { tipe: 'triangle', vol: 0.075, gema: 0.5 });
          if (T > 0.22) { if (s === 0 || s === 6 || s === 10) this.taiko(0.55 * T + 0.15, k, 62, m); if (s % 4 === 2) this.desis(0.05, 7000, { vol: 0.07 * T, kapan: k, ke: m, tipe: 'highpass' }); }
          if (T > 0.55) { if (s % 2 === 0) N(ak[0] - 12 + (s % 8 === 6 ? 12 : 0), 0.18, { tipe: 'sawtooth', vol: 0.15 * T, saring: 700 }); if (s === 4 || s === 12) this.desis(0.16, 1700, { vol: 0.28 * T, kapan: k, ke: m, q: 0.8, gema: 0.15 }); }
        } else {
          if (s === 0) { N(ak[0] - 12, 1.6, { vol: 0.32 }); for (const n of ak) N(n + 12, 2, { tipe: 'triangle', vol: 0.028, masuk: 0.3, gema: 0.3 }); }
          const pola = [0, -1, 2, -1, 1, 2, -1, 3, 0, -1, 2, 3, 1, -1, 2, -1][s]; if (pola >= 0) this.petik(ak[pola] + 12, 0.15 + (s % 4 === 0 ? 0.07 : 0), k, m, 0.994, 0.75);
          const l = L.lead[i % 32]; if (l > 0 && (Math.floor(i / 64) % 2 === 1 || T > 0.45)) { this.petik(l + 12, 0.20, k, m, 0.996, 0.85); if (T > 0.4) { N(l + 12, 0.35, { vol: 0.06, masuk: 0.04, gema: 0.4 }); this.desis(0.25, hz(l + 24), { vol: 0.02, q: 9, kapan: k, ke: m }); } }
          if (s === 0 || (s === 10 && T > 0.15)) this.taiko(0.42 + 0.35 * T, k, 70, m); if (T > 0.25 && (s === 6 || s === 12 || s === 14)) this.taiko(0.4 * T, k, 105, m); if (s % 4 === 2) this.desis(0.04, 6500, { vol: 0.05 + 0.05 * T, kapan: k, ke: m, tipe: 'highpass' }); if (T > 0.6 && s % 2 === 1) this.desis(0.03, 9000, { vol: 0.05 * T, kapan: k, ke: m, tipe: 'highpass' }); if (T > 0.5 && (s === 4 || s === 12)) this.desis(0.07, 1100, { vol: 0.35 * T, kapan: k, ke: m, q: 2.5 });
        }
        this._berikut += st; this.langkah16++;
      }
    }; setInterval(detak, 70);
  }
}
