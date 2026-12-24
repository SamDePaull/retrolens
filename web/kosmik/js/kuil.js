// Kuil gelap untuk Malevolent Shrine: panggung bertingkat, tiang, mulut bertaring, dua atap melengkung bertanduk, genangan merah, dan tengkorak kerbau di kakinya.
// Semuanya bentuk sederhana yang digabung menjadi satu jala, jadi seluruh kuil hanya tiga kali gambar.
import { THREE, tinggi } from 'jurus/permainan.js';
import { DERAU3 } from 'jurus/efek.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), rnd = (a, b) => a + Math.random() * (b - a), HITAM = '#17110f', KAYU = '#2a1713', EMAS = '#6d4a22', TULANG = '#b9ab93', GENTENG = '#120e12', MERAH = '#ff1a26';
const M = (x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, s = 1) => new THREE.Matrix4().compose(V(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), typeof s === 'number' ? V(s, s, s) : V(...s));
// bagian = [geometri, letak, warna, pijar]; pijar > 0 = menyala sendiri
function gabung(L) {
  const P = [], N = [], C = [], c = new THREE.Color(); for (const [g0, m, warna, pijar = 0] of L) { const g = g0.index ? g0.toNonIndexed() : g0.clone(); if (m) g.applyMatrix4(m); const p = g.attributes.position.array, n = g.attributes.normal.array; c.set(warna); for (let i = 0; i < p.length; i++) { P.push(p[i]); N.push(n[i]); } for (let i = 0; i < p.length / 3; i++) C.push(c.r, c.g, c.b, pijar); g.dispose(); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(N, 3)); g.setAttribute('aC', new THREE.Float32BufferAttribute(C, 4)); return g;
}
// atap limas yang cekung dan sudut-sudutnya mencuat ke atas; w, d = setengah lebar dan setengah dalam
function atap(w, d, h, angkat, n = 22) {
  const g = new THREE.PlaneGeometry(2, 2, n, n); g.rotateX(-Math.PI / 2); const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i), m = Math.max(Math.abs(x), Math.abs(z)); p.setXYZ(i, x * w * (1 + 0.10 * Math.pow(Math.abs(z), 6)), h * Math.pow(1 - m, 1.7) + angkat * Math.pow(Math.abs(x * z), 2.6) + angkat * 0.16 * Math.pow(m, 8), z * d * (1 + 0.10 * Math.pow(Math.abs(x), 6))); } g.computeVertexNormals(); return g;
}
// tanduk: pipa yang meruncing sepanjang lengkungan
function tanduk(titik, r, n = 14, sisi = 8) { const k = new THREE.CatmullRomCurve3(titik), g = new THREE.TubeGeometry(k, n, r, sisi, false), p = g.attributes.position; for (let i = 0; i <= n; i++) { const o = k.getPointAt(i / n), s = Math.max(0.03, Math.pow(1 - i / n, 0.72)); for (let j = 0; j <= sisi; j++) { const a = i * (sisi + 1) + j; p.setXYZ(a, o.x + (p.getX(a) - o.x) * s, o.y + (p.getY(a) - o.y) * s, o.z + (p.getZ(a) - o.z) * s); } } g.computeVertexNormals(); return g; }
const kotak = (w, h, d) => new THREE.BoxGeometry(w, h, d), kerucut = (r, h, s = 6) => new THREE.ConeGeometry(r, h, s, 1);

function susunan() {
  const L = [], T = (g, m, w, p) => L.push([g, m, w, p]);
  // panggung bertingkat dan tangga
  T(kotak(51, 9, 37), M(0, -4.6, 0), HITAM); T(kotak(52, 2, 38), M(0, 0.4, 0), HITAM); T(kotak(46, 1.8, 33), M(0, 2.3, 0), KAYU); T(kotak(41, 1.6, 29), M(0, 4.0, 0), HITAM); T(kotak(41.6, 0.35, 29.6), M(0, 4.85, 0), EMAS); for (let i = 0; i < 6; i++) T(kotak(13 - i * 0.5, 0.85, 1.6), M(0, 0.4 + i * 0.82, 21.4 - i * 1.35), i % 2 ? KAYU : HITAM);
  // tiang depan dan belakang dengan gelang
  for (const x of [-17.5, -11.2, 11.2, 17.5]) for (const z of [11.6, -11.6]) { T(new THREE.CylinderGeometry(1.0, 1.25, 13.4, 12), M(x, 11.6, z), KAYU); for (const y of [5.7, 11.2, 17.2]) T(new THREE.CylinderGeometry(1.45, 1.45, 0.7, 12), M(x, y, z), EMAS); }
  T(kotak(39, 1.3, 25.4), M(0, 18.1, 0), HITAM); T(kotak(41, 0.6, 27.2), M(0, 19.0, 0), EMAS);
  // badan bawah dengan mulut: rongga menyala, gusi gelap, dua baris taring
  T(kotak(30, 13.4, 19), M(0, 11.6, -1.4), HITAM); for (const s of [-1, 1]) for (let i = 0; i < 4; i++) T(kotak(0.5, 12.6, 0.5), M(s * (10.4 + i * 1.35), 11.4, 8.3), EMAS);
  const mulut = new THREE.CircleGeometry(1, 34); T(mulut, M(0, 11.2, 8.25, 0, 0, 0, [9.0, 5.2, 1]), '#5a0508', 1.5); T(mulut, M(0, 11.0, 8.35, 0, 0, 0, [6.4, 3.3, 1]), MERAH, 1.7); T(new THREE.TorusGeometry(1, 0.115, 8, 40), M(0, 11.2, 8.4, 0, 0, 0, [9.2, 5.5, 5]), KAYU);
  for (let i = 0; i < 11; i++) { const u = (i / 10 - 0.5) * 2, a = Math.sqrt(1 - u * u * 0.80), t = i === 2 || i === 8 ? 4.4 : 2.7; T(kerucut(0.78, t, 7), M(u * 8.2, 11.4 + a * 5.0 - t * 0.44, 8.9, Math.PI, 0, u * 0.10), TULANG, 0.05); if (i % 10) T(kerucut(0.70, t * 0.78, 7), M(u * 7.6, 11.0 - a * 4.8 + t * 0.32, 8.9, 0, 0, u * 0.10), TULANG, 0.05); }
  // atap bawah: tulang rusuk menjuntai di sepanjang tepinya
  T(atap(27.5, 20.5, 8.4, 5.4), M(0, 18.6, 0), GENTENG); T(atap(26.6, 19.6, 7.4, 5.2), M(0, 18.0, 0), '#3a0c0e'); for (let i = 0; i < 27; i++) { const x = (i / 26 - 0.5) * 49, t = 1.5 + (i * 7 % 5) * 0.45; T(kerucut(0.34, t, 5), M(x, 19.0 + 5.2 * Math.pow(Math.abs(x) / 27.5, 2.6) - t * 0.5, 20.4, Math.PI), TULANG); } for (const s of [-1, 1]) for (const z of [1, -1]) T(tanduk([V(s * 28.5, 23.6, z * 21.2), V(s * 31.5, 25.0, z * 23.4), V(s * 32.8, 28.8, z * 24.2), V(s * 30.8, 32.0, z * 23)], 0.85, 9, 6), null, TULANG);
  // badan atas dengan dua mata, atap atas, dan sepasang tanduk besar
  T(kotak(19, 7.4, 13), M(0, 27.2, -0.6), KAYU); T(kotak(20.4, 0.7, 14.4), M(0, 24.2, -0.6), EMAS); for (const s of [-1, 1]) { T(new THREE.CircleGeometry(1, 20), M(s * 4.5, 28.0, 6.0, 0, 0, s * 0.42, [2.5, 0.72, 1]), MERAH, 2.6); T(new THREE.CylinderGeometry(0.7, 0.8, 7.4, 10), M(s * 9.6, 27.4, 6.2), HITAM); }
  T(atap(17.5, 13.6, 9.6, 4.6), M(0, 29.6, -0.6), GENTENG); T(atap(16.8, 12.9, 8.6, 4.4), M(0, 29.0, -0.6), '#3a0c0e'); T(kotak(10.5, 1.5, 1.7), M(0, 38.7, -0.6), EMAS); for (const s of [-1, 1]) { T(tanduk([V(s * 4.6, 38.4, -0.6), V(s * 10.8, 39.4, -0.4), V(s * 15.2, 43.0, 0.4), V(s * 15.8, 48.6, 1.6), V(s * 12.6, 52.4, 2.6)], 1.75, 18, 9), null, TULANG); T(tanduk([V(s * 18.3, 34.0, 13.6), V(s * 20.6, 35.4, 15.0), V(s * 21.2, 38.2, 15.4), V(s * 19.8, 40.6, 14.8)], 0.62, 8, 6), null, TULANG); }
  // tengkorak kerbau besar di bubungan
  L.push(...tengkorak().map(([g, m, w, p]) => [g, M(0, 36.4, 9.0, 0.10, 0, 0, 3.1).multiply(m || new THREE.Matrix4()), w, p])); return L;
}
function tengkorak() {
  const L = [[new THREE.SphereGeometry(0.62, 10, 8), M(0, 0.30, 0, 0, 0, 0, [1.0, 0.82, 0.95]), TULANG], [new THREE.CylinderGeometry(0.46, 0.27, 1.25, 8), M(0, -0.34, 0.52, 0.52, 0, 0, [1, 1, 0.78]), TULANG], [kotak(0.42, 0.20, 0.18), M(0, -0.80, 0.90, 0.5), '#1a0f0c']]; for (const s of [-1, 1]) { L.push([new THREE.SphereGeometry(0.19, 8, 6), M(s * 0.34, 0.20, 0.47, 0, 0, 0, [1, 1.15, 0.7]), '#120505', 0.02], [tanduk([V(s * 0.45, 0.50, -0.05), V(s * 1.15, 0.62, -0.12), V(s * 1.72, 1.02, 0.04), V(s * 1.78, 1.62, 0.26)], 0.20, 7, 6), null, TULANG]); } return L;
}

const VERT = /* glsl */`attribute vec4 aC; varying vec3 vN, vW; varying vec4 vC; void main() { mat4 M = modelMatrix;
  #ifdef USE_INSTANCING
  M = M * instanceMatrix;
  #endif
  vec4 w = M * vec4(position, 1.); vW = w.xyz; vN = mat3(M) * normal; vC = aC; gl_Position = projectionMatrix * viewMatrix * w; }`;
const FRAG = DERAU3 + /* glsl */`varying vec3 vN, vW; varying vec4 vC; uniform float uT, uY, uSk; uniform vec3 c, uHadapK;
  void main() { vec3 v = normalize(cameraPosition - vW), n = normalize(vN); if (dot(n, v) < 0.) n = -n; float t = max(vW.y - uY, 0.) / uSk, jk = length(cameraPosition - vW) / uSk, tepi = pow(1. - dot(n, v), 3.); vec3 pj = vW / uSk; float serat = n31(pj * vec3(.8, .22, .8)) * .6 + n31(pj * 2.7) * .4;
    vec3 w = vC.rgb * (.26 + .60 * max(dot(n, normalize(uHadapK + vec3(.25, .9, 0.))), 0.)) * (.45 + 1.05 * serat);
    w += c * (.10 + .55 * max(-n.y, 0.) + .30 * max(dot(n, uHadapK), 0.)) * exp(-t * .075) * (.75 + .25 * sin(uT * 2.1 + pj.x * .1)); w += c * tepi * (.30 + .55 * smoothstep(8., 44., t));   // cahaya merah dari genangan di bawah, dan garis tepi yang menyala
    w += vC.rgb * vC.a * (.82 + .18 * sin(uT * 7. + pj.x * .8)) * (.55 + .9 * n31(vec3(pj.xy * .5, uT * 1.2))); w = mix(w, vec3(.055, .006, .010), 1. - exp(-pow(jk * .0050, 2.))); gl_FragColor = vec4(w, 1.); }`;

// Hasil: grup yang bagian depannya menghadap +Z. `letak(x, z, yaw, sk)` menaruhnya di padang dengan ukuran sk kali semula, `naik(k)` 0..1 = kemunculannya dari dalam tanah
export function modelKuil(E, warna) {
  const u = { uT: E.u.uT, uY: { value: 0 }, uSk: { value: 1 }, c: { value: new THREE.Color(warna) }, uHadapK: { value: V(0, 0, 1) } }, bahan = new THREE.ShaderMaterial({ uniforms: u, vertexShader: VERT, fragmentShader: FRAG, side: THREE.DoubleSide }), G = new THREE.Group(), badan = new THREE.Mesh(gabung(susunan()), bahan), n = 92, tk = new THREE.InstancedMesh(gabung(tengkorak()), bahan, n), o = new THREE.Object3D(); badan.frustumCulled = tk.frustumCulled = false; G.add(badan);
  const kolam = new THREE.Mesh(new THREE.PlaneGeometry(2, 2, 34, 26).rotateX(-Math.PI / 2), E.mat(DERAU3 + 'uniform vec3 c; void main() { vec2 q = vUv * 2. - 1.; float r = length(q) + (n31(vec3(q * 5., 1.)) - .5) * .28, a = 1. - smoothstep(.72, .86, r); if (a < .01) discard; float n = n31(vec3(q * vec2(26., 20.), uT * .7)) * .6 + n31(vec3(q * vec2(60., 46.), uT * 1.1)) * .4, f = pow(1. - abs(normalize(vVw).y), 2.); vec3 w = vec3(.045, .002, .004) + c * (.16 + .55 * pow(n, 3.) + .16 * f) + vec3(1., .55, .45) * pow(n, 11.) * 2.4; w += c * exp(-pow((r - .74) / .035, 2.)) * .8; gl_FragColor = vec4(w, a * .97 * k); }', { c: { value: new THREE.Color(warna) } }, { campur: THREE.NormalBlending })); kolam.frustumCulled = false; kolam.renderOrder = 2; G.userData = { kolam, tk, badan };
  let sk = 1; const letak = (x, z, yaw, skala = 1) => {
    sk = u.uSk.value = skala; badan.scale.setScalar(sk);
    const y = tinggi(x, z), c = Math.cos(yaw), s = Math.sin(yaw), P = kolam.geometry.attributes.position; G.position.set(x, y, z); badan.rotation.y = yaw; u.uY.value = y; u.uHadapK.value.set(s, 0, c); kolam.position.set(0, 0, 0);
    for (let i = 0; i < P.count; i++) { const a = (i % 35 / 34 * 2 - 1) * 58 * sk, b = (Math.floor(i / 35) / 26 * 2 - 1) * 46 * sk, wx = a * c + b * s, wz = -a * s + b * c; P.setXYZ(i, wx, tinggi(x + wx, z + wz) - y + 0.30, wz); } P.needsUpdate = true;
    for (let i = 0; i < n; i++) { const a = rnd(0, 6.283), j = i < 26 ? rnd(1.0, 1.12) : rnd(1.14, 1.75), lx = Math.cos(a) * 27 * j * sk, lz = Math.min(Math.sin(a) * 21 * j + 1, 23 + (i % 5) * 0.5) * sk, wx = lx * c + lz * s, wz = -lx * s + lz * c, k = (i < 12 ? rnd(2.6, 3.8) : rnd(1.3, 2.6)) * sk; o.position.set(wx, tinggi(x + wx, z + wz) - y + k * 0.30, wz); o.rotation.set(rnd(-0.4, 0.5), yaw + rnd(-0.9, 0.9), rnd(-0.45, 0.45)); o.scale.setScalar(k); o.updateMatrix(); tk.setMatrixAt(i, o.matrix); } tk.instanceMatrix.needsUpdate = true;
  };
  G.add(kolam, tk); return { grup: G, letak, naik: k => { badan.position.y = -56 * sk * (1 - k); badan.visible = k > 0; tk.position.y = -9 * sk * (1 - k); kolam.material.uniforms.k.value = k; } };
}
