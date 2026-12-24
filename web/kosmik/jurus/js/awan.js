// Awan sungguhan di atas padang: gumpalan lembut yang bisa ditembus dan dilihat dari atas. Dipakai game yang pemainnya bisa terbang.
import * as THREE from 'three';
import { tinggi } from './dunia.js';

const LEBAR = 560, ALAS = 82, PUSAT = [0, -62], N = 256;   // hamparan (meter), tinggi alas awan, tengah kota yang dibiarkan lebih lega supaya sasaran tetap terlihat dari atas
const jepit1 = x => Math.min(1, Math.max(0, x)), ss = (a, b, x) => { const t = jepit1((x - a) / (b - a)); return t * t * (3 - 2 * t); };
const WARNA_AWAN = /* glsl */`
  uniform vec3 uSurya, uWarnaSurya, uAwan, uAwanGelap, uKabut, uWarnaGelap; uniform float uGelap;
  vec3 warnaAwan(vec3 n, vec3 arah, float tipis) {   // n = arah permukaan gumpalan, arah = arah pandang, tipis = seberapa tembus cahaya
    float lit = smoothstep(.12, .96, .5 + .5 * dot(n, uSurya)), at = .5 + .5 * n.y, s = max(dot(arah, uSurya), 0.); vec3 teduh = mix(uAwanGelap, uKabut, .46) * vec3(.90, .82, .98);
    vec3 c = mix(teduh * (.56 + .46 * at), uAwan * vec3(1.08, 1., .94), clamp(lit * .86 + at * .26 - .06, 0., 1.)); c += uWarnaSurya * (pow(s, 7.) * (.18 + tipis) * .75 + pow(s, 2.5) * .10);
    return mix(c, c * .06 + uWarnaGelap * (.016 + .11 * lit * at + .05 * tipis), uGelap); }`;

export class Awan {
  constructor(scene, dunia, { gumpal = 66, isi = 13 } = {}) {
    this.dunia = dunia; const R = dunia._acak(41), L = this.L = [], pusat = [];
    for (let i = 0, coba = 0; i < gumpal && coba < 6000; coba++) {
      const x = (R() - 0.5) * LEBAR, z = (R() - 0.5) * LEBAR; if (pusat.some(a => Math.hypot(a[0] - x, a[1] - z) < 42)) continue; i++; pusat.push([x, z]);
      const b = 0.75 + R() * 0.8, y = ALAS + R() * 8, ar = R() * 3.14, cs = Math.cos(ar), sn = Math.sin(ar), lj = 30 * b, tg = 15 * b;   // satu gumpal: alas rata, puncak membulat; puff besar di tengah, kecil di pinggir
      for (let k = 0; k < isi; k++) { const a = R() * 6.283, r = Math.sqrt((k + 0.3) / isi), dx = Math.cos(a + k * 2.4) * r * lj, dz = Math.sin(a + k * 2.4) * r * lj * 0.62, puncak = (1 - r * r) * tg, dy = puncak * (0.25 + 0.75 * R()), n = new THREE.Vector3(dx * cs - dz * sn, (dy - tg * 0.28) * 2.1, dx * sn + dz * cs).normalize(); L.push({ x: x + dx * cs - dz * sn, z: z + dx * sn + dz * cs, y: y + dy, s: (17 - r * 9 + R() * 4) * b, rupa: Math.floor(R() * 4), putar: R() * 6.283, tebal: 0.95 - 0.35 * r, n }); }
    }
    this.n = L.length; const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); this.A = {}; for (const k of ['aP', 'aQ', 'aN']) { const at = this.A[k] = new THREE.InstancedBufferAttribute(new Float32Array(this.n * 4), 4); at.setUsage(THREE.DynamicDrawUsage); g.setAttribute(k, at); } g.instanceCount = this.n;
    const u = dunia.u; this.u = { uWaktu: u.uWaktu, uSurya: u.uSurya, uWarnaSurya: u.uWarnaSurya, uAwan: u.uAwan, uAwanGelap: u.uAwanGelap, uKabut: u.uKabut, uGelap: u.uGelap, uWarnaGelap: u.uWarnaGelap, uWilayah: u.uWilayah, uNeraka: u.uNeraka, uTerang: u.uTerang, uWarnaTerang: u.uWarnaTerang, tA: { value: this._corak() }, uAda: { value: 1 }, uTebal: { value: 0 }, uLubang: { value: Array.from({ length: 3 }, () => new THREE.Vector4(0, 0, 1, 0)) } };
    const m = new THREE.ShaderMaterial({ uniforms: this.u, transparent: true, depthWrite: false, vertexShader: /* glsl */`
        attribute vec4 aP, aQ, aN; uniform vec4 uLubang[3]; varying vec2 vQ, vUv; varying vec3 vW, vKa, vAt, vN; varying float vA, vJ;
        void main() {
          vec3 p = aP.xyz; for (int i = 0; i < 3; i++) { vec4 l = uLubang[i]; if (l.w <= 0.) continue; vec2 d = p.xz - l.xy; float r = length(d) + .01, k = smoothstep(l.z * 1.35, l.z * .55, r) * l.w; p.xz += d / r * k * l.z * .75; }
          vJ = distance(p, cameraPosition); vA = aQ.z * smoothstep(aP.w * .10, aP.w * .95, vJ) * (1. - smoothstep(235., 300., vJ)); if (vA < .004) { gl_Position = vec4(2., 2., 2., 1.); return; }
          vKa = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]); vAt = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]); vQ = position.xy; float a = aQ.y, cs = cos(a), sn = sin(a); vec2 q = mat2(cs, -sn, sn, cs) * position.xy * .5 + .5; vUv = (q * .96 + .02 + vec2(mod(aQ.x, 2.), floor(aQ.x / 2.))) * .5; vN = aN.xyz;
          vW = p + (vKa * position.x + vAt * position.y * .84) * aP.w; gl_Position = projectionMatrix * viewMatrix * vec4(vW, 1.); }`,
      fragmentShader: /* glsl */`
        uniform sampler2D tA; uniform vec3 uWarnaTerang; uniform vec4 uTerang; uniform float uWilayah, uNeraka, uAda; varying vec2 vQ, vUv; varying vec3 vW, vKa, vAt, vN; varying float vA, vJ; ${WARNA_AWAN}
        void main() {
          float r2 = dot(vQ, vQ); if (r2 > 1.) discard; vec4 t = texture2D(tA, vUv); float d = smoothstep(.04, .62, t.r) * (1. - smoothstep(.72, 1., r2)), a = d * vA * uAda * (1. - uWilayah); if (a < .004) discard;
          vec3 kd = normalize(vW - cameraPosition), n = normalize((vKa * vQ.x + vAt * vQ.y - kd * sqrt(max(.1, 1. - r2))) * .62 + vN * .85 + (vKa * .4 + vAt) * (t.g - .5) * .55), c = warnaAwan(n, kd, 1. - d);
          float lt = uTerang.w * exp(-dot(vW - uTerang.xyz, vW - uTerang.xyz) / 2600.); c += uWarnaTerang * lt * (.35 + .5 * t.g); c = mix(c, vec3(.16, .010, .012) * (.35 + n.y * .5 + t.g), uNeraka * .9); c = mix(c, uKabut, (1. - exp(-pow(vJ * .0030, 2.))) * .70 * (1. - uNeraka)); gl_FragColor = vec4(c, a); }` });
    const o = this.m = new THREE.Mesh(g, m); o.frustumCulled = false; o.renderOrder = 1; scene.add(o);
    // kabut yang menyelimuti layar selagi kamera berada di dalam gumpalan
    const kb = this.kabut = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({ uniforms: this.u, transparent: true, depthWrite: false, depthTest: false, vertexShader: 'varying vec2 vUv; varying vec3 vD; void main() { vUv = uv; vec4 p = inverse(projectionMatrix) * vec4(position.xy, 1., 1.); vD = (vec4(p.xyz / p.w, 0.) * viewMatrix).xyz; gl_Position = vec4(position.xy, 0., 1.); }',
      fragmentShader: `uniform sampler2D tA; uniform float uWaktu, uTebal, uWilayah; varying vec2 vUv; varying vec3 vD; ${WARNA_AWAN} void main() { vec3 d = normalize(vD); float g = texture2D(tA, vUv * .42 + vec2(uWaktu * .11, -uWaktu * .23)).g * .6 + texture2D(tA, vUv * .23 - vec2(uWaktu * .07, uWaktu * .15)).g * .4; gl_FragColor = vec4(warnaAwan(normalize(vec3(0., .55, 0.) - d * .6), d, .55), uTebal * (.62 + .62 * g) * (1. - uWilayah)); }` })); kb.frustumCulled = false; kb.renderOrder = 60; kb.visible = false; scene.add(kb);
    this.urut = L.map((_, i) => i); this.jarak = new Float32Array(this.n); this._t = 0; this.lubangT = []; this.tebalMau = 0;
  }
  // empat corak gumpalan dalam satu lembar: merah = kerapatan, hijau = lekuk cahaya
  _corak() {
    const h = (x, y, s) => { const a = Math.sin(x * 127.1 + y * 311.7 + s * 74.7) * 43758.5453; return a - Math.floor(a); }, ns = (x, y, s) => { const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j, a = u * u * (3 - 2 * u), b = v * v * (3 - 2 * v); return (h(i, j, s) * (1 - a) + h(i + 1, j, s) * a) * (1 - b) + (h(i, j + 1, s) * (1 - a) + h(i + 1, j + 1, s) * a) * b; }, fbm = (x, y, s, o) => { let v = 0, a = 0.5; for (let i = 0; i < o; i++) { v += a * ns(x, y, s + i * 7); x = x * 2.03 + 3.1; y = y * 2.03 + 1.7; a *= 0.5; } return v; };
    const D = new Uint8Array(N * N * 4), K = N / 2; for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const s = (i >= K ? 1 : 0) + (j >= K ? 2 : 0), x = (i % K + 0.5) / K, y = (j % K + 0.5) / K, r = Math.hypot(x - 0.5, y - 0.5) * 2, f = fbm(x * 3.0, y * 3.0, s * 13, 5), g = fbm(x * 3.4 + 9, y * 3.4 + 4, s * 13 + 5, 3), o = (j * N + i) * 4; D[o] = 255 * jepit1((1 - r * r) * 1.30 - (0.86 - f) * 1.12); D[o + 1] = 255 * jepit1((g - 0.44) * 1.5 + 0.5); D[o + 2] = 0; D[o + 3] = 255; }
    const t = new THREE.DataTexture(D, N, N); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter; t.generateMipmaps = true; t.needsUpdate = true; return t;
  }
  // sesuatu menembus lapisan awan: lubang yang menganga lalu menutup lagi pelan-pelan
  lubang(x, z, r = 40, lama = 9) { this.lubangT.push({ x, z, r, lama, t: 0 }); if (this.lubangT.length > 3) this.lubangT.shift(); }
  langkah(dt, kamera) {
    this._t -= dt; const c = kamera.position, y = c.y - tinggi(c.x, c.z), W = this.dunia.u.uWaktu.value, U = this.u; U.uAda.value = 0.70 + 0.30 * jepit1((y - 10) / 50); this.m.visible = U.uWilayah.value < 0.98; U.uTebal.value += (this.tebalMau - U.uTebal.value) * (1 - Math.exp(-dt * 7)); this.kabut.visible = this.m.visible && U.uTebal.value > 0.01;
    this.lubangT = this.lubangT.filter(l => (l.t += dt) < l.lama); U.uLubang.value.forEach((v, i) => { const l = this.lubangT[i]; if (l) v.set(l.x, l.z, l.r, Math.min(1, l.t * 3.2) * (1 - Math.pow(l.t / l.lama, 3))); else v.w = 0; });
    if (this._t > 0 || !this.m.visible) return; this._t = 0.12; const L = this.L, J = this.jarak, geser = W * 0.8, bungkus = v => ((v + LEBAR / 2) % LEBAR + LEBAR) % LEBAR - LEBAR / 2, { aP, aQ, aN } = this.A; let padat = 0;   // awan hanyut pelan; diurutkan dari yang terjauh supaya tumpukannya benar
    for (let i = 0; i < this.n; i++) { const o = L[i]; o.px = c.x + bungkus(o.x + geser - c.x); o.pz = c.z + bungkus(o.z - c.z); J[i] = (o.px - c.x) ** 2 + (o.y - c.y) ** 2 + (o.pz - c.z) ** 2; o.a = o.tebal * jepit1((LEBAR / 2 - Math.max(Math.abs(o.px - c.x), Math.abs(o.pz - c.z))) / 40) * (0.06 + 0.94 * ss(30, 74, Math.hypot(o.px - PUSAT[0], (o.pz - PUSAT[1]) * 0.9))); if (J[i] < o.s * o.s) padat += o.a * (1 - Math.sqrt(J[i]) / o.s); }
    this.tebalMau = Math.min(0.86, 1 - Math.exp(-padat * 1.25)); this.urut.sort((a, b) => J[b] - J[a]); this.urut.forEach((i, k) => { const o = L[i], n = o.n; aP.array.set([o.px, o.y, o.pz, o.s], k * 4); aQ.array.set([o.rupa, o.putar, o.a, 0], k * 4); aN.array.set([n.x, n.y, n.z, 0], k * 4); }); aP.needsUpdate = aQ.needsUpdate = aN.needsUpdate = true;
  }
}
