// Efek visual: partikel di GPU (posisi dihitung di shader dari waktu lahir), serpihan, bola api, cincin kejut, kubah, pilar, kilat, petir, batu melayang.
import * as THREE from 'three';
import { tinggi, GLSL_TINGGI } from './dunia.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), C = v => v.isColor ? v : new THREE.Color(v), rnd = (a = 1, b) => b === undefined ? Math.random() * a : a + Math.random() * (b - a);
export const DERAU3 = /* glsl */`
  float h31(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
  float n31(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
    return mix(mix(mix(h31(i), h31(i + vec3(1,0,0)), f.x), mix(h31(i + vec3(0,1,0)), h31(i + vec3(1,1,0)), f.x), f.y), mix(mix(h31(i + vec3(0,0,1)), h31(i + vec3(1,0,1)), f.x), mix(h31(i + vec3(0,1,1)), h31(i + vec3(1,1,1)), f.x), f.y), f.z); }
  float fbm3(vec3 p) { return n31(p) * .55 + n31(p * 2.1 + 7.) * .28 + n31(p * 4.3 + 3.) * .17; }`;

const VERT_P = /* glsl */`
  attribute vec4 aP0, aV, aW, aC, aX; uniform float uT, uLembut; varying vec2 vUv; varying vec4 vC; varying vec3 vI, vW; varying float vJ, vDt; ${GLSL_TINGGI}
  void main() { vDt = 9.;
    float tt = uT - aP0.w, u = tt / aV.w; if (u < 0. || u >= 1.) { gl_Position = vec4(2., 2., 2., 1.); return; }
    vUv = uv * 2. - 1.; vC = aC; vI = vec3(u, aW.z, aW.w); vec3 p, vel; float k = max(aX.x, .001);
    if (aW.z > 3.5) { float s = pow(1. - u, 1.6), a = u * aX.y + aX.z; vec3 o = aV.xyz * s; float ca = cos(a), sa = sin(a); o.xz = mat2(ca, -sa, sa, ca) * o.xz; p = aP0.xyz + o; vel = -o + vec3(-o.z, 0., o.x) * .8; }
    else { float e = exp(-k * tt); p = aP0.xyz + aV.xyz * (1. - e) / k + vec3(0., -.5 * aX.y * tt * tt, 0.); vel = aV.xyz * e + vec3(0., -aX.y * tt, 0.); }
    float sz = mix(aW.x, aW.y, aW.z > 1.5 && aW.z < 3.5 ? 1. - pow(1. - u, 2.2) : u); if (uLembut > .5 && aW.z > 1.5 && aW.z < 3.5) p.y = max(p.y, tinggi(p.xz) + sz * .34); vW = p;
    vec4 mv = viewMatrix * vec4(p, 1.); vJ = -mv.z; vec2 q = position.xy * 2.; if (aW.z > 1.5 && aW.z < 3.5) { sz *= smoothstep(1.5, 9., vJ); if (vJ < 1.6) { gl_Position = vec4(2., 2., 2., 1.); return; } }
    if (aW.z < .5 || aW.z > 3.5) { vec3 vv = (viewMatrix * vec4(vel, 0.)).xyz; float L = length(vv.xy) + .0001; vec2 d = vv.xy / L; float st = 1. + min(L * aX.w, 9.); mv.xy += (d * q.x * st + vec2(-d.y, d.x) * q.y) * sz; }
    else { float r = aX.z + tt * aX.w, c = cos(r), s = sin(r); vec2 o = mat2(c, s, -s, c) * q * sz; mv.xy += o; if (uLembut > .5 && aW.z > 1.5) { vec3 w = p + vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]) * o.x + vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]) * o.y; vDt = (w.y - tinggi(w.xz)) / sz; } }   // asap menipis di permukaan tanah, bukan terpotong lurus
    gl_Position = projectionMatrix * mv; }`;

export class Partikel {
  constructor(n, frag, blending, u, urut, vert = VERT_P) {
    this.n = n; this.i = 0; const g = this.g = new THREE.InstancedBufferGeometry(); const q = new THREE.PlaneGeometry(1, 1); g.index = q.index; g.setAttribute('position', q.attributes.position); g.setAttribute('uv', q.attributes.uv); g.instanceCount = n; this.a = {};
    for (const k of ['aP0', 'aV', 'aW', 'aC', 'aX']) { const at = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); at.setUsage(THREE.DynamicDrawUsage); g.setAttribute(k, at); this.a[k] = at; }
    this.a.aP0.array.fill(-999); this.m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: u, vertexShader: vert, fragmentShader: frag, transparent: true, depthWrite: false, blending })); this.m.frustumCulled = false; this.m.renderOrder = urut; this.awal = 0; this.baru = 0;
  }
  tambah(p, v, umur, s0, s1, jenis, warna, alfa, seret, grav, putar, ekor, t) {
    const i = this.i, o = i * 4, a = this.a; this.i = (i + 1) % this.n; this.baru++;
    const P = a.aP0.array; P[o] = p.x; P[o + 1] = p.y; P[o + 2] = p.z; P[o + 3] = t; const W = a.aV.array; W[o] = v.x; W[o + 1] = v.y; W[o + 2] = v.z; W[o + 3] = umur;
    const S = a.aW.array; S[o] = s0; S[o + 1] = s1; S[o + 2] = jenis; S[o + 3] = Math.random(); const K = a.aC.array; K[o] = warna.r; K[o + 1] = warna.g; K[o + 2] = warna.b; K[o + 3] = alfa; const X = a.aX.array; X[o] = seret; X[o + 1] = grav; X[o + 2] = putar; X[o + 3] = ekor;
  }
  kosongkan() { this.a.aP0.array.fill(-999); this.baru = this.n; }
  kirim() {                                           // unggah hanya bagian yang berubah
    if (!this.baru) return; const n = Math.min(this.baru, this.n), a = (this.i - n + this.n) % this.n;
    for (const k in this.a) { const at = this.a[k]; at.clearUpdateRanges(); if (a + n <= this.n) at.addUpdateRange(a * 4, n * 4); else { at.addUpdateRange(a * 4, (this.n - a) * 4); at.addUpdateRange(0, (a + n - this.n) * 4); } at.needsUpdate = true; } this.baru = 0;
  }
}

// Petir: pita bergerigi yang selalu menghadap kamera. Satu jala untuk semua kilatan, yang tertua ditimpa
const T_PETIR = 17;
class Petir {
  constructor(u, n = 120) {
    this.n = n; this.i = 0; const nv = n * T_PETIR * 2, g = new THREE.BufferGeometry(), idx = []; this.a = {}; for (const [k, s] of [['position', 3], ['aT', 3], ['aX', 4], ['aC', 4]]) { const at = this.a[k] = new THREE.BufferAttribute(new Float32Array(nv * s), s); at.setUsage(THREE.DynamicDrawUsage); g.setAttribute(k, at); } this.a.aX.array.fill(-999);
    for (let b = 0; b < n; b++) for (let i = 0; i < T_PETIR - 1; i++) { const o = (b * T_PETIR + i) * 2; idx.push(o, o + 1, o + 2, o + 2, o + 1, o + 3); } g.setIndex(idx);
    this.m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: u, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
      vertexShader: /* glsl */`attribute vec3 aT; attribute vec4 aX, aC; uniform float uT; varying vec4 vC; varying vec2 vS; float hp(float x) { return fract(sin(x * 91.7) * 43758.5); }
        void main() { float u = (uT - aX.z) / aX.w; if (!(u >= 0. && u < 1.)) { gl_Position = vec4(2., 2., 2., 1.); return; } vec4 v = viewMatrix * vec4(position, 1.); vec3 t = (viewMatrix * vec4(aT, 0.)).xyz, n = cross(t, v.xyz); v.xyz += n / max(length(n), 1e-4) * aX.x * max(aX.y, -v.z * .0016) * (1. - u * .45);
          vS = vec2(aX.x, aC.w); vC = vec4(aC.rgb, (1. - u * u) * (.45 + .55 * step(.28, hp(floor(uT * 40.) + aX.z * 7.)))); gl_Position = projectionMatrix * v; }`,
      fragmentShader: 'varying vec4 vC; varying vec2 vS; void main() { float d = abs(vS.x); if (vS.y < .5) { float i = smoothstep(.30, .10, d); gl_FragColor = vec4((vC.rgb * (exp(-d * d * 5.5) - .004) * 1.5 + mix(vC.rgb, vec3(1.), .8) * i * 3.2) * vC.a, 0.); } else { float i = smoothstep(.40, .30, d); gl_FragColor = vec4((vC.rgb * exp(-pow((d - .42) / .20, 2.)) * 3.4 + mix(vC.rgb, vec3(1.), .5) * exp(-pow((d - .38) / .05, 2.)) * 2.) * (1. - i) * vC.a, i * min(1., vC.a * 1.6)); } }' })); this.m.frustumCulled = false; this.m.renderOrder = 9;
  }
  pasang(P, lebar, warna, umur, gelap, t, terang, W = null) {
    const b = this.i, A = this.a; this.i = (b + 1) % this.n; const n = P.length;
    for (let i = 0; i < T_PETIR; i++) { const k = Math.min(i, n - 1), p = P[k], q = P[Math.min(n - 1, k + 1)], r = P[Math.max(0, k - 1)], w = W ? W[k] : lebar * (0.35 + 0.65 * Math.sqrt(Math.max(0, 1 - i / (T_PETIR - 1)))); for (let s = 0; s < 2; s++) { const o = (b * T_PETIR + i) * 2 + s; A.position.array.set([p.x, p.y, p.z], o * 3); A.aT.array.set([q.x - r.x, q.y - r.y, q.z - r.z], o * 3); A.aX.array.set([s ? 1 : -1, w, t, umur], o * 4); A.aC.array.set([warna.r * terang, warna.g * terang, warna.b * terang, gelap ? 1 : 0], o * 4); } }
    const v0 = b * T_PETIR * 2, nv = T_PETIR * 2; for (const k in A) { A[k].addUpdateRange(v0 * A[k].itemSize, nv * A[k].itemSize); A[k].needsUpdate = true; } this.kotor = true;
  }
  kosongkan() { this.a.aX.array.fill(-999); this.a.aX.clearUpdateRanges(); this.a.aX.needsUpdate = true; }
  bersihkanRentang() { if (this.kotor) this.kotor = false; else for (const k in this.a) if (this.a[k].updateRanges.length) this.a[k].clearUpdateRanges(); }
}

export class Efek {
  constructor(scene, dunia, mutu) {
    this.scene = scene; this.dunia = dunia; this.t = 0; this.kali = mutu.partikel; this.aktif = [];
    this.u = { uT: { value: 0 }, uSuryaV: { value: V(0, 1, 0) }, uWarnaSurya: dunia.u.uWarnaSurya, uKabut: dunia.u.uKabut, uWilayah: dunia.u.uWilayah, uGelap: dunia.u.uGelap, uTerang: dunia.u.uTerang, uWarnaTerang: dunia.u.uWarnaTerang, uWarnaGelap: dunia.u.uWarnaGelap, uSorot: { value: 0 }, uGali: dunia.u.uGali, uLembut: { value: 0 } };
    this.sinar = new Partikel(9000, /* glsl */`varying vec2 vUv; varying vec4 vC; varying vec3 vI; void main() { float r = length(vUv); if (r > 1.) discard; float a = vI.y < .5 || vI.y > 3.5 ? pow(1. - r, 1.6) * 1.6 : exp(-r * r * 4.5) - .011; float f = vI.y > 3.5 ? smoothstep(0., .25, vI.x) : 1. - smoothstep(.55, 1., vI.x); a *= f; gl_FragColor = vec4(vC.rgb * vC.a * (a + a * a * 1.4), 1.); }`, THREE.AdditiveBlending, this.u, 6);
    this.asap = new Partikel(2400, /* glsl */`varying vec2 vUv; varying vec4 vC; varying vec3 vI, vW; varying float vJ, vDt; uniform vec3 uSuryaV, uWarnaSurya, uKabut, uWarnaTerang, uWarnaGelap; uniform vec4 uTerang; uniform float uT, uWilayah, uGelap, uSorot; ${DERAU3}
      void main() { float r = length(vUv); if (r > 1.) discard; float u = vI.x; if (1.475 - r < .10 + u * .42) discard; vec3 pn = vec3(vUv * 1.7 + vI.z * 31., vI.z * 9. + uT * .16 + u * .5); float n = n31(pn) * .62 + n31(pn * 2.4 + 7.) * .38; float isi = 1. - r + (n - .5) * .95; float a = smoothstep(.10 + u * .42, .30 + u * .55, isi) * vC.a * (1. - smoothstep(.45, 1., u)) * smoothstep(0., .05, u) * smoothstep(-.03, .12, vDt); if (a < .004) discard;
        vec3 nn = normalize(vec3(vUv + (n - .5) * 1.1, sqrt(max(0., 1. - r * r)) + .2)); float l = dot(nn, uSuryaV) * .5 + .5; l = mix(l, smoothstep(.42, .62, l), .45); vec3 c = vC.rgb * mix(vec3(.34, .36, .40), vec3(1.05) + uWarnaSurya * .28, l);
        if (vI.y > 2.5) { float p = clamp((1. - u * 1.75) * 1.5 + (n - .5) * 1.5 + (.42 - r) * .7, 0., 1.6); vec3 api = mix(vec3(.10, .07, .06), vC.rgb, smoothstep(.15, .62, p)); api = mix(api, mix(vC.rgb, vec3(1., .95, .75), .65) * 2.6, smoothstep(.62, 1.15, p)); c = api * (1. + smoothstep(.3, 1., p) * 1.5); }
        c = mix(c * (1. - max(uWilayah * .55, uGelap * .45)), uKabut * (1. - uWilayah * .8), clamp(vJ / 260., 0., .55)); c += (vC.rgb + .06) * uWarnaGelap * uGelap * uSorot * (.10 + .50 * l); if (uSorot * uTerang.w > .01) { vec3 q = vW - uTerang.xyz; c += (vC.rgb + .10) * uWarnaTerang * uTerang.w * uSorot * exp(-dot(q, q) / 700.) * (.35 + .65 * l); } gl_FragColor = vec4(c, a); }`, THREE.NormalBlending, this.u, 5);
    this.kilatan = new Petir(this.u); scene.add(this.sinar.m, this.asap.m, this.kilatan.m); this._serpih(); this._batuAwal();
    this.lampu = Array.from({ length: 4 }, () => { const l = new THREE.PointLight('#fff', 0, 90, 1.6); scene.add(l); return { l, k: 0, sisa: 0, lama: 1 }; });
    this.distorsi = []; this.gBola = new THREE.IcosahedronGeometry(1, 24); this.gHalus = new THREE.SphereGeometry(1, 40, 26);
    this.kilat = 0; this.warnaKilat = C('#fff').clone();
  }
  _serpih() {                                          // serpihan kecil balistik (bukan fisika), murah & banyak
    const n = this.nS = 1500, g = new THREE.InstancedBufferGeometry(), b = new THREE.BoxGeometry(1, 1, 1).toNonIndexed(); g.setAttribute('position', b.attributes.position); g.setAttribute('normal', b.attributes.normal); g.instanceCount = n; this.aS = {};
    for (const k of ['aP0', 'aV', 'aW', 'aC']) { const at = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); g.setAttribute(k, at); this.aS[k] = at; } this.aS.aP0.array.fill(-999); this.iS = 0; this.bS = false;
    const m = new THREE.ShaderMaterial({ uniforms: { ...this.u, uSurya: this.dunia.u.uSurya }, vertexShader: /* glsl */`attribute vec4 aP0, aV, aW, aC; uniform float uT, uSorot; uniform vec4 uTerang; uniform vec3 uSurya, uWarnaSurya, uWarnaTerang; varying vec3 vC;
      void main() { float tt = uT - aP0.w, u = tt / aV.w; if (u < 0. || u >= 1.) { gl_Position = vec4(2., 2., 2., 1.); return; }
        float tj = (aV.y + sqrt(max(0., aV.y * aV.y + 30. * max(aP0.y - aC.w, 0.)))) / 15.; float t2 = min(tt, tj); vec3 p = aP0.xyz + aV.xyz * t2 - vec3(0., 7.5 * t2 * t2, 0.); vec3 ax = normalize(aW.xyz); float a = min(t2, tj) * aW.w; float c = cos(a), s = sin(a);
        float sk = length(aW.xyz) * (1. - smoothstep(.8, 1., u)); vec3 q = position * (aW.w < 0. ? vec3(1.5, .06, 1.) : vec3(1., .7, .85)) * sk; q = q * c + cross(ax, q) * s + ax * dot(ax, q) * (1. - c); vec3 nn = normal * c + cross(ax, normal) * s + ax * dot(ax, normal) * (1. - c);
        vec3 kt = uTerang.xyz - p; vC = aC.rgb * (.38 + uWarnaSurya * max(dot(nn, uSurya), 0.) * 1.3 + uWarnaTerang * uTerang.w * uSorot * exp(-dot(kt, kt) / 900.) * (.3 + 1.5 * max(dot(nn, normalize(kt)), 0.))); gl_Position = projectionMatrix * viewMatrix * vec4(p + q, 1.); }`, fragmentShader: 'varying vec3 vC; void main() { gl_FragColor = vec4(vC, 1.); }' });
    const M = new THREE.Mesh(g, m); M.frustumCulled = false; this.scene.add(M);
  }
  serpihan(p, n, laju, warna, ukuran = 0.2, { atas = 1, sebar = 0.6, arah = null, tipis = false } = {}) {   // tipis = pecahan kaca
    n = Math.round(n * this.kali); const c = C(warna), a = this.aS, y = tinggi(p.x, p.z);
    for (let i = 0; i < n; i++) { const o = this.iS * 4; this.iS = (this.iS + 1) % this.nS; const th = rnd(6.283), f = laju * rnd(0.3, 1.1); a.aP0.array.set([p.x + rnd(-sebar, sebar), p.y + rnd(-sebar, sebar), p.z + rnd(-sebar, sebar), this.t], o); a.aV.array.set([Math.cos(th) * f + (arah ? arah.x * laju : 0), rnd(0.35, 1.2) * laju * atas + (arah ? arah.y * laju : 0), Math.sin(th) * f + (arah ? arah.z * laju : 0), rnd(2, 4.2)], o); const s = ukuran * rnd(0.35, 1.3), x = V(rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)).normalize().multiplyScalar(s); a.aW.array.set([x.x, x.y, x.z, rnd(5, 16) * (tipis ? -0.6 : 1)], o); const k = rnd(0.7, 1.15); a.aC.array.set([c.r * k, c.g * k, c.b * k, y + s * 0.3], o); } this.bS = true;
  }

  percik(p, n, laju, warna, { ukuran = 0.10, umur = 0.8, grav = 9, seret = 1.2, ekor = 0.16, atas = 0, terang = 2.4, arah = null, sebar = 0, kerucut = 1 } = {}) {
    n = Math.ceil(n * this.kali); const c = C(warna); for (let i = 0; i < n; i++) { const d = V(rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)).normalize(); if (arah) d.multiplyScalar(kerucut).add(arah).normalize(); d.y += atas; const f = laju * (0.25 + 0.9 * Math.random()); this.sinar.tambah(sebar ? V(p.x + rnd(-sebar, sebar), p.y + rnd(-sebar, sebar), p.z + rnd(-sebar, sebar)) : p, d.multiplyScalar(f), umur * rnd(0.5, 1.25), ukuran * rnd(0.6, 1.3), ukuran * 0.15, 0, c, terang, seret, grav, 0, ekor, this.t); }
  }
  bara(p, n, sebar, warna, { ukuran = 0.12, umur = 2.4, naik = 2, terang = 1.6 } = {}) { n = Math.ceil(n * this.kali); const c = C(warna); for (let i = 0; i < n; i++) this.sinar.tambah(V(p.x + rnd(-sebar, sebar), p.y + rnd(-sebar * 0.4, sebar * 0.6), p.z + rnd(-sebar, sebar)), V(rnd(-2, 2), rnd(0.3, 1.4) * naik, rnd(-2, 2)), umur * rnd(0.5, 1.3), ukuran * rnd(0.5, 1.3), 0.01, 1, c, terang, 0.7, -0.5, 0, 0, this.t); }
  serap(p, n, r, warna, { ukuran = 0.05, umur = 0.7, putar = 5, terang = 2.2, ekor = 0.3 } = {}) { n = Math.ceil(n * this.kali); const c = C(warna); for (let i = 0; i < n; i++) { const d = V(rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)).normalize().multiplyScalar(r * rnd(0.6, 1.25)); this.sinar.tambah(p, d, umur * rnd(0.6, 1.2), ukuran * rnd(0.5, 1.2), ukuran * 0.3, 4, c, terang, 0, putar * rnd(0.6, 1.3), rnd(6.283), ekor, this.t); } }
  cahaya(p, ukuran, warna, umur = 0.4, terang = 2) { this.sinar.tambah(p, V(), umur, ukuran, ukuran * 0.35, 1, C(warna), terang, 1, 0, 0, 0, this.t); }
  debu(p, n, r, warna = '#b79a72', { ukuran = 2.4, umur = 3, laju = 5, atas = 0.5, alfa = 0.62 } = {}) { n = Math.ceil(n * this.kali); const c = C(warna); for (let i = 0; i < n; i++) { const a = rnd(6.283), f = Math.sqrt(Math.random()); const q = V(p.x + Math.cos(a) * r * f, p.y + rnd(0, 0.8), p.z + Math.sin(a) * r * f); this.asap.tambah(q, V(Math.cos(a) * laju * rnd(0.3, 1.1), rnd(0.2, 1) * laju * atas, Math.sin(a) * laju * rnd(0.3, 1.1)), umur * rnd(0.6, 1.3), ukuran * 0.35, ukuran * rnd(0.8, 1.7), 2, c, alfa, 1.5, -0.35, rnd(6.283), rnd(-0.3, 0.3), this.t); } }
  gumpalApi(p, n, r, warna = '#ff7a1e', { ukuran = 3, umur = 1.1, laju = 9, atas = 0.4 } = {}) { n = Math.ceil(n * this.kali); const c = C(warna); for (let i = 0; i < n; i++) { const d = V(rnd(-1, 1), rnd(-0.5, 1), rnd(-1, 1)).normalize(); this.asap.tambah(V(p.x + d.x * r * 0.3, p.y + d.y * r * 0.3, p.z + d.z * r * 0.3), V(d.x * laju, d.y * laju + laju * atas, d.z * laju).multiplyScalar(rnd(0.4, 1.1)), umur * rnd(0.7, 1.4), ukuran * 0.4, ukuran * rnd(0.8, 1.5), 3, c, 0.95, 2.4, -1.4, rnd(6.283), rnd(-0.8, 0.8), this.t); } }

  // ---- benda efek sementara: fn(k 0..1, dt, obj) dipanggil tiap frame
  putar(obj, lama, fn, selesai = null) { if (obj) this.scene.add(obj); const e = { obj, lama, fn, umur: 0, selesai, mati: false }; this.aktif.push(e); fn?.(0, 0, obj); return e; }
  hapus(e) { if (e.mati) return; e.mati = true; if (e.obj) { this.scene.remove(e.obj); e.obj.traverse(o => { if (o.isMesh && o.material && !o.material.bersama) o.material.dispose(); if (o.geometry && o.geometry.sekali) o.geometry.dispose(); }); } }
  mat(frag, u, { sisi = THREE.DoubleSide, campur = THREE.AdditiveBlending, vert = null, tulis = false } = {}) { return new THREE.ShaderMaterial({ uniforms: { uT: this.u.uT, k: { value: 0 }, ...u }, side: sisi, transparent: !tulis, depthWrite: tulis, blending: campur, vertexShader: vert || 'varying vec2 vUv; varying vec3 vP, vN, vVw; void main() { vUv = uv; vP = position; vec4 m = modelViewMatrix * vec4(position, 1.); vN = normalMatrix * normal; vVw = -m.xyz; gl_Position = projectionMatrix * m; }', fragmentShader: 'varying vec2 vUv; varying vec3 vP, vN, vVw; uniform float uT, k; ' + frag }); }

  cincinTanah(p, r, warna, lama = 0.9, tebal = 0.22, terang = 2) {
    const g = new THREE.PlaneGeometry(2, 2, 22, 22); g.rotateX(-Math.PI / 2); g.sekali = true; const P = g.attributes.position; for (let i = 0; i < P.count; i++) P.setY(i, tinggi(p.x + P.getX(i) * r, p.z + P.getZ(i) * r) + 0.35);
    const m = this.mat(DERAU3 + 'uniform vec3 c; uniform float tb, tr; void main() { vec2 q = vUv * 2. - 1.; float r = length(q), a = atan(q.y, q.x); float R = 1. - pow(1. - k, 3.); float d = (r - R * .92) / tb; float n = n31(vec3(cos(a) * 4., sin(a) * 4., uT * 3.)); float w = exp(-d * d * 9.) + smoothstep(R * .92, R * .92 - tb * 2.4, r) * .0 + step(r, R * .92) * exp(d * 2.2) * .55 * n; gl_FragColor = vec4(c * w * tr * (1. - k) * (1. - k * .4) * step(r, 1.) * (.06 + .94 * smoothstep(7., 34., length(vVw))), 1.); }', { c: { value: C(warna) }, tb: { value: tebal }, tr: { value: terang } }); const o = new THREE.Mesh(g, m); o.position.set(p.x, 0, p.z); o.scale.set(r, 1, r); o.renderOrder = 3; o.frustumCulled = false;
    return this.putar(o, lama, k => { m.uniforms.k.value = k; });
  }
  kubah(p, r, warna, lama = 0.55, terang = 1.6) { const m = this.mat('uniform vec3 c; uniform float tr; void main() { float f = pow(1. - abs(dot(normalize(vN), normalize(vVw))), 2.6); gl_FragColor = vec4(c * f * tr * pow(1. - k, 1.5), 1.); }', { c: { value: C(warna) }, tr: { value: terang } }); const o = new THREE.Mesh(this.gHalus, m); o.position.copy(p); o.renderOrder = 4; return this.putar(o, lama, k => { m.uniforms.k.value = k; o.scale.setScalar(Math.max(0.01, r * (1 - Math.pow(1 - k, 3)))); }); }
  bolaApi(p, r, dalam, luar, lama = 1.0) {              // bola api berombak: inti terang -> warna luar -> habis dimakan derau
    const m = this.mat(DERAU3 + 'uniform vec3 a, b; void main() { vec3 d = normalize(vP); float n = fbm3(d * 2.6 + vec3(0., -uT * .9, k * 3.)); float hb = smoothstep(k * 1.25 - .25, k * 1.25 + .05, n + .12); if (hb < .5) discard; float f = abs(dot(normalize(vN), normalize(vVw))); float p = clamp(f * .8 + n * .7 - k * 1.05, 0., 1.4); vec3 c = mix(b * .16, b, smoothstep(.05, .42, p)); c = mix(c, a * 2.5, smoothstep(.42, .95, p)); gl_FragColor = vec4(c * (1.35 - k * .6), 1.); }', { a: { value: C(dalam) }, b: { value: C(luar) } }, { campur: THREE.NormalBlending, tulis: true, sisi: THREE.FrontSide,
      vert: DERAU3 + 'varying vec2 vUv; varying vec3 vP, vN, vVw; uniform float uT, k; void main() { vUv = uv; vP = position; float n = fbm3(position * 2.2 + vec3(0., -uT * 1.1, k * 2.)); vec3 q = position * (1. + (n - .5) * (.55 + k * .5)); vec4 m = modelViewMatrix * vec4(q, 1.); vN = normalMatrix * normalize(position + (n - .5) * .6); vVw = -m.xyz; gl_Position = projectionMatrix * m; }' });
    const o = new THREE.Mesh(this.gBola, m); o.position.copy(p); return this.putar(o, lama, k => { m.uniforms.k.value = k; o.scale.setScalar(Math.max(0.01, r * (0.25 + 0.85 * (1 - Math.pow(1 - k, 4))))); o.position.y = p.y + k * r * 0.35; });
  }
  pilar(p, r, h, warna, lama = 0.8, terang = 2) { const g = new THREE.CylinderGeometry(1, 1, 1, 36, 1, true); g.translate(0, 0.5, 0); g.sekali = true; const m = this.mat(DERAU3 + 'uniform vec3 c; uniform float tr; void main() { float f = abs(dot(normalize(vN), normalize(vVw))); float n = n31(vec3(vUv.x * 14., vUv.y * 3. - uT * 5., 1.)); gl_FragColor = vec4(c * tr * pow(f, 1.6) * (.45 + n) * pow(1. - vUv.y, 1.4) * smoothstep(0., .06, k) * pow(1. - k, 1.6), 1.); }', { c: { value: C(warna) }, tr: { value: terang } }); const o = new THREE.Mesh(g, m); o.position.copy(p); o.renderOrder = 4; return this.putar(o, lama, k => { m.uniforms.k.value = k; o.scale.set(r * (1 - k * 0.55), h, r * (1 - k * 0.55)); }); }
  sinarKilat(p, warna, kuat = 300, lama = 0.6) { let b = this.lampu[0]; for (const l of this.lampu) if (l.k * l.sisa < b.k * b.sisa) b = l; b.l.color.copy(C(warna)); b.l.position.copy(p); b.k = kuat; b.sisa = b.lama = lama; const u = this.dunia.u; u.uTerang.value.set(p.x, p.y, p.z, Math.min(2.2, kuat / 260)); u.uWarnaTerang.value.copy(C(warna)); this._tT = lama; this._tL = lama; }
  bengkok(p, r, kuat = 1, lama = 0.7, jenis = 'kejut') { const d = { p: p.clone(), r, kuat, lama, umur: 0, jenis }; this.distorsi.push(d); if (this.distorsi.length > 6) this.distorsi.shift(); return d; }
  layarKilat(kuat, warna = '#fff') { this.kilat = Math.max(this.kilat, kuat); this.warnaKilat.copy(C(warna)); }

  // kilatan bergerigi dari a ke b, bercabang. gelap = inti hitam dengan tepi menyala
  petir(a, b, { warna = '#fff', lebar = 0.12, acak = 0.16, umur = 0.16, cabang = 1, gelap = false, terang = 1 } = {}) {
    const c = C(warna), ab = V().subVectors(b, a), L = ab.length() || 1, s1 = V(-ab.z, 0, ab.x); if (s1.lengthSq() < 1e-6) s1.set(1, 0, 0); s1.normalize(); const s2 = V().crossVectors(ab, s1).normalize(), n = T_PETIR, P = Array.from({ length: n }, (_, i) => V().copy(a).addScaledVector(ab, i / (n - 1)));
    for (let r = n - 1, h = acak * L; r > 1; r >>= 1, h *= 0.56) for (let i = r >> 1; i < n; i += r) { const o = rnd(-h, h), q = rnd(-h, h) * 0.7; for (let k = Math.max(1, i - (r >> 1) + 1); k < Math.min(n - 1, i + (r >> 1)); k++) { const w = 1 - Math.abs(k - i) / (r >> 1); P[k].addScaledVector(s1, o * w).addScaledVector(s2, q * w); } }
    this.kilatan.pasang(P, lebar, c, umur, gelap, this.t, terang); for (let i = 0; i < cabang; i++) { const k = 3 + Math.floor(Math.random() * (n - 7)), q = P[k], u = V().copy(ab).multiplyScalar(rnd(0.18, 0.42)).addScaledVector(s1, rnd(-0.32, 0.32) * L).addScaledVector(s2, rnd(-0.28, 0.28) * L); this.petir(q, u.add(q), { warna: c, lebar: lebar * 0.55, acak: acak * 1.1, umur: umur * 0.85, cabang: 0, gelap, terang }); }
  }
  // petir yang pangkalnya dekat mata (dari tangan ke sasaran jauh): titiknya dibagi rata di layar, bukan di dunia, jadi tetap bergerigi dan sama tebal dari pangkal sampai ujung. lebar dan acak = per meter jarak dari mata
  petirMata(a, b, { warna = '#fff', lebar = 0.007, acak = 0.07, umur = 0.16, cabang = 2, gelap = false, terang = 1 } = {}) {
    const K = this.kamera; if (!K) return; const e = K.position, c = C(warna), n = T_PETIR, za = Math.max(0.2, a.distanceTo(e)), zb = Math.max(0.2, b.distanceTo(e)), ab = V().subVectors(b, a), s1 = V(1, 0, 0).applyQuaternion(K.quaternion), s2 = V(0, 1, 0).applyQuaternion(K.quaternion), ox = new Float32Array(n), oy = new Float32Array(n), P = [], W = [], D = [];
    for (let r = n - 1, h = acak; r > 1; r >>= 1, h *= 0.58) for (let i = r >> 1; i < n; i += r) { const o = rnd(-h, h), q = rnd(-h, h); for (let k = Math.max(1, i - (r >> 1) + 1); k < Math.min(n - 1, i + (r >> 1)); k++) { const w = 1 - Math.abs(k - i) / (r >> 1); ox[k] += o * w; oy[k] += q * w; } }
    for (let i = 0; i < n; i++) { const t = i / (n - 1), s = t * za / (zb - t * (zb - za)), d = za + s * (zb - za); D.push(d); P.push(V().copy(a).addScaledVector(ab, s).addScaledVector(s1, ox[i] * d).addScaledVector(s2, oy[i] * d)); W.push(lebar * d * (0.45 + 0.55 * Math.sin(Math.PI * Math.min(1, 0.12 + t * 0.95)))); }
    this.kilatan.pasang(P, 1, c, umur, gelap, this.t, terang, W); for (let i = 0; i < cabang; i++) { const k = 2 + Math.floor(Math.random() * (n - 5)), q = P[k], u = rnd(6.283), l = rnd(1.2, 3.2) * acak * D[k]; this.petirMata(q, V().copy(q).addScaledVector(s1, Math.cos(u) * l).addScaledVector(s2, Math.sin(u) * l), { warna: c, lebar: lebar * 0.55, acak: acak * 0.4, umur: umur * 0.85, cabang: 0, gelap, terang }); }
  }
  // petir yang merambat di permukaan tanah, menjauh dari p
  petirTanah(p, r, n, o = {}) { for (let i = 0; i < n; i++) { const a = rnd(6.283), j = r * rnd(0.55, 1.1), k = r * rnd(0.05, 0.3), x0 = p.x + Math.cos(a) * k, z0 = p.z + Math.sin(a) * k, x1 = p.x + Math.cos(a + rnd(-0.5, 0.5)) * j, z1 = p.z + Math.sin(a + rnd(-0.5, 0.5)) * j; this.petir(V(x0, tinggi(x0, z0) + 0.4, z0), V(x1, tinggi(x1, z1) + 0.3, z1), { acak: 0.13, ...o }); } }
  // cincin kejut tegak lurus arah geraknya; maju = meter per detik
  cincinTegak(p, arah, r, warna, { lama = 0.7, tebal = 0.10, terang = 1.6, maju = 0, mulai = 0.12 } = {}) {
    const m = this.mat(DERAU3 + 'uniform vec3 c; uniform float tb, tr, m0; void main() { vec2 q = vUv * 2. - 1.; float r = length(q), a = atan(q.y, q.x), R = mix(m0, .90, 1. - pow(1. - k, 3.)), n = n31(vec3(cos(a) * 5., sin(a) * 5., uT * 5.)), d = (r - R - (n - .5) * .05) / tb; gl_FragColor = vec4((c * (exp(-d * d * 5.) * (.5 + n) + step(d, 0.) * exp(d * 1.6) * .30 * n) + mix(c, vec3(1.), .7) * exp(-d * d * 60.) * .9) * tr * pow(1. - k, 1.6) * step(r, 1.), 1.); }', { c: { value: C(warna) }, tb: { value: tebal }, tr: { value: terang }, m0: { value: mulai } });
    const o = new THREE.Mesh(this.gBidang ||= new THREE.PlaneGeometry(2, 2), m), u = V().copy(arah).normalize(); o.position.copy(p); o.quaternion.setFromUnitVectors(V(0, 0, 1), u); o.scale.setScalar(r); o.renderOrder = 4; return this.putar(o, lama, (k, dt) => { m.uniforms.k.value = k; if (maju) o.position.addScaledVector(u, maju * dt * (1 - k * 0.6)); });
  }
  // tanah yang tersembur: tirai debu dan bongkahan yang melengkung jatuh. arah = arah semburan (boleh bukan satuan)
  sembur(p, arah, n, r, warna = '#6f5234', { ukuran = 3, umur = 1.7, laju = 14, alfa = 0.85, sebar = 0.35 } = {}) {
    n = Math.ceil(n * this.kali); const c = C(warna), g = c.clone().multiplyScalar(0.55); for (let i = 0; i < n; i++) { const v = V(arah.x + rnd(-sebar, sebar), arah.y + rnd(-sebar, sebar) * 0.6, arah.z + rnd(-sebar, sebar)).multiplyScalar(laju * rnd(0.45, 1.15)); this.asap.tambah(V(p.x + rnd(-r, r), p.y + rnd(0, 0.5), p.z + rnd(-r, r)), v, umur * rnd(0.7, 1.3), ukuran * 0.45, ukuran * rnd(0.9, 1.9), 2, Math.random() < 0.4 ? g : c, alfa, 0.9, 13, rnd(6.283), rnd(-1.2, 1.2), this.t); }
  }
  // cakram pusaran mendatar (piringan akresi) yang miring; atur `kuat` dan skala dari luar
  piringan(warna, { lubang = 0.24, lengan = 3, laju = 9 } = {}) {
    const m = this.mat(DERAU3 + 'uniform vec3 c; uniform float tr, lb, ln, lj; void main() { vec2 q = vUv * 2. - 1.; float r = length(q); if (r > 1. || r < lb * .6) discard; float a = atan(q.y, q.x), l = log(r + .03); float s = .5 + .5 * sin(a * ln + l * 8. - uT * lj), s2 = .5 + .5 * sin(a * (ln + 4.) + l * 13. - uT * lj * 1.5), n = n31(vec3(cos(a + l * 2.4 - uT * lj * .3) * 4., sin(a + l * 2.4 - uT * lj * .3) * 4., l * 5.)); float w = (pow(s, 2.5) * .8 + pow(s2, 4.) * .7 + n * .55) * smoothstep(lb * .6, lb * 1.15, r) * pow(1. - r, 1.15); gl_FragColor = vec4((c * w * 3. + mix(c, vec3(1.), .75) * (exp(-pow((r - lb * 1.08) / .030, 2.)) * 1.8 + pow(w, 3.) * 2.4)) * tr, 1.); }', { c: { value: C(warna) }, tr: { value: 0 }, lb: { value: lubang }, ln: { value: lengan }, lj: { value: laju } });
    const g = new THREE.PlaneGeometry(2, 2); g.rotateX(-Math.PI / 2); g.sekali = true; const o = new THREE.Mesh(g, m); o.frustumCulled = false; o.renderOrder = 4; o.u = m.uniforms; return o;
  }
  // corong angin: garis-garis cahaya yang berpilin naik dari tanah ke pusat pusaran. Atur `tr` dan skala dari luar
  corong(warna, { bawah = 1, atas = 0.22, laju = 2.4 } = {}) {
    const g = new THREE.CylinderGeometry(atas, bawah, 1, 48, 12, true), p = g.attributes.position; g.translate(0, 0.5, 0); for (let i = 0; i < p.count; i++) { const y = p.getY(i), k = (atas + (bawah - atas) * Math.pow(1 - y, 2.2)) / (atas + (bawah - atas) * (1 - y)); p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k); } g.sekali = true;
    const m = this.mat(DERAU3 + 'uniform vec3 c; uniform float tr, lj; void main() { float y = vUv.y, a = vUv.x * 6.283 + y * 5. - uT * lj * (1. + y * 1.6), n = n31(vec3(cos(a) * 3.2, sin(a) * 3.2, y * 2.2 - uT * 1.3)), g1 = pow(.5 + .5 * sin(a * 7. + n * 5.), 7.); gl_FragColor = vec4((c * (pow(n, 2.4) * .8 + g1 * .8) + vec3(1.) * pow(g1, 5.) * .7) * smoothstep(0., .10, y) * (1. - smoothstep(.70, 1., y)) * tr, 1.); }', { c: { value: C(warna) }, tr: { value: 0 }, lj: { value: laju } }); const o = new THREE.Mesh(g, m); o.renderOrder = 4; o.frustumCulled = false; o.u = m.uniforms; return o;
  }
  // sabetan: garis tipis yang melesat dari satu ujung ke ujung lain lalu memudar. u = arah garis, panjang dalam meter; lengkung > 0 = bentuk sabit
  sabetan(p, u, panjang, { warna = '#fff', lebar = 0.5, lama = 0.35, terang = 2.4, lengkung = 0, gelap = false, normal = null, tunda = 0 } = {}) {
    const m = new THREE.ShaderMaterial({ uniforms: { k: { value: 0 }, c: { value: C(warna) }, tr: { value: terang }, lk: { value: lengkung }, gl: { value: gelap ? 1 : 0 } }, side: THREE.DoubleSide, transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: 'varying vec2 vUv; uniform float k, tr, lk, gl; uniform vec3 c; void main() { float x = vUv.x, y = vUv.y * 2. - 1.; y -= lk * (1. - 4. * (x - .5) * (x - .5)) * .7; float maju = smoothstep(0., .28, k) * 1.12, ekor = smoothstep(.22, 1., k), ada = smoothstep(maju, maju - .10, x) * smoothstep(ekor * .9 - .25, ekor * .9 + .1, x), tb = pow(max(4. * x * (1. - x), 0.), .7) * (1. - k * .6), d = abs(y) / max(tb * (lk > 0. ? .28 : 1.), .001); float inti = smoothstep(.22, .06, d), cahaya = exp(-d * d * 7.) - .001; ada *= 1. - pow(k, 3.); if (d > 1. || ada < .004) discard; gl_FragColor = gl > .5 ? vec4((c * cahaya * 1.6 * (1. - inti) + c * exp(-pow((d - .22) / .07, 2.)) * 2.) * ada * tr * .6, inti * ada) : vec4((c * cahaya + mix(c, vec3(1.), .85) * inti * 1.6) * ada * tr, inti * ada * .4); }' });
    const g = this.gBidang ||= new THREE.PlaneGeometry(2, 2), o = new THREE.Mesh(g, m), x = V().copy(u).normalize(), z = V().copy(normal || V().subVectors(this.kamera?.position || V(0, 5, 5), p)); z.addScaledVector(x, -z.dot(x)); if (z.lengthSq() < 1e-6) z.set(0, 1, 0); z.normalize(); o.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(x, V().crossVectors(z, x), z)); o.position.copy(p); o.scale.set(panjang / 2, lebar * (lengkung ? 3 : 1), 1); o.renderOrder = 9; o.frustumCulled = false; o.visible = !tunda; const L = lama + tunda; return this.putar(o, L, q => { const t = (q * L - tunda) / lama; o.visible = t >= 0; m.uniforms.k.value = Math.max(0, t); });
  }
  // dinding debu melingkar yang melebar dari titik ledak
  dindingDebu(p, r, warna = '#a98a62', { laju = 24, n = 40, ukuran = 5, umur = 2.4, atas = 0.32 } = {}) { const y = tinggi(p.x, p.z); n = Math.ceil(n * this.kali); const c = C(warna); for (let i = 0; i < n; i++) { const a = i / n * 6.283 + rnd(-0.1, 0.1), f = rnd(0.8, 1.15); this.asap.tambah(V(p.x + Math.cos(a) * r, Math.max(y, tinggi(p.x + Math.cos(a) * r, p.z + Math.sin(a) * r)) + rnd(0.2, 1.4), p.z + Math.sin(a) * r), V(Math.cos(a) * laju * f, laju * atas * rnd(0.3, 1.2), Math.sin(a) * laju * f), umur * rnd(0.7, 1.3), ukuran * 0.5, ukuran * rnd(1.2, 2.1), 2, c, 0.72, 1.5, 1.2, rnd(6.283), rnd(-0.5, 0.5), this.t); } }

  // kerikil dan bongkahan tanah yang terangkat selagi tenaga dikumpulkan: angkat(k, pusat, jari-jari) dipanggil tiap frame; begitu berhenti dipanggil semuanya jatuh
  _batuAwal() {
    const n = 110, bahan = new THREE.MeshStandardMaterial({ roughness: 1, flatShading: true }), o = this.batu = new THREE.InstancedMesh(new THREE.DodecahedronGeometry(1, 0), bahan, n), c = new THREE.Color();
    // permukaannya berbintik, dan tepinya menangkap warna langit saat suasana menggelap, supaya tidak menjadi gumpalan hitam
    bahan.onBeforeCompile = s => {
      s.uniforms.uGelap = this.u.uGelap; s.uniforms.uWarnaGelap = this.u.uWarnaGelap; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vBt;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvBt = position * 2.6 + float(gl_InstanceID) * 3.7;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vBt; uniform float uGelap; uniform vec3 uWarnaGelap; ${DERAU3}`).replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb *= .60 + .80 * (n31(vBt) * .65 + n31(vBt * 3.3) * .35);')
        .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n{ float tp = 1. - clamp(dot(normal, normalize(vViewPosition)), 0., 1.); totalEmissiveRadiance += (diffuseColor.rgb + .04) * uWarnaGelap * uGelap * (.30 + 1.1 * max(normal.y, 0.) + 2.4 * tp * tp * tp); }');
    }; o.castShadow = true; o.frustumCulled = false; o.visible = false; this.dB = [];
    for (let i = 0; i < n; i++) { o.setMatrixAt(i, _nol); o.setColorAt(i, c.set(['#6b5136', '#4d3a29', '#7d7a6c', '#5b5a52'][i % 4]).multiplyScalar(rnd(0.7, 1.2))); this.dB.push({ hidup: false, x: 0, y: 0, z: 0, vy: 0, vx: 0, vz: 0, s: 0.05 + Math.pow(Math.random(), 2.4) * 0.38, th: rnd(6.283), q: rnd(9), naik: rnd(0.8, 5.5), ambang: 0.12 + 0.8 * i / n }); } this.scene.add(o); this.angkatK = 0; this.angkatP = V(); this.angkatR = 8;
  }
  angkat(k, pus, r = 12) { this.angkatK = Math.max(this.angkatKini ? this.angkatK : 0, k); this.angkatKini = true; this.angkatP.copy(pus); this.angkatR = r; }
  hempasBatu(arah, laju, dari = null) { for (const b of this.dB) if (b.hidup) { if (dari) { arah = V(b.x - dari.x, 0, b.z - dari.z).normalize(); arah.y = 0.8; } b.vx = arah.x * laju * rnd(0.4, 1.2) + rnd(-3, 3); b.vz = arah.z * laju * rnd(0.4, 1.2) + rnd(-3, 3); b.vy = rnd(1, 7) + Math.max(0, arah.y) * laju * 0.5; } }
  // batu besar tidak muncul lurus di depan kamera, supaya sasaran tidak tertutup
  _diTengah(x, z) { const K = this.kamera; if (!K) return false; const e = K.matrixWorld.elements, dx = x - K.position.x, dz = z - K.position.z, maju = -dx * e[8] - dz * e[10]; return maju > 0 && Math.abs(dz * e[8] - dx * e[10]) < maju * 0.24; }
  _batuLangkah(dt) {
    const k = this.angkatKini ? this.angkatK : 0; this.angkatKini = false; let ada = false; if (!dt) return; const S = _bs; for (let i = 0; i < this.dB.length; i++) {
      const b = this.dB[i]; if (!b.hidup) { if (k <= b.ambang || Math.random() > dt * 7) continue; const a = rnd(6.283), j = 2.4 + Math.sqrt(Math.random()) * this.angkatR; b.x = this.angkatP.x + Math.cos(a) * j; b.z = this.angkatP.z + Math.sin(a) * j; if (b.s > 0.1 && this._diTengah(b.x, b.z)) continue; b.dasar = tinggi(b.x, b.z); b.y = b.dasar - b.s; b.vx = b.vz = 0; b.vy = 1; b.hidup = true; this.asap.tambah(V(b.x, b.dasar + 0.1, b.z), V(0, 0.8, 0), 0.9, 0.3, 0.8 + b.s * 2, 2, _cDebu, 0.4, 1, 0, 0, 0, this.t); }
      ada = true; if (k > b.ambang * 0.8) { const mau = b.dasar + b.naik * (0.4 + 0.8 * k) + Math.sin(this.t * 1.7 + b.q) * 0.25; b.vy += ((mau - b.y) * 5 - b.vy * 3.2) * dt; b.vx *= Math.exp(-dt * 2); b.vz *= Math.exp(-dt * 2); } else { b.vy -= 15 * dt; } b.x += b.vx * dt; b.y += b.vy * dt; b.z += b.vz * dt; b.th += dt * (1.1 + b.q * 0.2);
      if (b.y < tinggi(b.x, b.z) - b.s * 1.2 && b.vy < 0) { b.hidup = false; this.batu.setMatrixAt(i, _nol); continue; } S.position.set(b.x, b.y, b.z); S.rotation.set(b.th, b.th * 0.7 + b.q, b.q); S.scale.set(b.s, b.s * 0.75, b.s * 1.1); S.updateMatrix(); this.batu.setMatrixAt(i, S.matrix);
    } if (ada || this.batu.visible) this.batu.instanceMatrix.needsUpdate = true; this.batu.visible = ada;
  }

  // ledakan megah lengkap. s = skala (1 = rumah)
  ledakan(p, s, dalam, luar, { api = true, tanah = '#a98a62', asapGelap = '#4c4038' } = {}) {
    const y = tinggi(p.x, p.z), dekat = p.y - y < 6 * s;
    this.bolaApi(p, 5.2 * s, dalam, luar, 0.75 + 0.35 * s); if (s > 0.8) for (let i = 0; i < 3; i++) this.bolaApi(V(p.x + rnd(-3, 3) * s, p.y + rnd(0, 3) * s, p.z + rnd(-3, 3) * s), rnd(2, 3.2) * s, dalam, luar, rnd(0.7, 1.2));
    this.kubah(p, 15 * s, dalam, 0.5); this.kubah(p, 9 * s, luar, 0.35, 2.4); if (dekat) { this.cincinTanah(p, 20 * s, luar, 0.95); this.dunia.bakar(p.x, p.z, 5.2 * s, 1, 1); this.debu(V(p.x, y + 0.3, p.z), 26 * s, 3 * s, tanah, { ukuran: 4.2 * s, umur: 3.4, laju: 15 * s, atas: 0.22 }); } this.dunia.kejut(p.x, p.z, 1.1 * Math.min(1.6, s), 38, 34 + 26 * s);
    if (api) this.gumpalApi(p, 20 * s, 3 * s, luar, { ukuran: 4.4 * s, laju: 11 * s, umur: 1.3 }); this.debu(p, 12 * s, 2.5 * s, asapGelap, { ukuran: 5.5 * s, umur: 4.2, laju: 5 * s, atas: 1.5, alfa: 0.7 });
    this.percik(p, 130 * s, 34 * s, luar, { ukuran: 0.16 * Math.sqrt(s), umur: 1.1, atas: 0.25 }); this.percik(p, 60 * s, 22 * s, dalam, { ukuran: 0.13, umur: 0.7, atas: 0.2, terang: 4 }); this.bara(p, 46 * s, 5 * s, luar, { umur: 3.2, naik: 4 }); this.serpihan(p, 60 * s, 15 * Math.sqrt(s), '#8a7a62', 0.26 * Math.sqrt(s));
    this.cahaya(p, 17 * s, dalam, 0.32, 2.6); this.sinarKilat(p.clone().setY(p.y + 2), dalam, 900 * s, 0.7); this.bengkok(p, 20 * s, 1.1 * Math.min(1.5, s), 0.65);
  }

  langkah(dt, t, kamera) {
    this.kamera = kamera; this.t = t; this.u.uT.value = t; this.u.uSuryaV.value.copy(this.dunia.arahSurya).transformDirection(kamera.matrixWorldInverse);
    for (const e of [...this.aktif]) { if (e.mati) continue; e.umur += dt; const k = Math.min(1, e.umur / e.lama); e.fn?.(k, dt, e.obj); if (k >= 1) { this.hapus(e); e.selesai?.(); } } this.aktif = this.aktif.filter(e => !e.mati);
    for (const l of this.lampu) { l.sisa = Math.max(0, l.sisa - dt); l.l.intensity = l.k * Math.pow(l.sisa / l.lama, 2); } if (this._tT > 0) { this._tT -= dt; this.dunia.u.uTerang.value.w *= Math.pow(0.02, dt / this._tL); } else this.dunia.u.uTerang.value.w = 0;
    for (const d of this.distorsi) d.umur += dt; this.distorsi = this.distorsi.filter(d => d.umur < d.lama); this._batuLangkah(dt); this.sinar.kirim(); this.asap.kirim(); this.kilatan.bersihkanRentang(); if (this.bS) { for (const k in this.aS) this.aS[k].needsUpdate = true; this.bS = false; }
  }
  bersih() { for (const e of this.aktif) this.hapus(e); this.aktif = []; this.distorsi = []; this.sinar.kosongkan(); this.asap.kosongkan(); this.kilatan.kosongkan(); for (let i = 0; i < this.dB.length; i++) { this.dB[i].hidup = false; this.batu.setMatrixAt(i, _nol); } this.batu.visible = false; this.batu.instanceMatrix.needsUpdate = true; this.aS.aP0.array.fill(-999); this.bS = true; for (const l of this.lampu) l.sisa = 0; this.kilat = 0; }
}
const _nol = new THREE.Matrix4().makeScale(0, 0, 0), _bs = new THREE.Object3D(), _cDebu = new THREE.Color('#8d7551');
