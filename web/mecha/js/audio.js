// Suara MECHA RAKSASA: semua dibuat langsung dengan WebAudio (tanpa file suara).
// Musik: menu (santai), tempur, bos. Efek: langkah, tinju, ledakan, sinar, perisai, roket, runtuh, guruh, hujan.
const hz = n => 440 * Math.pow(2, (n - 69) / 12);

const LAGU = {
  menu: { bpm: 96, akor: [[48, 52, 55], [45, 48, 52], [41, 45, 48], [43, 47, 50]],
    melodi: [72, -1, -1, 74, 76, -1, 74, -1, 72, -1, 69, -1, 67, -1, -1, -1, 69, -1, 72, -1, 74, -1, 72, 69, 67, -1, 64, -1, 67, -1, -1, -1] },
  tempur: { bpm: 132, akor: [[45, 48, 52], [41, 45, 48], [43, 47, 50], [40, 43, 47]],
    melodi: [69, -1, 72, -1, 76, -1, 74, 72, 74, -1, 72, -1, 69, -1, 67, -1, 65, -1, 69, -1, 72, -1, 74, -1, 76, -1, 79, -1, 76, -1, 74, -1] },
  bos: { bpm: 146, akor: [[50, 53, 57], [46, 50, 53], [48, 52, 55], [45, 49, 52]],
    melodi: [74, 74, -1, 77, -1, 74, 72, -1, 70, -1, 69, -1, 70, 72, -1, -1, 74, 74, -1, 77, -1, 81, 79, -1, 77, -1, 76, -1, 73, -1, -1, -1] },
};

export class Suara {
  constructor() { this.ctx = null; this.on = true; this.musikOn = true; this._next = 0; this._step = 0; this.lagu = 'menu'; this.batas = {}; }

  start() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const C = this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    this.master = C.createGain(); this.master.gain.value = this.on ? 0.8 : 0;
    const comp = C.createDynamicsCompressor(); comp.threshold.value = -16; comp.ratio.value = 4;
    this.master.connect(comp).connect(C.destination);
    this.musik = C.createGain(); this.musik.gain.value = this.musikOn ? 0.3 : 0; this.musik.connect(this.master);
    this.sfx = C.createGain(); this.sfx.gain.value = 0.9; this.sfx.connect(this.master);
    const len = C.sampleRate * 2;
    this.noise = C.createBuffer(1, len, C.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    // suara terus-menerus: dengung sinar, sinar bos, servo lengan, hujan
    const loopOsc = (tipe, f, lpF) => {
      const o = C.createOscillator(); o.type = tipe; o.frequency.value = f;
      const o2 = C.createOscillator(); o2.type = tipe; o2.frequency.value = f * 1.007;
      const lp = C.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = lpF; lp.Q.value = 4;
      const g = C.createGain(); g.gain.value = 0;
      o.connect(lp); o2.connect(lp); lp.connect(g).connect(this.sfx); o.start(); o2.start();
      return { o, o2, lp, g };
    };
    const loopNoise = (tipe, f, q) => {
      const s = C.createBufferSource(); s.buffer = this.noise; s.loop = true;
      const fl = C.createBiquadFilter(); fl.type = tipe; fl.frequency.value = f; fl.Q.value = q;
      const g = C.createGain(); g.gain.value = 0;
      s.connect(fl).connect(g).connect(this.sfx); s.start();
      return { g, fl };
    };
    this.dengung = loopOsc('sawtooth', 110, 1800);
    this.dengungN = loopNoise('bandpass', 2400, 1.2);
    this.dengungBos = loopOsc('sawtooth', 70, 900);
    this.servoN = loopNoise('bandpass', 900, 3);
    this.hujanN = loopNoise('lowpass', 1400, 0.4);
    this.mulaiMusik();
  }

  setOn(v) { this.on = v; if (this.master) this.master.gain.setTargetAtTime(v ? 0.8 : 0, this.ctx.currentTime, 0.05); }
  setMusik(v) { this.musikOn = v; if (this.musik) this.musik.gain.setTargetAtTime(v ? 0.3 : 0, this.ctx.currentTime, 0.1); }
  ganti(lagu) { if (this.lagu !== lagu) { this.lagu = lagu; this._step = 0; } }

  sinar(on) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    this.dengung.g.gain.setTargetAtTime(on ? 0.12 : 0, t, 0.05);
    this.dengungN.g.gain.setTargetAtTime(on ? 0.18 : 0, t, 0.05);
    if (on) { const f = 105 + Math.random() * 12; this.dengung.o.frequency.setTargetAtTime(f, t, 0.02); this.dengung.o2.frequency.setTargetAtTime(f * 1.5, t, 0.02); }
  }
  sinarBos(on) { if (!this.ctx) return; this.dengungBos.g.gain.setTargetAtTime(on ? 0.16 : 0, this.ctx.currentTime, 0.06); }
  servo(level) { if (!this.ctx) return; const t = this.ctx.currentTime; this.servoN.g.gain.setTargetAtTime(Math.min(0.12, level * 0.012), t, 0.08); this.servoN.fl.frequency.setTargetAtTime(600 + level * 60, t, 0.1); }
  hujan(on) { if (!this.ctx) return; this.hujanN.g.gain.setTargetAtTime(on ? 0.16 : 0, this.ctx.currentTime, 0.5); }
  diam() { if (!this.ctx) return; this.sinar(false); this.sinarBos(false); this.servo(0); }

  nada(f, dur, tipe = 'sine', vol = 0.3, kapan = 0, tujuan = null, geser = 0) {
    const C = this.ctx; if (!C) return;
    const t = C.currentTime + kapan;
    const o = C.createOscillator(); o.type = tipe; o.frequency.setValueAtTime(f, t);
    if (geser) o.frequency.exponentialRampToValueAtTime(Math.max(20, f * geser), t + dur);
    const g = C.createGain();
    g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(vol, t + 0.008);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g).connect(tujuan || this.sfx); o.start(t); o.stop(t + dur + 0.05);
  }
  desis(dur, f, vol, tipe = 'bandpass', q = 1, kapan = 0, f2 = 0, tujuan = null) {
    const C = this.ctx; if (!C) return;
    const t = C.currentTime + kapan;
    const s = C.createBufferSource(); s.buffer = this.noise;
    s.playbackRate.value = 0.8 + Math.random() * 0.4;
    const fl = C.createBiquadFilter(); fl.type = tipe; fl.frequency.setValueAtTime(f, t); fl.Q.value = q;
    if (f2) fl.frequency.exponentialRampToValueAtTime(f2, t + dur);
    const g = C.createGain(); g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(fl).connect(g).connect(tujuan || this.sfx); s.start(t, Math.random()); s.stop(t + dur + 0.05);
  }

  main(nama) {
    if (!this.ctx) return;
    // batasi suara yang sama agar tidak menumpuk
    const now = this.ctx.currentTime, jeda = { langkah: 0.12, pukul: 0.05, letup: 0.04, tembak: 0.05, ledakKecil: 0.06, puing: 0.08 }[nama] ?? 0.02;
    if ((this.batas[nama] || 0) > now) return;
    this.batas[nama] = now + jeda;
    switch (nama) {
      case 'klik': this.nada(880, 0.06, 'triangle', 0.15); break;
      case 'langkah': this.nada(55, 0.35, 'sine', 0.55, 0, null, 0.5); this.desis(0.25, 300, 0.35, 'lowpass', 0.7); this.desis(0.06, 2500, 0.06, 'highpass'); break;
      case 'hentak': this.nada(48, 0.6, 'sine', 0.8, 0, null, 0.4); this.desis(0.6, 500, 0.7, 'lowpass', 0.6, 0, 80); break;
      case 'hentakBesar': this.nada(38, 1.2, 'sine', 1, 0, null, 0.4); this.desis(1.4, 700, 0.9, 'lowpass', 0.6, 0, 60); this.desis(0.3, 2000, 0.3, 'bandpass'); break;
      case 'pukul': this.nada(110, 0.18, 'sine', 0.6, 0, null, 0.45); this.desis(0.12, 1800, 0.45, 'bandpass', 1.2); for (const f of [740, 1110]) this.nada(f, 0.25, 'square', 0.04); break;
      case 'pukulBesi': this.nada(90, 0.25, 'sine', 0.7, 0, null, 0.4); for (const f of [420, 630, 950]) this.nada(f, 0.7, 'sine', 0.1); this.desis(0.1, 4000, 0.25, 'highpass'); break;
      case 'tangkis': for (const f of [1320, 1980]) this.nada(f, 0.35, 'triangle', 0.12); this.desis(0.08, 5000, 0.3, 'highpass'); break;
      case 'tangkisPerisai': this.nada(520, 0.25, 'sawtooth', 0.1, 0, null, 2.2); this.nada(1040, 0.3, 'sine', 0.12, 0, null, 1.5); this.desis(0.2, 3000, 0.25, 'bandpass', 3); break;
      case 'runtuh': this.desis(2.2, 600, 0.9, 'lowpass', 0.5, 0, 90); this.nada(50, 1.6, 'sine', 0.5, 0.05, null, 0.6);
        for (let i = 0; i < 6; i++) this.desis(0.15, 1200 + Math.random() * 1500, 0.25, 'bandpass', 2, 0.1 + i * 0.22); break;
      case 'puing': this.desis(0.25, 900, 0.35, 'lowpass', 1); break;
      case 'ledak': this.desis(1.6, 900, 1.0, 'lowpass', 0.7, 0, 60); this.nada(65, 1.0, 'sine', 0.9, 0, null, 0.3); this.desis(0.4, 3000, 0.4, 'highpass'); break;
      case 'ledakKecil': this.desis(0.7, 1200, 0.6, 'lowpass', 0.7, 0, 120); this.nada(90, 0.4, 'sine', 0.5, 0, null, 0.4); break;
      case 'ledakBesar': this.desis(3, 700, 1, 'lowpass', 0.6, 0, 40); this.nada(45, 2.2, 'sine', 1, 0, null, 0.3); this.desis(0.6, 3000, 0.5, 'highpass'); break;
      case 'letup': this.desis(0.12, 2000, 0.35, 'bandpass', 1.5); this.nada(300, 0.08, 'square', 0.08, 0, null, 0.4); break;
      case 'tembak': this.nada(1400, 0.16, 'square', 0.08, 0, null, 0.3); this.nada(700, 0.16, 'sawtooth', 0.05, 0, null, 0.3); break;
      case 'meriam': this.nada(80, 0.3, 'sine', 0.5, 0, null, 0.5); this.desis(0.25, 800, 0.4, 'lowpass', 1); break;
      case 'rudal': this.desis(0.8, 500, 0.4, 'bandpass', 1.5, 0, 2500); break;
      case 'hantam': this.nada(70, 0.35, 'sine', 0.6, 0, null, 0.5); this.desis(0.3, 900, 0.5, 'lowpass', 1); break;
      case 'sinarMulai': this.nada(200, 0.4, 'sawtooth', 0.12, 0, null, 4); this.desis(0.4, 800, 0.3, 'bandpass', 2, 0, 5000); break;
      case 'perisai': this.nada(300, 0.35, 'sine', 0.15, 0, null, 2.5); this.nada(450, 0.35, 'triangle', 0.08, 0.05, null, 2.2); break;
      case 'roket': this.desis(0.9, 400, 0.6, 'bandpass', 1.2, 0, 3000); this.nada(120, 0.3, 'sawtooth', 0.15, 0, null, 3); break;
      case 'roketSiap': this.nada(880, 0.1, 'triangle', 0.12); this.nada(1320, 0.15, 'triangle', 0.12, 0.08); break;
      case 'pasang': this.nada(200, 0.1, 'square', 0.15, 0, null, 0.6); this.desis(0.06, 3000, 0.2, 'highpass'); break;
      case 'ambil': this.nada(180, 0.15, 'triangle', 0.25, 0, null, 1.6); this.desis(0.1, 1500, 0.2, 'bandpass'); break;
      case 'lempar': this.desis(0.45, 600, 0.45, 'bandpass', 1.5, 0, 2200); break;
      case 'mulai': [392, 523, 659, 784].forEach((f, i) => this.nada(f, 0.18, 'square', 0.1, i * 0.08)); break;
      case 'hitung': this.nada(660, 0.15, 'square', 0.12); break;
      case 'hitungAkhir': this.nada(1320, 0.4, 'square', 0.14); break;
      case 'gelombang': [220, 277, 330].forEach((f, i) => this.nada(f, 0.9, 'sawtooth', 0.08, i * 0.02)); this.nada(110, 0.9, 'square', 0.1); break;
      case 'bos': for (let i = 0; i < 4; i++) { this.nada(440, 0.35, 'sawtooth', 0.12, i * 0.5, null, 0.7); this.nada(220, 0.35, 'square', 0.08, i * 0.5 + 0.02, null, 0.7); } break;
      case 'bintang': [1047, 1319, 1568, 2093].forEach((f, i) => this.nada(f, 0.35, 'triangle', 0.22, i * 0.06)); break;
      case 'menang':
        [523, 659, 784, 1047, 784, 1047, 1319].forEach((f, i) => this.nada(f, 0.35, 'square', 0.12, i * 0.12));
        [262, 330, 392, 523].forEach((f, i) => this.nada(f, 1.4, 'triangle', 0.18, 0.5 + i * 0.02)); break;
      case 'kalah': [392, 349, 311, 262].forEach((f, i) => this.nada(f, 0.45, 'triangle', 0.22, i * 0.2)); this.nada(60, 1.5, 'sine', 0.5, 0.8, null, 0.5); break;
      case 'ko': this.nada(90, 1.2, 'sawtooth', 0.2, 0, null, 0.3); [784, 659, 523].forEach((f, i) => this.nada(f, 0.3, 'square', 0.12, 0.3 + i * 0.15)); break;
      case 'foto': this.desis(0.06, 3000, 0.4, 'highpass'); this.desis(0.08, 2000, 0.3, 'highpass', 1, 0.09); break;
      case 'guruh': this.desis(2.8, 400, 0.9, 'lowpass', 0.5, 0.15, 50); this.nada(40, 2, 'sine', 0.5, 0.1, null, 0.6); break;
    }
  }

  // ------------------------------------------------------------------ musik (dijadwalkan ke depan)
  mulaiMusik() {
    const tick = () => {
      if (!this.ctx) return;
      const C = this.ctx;
      const L = LAGU[this.lagu] || LAGU.menu;
      const step = 60 / L.bpm / 4;
      while (this._next < C.currentTime + 0.25) {
        if (this._next < C.currentTime) this._next = C.currentTime + 0.05;
        const t = this._next - C.currentTime;
        const i = this._step % 64;
        const bar = Math.floor(i / 16) % 4;
        const ak = L.akor[bar];
        const mus = this.musik;
        if (this.lagu === 'menu') {
          if (i % 16 === 0) for (const n of ak) this.nada(hz(n), 1.9, 'triangle', 0.07, t, mus);
          if (i % 2 === 0) this.nada(hz(ak[(i / 2) % 3] + 12), 0.25, 'sine', 0.07, t, mus);
          if (i % 8 === 0) this.nada(hz(ak[0] - 12), 0.6, 'triangle', 0.22, t, mus);
          const m = L.melodi[i % 32];
          if (m > 0 && this._step % 128 >= 64) this.nada(hz(m), 0.4, 'triangle', 0.1, t, mus);
          if (i % 8 === 4) this.desisMusik(t, 0.05, 8000, 0.05);
        } else {
          const bos = this.lagu === 'bos';
          // bass berdenyut per 1/8
          if (i % 2 === 0) this.nada(hz(ak[0] - 24 + (i % 8 === 6 ? 12 : 0)), 0.16, 'sawtooth', 0.16, t, mus);
          // drum
          if (i % 8 === 0 || (bos && i % 8 === 3) || i % 16 === 10) this.nada(62, 0.22, 'sine', 0.55, t, mus, 0.35);
          if (i % 8 === 4) { this.desisMusik(t, 0.14, 1800, 0.28, 'bandpass'); this.nada(190, 0.08, 'triangle', 0.12, t, mus, 0.6); }
          if (i % 2 === 1 || bos) this.desisMusik(t, 0.03, 9000, 0.045);
          // akor "brass" saat ganti bar
          if (i % 16 === 0) for (const n of ak) { this.nada(hz(n + 12), 0.5, 'sawtooth', 0.045, t, mus); this.nada(hz(n + 12) * 1.005, 0.5, 'square', 0.03, t, mus); }
          if (i % 16 === 6 || i % 16 === 8) for (const n of ak) this.nada(hz(n + 12), 0.12, 'square', 0.03, t, mus);
          // melodi
          const m = L.melodi[i % 32];
          if (m > 0) { this.nada(hz(m), 0.22, 'square', 0.055, t, mus); this.nada(hz(m + 12), 0.1, 'triangle', 0.03, t, mus); }
          // arpeggio
          if (i % 2 === 1) this.nada(hz(ak[(i >> 1) % 3] + 24), 0.08, 'triangle', 0.025, t, mus);
        }
        this._next += step; this._step++;
      }
    };
    this._next = this.ctx.currentTime + 0.1;
    setInterval(tick, 60);
  }
  desisMusik(kapan, dur, f, vol, tipe = 'highpass') {
    const C = this.ctx, t = C.currentTime + kapan;
    const s = C.createBufferSource(); s.buffer = this.noise;
    const fl = C.createBiquadFilter(); fl.type = tipe; fl.frequency.value = f;
    const g = C.createGain(); g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(fl).connect(g).connect(this.musik); s.start(t, Math.random()); s.stop(t + dur + 0.02);
  }
}
