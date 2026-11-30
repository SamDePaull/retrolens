// Suara sintetis (WebAudio): tanpa file suara. Ikut terekam saat REKAM.
export class Sfx {
  constructor() {
    this.ctx = null;
    this.on = true;
  }

  start() {
    if (this.ctx) return;
    const C = this.ctx = new (window.AudioContext || window.webkitAudioContext)();
    this.master = C.createGain();
    this.master.gain.value = 0.7;
    const comp = C.createDynamicsCompressor();
    this.master.connect(comp);
    comp.connect(C.destination);
    this.stream = C.createMediaStreamDestination();
    comp.connect(this.stream);
    const len = C.sampleRate * 2;
    this.noise = C.createBuffer(1, len, C.sampleRate);
    const d = this.noise.getChannelData(0);
    for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    // gemeretak percikan (berulang), volumenya diatur dari banyaknya percikan
    const src = C.createBufferSource();
    src.buffer = this.noise; src.loop = true;
    const hp = C.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 2500;
    this.crackGain = C.createGain(); this.crackGain.gain.value = 0;
    const am = C.createGain(); am.gain.value = 0;
    const lfo = C.createOscillator(); lfo.type = 'square'; lfo.frequency.value = 37;
    const lfoG = C.createGain(); lfoG.gain.value = 0.5;
    lfo.connect(lfoG).connect(am.gain);
    src.connect(hp).connect(am).connect(this.crackGain).connect(this.master);
    src.start(); lfo.start();
    // dengung lingkaran sihir
    this.humGain = C.createGain(); this.humGain.gain.value = 0;
    for (const f of [55, 110.5, 165.3]) {
      const o = C.createOscillator(); o.type = 'sawtooth'; o.frequency.value = f;
      const lp = C.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.value = 400;
      o.connect(lp).connect(this.humGain); o.start();
    }
    this.humGain.connect(this.master);
  }

  setLevels(crackle, hum) {
    if (!this.ctx) return;
    const t = this.ctx.currentTime;
    this.crackGain.gain.setTargetAtTime(this.on ? Math.min(0.25, crackle) : 0, t, 0.08);
    this.humGain.gain.setTargetAtTime(this.on ? Math.min(0.08, hum) : 0, t, 0.15);
  }

  _noiseBurst(dur, f0, f1, type = 'bandpass', gain = 0.6, q = 1) {
    const C = this.ctx, t = C.currentTime;
    const s = C.createBufferSource(); s.buffer = this.noise;
    const f = C.createBiquadFilter(); f.type = type; f.Q.value = q;
    f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(f1, t + dur);
    const g = C.createGain(); g.gain.setValueAtTime(gain, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    s.connect(f).connect(g).connect(this.master);
    s.start(t, Math.random()); s.stop(t + dur);
  }

  _tone(dur, f0, f1, type = 'sine', gain = 0.5) {
    const C = this.ctx, t = C.currentTime;
    const o = C.createOscillator(); o.type = type;
    o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + dur);
    const g = C.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(gain, t + 0.01);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    o.connect(g).connect(this.master); o.start(t); o.stop(t + dur);
  }

  play(name) {
    if (!this.ctx || !this.on) return;
    if (name === 'buka') { this._noiseBurst(0.6, 300, 3000, 'bandpass', 0.5, 2); this._tone(0.8, 220, 440, 'triangle', 0.15); }
    else if (name === 'portal') { this._noiseBurst(1.4, 200, 4000, 'bandpass', 0.7, 1.5); this._tone(1.5, 80, 160, 'sawtooth', 0.12); }
    else if (name === 'tutup') this._noiseBurst(0.5, 3000, 200, 'bandpass', 0.5, 2);
    else if (name === 'lempar') this._noiseBurst(0.45, 600, 2500, 'bandpass', 0.6, 1);
    else if (name === 'ledak') { this._tone(1.2, 120, 30, 'sine', 0.9); this._noiseBurst(1.5, 4000, 80, 'lowpass', 0.9, 0.7); }
    else if (name === 'isi') this._tone(0.7, 150, 600, 'sawtooth', 0.08);
    else if (name === 'cambuk') { this._noiseBurst(0.12, 6000, 1500, 'highpass', 0.9, 0.5); }
    else if (name === 'waktu') { this._tone(1.2, 1320, 1318, 'sine', 0.2); this._tone(1.4, 1760, 1755, 'sine', 0.12); }
    else if (name === 'perisai') { this._tone(1.0, 220, 330, 'triangle', 0.2); this._noiseBurst(0.8, 500, 2000, 'bandpass', 0.4, 3); }
  }
}
