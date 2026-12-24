// Lengan baju: satu tabung kain dari manset sampai bahu yang menekuk halus di siku, dipakai di kedua sudut pandang. Bentuknya dihitung ulang tiap frame.
import * as THREE from 'three';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), halus = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const RUAS = 40, SISI = 18;

export class LenganBaju {
  // bahan = bahan lengan dari Tangan3D, jadi manset, label, dan cahayanya sama dengan pandangan pertama (uv.y = jarak dari manset)
  constructor(bahan, sisi, gaya) {
    this.cermin = sisi === 'kiri' ? -1 : 1; this.gaya = gaya; const n = (RUAS + 1) * (SISI + 1), idx = [], g = new THREE.BufferGeometry();
    for (let j = 0; j < RUAS; j++) for (let i = 0; i < SISI; i++) { const k = j * (SISI + 1) + i, a = k + 1, b = k + SISI + 1, c = b + 1; if (this.cermin > 0) idx.push(k, a, b, a, c, b); else idx.push(k, b, a, a, b, c); }
    for (const [nama, u] of [['position', 3], ['normal', 3], ['uv', 2]]) g.setAttribute(nama, new THREE.BufferAttribute(new Float32Array(n * u), u).setUsage(THREE.DynamicDrawUsage)); g.setIndex(idx);
    this.mesh = new THREE.Mesh(g, bahan); this.mesh.frustumCulled = false; this.mesh.castShadow = true; this.mesh.visible = false; this.p = V(); this.pl = V(); this.T = V(); this.N = V(); this.X = V();
  }
  // titik di lintasan pergelangan -> siku -> bahu dengan siku membulat; d = jarak dari pergelangan
  _titik(d, W, E, S, l1, l2, r, keluar) {
    if (d < l1 - r) return keluar.lerpVectors(W, E, d / l1); if (d > l1 + r) return keluar.lerpVectors(E, S, Math.min(1.02, (d - l1) / l2));
    const t = (d - l1 + r) / (2 * r), a = (1 - t) * (1 - t), b = 2 * t * (1 - t), c = t * t, ka = 1 - r / l1, kc = r / l2; return keluar.set(0, 0, 0).addScaledVector(W, a * (1 - ka)).addScaledVector(E, a * ka + b + c * (1 - kc)).addScaledVector(S, c * kc);
  }
  _jari(d, j, sk, tekuk) {                             // d = jarak dari manset, j = jarak ke siku
    const k = this.gaya === 'kosmik', manset = (k ? 0.0365 : 0.0395) * sk, v = d / (0.34 * sk), kembung = k ? halus(0.145, 0.235, v) : halus(0, 0.6, v), s = Math.max(0, -j) / 0.28;
    return manset + kembung * ((k ? 0.066 : 0.060) - manset) + (k ? 0.012 * Math.exp(-Math.pow((v - 0.27) / 0.08, 2)) : 0) + halus(-0.06, 0.10, -j) * 0.008 + Math.min(1, s) * (k ? 0.011 : 0.011) + tekuk * 0.006 * Math.exp(-j * j / 0.004);
  }
  atur(S, E, W, punggung, sk) {
    const g = this.mesh.geometry, P = g.attributes.position, Nn = g.attributes.normal, U = g.attributes.uv, { p, pl, T, N, X } = this, l1 = W.distanceTo(E), l2 = E.distanceTo(S), r = Math.min(0.095, l1 * 0.42, l2 * 0.42), d0 = 0.019 * sk, D = l1 + l2 - d0, k = this.gaya === 'kosmik', panjang = 0.34 * sk;
    const tekuk = Math.max(0, 1 - Math.abs(T.subVectors(E, W).normalize().dot(X.subVectors(S, E).normalize()))), beku = (Math.ceil(13 * (l1 - d0) / panjang - 0.5) + 0.5) / 13; T.subVectors(E, W).normalize(); N.copy(punggung).addScaledVector(T, -punggung.dot(T)); if (N.lengthSq() < 1e-4) N.set(0, 1, 0).addScaledVector(T, -T.y); N.normalize(); this._titik(d0 - 0.004, W, E, S, l1, l2, r, pl); let rl = this._jari(0, l1, sk, tekuk);
    for (let j = 0; j <= RUAS; j++) {
      const t = j / RUAS, d = D * (t < 0.4 ? t * 0.75 : 0.3 + (t - 0.4) * (0.7 / 0.6)), js = l1 - d0 - d; this._titik(d0 + d, W, E, S, l1, l2, r, p); T.subVectors(p, pl); const pj = T.length() || 1e-4; T.divideScalar(pj); N.addScaledVector(T, -N.dot(T)).normalize(); X.crossVectors(N, T).multiplyScalar(this.cermin);
      const R = this._jari(d, js, sk, tekuk), lereng = Math.max(-1.2, Math.min(1.2, (R - rl) / pj)), v = d / panjang, lipat = halus(0.16, 0.27, v) * (k ? 1 : 0.6), dekat = Math.exp(-js * js / 0.010), vv = k ? v : Math.min(v, beku);
      for (let i = 0; i <= SISI; i++) {
        const a = i / SISI * Math.PI * 2, ca = Math.cos(a), sa = Math.sin(a), gel = Math.sin(d * 88 + Math.sin(a * 2 + 0.6) * 1.7), rr = R + lipat * (gel * (0.0016 + 0.0030 * dekat * (0.4 + tekuk)) + Math.sin(a * 3 + d * 21) * 0.0022), q = (j * (SISI + 1) + i) * 3, m = lereng + lipat * Math.cos(d * 88 + Math.sin(a * 2 + 0.6) * 1.7) * (0.12 + 0.20 * dekat);
        const nx = X.x * ca + N.x * sa, ny = X.y * ca + N.y * sa, nz = X.z * ca + N.z * sa; P.array[q] = p.x + nx * rr; P.array[q + 1] = p.y + ny * rr; P.array[q + 2] = p.z + nz * rr; const l = Math.hypot(1, m); Nn.array[q] = (nx - T.x * m) / l; Nn.array[q + 1] = (ny - T.y * m) / l; Nn.array[q + 2] = (nz - T.z * m) / l; U.array[(q / 3) * 2] = i / SISI; U.array[(q / 3) * 2 + 1] = vv;
      }
      pl.copy(p); rl = R;
    }
    P.needsUpdate = Nn.needsUpdate = U.needsUpdate = true;
  }
}
