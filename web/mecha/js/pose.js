// Pelacak badan MECHA RAKSASA: MediaPipe Pose (badan, sampai 2 orang) + Hand Landmarker (kepalan / telapak terbuka).
// Hasilnya "kendali" per pemain: arah lengan & kaki dalam bingkai dada, condong badan, geser (berjalan), dan gestur jurus.
// Bingkai mecha: X = kiri pemain, Y = atas, Z = ke arah kamera (= depan mecha).
import * as THREE from 'three';
import { FilesetResolver, PoseLandmarker, HandLandmarker } from '@mediapipe/tasks-vision';
import { classify, demoHand } from '../../js/tracker.js';
import { kendaliKosong } from './mecha.js';

const WASM = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.2.3/wasm';
const MODEL_POSE = new URL('../../../pose_landmarker_lite.task', import.meta.url).href;
const MODEL_TANGAN = new URL('../../../hand_landmarker.task', import.meta.url).href;

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const dz = (v, z) => (Math.abs(v) < z ? 0 : (v - Math.sign(v) * z) / (1 - z));
export const TITIK = { hidung: 0, bahuL: 11, bahuR: 12, sikuL: 13, sikuR: 14, pgL: 15, pgR: 16, pinggulL: 23, pinggulR: 24,
  lututL: 25, lututR: 26, tumitL: 27, tumitR: 28 };
const SAMBUNG = [[11, 12], [11, 13], [13, 15], [12, 14], [14, 16], [11, 23], [12, 24], [23, 24], [23, 25], [25, 27], [24, 26], [26, 28], [27, 31], [28, 32]];
const SAMBUNG_TANGAN = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11], [11, 12], [9, 13], [13, 14],
  [14, 15], [15, 16], [13, 17], [17, 18], [18, 19], [19, 20], [0, 17]];

class OneEuro {
  constructor(minCut = 1.5, beta = 6, dCut = 1.0) { Object.assign(this, { minCut, beta, dCut, x: null, dx: 0 }); }
  alpha(cut, dt) { const r = 2 * Math.PI * cut * dt; return r / (r + 1); }
  f(x, dt) {
    if (this.x === null) { this.x = x; return x; }
    const dx = (x - this.x) / dt;
    this.dx += this.alpha(this.dCut, dt) * (dx - this.dx);
    const cut = this.minCut + this.beta * Math.abs(this.dx);
    this.x += this.alpha(cut, dt) * (x - this.x);
    return this.x;
  }
}

// ------------------------------------------------------------------ satu pemain
class Pemain {
  constructor(id) {
    this.id = id;
    this.fD = []; this.fG = [];
    this.kal = null; this.kumpul = null;
    this.k = kendaliKosong();
    this.hilang = 99;
    this.tanganLalu = { L: null, R: null }; this.tanganStabil = { L: null, R: null }; this.tanganHitung = { L: 0, R: 0 };
    this.sinarT = 0; this.perisaiT = 0; this.isi = { L: 0, R: 0 }; this.siap = { L: false, R: false }; this.lepasT = { L: 0, R: 0 };
    this.relLalu = { L: null, R: null };
    this.panjangLengan = 0.55;
    this.kakiLalu = null;
    this.pusat = null;
  }

  // o = { img: [{x,y,v}] (layar dicerminkan), dunia: [V3 bingkai mecha], vis: [] }, tangan = { L, R } pose tangan atau null
  proses(o, tangan, t, dt, asp) {
    const k = this.k;
    this.hilang = 0;
    k.ada = true;
    // haluskan
    const D = o.dunia.map((p, i) => {
      const F = this.fD[i] || (this.fD[i] = [new OneEuro(), new OneEuro(), new OneEuro()]);
      return V(F[0].f(p.x, dt), F[1].f(p.y, dt), F[2].f(p.z, dt));
    });
    const G = o.img.map((p, i) => {
      const F = this.fG[i] || (this.fG[i] = [new OneEuro(1, 4), new OneEuro(1, 4)]);
      return { x: F[0].f(p.x, dt), y: F[1].f(p.y, dt), v: p.v };
    });
    this.G = G; this.D = D; this.vis = o.vis;
    const vis = i => o.vis[i] ?? 1;
    const T = TITIK;
    // bingkai dada
    const bahuL = D[T.bahuL], bahuR = D[T.bahuR], pgl = D[T.pinggulL], pgr = D[T.pinggulR];
    const sumbuX = V().subVectors(bahuL, bahuR).normalize();
    const tengahBahu = V().addVectors(bahuL, bahuR).multiplyScalar(0.5);
    const tengahPinggul = V().addVectors(pgl, pgr).multiplyScalar(0.5);
    const pinggulTerlihat = Math.min(vis(T.pinggulL), vis(T.pinggulR)) > 0.5;
    const atas = pinggulTerlihat ? V().subVectors(tengahBahu, tengahPinggul).normalize() : V(0, 1, 0);
    const sumbuZ = V().crossVectors(sumbuX, atas).normalize();
    const sumbuY = V().crossVectors(sumbuZ, sumbuX).normalize();
    const qDada = new THREE.Quaternion().setFromRotationMatrix(new THREE.Matrix4().makeBasis(sumbuX, sumbuY, sumbuZ));
    const qInv = qDada.clone().invert();
    // panjang lengan (meter) untuk skala gestur
    const pj = ['L', 'R'].map(s => D[T['siku' + s]].distanceTo(D[T['bahu' + s]]) + D[T['pg' + s]].distanceTo(D[T['siku' + s]]));
    this.panjangLengan += (clamp((pj[0] + pj[1]) / 2, 0.35, 0.9) - this.panjangLengan) * Math.min(1, dt * 2);
    const PL = this.panjangLengan;

    // lengan
    k.lengan = k.lengan || {};
    const rel = {}, kec = {};
    for (const s of ['L', 'R']) {
      const sh = D[T['bahu' + s]], el = D[T['siku' + s]], wr = D[T['pg' + s]];
      const andal = vis(T['siku' + s]) > 0.25 && vis(T['pg' + s]) > 0.2;
      if (andal || !k.lengan[s]) {
        const a = V().subVectors(el, sh).normalize().applyQuaternion(qInv);
        const b = V().subVectors(wr, el).normalize().applyQuaternion(qInv);
        k.lengan[s] = { atas: a, bawah: b };
      }
      rel[s] = V().subVectors(wr, sh).applyQuaternion(qInv).divideScalar(PL);
      kec[s] = this.relLalu[s] ? V().subVectors(rel[s], this.relLalu[s]).multiplyScalar(PL / dt) : V();
      this.relLalu[s] = rel[s].clone();
    }
    k.rel = rel; k.kecTangan = kec;

    // condong badan relatif terhadap kalibrasi
    const qRel = this.kal ? this.kal.qInv.clone().multiply(qDada) : qDada.clone();
    const e = new THREE.Euler().setFromQuaternion(qRel, 'YXZ');
    k.torso = { yaw: clamp(e.y, -0.7, 0.7), pitch: clamp(e.x, -0.5, 0.55), roll: clamp(e.z, -0.4, 0.4) };

    // kaki (hanya kalau lutut & pergelangan kaki jelas terlihat)
    const kakiTerlihat = [T.lututL, T.lututR, T.tumitL, T.tumitR].every(i => vis(i) > 0.6) && pinggulTerlihat;
    if (kakiTerlihat) {
      k.kaki = {};
      for (const s of ['L', 'R']) {
        const hp = D[T['pinggul' + s]], kn = D[T['lutut' + s]], an = D[T['tumit' + s]];
        k.kaki[s] = { atas: V().subVectors(kn, hp).normalize().applyQuaternion(qInv), bawah: V().subVectors(an, kn).normalize().applyQuaternion(qInv) };
      }
    } else k.kaki = null;

    // geser (berjalan): posisi bahu di layar dibanding kalibrasi
    const gL = G[T.bahuL], gR = G[T.bahuR];
    const sx = (gL.x + gR.x) / 2, lebar = Math.hypot((gL.x - gR.x) * asp, gL.y - gR.y);
    this.pusat = { x: sx, lebar };
    if (this.kumpul) { this.kumpul.x += sx; this.kumpul.lebar += lebar; this.kumpul.q.push(qDada.clone()); this.kumpul.n++; }
    if (this.kal) {
      k.gerak.x = clamp(dz((sx - this.kal.x) / 0.11, 0.28), -1, 1);
      k.gerak.z = clamp(dz((lebar / this.kal.lebar - 1) / 0.16, 0.3), -1, 1);
    } else { k.gerak.x = 0; k.gerak.z = 0; }

    // tangan: pose stabil (2 frame berturut-turut) + kejadian genggam/lepas
    for (const s of ['L', 'R']) {
      const p = tangan ? tangan[s] : null;
      if (p === this.tanganLalu[s]) this.tanganHitung[s]++; else this.tanganHitung[s] = 1;
      this.tanganLalu[s] = p;
      if (this.tanganHitung[s] >= 2 && p !== null && p !== this.tanganStabil[s]) {
        const lama = this.tanganStabil[s];
        if (p === 'fist' && lama && lama !== 'fist') k.genggam[s] = true;
        if (lama === 'fist' && (p === 'open' || p === 'other')) k.lepas[s] = true;
        this.tanganStabil[s] = p;
      }
      k.tangan[s] = this.tanganStabil[s];
    }

    // ---------------- gestur
    const g = k.gestur;
    const jarakTangan = V().subVectors(D[T.pgL], D[T.pgR]).length() / PL;
    // PERISAI: lengan bawah bersilang di depan dada (pergelangan kiri berada di sisi kanan)
    const wrL = V().subVectors(D[T.pgL], tengahBahu).applyQuaternion(qInv), wrR = V().subVectors(D[T.pgR], tengahBahu).applyQuaternion(qInv);
    const calonPerisai = wrL.x < wrR.x - 0.02 && rel.L.z > 0.12 && rel.R.z > 0.12 && wrL.y > -0.75 * PL && wrR.y > -0.75 * PL && wrL.y < 0.45 * PL && wrR.y < 0.45 * PL;
    this.perisaiT = calonPerisai ? Math.max(this.perisaiT, 0) + dt : Math.max(-1, Math.min(this.perisaiT, 0) - dt);
    g.perisai = (g.perisai && this.perisaiT > -0.15) || this.perisaiT > 0.12;
    // SINAR: dua lengan lurus ke depan, kedua tangan berdekatan, tidak mengepal
    const calonSinar = rel.L.z > (g.sinar ? 0.42 : 0.6) && rel.R.z > (g.sinar ? 0.42 : 0.6) && jarakTangan < (g.sinar ? 0.75 : 0.5)
      && Math.abs(rel.L.y) < 0.65 && Math.abs(rel.R.y) < 0.65 && k.tangan.L !== 'fist' && k.tangan.R !== 'fist' && !calonPerisai;
    this.sinarT = calonSinar ? this.sinarT + dt : 0;
    g.sinar = calonSinar && (g.sinar || this.sinarT > 0.18);
    // TINJU ROKET: tarik kepalan ke samping dada (di belakang garis bahu), tahan sampai terisi, lalu tinju ke depan
    for (const s of ['L', 'R']) {
      const r = rel[s];
      const calon = r.z < 0.08 && r.length() < 0.7 && r.y > -0.45 && k.tangan[s] !== 'open' && !g.perisai;
      if (calon && !this.siap[s]) { this.isi[s] = Math.min(1, this.isi[s] + dt / 0.6); if (this.isi[s] >= 1) this.siap[s] = true; }
      else if (!this.siap[s]) this.isi[s] = Math.max(0, this.isi[s] - dt / 0.4);
      if (this.siap[s]) {
        if (kec[s].z > 1.1 && r.z > 0.3) { g['roket' + s] = true; this.siap[s] = false; this.isi[s] = 0; }
        else if (!calon && r.z < 0.3) { this.lepasT[s] += dt; if (this.lepasT[s] > 0.9) { this.siap[s] = false; this.isi[s] = 0; } }
        else this.lepasT[s] = 0;
      }
      g['isi' + s] = this.siap[s] ? 1 : this.isi[s];
    }
    return k;
  }

  mulaiKalibrasi() { this.kumpul = { x: 0, lebar: 0, q: [], n: 0 }; }
  selesaiKalibrasi() {
    const c = this.kumpul; this.kumpul = null;
    if (!c || c.n < 3) { if (this.pusat) this.kal = { x: this.pusat.x, lebar: this.pusat.lebar, qInv: new THREE.Quaternion() }; return !!this.pusat; }
    const q = c.q[Math.floor(c.q.length / 2)];
    // hanya condong yaw/pitch kecil yang dianggap netral; sisakan putaran badan sebenarnya
    this.kal = { x: c.x / c.n, lebar: c.lebar / c.n, qInv: q.clone().invert() };
    return true;
  }

  kosong() {
    this.hilang++;
    if (this.hilang > 8) {
      const k = this.k; k.ada = false; k.gerak.x = 0; k.gerak.z = 0; k.gestur.sinar = false; k.gestur.perisai = false; k.lengan = null; k.kaki = null;
      this.relLalu = { L: null, R: null };
    }
    return this.k;
  }
}

// ------------------------------------------------------------------ pelacak (kamera + model)
export class Pelacak {
  constructor(pip) {
    this.cv = pip; this.g = pip.getContext('2d');
    this.video = document.createElement('video');
    this.video.playsInline = true; this.video.muted = true;
    this.aktif = false; this.siap = false;
    this.pemain = [new Pemain(0), new Pemain(1)];
    this.orang = []; this.tangan = [];
    this.lastVT = -1; this.lastT = performance.now();
    this.nPemain = 1;
    this.pesan = '';
  }

  async nyalakan(onMsg) {
    if (this.aktif) return;
    onMsg?.('Membuka kamera...');
    const stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: 'user' }, audio: false });
    this.video.srcObject = stream;
    await this.video.play();
    if (!this.siap) {
      onMsg?.('Memuat MediaPipe...');
      const vision = await FilesetResolver.forVisionTasks(WASM);
      onMsg?.('Memuat model badan...');
      const opsiPose = dlg => ({ baseOptions: { modelAssetPath: MODEL_POSE, delegate: dlg }, runningMode: 'VIDEO', numPoses: 2,
        minPoseDetectionConfidence: 0.5, minPosePresenceConfidence: 0.5, minTrackingConfidence: 0.5 });
      try { this.pose = await PoseLandmarker.createFromOptions(vision, opsiPose('GPU')); } catch (e) { this.pose = await PoseLandmarker.createFromOptions(vision, opsiPose('CPU')); }
      onMsg?.('Memuat model tangan...');
      const opsiT = dlg => ({ baseOptions: { modelAssetPath: MODEL_TANGAN, delegate: dlg }, runningMode: 'VIDEO', numHands: 4,
        minHandDetectionConfidence: 0.45, minHandPresenceConfidence: 0.45, minTrackingConfidence: 0.45 });
      try { this.hand = await HandLandmarker.createFromOptions(vision, opsiT('GPU')); } catch (e) { this.hand = await HandLandmarker.createFromOptions(vision, opsiT('CPU')); }
      this.siap = true;
    }
    this.aktif = true;
  }

  matikan() {
    this.aktif = false;
    const s = this.video.srcObject;
    if (s) s.getTracks().forEach(t => t.stop());
    this.video.srcObject = null;
    for (const p of this.pemain) { p.hilang = 99; p.kosong(); }
    this.g.clearRect(0, 0, this.cv.width, this.cv.height);
  }

  // dipanggil tiap frame: deteksi hanya saat ada frame kamera baru
  update(nPemain = 1) {
    this.nPemain = nPemain;
    if (!this.aktif || this.video.readyState < 2) return this.pemain.map(p => p.k);
    const vt = this.video.currentTime;
    if (vt !== this.lastVT) {
      this.lastVT = vt;
      const now = performance.now();
      const rP = this.pose.detectForVideo(this.video, now);
      const rH = this.hand.detectForVideo(this.video, now + 0.01);
      const orang = (rP.landmarks || []).map((lms, i) => ubahOrang(lms, rP.worldLandmarks?.[i] || lms));
      const tangan = (rH.landmarks || []).map(lms => ({ lm: lms.map(p => ({ x: 1 - p.x, y: p.y, z: p.z })) }));
      this.prosesMentah(orang, tangan, now / 1000, nPemain);
      this.gambar();
    }
    return this.pemain.map(p => p.k);
  }

  // titik masuk yang bisa diuji: orang (sudah diubah ke bingkai mecha) + tangan (lm layar dicerminkan)
  prosesMentah(orang, tangan, t, nPemain = 1, asp = null) {
    asp = asp || (this.video.videoWidth ? this.video.videoWidth / this.video.videoHeight : 16 / 9);
    const dt = clamp(t - (this.lastT || t - 1 / 30), 1 / 120, 0.1);
    this.lastT = t;
    this.orang = orang; this.tangan = tangan;
    // pilih orang untuk tiap slot pemain
    const tengah = o => (o.img[11].x + o.img[12].x) / 2;
    const lebar = o => Math.abs(o.img[11].x - o.img[12].x);
    let slot = [null, null];
    if (nPemain === 1) {
      if (orang.length) slot[0] = [...orang].sort((a, b) => lebar(b) - lebar(a))[0];
    } else {
      const urut = [...orang].sort((a, b) => tengah(a) - tengah(b));
      if (urut.length >= 2) slot = [urut[0], urut[urut.length - 1]];
      else if (urut.length === 1) {
        const c = tengah(urut[0]);
        const p0 = this.pemain[0].pusat, p1 = this.pemain[1].pusat;
        const d0 = p0 ? Math.abs(p0.x - c) : (c < 0.5 ? 0 : 1), d1 = p1 ? Math.abs(p1.x - c) : (c >= 0.5 ? 0 : 1);
        slot[d0 <= d1 ? 0 : 1] = urut[0];
      }
    }
    // tangan → orang terdekat (pergelangan pose vs pergelangan tangan di layar)
    const poseTangan = [{ L: null, R: null }, { L: null, R: null }];
    const jarakBaik = [{ L: 0.12, R: 0.12 }, { L: 0.12, R: 0.12 }];
    for (const h of tangan) {
      const w = h.lm[0];
      for (let i = 0; i < 2; i++) {
        const o = slot[i]; if (!o) continue;
        for (const s of ['L', 'R']) {
          const pw = o.img[TITIK['pg' + s]];
          const d = Math.hypot((pw.x - w.x) * asp, pw.y - w.y);
          if (d < jarakBaik[i][s]) {
            jarakBaik[i][s] = d;
            const lalu = this.pemain[i].tanganStabil[s];
            poseTangan[i][s] = classify(h, asp, lalu).pose;
            h.milik = i; h.sisi = s; h.pose = poseTangan[i][s];
          }
        }
      }
    }
    for (let i = 0; i < 2; i++) {
      if (i >= nPemain) { this.pemain[i].kosong(); continue; }
      if (slot[i]) this.pemain[i].proses(slot[i], poseTangan[i], t, dt, asp); else this.pemain[i].kosong();
    }
    this.slot = slot;
    return this.pemain.map(p => p.k);
  }

  mulaiKalibrasi() { for (const p of this.pemain) p.mulaiKalibrasi(); }
  selesaiKalibrasi() { return this.pemain.map(p => p.selesaiKalibrasi()); }
  terlihat(i) { return this.pemain[i].hilang === 0 || this.pemain[i].hilang < 3; }

  gambar() {
    const g = this.g, W = this.cv.width, H = this.cv.height;
    g.save();
    g.clearRect(0, 0, W, H);
    // video "cover" ke kanvas, dicerminkan
    const vw = this.video.videoWidth || 4, vh = this.video.videoHeight || 3;
    const s = Math.max(W / vw, H / vh), dw = vw * s, dh = vh * s;
    g.translate(W, 0); g.scale(-1, 1);
    g.drawImage(this.video, (W - dw) / 2, (H - dh) / 2, dw, dh);
    g.restore();
    g.fillStyle = 'rgba(0,15,35,0.3)'; g.fillRect(0, 0, W, H);
    const px = x => (W - dw) / 2 + x * dw, py = y => (H - dh) / 2 + y * dh;
    const warna = ['#4fe3ff', '#ff8a5a'];
    (this.slot || []).forEach((o, i) => {
      if (!o) return;
      const P = this.pemain[i].G || o.img;
      g.strokeStyle = warna[i]; g.lineWidth = 3; g.lineCap = 'round';
      g.beginPath();
      for (const [a, b] of SAMBUNG) { if ((o.img[a].v ?? 1) < 0.4 || (o.img[b].v ?? 1) < 0.4) continue; g.moveTo(px(P[a].x), py(P[a].y)); g.lineTo(px(P[b].x), py(P[b].y)); }
      g.stroke();
      const k = this.pemain[i].k;
      for (const s of ['L', 'R']) {
        const w = P[TITIK['pg' + s]];
        const pose = k.tangan[s];
        g.fillStyle = pose === 'fist' ? '#ff5a4e' : pose === 'open' ? '#5be37d' : '#ffffff';
        g.beginPath(); g.arc(px(w.x), py(w.y), 6, 0, 7); g.fill();
        const isi = k.gestur['isi' + s];
        if (isi > 0) { g.strokeStyle = isi >= 1 ? '#ffd23a' : 'rgba(255,210,58,0.7)'; g.lineWidth = 4; g.beginPath(); g.arc(px(w.x), py(w.y), 12, -Math.PI / 2, -Math.PI / 2 + isi * Math.PI * 2); g.stroke(); }
      }
      const label = [k.gestur.sinar && 'SINAR', k.gestur.perisai && 'PERISAI', (k.gestur.isiL >= 1 || k.gestur.isiR >= 1) && 'ROKET SIAP',
        k.gerak.x > 0.1 && 'KANAN', k.gerak.x < -0.1 && 'KIRI', k.gerak.z > 0.1 && 'MAJU', k.gerak.z < -0.1 && 'MUNDUR', k.kaki && 'KAKI'].filter(Boolean).join(' ');
      const nose = P[0];
      g.font = 'bold 13px system-ui, sans-serif'; g.textAlign = 'center';
      g.fillStyle = warna[i];
      g.fillText((this.nPemain > 1 ? (i === 0 ? 'P1 ' : 'P2 ') : '') + label, px(nose.x), Math.max(16, py(nose.y) - 28));
    });
    for (const h of this.tangan) {
      if (h.milik === undefined) continue;
      g.strokeStyle = 'rgba(255,255,255,0.55)'; g.lineWidth = 1.5;
      g.beginPath();
      for (const [a, b] of SAMBUNG_TANGAN) { g.moveTo(px(h.lm[a].x), py(h.lm[a].y)); g.lineTo(px(h.lm[b].x), py(h.lm[b].y)); }
      g.stroke();
    }
    if (this.pesan) {
      g.fillStyle = 'rgba(0,0,0,0.55)'; g.fillRect(0, H - 28, W, 28);
      g.fillStyle = '#fff'; g.font = 'bold 14px system-ui, sans-serif'; g.textAlign = 'center';
      g.fillText(this.pesan, W / 2, H - 9);
    }
  }
}

// MediaPipe (x kanan gambar, y bawah, z menjauh dari kamera) → bingkai mecha (X = kiri pemain, Y atas, Z ke kamera)
export function ubahOrang(lms, wl) {
  return {
    img: lms.map(p => ({ x: 1 - p.x, y: p.y, v: p.visibility ?? 1 })),
    dunia: wl.map(p => V(p.x, -p.y, -p.z)),
    vis: wl.map((p, i) => Math.min(p.visibility ?? 1, lms[i].visibility ?? 1)),
  };
}

// ------------------------------------------------------------------ orang & tangan sintetis (uji tanpa kamera)
// arah lengan dalam bingkai dada (X kiri, Y atas, Z ke kamera); geser = meter ke kanan pemain; dekat = skala (1 normal)
export function orangSintetis(o = {}) {
  const asp = o.asp || 16 / 9, geser = o.geser || 0, dekat = o.dekat || 1, yaw = o.yaw || 0;
  const q = new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), yaw);
  const L = o.lengan || {};
  const A = (s, def) => (L[s] ? { atas: V(...L[s].atas).normalize(), bawah: V(...L[s].bawah).normalize() } : def);
  const turun = { atas: V(0.15, -1, 0.05).normalize(), bawah: V(0.05, -1, 0.15).normalize() };
  const lL = A('L', turun), lR = A('R', { atas: V(-0.15, -1, 0.05).normalize(), bawah: V(-0.05, -1, 0.15).normalize() });
  const P = new Array(33).fill(null).map(() => V(0, 0.6, 0));
  const bahuL = V(0.18, 0.5, 0), bahuR = V(-0.18, 0.5, 0);
  const rot = v => v.clone().applyQuaternion(q);
  P[0] = rot(V(0, 0.72, 0.06));
  for (let i = 1; i <= 10; i++) P[i] = rot(V((i % 2 ? 0.04 : -0.04), 0.72, 0.06));
  P[11] = rot(bahuL); P[12] = rot(bahuR);
  P[13] = P[11].clone().addScaledVector(rot(lL.atas), 0.28); P[15] = P[13].clone().addScaledVector(rot(lL.bawah), 0.26);
  P[14] = P[12].clone().addScaledVector(rot(lR.atas), 0.28); P[16] = P[14].clone().addScaledVector(rot(lR.bawah), 0.26);
  for (const [w, a, b, c] of [[15, 17, 19, 21], [16, 18, 20, 22]]) { P[a] = P[w].clone(); P[b] = P[w].clone(); P[c] = P[w].clone(); }
  P[23] = V(0.1, 0, 0); P[24] = V(-0.1, 0, 0);
  const kk = o.kaki || {};
  const kakiDef = sx => ({ atas: V(0.03 * sx, -1, 0), bawah: V(0, -1, -0.02) });
  for (const [s, hp, kn, an, ti] of [['L', 23, 25, 27, 31], ['R', 24, 26, 28, 32]]) {
    const K = kk[s] ? { atas: V(...kk[s].atas).normalize(), bawah: V(...kk[s].bawah).normalize() } : kakiDef(s === 'L' ? 1 : -1);
    P[kn] = P[hp].clone().addScaledVector(K.atas, 0.45); P[an] = P[kn].clone().addScaledVector(K.bawah, 0.42);
    P[29 + (s === 'L' ? 0 : 1)] = P[an].clone(); P[ti] = P[an].clone().add(V(0, -0.03, 0.12));
  }
  const kakiVis = o.kakiTerlihat ? 0.95 : 0.15;
  const vis = P.map((_, i) => (i >= 25 ? kakiVis : (i >= 23 ? (o.duduk ? 0.3 : 0.9) : 0.98)));
  // layar (dicerminkan): kiri pemain tampil di kiri layar → x mengecil saat X membesar
  const s = 0.42 * dekat, cx = 0.5 + geser * 0.42 * dekat, cy = 0.62;
  const img = P.map((p, i) => ({ x: cx - p.x * s / asp, y: cy - p.y * s, v: vis[i] }));
  return { img, dunia: P.map(p => p.clone()), vis };
}

// tangan sintetis di pergelangan orang sintetis (untuk menguji kepalan/telapak)
export function tanganSintetis(orang, sisi, pose, asp = 16 / 9) {
  const w = orang.img[TITIK['pg' + sisi]];
  const h = demoHand(pose, w.x, w.y, 0.09, 0, asp);
  return { lm: h.lm };
}
