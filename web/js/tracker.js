// Pelacak tangan: MediaPipe (kamera) atau tangan sintetis (DEMO). Hasil per tangan:
// { id, lm[21] (koordinat layar 0..1, sudah dicerminkan), world[21] (3D, meter), size, palm, pose, roll, normal }
import { FilesetResolver, HandLandmarker } from '@mediapipe/tasks-vision';

const WASM = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.2.3/wasm';
const MODEL = new URL('../../hand_landmarker.task', import.meta.url).href;  // dari web/js/ ke folder utama (dipakai SIHIR & RACING TEAM)

class OneEuro {
  constructor(minCut = 1.2, beta = 8, dCut = 1.0) { Object.assign(this, { minCut, beta, dCut, x: null, dx: 0 }); }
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

const d2 = (a, b, asp) => Math.hypot((a.x - b.x) * asp, a.y - b.y);

export function classify(h, asp, prevPose) {
  const L = h.lm;
  const s = Math.max(1e-4, d2(L[0], L[9], asp));
  const ext = [[8, 6], [12, 10], [16, 14], [20, 18]].map(([t, p]) => d2(L[t], L[0], asp) > d2(L[p], L[0], asp) * 1.12);
  const pinchR = d2(L[4], L[8], asp) / s;
  const reach = Math.max(...[8, 12, 16, 20].map(k => d2(L[k], L[0], asp))) / s;
  // cubit: jempol menyentuh telunjuk DAN telunjuk masih terjulur (kalau tergulung ke telapak = kepalan)
  const idxReach = d2(L[8], L[0], asp) / s;
  const pinch = pinchR < (prevPose === 'pinch' ? 0.5 : 0.3) && idxReach > 1.1;
  let pose = 'other';
  if (pinch && ext[1]) pose = 'pinch';
  else if (pinch && !ext[1] && !ext[2]) pose = 'pinch';
  else if (ext.every(e => e)) pose = 'open';
  else if (ext[0] && !ext[1] && !ext[2] && !ext[3]) pose = 'point';
  else if (!ext.some(e => e) || reach < 1.35) pose = 'fist';
  return { pose, size: s, pinchR };
}

function finish(h, asp, prev) {
  const L = h.lm;
  const c = classify(h, asp, prev ? prev.pose : null);
  h.pose = c.pose;
  h.size = c.size;
  h.palm = { x: (L[0].x + L[5].x + L[9].x + L[13].x + L[17].x) / 5, y: (L[0].y + L[5].y + L[9].y + L[13].y + L[17].y) / 5 };
  h.pinchPt = { x: (L[4].x + L[8].x) / 2, y: (L[4].y + L[8].y) / 2 };
  h.tip = L[8];
  h.roll = Math.atan2((L[9].x - L[0].x) * asp, -(L[9].y - L[0].y));  // 0 = tangan tegak, + = miring kanan
  // arah telapak (3D) dari titik dunia: silang (pergelangan->telunjuk) x (pergelangan->kelingking)
  const W = h.world;
  const a = [W[5].x - W[0].x, W[5].y - W[0].y, W[5].z - W[0].z];
  const b = [W[17].x - W[0].x, W[17].y - W[0].y, W[17].z - W[0].z];
  let n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const nl = Math.hypot(...n) || 1;
  n = n.map(v => v / nl);
  if (n[2] > 0) n = n.map(v => -v);       // selalu menghadap kamera
  h.normal = { x: n[0], y: -n[1], z: -n[2] };  // ke koordinat three (y ke atas, z ke kamera)
  return h;
}

export class Tracker {
  constructor() {
    this.landmarker = null;
    this.hands = [];
    this.filters = {};
    this.nextId = 1;
    this.crop = { sx: 1, sy: 1, ox: 0, oy: 0 };
  }

  async init(onMsg) {
    onMsg('Memuat MediaPipe...');
    const vision = await FilesetResolver.forVisionTasks(WASM);
    onMsg('Memuat model tangan...');
    const opts = (delegate) => ({ baseOptions: { modelAssetPath: MODEL, delegate }, runningMode: 'VIDEO', numHands: 2,
      minHandDetectionConfidence: 0.5, minHandPresenceConfidence: 0.5, minTrackingConfidence: 0.5 });
    try {
      this.landmarker = await HandLandmarker.createFromOptions(vision, opts('GPU'));
    } catch (e) {
      this.landmarker = await HandLandmarker.createFromOptions(vision, opts('CPU'));
    }
  }

  // Video ditampilkan "cover" (dipotong supaya memenuhi layar): titik video -> titik layar
  setCrop(vw, vh, cw, ch) {
    const s = Math.max(cw / vw, ch / vh);
    this.crop = { sx: vw * s / cw, sy: vh * s / ch, ox: (1 - vw * s / cw) / 2, oy: (1 - vh * s / ch) / 2 };
  }

  detect(video, now, asp) {
    if (!this.landmarker || video.readyState < 2) { this.hands = []; return this.hands; }
    const r = this.landmarker.detectForVideo(video, now);
    const { sx, sy, ox, oy } = this.crop;
    const raw = (r.landmarks || []).map((lms, i) => ({
      lm: lms.map(p => ({ x: ox + (1 - p.x) * sx, y: oy + p.y * sy, z: p.z })),
      world: (r.worldLandmarks && r.worldLandmarks[i] ? r.worldLandmarks[i] : lms).map(p => ({ x: -p.x, y: p.y, z: p.z })),
    }));
    return this.ingest(raw, now / 1000, asp);
  }

  // Cocokkan dengan tangan sebelumnya (supaya id stabil), haluskan, lalu kenali pose
  ingest(raw, t, asp) {
    const prev = this.hands;
    const out = [];
    const used = new Set();
    for (const h of raw) {
      let best = null, bd = 0.25;
      for (const p of prev) {
        if (used.has(p.id)) continue;
        const d = Math.hypot(h.lm[0].x - p.lm[0].x, h.lm[0].y - p.lm[0].y);
        if (d < bd) { bd = d; best = p; }
      }
      const id = best ? best.id : this.nextId++;
      used.add(id);
      const dt = Math.max(1 / 120, Math.min(0.1, t - (this.lastT || t - 1 / 30)));
      const F = this.filters[id] || (this.filters[id] = h.lm.map(() => [new OneEuro(), new OneEuro()]));
      h.lm = h.lm.map((p, k) => ({ x: F[k][0].f(p.x, dt), y: F[k][1].f(p.y, dt), z: p.z }));
      h.id = id;
      out.push(finish(h, asp, best));
    }
    for (const k of Object.keys(this.filters)) if (!used.has(+k)) delete this.filters[k];
    this.lastT = t;
    this.hands = out;
    return out;
  }
}

// ---------------------------------------------------------------------------------------------
// DEMO: tangan sintetis yang memainkan semua mantra (untuk mencoba tanpa kamera & untuk pengujian)
// ---------------------------------------------------------------------------------------------
const OPEN = [[0, 0], [-0.35, -0.12], [-0.6, -0.3], [-0.8, -0.45], [-0.95, -0.6], [-0.33, -0.95], [-0.38, -1.35], [-0.4, -1.6],
  [-0.42, -1.82], [0, -1], [0, -1.45], [0, -1.72], [0, -1.97], [0.28, -0.95], [0.32, -1.36], [0.34, -1.6], [0.36, -1.8],
  [0.52, -0.85], [0.62, -1.15], [0.68, -1.33], [0.72, -1.5]];

function shape(pose) {
  const P = OPEN.map(p => [...p]);
  // jari ditekuk: ujung melengkung kembali ke dekat pangkal (lebih dekat ke pergelangan daripada ruas tengah)
  const curl = (mcp, ids) => {
    const [mx, my] = P[mcp];
    P[ids[0]] = [mx, my - 0.28]; P[ids[1]] = [mx + 0.03, my - 0.12]; P[ids[2]] = [mx + 0.04, my + 0.04];
  };
  if (pose === 'fist' || pose === 'point' || pose === 'pinch') {
    curl(9, [10, 11, 12]); curl(13, [14, 15, 16]); curl(17, [18, 19, 20]);
    if (pose !== 'point') curl(5, [6, 7, 8]);
    if (pose === 'fist' || pose === 'point') { P[3] = [-0.45, -0.55]; P[4] = [-0.2, -0.68]; }
  }
  if (pose === 'pinch') { P[6] = [-0.5, -1.25]; P[7] = [-0.62, -1.35]; P[8] = [-0.7, -1.2]; P[4] = [-0.72, -1.18];
    P[3] = [-0.75, -0.85]; P[10] = [0, -1.45]; P[11] = [0, -1.72]; P[12] = [0, -1.97]; }
  return P;
}

export function demoHand(pose, x, y, size, roll = 0, asp = 16 / 9) {
  const c = Math.cos(roll), s = Math.sin(roll);
  const P = shape(pose);
  const lm = P.map(([px, py]) => {
    const rx = px * c - py * s, ry = px * s + py * c;
    return { x: x + rx * size / asp, y: y + ry * size, z: 0 };
  });
  const world = P.map(([px, py]) => ({ x: px * 0.09, y: py * 0.09, z: 0 }));
  return { lm, world };
}

const smooth = (a, b, k) => a + (b - a) * Math.min(1, Math.max(0, k));
const ease = k => k * k * (3 - 2 * k);

// Naskah demo (detik): tiap adegan menghasilkan daftar tangan
export function demoScene(t, asp) {
  const T = t % 44;
  const H = [];
  const R = (pose, x, y, size = 0.17, roll = 0) => H.push(demoHand(pose, x, y, size, roll, asp));
  if (T < 5) {                       // lingkaran sihir di dua tangan
    R('open', 0.68 + 0.03 * Math.sin(T), 0.62, 0.17, 0.15);
    if (T > 1.5) R('open', 0.3, 0.62 + 0.03 * Math.cos(T), 0.17, -0.15);
  } else if (T < 11) {               // sihir waktu: putar maju, lalu mundur
    const k = T - 5;
    const roll = k < 3 ? k * 1.6 : 4.8 - (k - 3) * 2.2;
    R('open', 0.55, 0.62, 0.18, roll);
  } else if (T < 14) {               // perisai: dua telapak berdekatan
    const k = ease(Math.min(1, (T - 11) / 1.5));
    R('open', smooth(0.75, 0.57, k), 0.6, 0.2, 0.1);
    R('open', smooth(0.25, 0.43, k), 0.6, 0.2, -0.1);
  } else if (T < 20) {               // bola energi: kepal, lalu hentak
    const k = T - 14;
    if (k < 3.2) R('fist', 0.62, 0.62, 0.17, 0);
    else if (k < 3.45) R('fist', smooth(0.62, 0.3, (k - 3.2) / 0.25), smooth(0.62, 0.35, (k - 3.2) / 0.25), 0.17, 0);
    else R('open', 0.3, 0.35, 0.17, 0);
  } else if (T < 27) {               // portal: telunjuk menggambar lingkaran
    const k = T - 20;
    if (k < 2.2) {
      const a = -Math.PI / 2 + ease(Math.min(1, k / 2)) * Math.PI * 2.15;
      R('point', 0.5 + Math.cos(a) * 0.17 / asp * 1.6, 0.7 + Math.sin(a) * 0.17, 0.15, 0);  // ujung telunjuk ~0,27 di atas pergelangan
    } else R('open', 0.82, 0.75, 0.15, 0.2);
  } else if (T < 31) {               // tutup portal dengan kepalan
    R('fist', 0.5, 0.5, 0.16, 0);
  } else if (T < 38) {               // tali cahaya dua tangan, lalu cambuk
    const k = T - 31;
    if (k < 4) {
      const sp = 0.12 + 0.12 * ease(Math.min(1, k / 1.5));
      R('pinch', 0.5 + sp + 0.02 * Math.sin(k * 3), 0.5 + 0.06 * Math.sin(k * 2.2), 0.16, 0.1);
      R('pinch', 0.5 - sp, 0.5 + 0.06 * Math.cos(k * 2), 0.16, -0.1);
    } else {
      const kk = k - 4;
      R('pinch', 0.55 + 0.18 * Math.sin(kk * 4.5), 0.4 + 0.05 * Math.cos(kk * 4.5), 0.16, 0.1);
    }
  } else {                           // penutup: lingkaran besar
    R('open', 0.5, 0.6, 0.22, 0.05 * Math.sin(T));
  }
  return H;
}
