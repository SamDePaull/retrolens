// Kontrol tangan lewat kamera (MediaPipe): telapak = gas, kepal = rem, miring = belok, tinggi tangan = condong,
// telunjuk = roket/soda, cubit = aksi (balon/payung/magnet), cubit dua tangan = TNT.
import { Tracker } from '../../js/tracker.js';

const SAMBUNG = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11], [11, 12], [9, 13], [13, 14],
  [14, 15], [15, 16], [13, 17], [17, 18], [18, 19], [19, 20], [0, 17]];

export class KontrolTangan {
  constructor(canvas) {
    this.cv = canvas; this.g = canvas.getContext('2d');
    this.video = document.createElement('video');
    this.video.playsInline = true; this.video.muted = true;
    this.tracker = new Tracker();
    this.aktif = false; this.siap = false;
    this.inp = { gas: 0, rem: 0, belok: 0, condong: 0, roket: false };
    this.aksi = [];           // antrean aksi sekali tekan: 'umum' | 'tnt'
    this.cubitMulai = 0; this.cubitSudah = false;
    this.label = '';
  }

  async nyalakan(onMsg) {
    if (this.aktif) return;
    onMsg?.('Membuka kamera...');
    const stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480, facingMode: 'user' }, audio: false });
    this.video.srcObject = stream;
    await this.video.play();
    if (!this.siap) { await this.tracker.init(m => onMsg?.(m)); this.siap = true; }
    this.tracker.setCrop(1, 1, 1, 1);
    this.aktif = true;
  }

  matikan() {
    this.aktif = false;
    const s = this.video.srcObject;
    if (s) s.getTracks().forEach(t => t.stop());
    this.video.srcObject = null;
    this.inp = { gas: 0, rem: 0, belok: 0, condong: 0, roket: false };
    this.g.clearRect(0, 0, this.cv.width, this.cv.height);
  }

  update() {
    if (!this.aktif || this.video.readyState < 2) return this.inp;
    const asp = this.video.videoWidth / this.video.videoHeight;
    const hands = this.tracker.detect(this.video, performance.now(), asp);
    this.olah(hands);
    this.gambar(hands, asp);
    return this.inp;
  }

  // ubah tangan -> masukan kendaraan (dipisah supaya bisa diuji dengan tangan sintetis)
  olah(hands) {
    const inp = { gas: 0, rem: 0, belok: 0, condong: 0, roket: false };
    // tangan pengemudi = tangan terbuka/kepal terbesar; tangan lain boleh memberi aksi
    const kemudi = [...hands].filter(h => h.pose === 'open' || h.pose === 'fist').sort((a, b) => b.size - a.size)[0];
    const lbl = [];
    if (kemudi) {
      if (kemudi.pose === 'open') { inp.gas = 1; lbl.push('GAS'); } else { inp.rem = 1; lbl.push('REM'); }
      const roll = kemudi.roll;
      const dz = 0.14;
      inp.belok = Math.abs(roll) < dz ? 0 : Math.max(-1, Math.min(1, (roll - Math.sign(roll) * dz) / 0.45));
      if (inp.belok > 0.15) lbl.push('BELOK KANAN'); else if (inp.belok < -0.15) lbl.push('BELOK KIRI');
      const y = kemudi.palm.y;
      inp.condong = Math.abs(y - 0.5) < 0.12 ? 0 : Math.max(-1, Math.min(1, (0.5 - y - Math.sign(0.5 - y) * 0.12) / 0.2));
      if (inp.condong > 0.2) lbl.push('CONDONG BELAKANG'); else if (inp.condong < -0.2) lbl.push('CONDONG DEPAN');
    }
    if (hands.some(h => h.pose === 'point')) { inp.roket = true; lbl.push('ROKET'); }
    const nCubit = hands.filter(h => h.pose === 'pinch').length;
    const now = performance.now();
    // cubit satu tangan = AKSI; cubit dua tangan = TNT. Ditunda 0,18 detik supaya cubit dua tangan tidak ikut memicu AKSI.
    if (nCubit > 0) {
      if (!this.cubitMulai) { this.cubitMulai = now; this.cubitSudah = false; }
      if (!this.cubitSudah) {
        if (nCubit >= 2) { this.aksi.push('tnt'); this.cubitSudah = true; }
        else if (now - this.cubitMulai > 180) { this.aksi.push('umum'); this.cubitSudah = true; }
      }
      lbl.push(nCubit >= 2 ? 'CUBIT DUA TANGAN (TNT)' : 'CUBIT (AKSI)');
    } else {
      if (this.cubitMulai && !this.cubitSudah) this.aksi.push('umum');
      this.cubitMulai = 0;
    }
    this.inp = inp;
    this.label = lbl.join(' + ') || (hands.length ? '...' : 'Tunjukkan tanganmu');
    return inp;
  }

  gambar(hands, asp) {
    const g = this.g, W = this.cv.width, H = this.cv.height;
    g.save();
    g.clearRect(0, 0, W, H);
    g.translate(W, 0); g.scale(-1, 1);
    g.drawImage(this.video, 0, 0, W, H);
    g.restore();
    g.fillStyle = 'rgba(0,20,40,0.25)'; g.fillRect(0, 0, W, H);
    for (const h of hands) {
      const warna = { open: '#5be37d', fist: '#ff5a4e', point: '#ffb020', pinch: '#4dd4ff' }[h.pose] || '#ffffff';
      g.strokeStyle = warna; g.lineWidth = 2.5;
      g.beginPath();
      for (const [a, b] of SAMBUNG) { g.moveTo(h.lm[a].x * W, h.lm[a].y * H); g.lineTo(h.lm[b].x * W, h.lm[b].y * H); }
      g.stroke();
      g.fillStyle = warna;
      for (const p of h.lm) { g.beginPath(); g.arc(p.x * W, p.y * H, 2.5, 0, 7); g.fill(); }
    }
    g.fillStyle = 'rgba(0,0,0,0.55)'; g.fillRect(0, H - 26, W, 26);
    g.fillStyle = '#fff'; g.font = 'bold 13px system-ui, sans-serif'; g.textAlign = 'center';
    g.fillText(this.label, W / 2, H - 8);
  }
}
