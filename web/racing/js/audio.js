// Suara RACING TEAM: semua dibuat langsung dengan WebAudio (tanpa file suara).
export class Suara {
  constructor() { this.ctx = null; this.on = true; this.musikOn = true; this._next = 0; this._step = 0; }

  start() {
    if (this.ctx) { if (this.ctx.state === 'suspended') this.ctx.resume(); return; }
    const C = this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    this.master = C.createGain(); this.master.gain.value = this.on ? 0.8 : 0;
    const comp = C.createDynamicsCompressor(); comp.threshold.value = -14; comp.ratio.value = 4;
    this.master.connect(comp).connect(C.destination);
    this.musik = C.createGain(); this.musik.gain.value = 0.32; this.musik.connect(this.master);
    this.sfx = C.createGain(); this.sfx.gain.value = 0.9; this.sfx.connect(this.master);
    const len = C.sampleRate * 2;
    this.noise = C.createBuffer(1, len, C.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    // mesin: dua gergaji + filter, volume & nada mengikuti putaran
    this.mesinG = C.createGain(); this.mesinG.gain.value = 0;
    const lp = C.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 700; lp.Q.value = 3;
    this.mesinLP = lp;
    this.osc = [55, 55.7, 110.3].map((f, i) => {
      const o = C.createOscillator(); o.type = i === 2 ? 'square' : 'sawtooth'; o.frequency.value = f;
      const g = C.createGain(); g.gain.value = i === 2 ? 0.25 : 0.5;
      o.connect(g).connect(lp); o.start(); return o;
    });
    lp.connect(this.mesinG).connect(this.sfx);
    // desis roket & angin
    const loopNoise = (type, f, q) => {
      const s = C.createBufferSource(); s.buffer = this.noise; s.loop = true;
      const fl = C.createBiquadFilter(); fl.type = type; fl.frequency.value = f; fl.Q.value = q;
      const g = C.createGain(); g.gain.value = 0;
      s.connect(fl).connect(g).connect(this.sfx); s.start();
      return { g, fl };
    };
    this.roketN = loopNoise('bandpass', 900, 0.6);
    this.anginN = loopNoise('lowpass', 500, 0.5);
    this.mulaiMusik();
  }

  setOn(v) { this.on = v; if (this.master) this.master.gain.setTargetAtTime(v ? 0.8 : 0, this.ctx.currentTime, 0.05); }
  setMusik(v) { this.musikOn = v; if (this.musik) this.musik.gain.setTargetAtTime(v ? 0.32 : 0, this.ctx.currentTime, 0.1); }

  // dipanggil tiap frame saat mengemudi
  mesin(putar, gas, roket, angin) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    const f = 48 + Math.min(1, Math.abs(putar) / 45) * 95 + gas * 12;
    this.osc[0].frequency.setTargetAtTime(f, t, 0.05); this.osc[1].frequency.setTargetAtTime(f * 1.012, t, 0.05);
    this.osc[2].frequency.setTargetAtTime(f * 2.01, t, 0.05);
    this.mesinLP.frequency.setTargetAtTime(380 + gas * 900 + Math.abs(putar) * 8, t, 0.08);
    this.mesinG.gain.setTargetAtTime(this.adaMesin ? 0.05 + gas * 0.11 : 0, t, 0.08);
    this.roketN.g.gain.setTargetAtTime(roket ? 0.55 : 0, t, 0.04);
    this.anginN.g.gain.setTargetAtTime(Math.min(0.35, angin * angin * 0.0016), t, 0.2);
    this.anginN.fl.frequency.setTargetAtTime(300 + angin * 40, t, 0.2);
  }
  diam() {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    for (const g of [this.mesinG.gain, this.roketN.g.gain, this.anginN.g.gain]) g.setTargetAtTime(0, t, 0.05);
  }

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
  desis(dur, f, vol, tipe = 'bandpass', q = 1, kapan = 0, f2 = 0) {
    const C = this.ctx; if (!C) return;
    const t = C.currentTime + kapan;
    const s = C.createBufferSource(); s.buffer = this.noise;
    s.playbackRate.value = 0.8 + Math.random() * 0.4;
    const fl = C.createBiquadFilter(); fl.type = tipe; fl.frequency.setValueAtTime(f, t); fl.Q.value = q;
    if (f2) fl.frequency.exponentialRampToValueAtTime(f2, t + dur);
    const g = C.createGain(); g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(fl).connect(g).connect(this.sfx); s.start(t, Math.random()); s.stop(t + dur + 0.05);
  }

  main(nama) {
    if (!this.ctx) return;
    switch (nama) {
      case 'klik': this.nada(880, 0.06, 'triangle', 0.15); break;
      case 'pasang': this.nada(240, 0.09, 'triangle', 0.35, 0, null, 0.6); this.desis(0.05, 2400, 0.12, 'highpass'); break;
      case 'buang': this.nada(320, 0.12, 'triangle', 0.25, 0, null, 0.4); break;
      case 'kayu': this.desis(0.18, 1400, 0.7, 'bandpass', 3); this.nada(160, 0.12, 'square', 0.12, 0, null, 0.5); break;
      case 'besi': for (const f of [520, 780, 1170]) this.nada(f, 0.6, 'sine', 0.12); this.desis(0.08, 5000, 0.25, 'highpass'); break;
      case 'ledak':
        this.desis(1.6, 900, 1.0, 'lowpass', 0.7, 0, 60);
        this.nada(70, 1.0, 'sine', 0.9, 0, null, 0.3); this.desis(0.4, 3000, 0.4, 'highpass'); break;
      case 'pop': this.desis(0.08, 2600, 0.6, 'bandpass', 1.5); this.nada(900, 0.06, 'square', 0.15, 0, null, 0.3); break;
      case 'cebur': this.desis(1.0, 1800, 0.8, 'lowpass', 0.8, 0, 200); this.nada(220, 0.5, 'sine', 0.3, 0.05, null, 0.5); break;
      case 'bintang': [1047, 1319, 1568, 2093].forEach((f, i) => this.nada(f, 0.35, 'triangle', 0.22, i * 0.06)); break;
      case 'menang':
        [523, 659, 784, 1047, 784, 1047, 1319].forEach((f, i) => this.nada(f, 0.35, 'square', 0.12, i * 0.12));
        [262, 330, 392, 523].forEach((f, i) => this.nada(f, 1.2, 'triangle', 0.18, 0.5 + i * 0.02)); break;
      case 'gagal': [392, 349, 311, 262].forEach((f, i) => this.nada(f, 0.4, 'triangle', 0.22, i * 0.18)); break;
      case 'mulai': [392, 523, 659, 784].forEach((f, i) => this.nada(f, 0.18, 'square', 0.1, i * 0.08)); break;
      case 'payung': this.desis(0.35, 600, 0.5, 'lowpass', 1, 0, 2400); break;
      case 'magnet': this.nada(110, 0.4, 'sawtooth', 0.15, 0, null, 2); break;
      case 'mentok': this.nada(90, 0.15, 'sine', 0.5, 0, null, 0.5); this.desis(0.1, 400, 0.3, 'lowpass'); break;
      case 'foto': this.desis(0.06, 3000, 0.4, 'highpass'); this.desis(0.08, 2000, 0.3, 'highpass', 1, 0.09); break;
    }
  }

  // ------------------------------------------------------------------ musik latar: lagu pulau ceria (dijadwalkan ke depan)
  mulaiMusik() {
    const BPM = 112, step = 60 / BPM / 4;
    // akor: C - Am - F - G (dua putaran dengan melodi berbeda)
    const akor = [[48, 52, 55], [45, 48, 52], [41, 45, 48], [43, 47, 50]];
    const melodi = [72, -1, 76, 79, 76, -1, 74, 72, 69, -1, 72, 76, 74, -1, 72, 69,
                    65, -1, 69, 72, 74, 72, 69, -1, 67, -1, 71, 74, 79, 77, 76, 74,
                    72, 76, 79, 84, 81, -1, 79, 76, 77, -1, 76, 74, 72, -1, -1, -1,
                    69, 72, 76, 74, 72, -1, 69, 67, 67, 69, 71, 74, 72, -1, -1, -1];
    const hz = n => 440 * Math.pow(2, (n - 69) / 12);
    const tick = () => {
      if (!this.ctx) return;
      const C = this.ctx;
      while (this._next < C.currentTime + 0.25) {
        if (this._next < C.currentTime) this._next = C.currentTime + 0.05;
        const t = this._next - C.currentTime;
        const i = this._step % 64;
        const bar = Math.floor(i / 16) % 4;
        const ak = akor[bar];
        if (i % 16 === 0 || i % 16 === 10) this.nada(hz(ak[0] - 12), 0.45, 'triangle', 0.32, t, this.musik);       // bass
        if (i % 16 === 6 || i % 16 === 14) this.nada(hz(ak[0]), 0.2, 'triangle', 0.18, t, this.musik);
        if (i % 4 === 2) for (const n of ak) this.nada(hz(n + 12), 0.16, 'square', 0.035, t, this.musik);       // ketukan akor
        const m = melodi[i];
        if (m > 0) { this.nada(hz(m), 0.3, 'triangle', 0.16, t, this.musik); this.nada(hz(m + 12), 0.12, 'sine', 0.05, t, this.musik); }
        if (i % 8 === 4) this.desisMusik(t, 0.06, 7000, 0.12);                                                        // tepuk
        if (i % 2 === 0) this.desisMusik(t, 0.03, 9000, 0.04);                                                        // shaker
        if (i % 16 === 0 || i % 16 === 8) this.nada(70, 0.18, 'sine', 0.35, t, this.musik, 0.4);                     // kick
        this._next += step; this._step++;
      }
    };
    this._next = this.ctx.currentTime + 0.1;
    setInterval(tick, 60);
  }
  desisMusik(kapan, dur, f, vol) {
    const C = this.ctx, t = C.currentTime + kapan;
    const s = C.createBufferSource(); s.buffer = this.noise;
    const fl = C.createBiquadFilter(); fl.type = 'highpass'; fl.frequency.value = f;
    const g = C.createGain(); g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(fl).connect(g).connect(this.musik); s.start(t, Math.random()); s.stop(t + dur + 0.02);
  }
}
