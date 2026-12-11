// Efek partikel MECHA RAKSASA: debu, puing balok, percikan logam, ledakan, api pendorong, gelombang kejut, konfeti.
import * as THREE from 'three';

const VS = `attribute float aSize; attribute float aAlpha; attribute vec3 aColor; varying float vA; varying vec3 vC;
  uniform float uScale;
  void main(){ vA = aAlpha; vC = aColor; vec4 mv = modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = aSize * uScale / max(0.1, -mv.z); gl_Position = projectionMatrix * mv; }`;
const FS = `varying float vA; varying vec3 vC; uniform float uSoft;
  void main(){ vec2 d = gl_PointCoord - 0.5; float r = length(d) * 2.0; if (r > 1.0) discard;
    float a = vA * mix(1.0 - step(0.85, r), pow(1.0 - r, 1.6), uSoft); gl_FragColor = vec4(vC, a); }`;

class Kolam {
  constructor(scene, n, additive, soft = 1) {
    this.n = n; this.i = 0;
    this.p = new Float32Array(n * 3); this.v = new Float32Array(n * 3);
    this.life = new Float32Array(n); this.age = new Float32Array(n);
    this.s0 = new Float32Array(n); this.s1 = new Float32Array(n);
    this.a0 = new Float32Array(n); this.g = new Float32Array(n); this.drag = new Float32Array(n);
    this.col = new Float32Array(n * 3); this.col1 = new Float32Array(n * 3);
    this.size = new Float32Array(n); this.alpha = new Float32Array(n); this.c = new Float32Array(n * 3);
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(this.p, 3).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute('aSize', new THREE.BufferAttribute(this.size, 1).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute('aAlpha', new THREE.BufferAttribute(this.alpha, 1).setUsage(THREE.DynamicDrawUsage));
    geo.setAttribute('aColor', new THREE.BufferAttribute(this.c, 3).setUsage(THREE.DynamicDrawUsage));
    this.mat = new THREE.ShaderMaterial({ vertexShader: VS, fragmentShader: FS, transparent: true, depthWrite: false,
      blending: additive ? THREE.AdditiveBlending : THREE.NormalBlending, uniforms: { uScale: { value: 600 }, uSoft: { value: soft } } });
    this.pts = new THREE.Points(geo, this.mat);
    this.pts.frustumCulled = false;
    this.pts.renderOrder = additive ? 5 : 4;
    scene.add(this.pts);
    this.geo = geo;
    this.aktif = 0;
  }
  spawn(x, y, z, vx, vy, vz, o) {
    const i = this.i; this.i = (this.i + 1) % this.n;
    this.p[i * 3] = x; this.p[i * 3 + 1] = y; this.p[i * 3 + 2] = z;
    this.v[i * 3] = vx; this.v[i * 3 + 1] = vy; this.v[i * 3 + 2] = vz;
    this.life[i] = o.life; this.age[i] = 0; this.s0[i] = o.s0; this.s1[i] = o.s1 ?? o.s0;
    this.a0[i] = o.a ?? 1; this.g[i] = o.g ?? 0; this.drag[i] = o.drag ?? 0;
    const c0 = o.c, c1 = o.c1 ?? o.c;
    this.col[i * 3] = c0.r; this.col[i * 3 + 1] = c0.g; this.col[i * 3 + 2] = c0.b;
    this.col1[i * 3] = c1.r; this.col1[i * 3 + 1] = c1.g; this.col1[i * 3 + 2] = c1.b;
    this.aktif = 3;
  }
  update(dt) {
    if (this.aktif <= 0) return;
    let ada = false;
    for (let i = 0; i < this.n; i++) {
      if (this.life[i] <= 0) { this.alpha[i] = 0; continue; }
      const a = (this.age[i] += dt), k = a / this.life[i];
      if (k >= 1) { this.life[i] = 0; this.alpha[i] = 0; continue; }
      ada = true;
      const j = i * 3, dr = Math.exp(-this.drag[i] * dt);
      this.v[j] *= dr; this.v[j + 1] = this.v[j + 1] * dr - this.g[i] * dt; this.v[j + 2] *= dr;
      this.p[j] += this.v[j] * dt; this.p[j + 1] += this.v[j + 1] * dt; this.p[j + 2] += this.v[j + 2] * dt;
      if (this.p[j + 1] < 0.05 && this.g[i] > 0) { this.p[j + 1] = 0.05; this.v[j + 1] *= -0.3; this.v[j] *= 0.6; this.v[j + 2] *= 0.6; }
      this.size[i] = this.s0[i] + (this.s1[i] - this.s0[i]) * Math.sqrt(k);
      this.alpha[i] = this.a0[i] * (k < 0.1 ? k / 0.1 : 1 - (k - 0.1) / 0.9);
      for (let q = 0; q < 3; q++) this.c[j + q] = this.col[j + q] + (this.col1[j + q] - this.col[j + q]) * k;
    }
    if (!ada) this.aktif--;
    for (const n of ['position', 'aSize', 'aAlpha', 'aColor']) this.geo.attributes[n].needsUpdate = true;
  }
}

const warnaCache = new Map();
const col = (h) => { let c = warnaCache.get(h); if (!c) { c = new THREE.Color(h); warnaCache.set(h, c); } return c; };
const R = () => Math.random() - 0.5;

export class Fx {
  constructor(scene) {
    this.scene = scene;
    this.asap = new Kolam(scene, 3500, false);
    this.api = new Kolam(scene, 3000, true);
    this.konfetiK = new Kolam(scene, 900, false, 0);
    // puing kecil (kubus) dengan pantulan di tanah
    this.serpih = [];
    const g = new THREE.BoxGeometry(1, 1, 1);
    this.serpihMesh = new THREE.InstancedMesh(g, new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.8 }), 500);
    this.serpihMesh.castShadow = true;
    this.serpihMesh.count = 0;
    this.serpihMesh.frustumCulled = false;
    scene.add(this.serpihMesh);
    // gelombang kejut: cincin yang membesar
    this.cincinList = [];
    this.geoCincin = new THREE.RingGeometry(0.85, 1, 64); this.geoCincin.rotateX(-Math.PI / 2);
    this._d = new THREE.Object3D();
    this._c = new THREE.Color();
    this._v = new THREE.Vector3();
  }
  setScale(h) { for (const k of [this.asap, this.api, this.konfetiK]) k.mat.uniforms.uScale.value = h * 0.9; }

  debu(p, n = 6, kuat = 1) {
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, s = (1.5 + Math.random() * 2.5) * kuat;
      this.asap.spawn(p.x + R() * 1.2, 0.3, p.z + R() * 1.2, Math.cos(a) * s, 0.5 + Math.random() * 1.2 * kuat, Math.sin(a) * s,
        { life: 1.0 + Math.random() * 0.8, s0: 0.6, s1: 2.6 * kuat, a: 0.4, c: col(0xcfc4ad), c1: col(0xeae2d2), drag: 1.8, g: -0.15 });
    }
  }
  debuBesar(p, rad = 6) {
    for (let i = 0; i < 70; i++) {
      const a = Math.random() * Math.PI * 2, r = Math.random() * rad, s = 2 + Math.random() * 5;
      this.asap.spawn(p.x + Math.cos(a) * r, 0.5 + Math.random() * 3, p.z + Math.sin(a) * r, Math.cos(a) * s, 1 + Math.random() * 3, Math.sin(a) * s,
        { life: 2.5 + Math.random() * 1.5, s0: 2, s1: 7, a: 0.45, c: col(0xb9ad98), c1: col(0xe0d8c8), drag: 1.2, g: -0.25 });
    }
  }
  puing(p, warna, n = 10, kuat = 5) {
    for (let i = 0; i < n; i++) {
      if (this.serpih.length >= 500) this.serpih.shift();
      this.serpih.push({ p: new THREE.Vector3(p.x + R() * 1.5, p.y + R() * 1.5, p.z + R() * 1.5),
        v: new THREE.Vector3(R() * kuat * 2, Math.random() * kuat * 1.4, R() * kuat * 2), r: new THREE.Euler(Math.random() * 6, Math.random() * 6, 0),
        w: new THREE.Vector3(R() * 12, R() * 12, R() * 12), s: 0.15 + Math.random() * 0.35, umur: 2.5 + Math.random() * 1.5, c: Math.random() < 0.3 ? 0x8a8f99 : warna });
    }
    for (let i = 0; i < n * 0.6; i++) this.asap.spawn(p.x + R() * 2, p.y + R() * 2, p.z + R() * 2, R() * 3, Math.random() * 2, R() * 3,
      { life: 1.4 + Math.random(), s0: 1, s1: 3.5, a: 0.35, c: col(0xc9bfae), c1: col(0xe8e2d6), drag: 1.5, g: -0.2 });
  }
  percik(p, warna = 0xffd27a, n = 26, kuat = 1) {
    for (let i = 0; i < n; i++) {
      const d = this._v.set(R(), R() + 0.2, R()).normalize().multiplyScalar((6 + Math.random() * 12) * kuat);
      this.api.spawn(p.x, p.y, p.z, d.x, d.y, d.z, { life: 0.25 + Math.random() * 0.3, s0: 0.35 * kuat, s1: 0.05, c: col(0xffffff), c1: col(warna), drag: 2.5, g: 14 });
    }
  }
  ledak(p, besar = 1) {
    for (let i = 0; i < 80 * besar; i++) {
      const d = this._v.set(R(), R() + 0.25, R()).normalize().multiplyScalar(5 + Math.random() * 12 * besar);
      this.api.spawn(p.x, p.y, p.z, d.x, d.y, d.z, { life: 0.5 + Math.random() * 0.6, s0: 1.6 * besar, s1: 0.3, c: col(0xfff2b0),
        c1: col(0xff3b00), drag: 3.2, g: 1.5 });
    }
    for (let i = 0; i < 45 * besar; i++) {
      const d = this._v.set(R(), R() + 0.35, R()).normalize().multiplyScalar(2 + Math.random() * 5 * besar);
      this.asap.spawn(p.x, p.y, p.z, d.x, d.y, d.z, { life: 2 + Math.random() * 1.2, s0: 1.2 * besar, s1: 5.5 * besar, a: 0.55,
        c: col(0x3a3330), c1: col(0x8a847e), drag: 1.8, g: -0.6 });
    }
    this.percik(p, 0xffb040, 20 * besar, 1.2);
    this.serpihan(p, 0x3a3f48, 10 * besar, 8 * besar);
  }
  serpihan(p, warna, n = 10, kuat = 4) {
    for (let i = 0; i < n; i++) {
      if (this.serpih.length >= 500) this.serpih.shift();
      this.serpih.push({ p: new THREE.Vector3(p.x + R() * 0.6, p.y + R() * 0.6, p.z + R() * 0.6),
        v: new THREE.Vector3(R() * kuat, Math.random() * kuat, R() * kuat), r: new THREE.Euler(Math.random() * 6, Math.random() * 6, 0),
        w: new THREE.Vector3(R() * 14, R() * 14, R() * 14), s: 0.1 + Math.random() * 0.22, umur: 2 + Math.random(), c: warna });
    }
  }
  api1(p, d, kuat = 1, warna1 = 0xfff0b0, warna2 = 0xff4a10) {      // semburan pendorong (d = arah semburan)
    for (let i = 0; i < 2; i++) {
      const s = 10 + Math.random() * 6;
      this.api.spawn(p.x, p.y, p.z, d.x * s + R() * 2, d.y * s + R() * 2, d.z * s + R() * 2,
        { life: 0.18 + Math.random() * 0.12, s0: 0.9 * kuat, s1: 0.15, a: 0.9, c: col(warna1), c1: col(warna2), drag: 3 });
    }
  }
  jejak(p, warna = 0x9a948e, ukuran = 1) {
    this.asap.spawn(p.x + R() * 0.2, p.y + R() * 0.2, p.z + R() * 0.2, R() * 0.6, 0.4, R() * 0.6,
      { life: 0.9, s0: 0.5 * ukuran, s1: 1.8 * ukuran, a: 0.4, c: col(warna), c1: col(0xdddddd), drag: 1, g: -0.3 });
  }
  kilau(p, warna = 0x7fe9ff, n = 20, kuat = 1) {
    for (let i = 0; i < n; i++) {
      const d = this._v.set(R(), R(), R()).normalize().multiplyScalar((2 + Math.random() * 4) * kuat);
      this.api.spawn(p.x, p.y, p.z, d.x, d.y, d.z, { life: 0.5, s0: 0.5 * kuat, s1: 0.05, c: col(warna), c1: col(0xffffff), drag: 3 });
    }
  }
  energi(p, warna, ke) {   // butir energi mengalir menuju titik 'ke' (isi tinju roket)
    const d = this._v.set(R(), R(), R()).normalize().multiplyScalar(1.4);
    this.api.spawn(p.x + d.x, p.y + d.y, p.z + d.z, -d.x * 3 + (ke ? ke.x : 0), -d.y * 3 + (ke ? ke.y : 0), -d.z * 3 + (ke ? ke.z : 0),
      { life: 0.35, s0: 0.45, s1: 0.05, c: col(warna), c1: col(0xffffff), drag: 1 });
  }
  cincin(p, rad = 10, warna = 0xffffff, lama = 0.6, tebal = 1) {
    const m = new THREE.Mesh(this.geoCincin, new THREE.MeshBasicMaterial({ color: warna, transparent: true, opacity: 0.8, depthWrite: false,
      blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false }));
    m.position.set(p.x, Math.max(0.15, p.y), p.z);
    m.renderOrder = 6;
    this.scene.add(m);
    this.cincinList.push({ m, t: 0, lama, rad, tebal });
  }
  konfeti(p, n = 200) {
    const warna = [0xff4d6d, 0xffc93c, 0x4dd4ff, 0x9b6bff, 0x5be37d, 0xffffff];
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, s = 3 + Math.random() * 8;
      this.konfetiK.spawn(p.x + R() * 4, p.y, p.z + R() * 4, Math.cos(a) * s, 10 + Math.random() * 10, Math.sin(a) * s,
        { life: 3 + Math.random() * 1.5, s0: 0.4, s1: 0.4, c: col(warna[i % warna.length]), drag: 1.2, g: 6 });
    }
  }
  update(dt) {
    this.asap.update(dt); this.api.update(dt); this.konfetiK.update(dt);
    const m = this.serpihMesh, d = this._d;
    let n = 0;
    if (this.serpih.length) this.serpih = this.serpih.filter(s => (s.umur -= dt) > 0);
    for (const s of this.serpih) {
      s.v.y -= 16 * dt;
      s.p.addScaledVector(s.v, dt);
      const lantai = s.s / 2;
      if (s.p.y < lantai) { s.p.y = lantai; s.v.multiplyScalar(0.4); s.v.y = Math.abs(s.v.y) * 0.3; s.w.multiplyScalar(0.5); }
      s.r.x += s.w.x * dt; s.r.y += s.w.y * dt; s.r.z += s.w.z * dt;
      d.position.copy(s.p); d.rotation.copy(s.r); d.scale.setScalar(s.s * Math.min(1, s.umur * 2)); d.updateMatrix();
      m.setMatrixAt(n, d.matrix); m.setColorAt(n, this._c.set(s.c));
      n++;
    }
    m.count = n;
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
    for (const c of this.cincinList) {
      c.t += dt;
      const k = c.t / c.lama;
      const r = c.rad * (1 - Math.pow(1 - Math.min(1, k), 2.2));
      c.m.scale.set(Math.max(0.01, r), 1, Math.max(0.01, r));
      c.m.material.opacity = 0.85 * (1 - k);
    }
    for (const c of this.cincinList.filter(c => c.t >= c.lama)) { this.scene.remove(c.m); c.m.material.dispose(); }
    this.cincinList = this.cincinList.filter(c => c.t < c.lama);
  }
}
