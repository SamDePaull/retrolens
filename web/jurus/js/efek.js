// Efek visual: partikel di GPU (posisi dihitung di shader dari waktu lahir), serpihan, bola api, cincin kejut, kubah, pilar, kilat.
import * as THREE from 'three';
import { tinggi } from './dunia.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), C = v => v.isColor ? v : new THREE.Color(v), rnd = (a = 1, b) => b === undefined ? Math.random() * a : a + Math.random() * (b - a);
export const DERAU3 = /* glsl */`
  float h31(vec3 p) { p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
  float n31(vec3 p) { vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
    return mix(mix(mix(h31(i), h31(i + vec3(1,0,0)), f.x), mix(h31(i + vec3(0,1,0)), h31(i + vec3(1,1,0)), f.x), f.y), mix(mix(h31(i + vec3(0,0,1)), h31(i + vec3(1,0,1)), f.x), mix(h31(i + vec3(0,1,1)), h31(i + vec3(1,1,1)), f.x), f.y), f.z); }
  float fbm3(vec3 p) { return n31(p) * .55 + n31(p * 2.1 + 7.) * .28 + n31(p * 4.3 + 3.) * .17; }`;

const VERT_P = /* glsl */`
  attribute vec4 aP0, aV, aW, aC, aX; uniform float uT; varying vec2 vUv; varying vec4 vC; varying vec3 vI; varying float vJ;
  void main() {
    float tt = uT - aP0.w, u = tt / aV.w; if (u < 0. || u >= 1.) { gl_Position = vec4(2., 2., 2., 1.); return; }
    vUv = uv * 2. - 1.; vC = aC; vI = vec3(u, aW.z, aW.w); vec3 p, vel; float k = max(aX.x, .001);
    if (aW.z > 3.5) { float s = pow(1. - u, 1.6), a = u * aX.y + aX.z; vec3 o = aV.xyz * s; float ca = cos(a), sa = sin(a); o.xz = mat2(ca, -sa, sa, ca) * o.xz; p = aP0.xyz + o; vel = -o + vec3(-o.z, 0., o.x) * .8; }
    else { float e = exp(-k * tt); p = aP0.xyz + aV.xyz * (1. - e) / k + vec3(0., -.5 * aX.y * tt * tt, 0.); vel = aV.xyz * e + vec3(0., -aX.y * tt, 0.); }
    float sz = mix(aW.x, aW.y, aW.z > 1.5 && aW.z < 3.5 ? 1. - pow(1. - u, 2.2) : u);
    vec4 mv = viewMatrix * vec4(p, 1.); vJ = -mv.z; vec2 q = position.xy * 2.; if (aW.z > 1.5 && aW.z < 3.5) { sz *= smoothstep(1.5, 9., vJ); if (vJ < 1.6) { gl_Position = vec4(2., 2., 2., 1.); return; } }
    if (aW.z < .5 || aW.z > 3.5) { vec3 vv = (viewMatrix * vec4(vel, 0.)).xyz; float L = length(vv.xy) + .0001; vec2 d = vv.xy / L; float st = 1. + min(L * aX.w, 9.); mv.xy += (d * q.x * st + vec2(-d.y, d.x) * q.y) * sz; }
    else { float r = aX.z + tt * aX.w, c = cos(r), s = sin(r); mv.xy += mat2(c, s, -s, c) * q * sz; }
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

export class Efek {
  constructor(scene, dunia, mutu) {
    this.scene = scene; this.dunia = dunia; this.t = 0; this.kali = mutu.partikel; this.aktif = [];
    this.u = { uT: { value: 0 }, uSuryaV: { value: V(0, 1, 0) }, uWarnaSurya: dunia.u.uWarnaSurya, uKabut: dunia.u.uKabut, uWilayah: dunia.u.uWilayah, uGelap: dunia.u.uGelap };
    this.sinar = new Partikel(9000, /* glsl */`varying vec2 vUv; varying vec4 vC; varying vec3 vI; void main() { float r = length(vUv); if (r > 1.) discard; float a = vI.y < .5 || vI.y > 3.5 ? pow(1. - r, 1.6) * 1.6 : exp(-r * r * 4.5) - .011; float f = vI.y > 3.5 ? smoothstep(0., .25, vI.x) : 1. - smoothstep(.55, 1., vI.x); a *= f; gl_FragColor = vec4(vC.rgb * vC.a * (a + a * a * 1.4), 1.); }`, THREE.AdditiveBlending, this.u, 6);
    this.asap = new Partikel(1500, /* glsl */`varying vec2 vUv; varying vec4 vC; varying vec3 vI; varying float vJ; uniform vec3 uSuryaV, uWarnaSurya, uKabut; uniform float uT, uWilayah, uGelap; ${DERAU3}
      void main() { float r = length(vUv); if (r > 1.) discard; float u = vI.x; if (1.475 - r < .10 + u * .42) discard; vec3 pn = vec3(vUv * 1.7 + vI.z * 31., vI.z * 9. + uT * .16 + u * .5); float n = n31(pn) * .62 + n31(pn * 2.4 + 7.) * .38; float isi = 1. - r + (n - .5) * .95; float a = smoothstep(.10 + u * .42, .30 + u * .55, isi) * vC.a * (1. - smoothstep(.45, 1., u)) * smoothstep(0., .05, u); if (a < .004) discard;
        vec3 nn = normalize(vec3(vUv + (n - .5) * 1.1, sqrt(max(0., 1. - r * r)) + .2)); float l = dot(nn, uSuryaV) * .5 + .5; l = mix(l, smoothstep(.42, .62, l), .45); vec3 c = vC.rgb * mix(vec3(.34, .36, .40), vec3(1.05) + uWarnaSurya * .28, l);
        if (vI.y > 2.5) { float p = clamp((1. - u * 1.75) * 1.5 + (n - .5) * 1.5 + (.42 - r) * .7, 0., 1.6); vec3 api = mix(vec3(.10, .07, .06), vC.rgb, smoothstep(.15, .62, p)); api = mix(api, mix(vC.rgb, vec3(1., .95, .75), .65) * 2.6, smoothstep(.62, 1.15, p)); c = api * (1. + smoothstep(.3, 1., p) * 1.5); }
        c = mix(c * (1. - max(uWilayah * .55, uGelap * .45)), uKabut * (1. - uWilayah * .8), clamp(vJ / 260., 0., .55)); gl_FragColor = vec4(c, a); }`, THREE.NormalBlending, this.u, 5);
    scene.add(this.sinar.m, this.asap.m); this._serpih();
    this.lampu = Array.from({ length: 4 }, () => { const l = new THREE.PointLight('#fff', 0, 90, 1.6); scene.add(l); return { l, k: 0, sisa: 0, lama: 1 }; });
    this.distorsi = []; this.gBola = new THREE.IcosahedronGeometry(1, 24); this.gHalus = new THREE.SphereGeometry(1, 40, 26);
    this.kilat = 0; this.warnaKilat = C('#fff').clone();
  }
  _serpih() {                                          // serpihan kecil balistik (bukan fisika), murah & banyak
    const n = this.nS = 900, g = new THREE.InstancedBufferGeometry(), b = new THREE.BoxGeometry(1, 1, 1).toNonIndexed(); g.setAttribute('position', b.attributes.position); g.setAttribute('normal', b.attributes.normal); g.instanceCount = n; this.aS = {};
    for (const k of ['aP0', 'aV', 'aW', 'aC']) { const at = new THREE.InstancedBufferAttribute(new Float32Array(n * 4), 4); g.setAttribute(k, at); this.aS[k] = at; } this.aS.aP0.array.fill(-999); this.iS = 0; this.bS = false;
    const m = new THREE.ShaderMaterial({ uniforms: { ...this.u, uSurya: this.dunia.u.uSurya }, vertexShader: /* glsl */`attribute vec4 aP0, aV, aW, aC; uniform float uT; uniform vec3 uSurya, uWarnaSurya; varying vec3 vC;
      void main() { float tt = uT - aP0.w, u = tt / aV.w; if (u < 0. || u >= 1.) { gl_Position = vec4(2., 2., 2., 1.); return; }
        float tj = (aV.y + sqrt(max(0., aV.y * aV.y + 30. * max(aP0.y - aC.w, 0.)))) / 15.; float t2 = min(tt, tj); vec3 p = aP0.xyz + aV.xyz * t2 - vec3(0., 7.5 * t2 * t2, 0.); vec3 ax = normalize(aW.xyz); float a = min(t2, tj) * aW.w; float c = cos(a), s = sin(a);
        float sk = length(aW.xyz) * (1. - smoothstep(.8, 1., u)); vec3 q = position * vec3(1., .7, .85) * sk; q = q * c + cross(ax, q) * s + ax * dot(ax, q) * (1. - c); vec3 nn = normal * c + cross(ax, normal) * s + ax * dot(ax, normal) * (1. - c);
        vC = aC.rgb * (.38 + uWarnaSurya * max(dot(nn, uSurya), 0.) * 1.3); gl_Position = projectionMatrix * viewMatrix * vec4(p + q, 1.); }`, fragmentShader: 'varying vec3 vC; void main() { gl_FragColor = vec4(vC, 1.); }' });
    const M = new THREE.Mesh(g, m); M.frustumCulled = false; this.scene.add(M);
  }
  serpihan(p, n, laju, warna, ukuran = 0.2, { atas = 1, sebar = 0.6, arah = null } = {}) {
    n = Math.round(n * this.kali); const c = C(warna), a = this.aS, y = tinggi(p.x, p.z);
    for (let i = 0; i < n; i++) { const o = this.iS * 4; this.iS = (this.iS + 1) % this.nS; const th = rnd(6.283), f = laju * rnd(0.3, 1.1); a.aP0.array.set([p.x + rnd(-sebar, sebar), p.y + rnd(-sebar, sebar), p.z + rnd(-sebar, sebar), this.t], o); a.aV.array.set([Math.cos(th) * f + (arah ? arah.x * laju : 0), rnd(0.35, 1.2) * laju * atas + (arah ? arah.y * laju : 0), Math.sin(th) * f + (arah ? arah.z * laju : 0), rnd(2, 4.2)], o); const s = ukuran * rnd(0.35, 1.3), x = V(rnd(-1, 1), rnd(-1, 1), rnd(-1, 1)).normalize().multiplyScalar(s); a.aW.array.set([x.x, x.y, x.z, rnd(5, 16)], o); const k = rnd(0.7, 1.15); a.aC.array.set([c.r * k, c.g * k, c.b * k, y + s * 0.3], o); } this.bS = true;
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
    const m = this.mat(DERAU3 + 'uniform vec3 c; uniform float tb, tr; void main() { vec2 q = vUv * 2. - 1.; float r = length(q), a = atan(q.y, q.x); float R = 1. - pow(1. - k, 3.); float d = (r - R * .92) / tb; float n = n31(vec3(cos(a) * 4., sin(a) * 4., uT * 3.)); float w = exp(-d * d * 9.) + smoothstep(R * .92, R * .92 - tb * 2.4, r) * .0 + step(r, R * .92) * exp(d * 2.2) * .55 * n; gl_FragColor = vec4(c * w * tr * (1. - k) * (1. - k * .4) * step(r, 1.), 1.); }', { c: { value: C(warna) }, tb: { value: tebal }, tr: { value: terang } }); const o = new THREE.Mesh(g, m); o.position.set(p.x, 0, p.z); o.scale.set(r, 1, r); o.renderOrder = 3; o.frustumCulled = false;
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
    this.t = t; this.u.uT.value = t; this.u.uSuryaV.value.copy(this.dunia.arahSurya).transformDirection(kamera.matrixWorldInverse);
    for (const e of [...this.aktif]) { if (e.mati) continue; e.umur += dt; const k = Math.min(1, e.umur / e.lama); e.fn?.(k, dt, e.obj); if (k >= 1) { this.hapus(e); e.selesai?.(); } } this.aktif = this.aktif.filter(e => !e.mati);
    for (const l of this.lampu) { l.sisa = Math.max(0, l.sisa - dt); l.l.intensity = l.k * Math.pow(l.sisa / l.lama, 2); } if (this._tT > 0) { this._tT -= dt; this.dunia.u.uTerang.value.w *= Math.pow(0.02, dt / this._tL); } else this.dunia.u.uTerang.value.w = 0;
    for (const d of this.distorsi) d.umur += dt; this.distorsi = this.distorsi.filter(d => d.umur < d.lama); this.sinar.kirim(); this.asap.kirim(); if (this.bS) { for (const k in this.aS) this.aS[k].needsUpdate = true; this.bS = false; }
  }
  bersih() { for (const e of this.aktif) this.hapus(e); this.aktif = []; this.distorsi = []; this.sinar.kosongkan(); this.asap.kosongkan(); this.aS.aP0.array.fill(-999); this.bS = true; for (const l of this.lampu) l.sisa = 0; this.kilat = 0; }
}
