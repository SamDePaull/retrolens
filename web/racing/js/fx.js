// Partikel lembut (asap, debu, api, ledakan, cipratan, konfeti) + serpihan kayu.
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
  }
  spawn(x, y, z, vx, vy, vz, o) {
    const i = this.i; this.i = (this.i + 1) % this.n;
    this.p.set([x, y, z], i * 3); this.v.set([vx, vy, vz], i * 3);
    this.life[i] = o.life; this.age[i] = 0; this.s0[i] = o.s0; this.s1[i] = o.s1 ?? o.s0;
    this.a0[i] = o.a ?? 1; this.g[i] = o.g ?? 0; this.drag[i] = o.drag ?? 0;
    const c0 = o.c, c1 = o.c1 ?? o.c;
    this.col.set([c0.r, c0.g, c0.b], i * 3); this.col1.set([c1.r, c1.g, c1.b], i * 3);
  }
  update(dt) {
    for (let i = 0; i < this.n; i++) {
      if (this.life[i] <= 0) { this.alpha[i] = 0; continue; }
      const a = (this.age[i] += dt), k = a / this.life[i];
      if (k >= 1) { this.life[i] = 0; this.alpha[i] = 0; continue; }
      const j = i * 3, dr = Math.exp(-this.drag[i] * dt);
      this.v[j] *= dr; this.v[j + 1] = this.v[j + 1] * dr - this.g[i] * dt; this.v[j + 2] *= dr;
      this.p[j] += this.v[j] * dt; this.p[j + 1] += this.v[j + 1] * dt; this.p[j + 2] += this.v[j + 2] * dt;
      this.size[i] = this.s0[i] + (this.s1[i] - this.s0[i]) * Math.sqrt(k);
      this.alpha[i] = this.a0[i] * (k < 0.1 ? k / 0.1 : 1 - (k - 0.1) / 0.9);
      for (let q = 0; q < 3; q++) this.c[j + q] = this.col[j + q] + (this.col1[j + q] - this.col[j + q]) * k;
    }
    for (const n of ['position', 'aSize', 'aAlpha', 'aColor']) this.geo.attributes[n].needsUpdate = true;
  }
}

const col = (h) => new THREE.Color(h);
const R = () => Math.random() - 0.5;

export class Fx {
  constructor(scene) {
    this.scene = scene;
    this.asap = new Kolam(scene, 2500, false);
    this.api = new Kolam(scene, 2000, true);
    this.konfetiK = new Kolam(scene, 900, false, 0);
    // serpihan (kubus kecil)
    this.serpih = [];
    const g = new THREE.BoxGeometry(1, 1, 1);
    this.serpihMesh = new THREE.InstancedMesh(g, new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.8 }), 300);
    this.serpihMesh.castShadow = true;
    this.serpihMesh.count = 0;
    this.serpihMesh.frustumCulled = false;
    scene.add(this.serpihMesh);
    this._d = new THREE.Object3D();
    this._c = new THREE.Color();
  }
  setScale(h) { for (const k of [this.asap, this.api, this.konfetiK]) k.mat.uniforms.uScale.value = h * 0.9; }

  debu(p, n = 3, kuat = 1) {
    for (let i = 0; i < n; i++) this.asap.spawn(p.x + R() * 0.3, p.y + 0.05, p.z + R() * 0.3, R() * 1.2 * kuat, 0.4 + Math.random() * 0.8 * kuat,
      R() * 1.2 * kuat, { life: 0.9 + Math.random() * 0.6, s0: 0.25, s1: 1.1 * kuat, a: 0.45, c: col(0xe8d5a6), c1: col(0xf6ead0), drag: 1.5, g: -0.2 });
  }
  asapKnalpot(p, v) {
    this.asap.spawn(p.x, p.y, p.z, v.x * 0.3 + R() * 0.3, 0.6 + Math.random() * 0.4, v.z * 0.3 + R() * 0.3,
      { life: 1.1, s0: 0.12, s1: 0.7, a: 0.35, c: col(0x777777), c1: col(0xdddddd), drag: 1, g: -0.4 });
  }
  semburan(p, d, kuat = 1, busa = false) {    // api roket (d = arah semburan, satuan)
    for (let i = 0; i < 3; i++) {
      const s = 6 + Math.random() * 4;
      if (busa) {
        this.asap.spawn(p.x, p.y, p.z, d.x * s + R() * 1.5, d.y * s + R() * 1.5, d.z * s + R() * 1.5,
          { life: 0.6, s0: 0.12, s1: 0.45, a: 0.9, c: col(0xffffff), c1: col(0xe9fff0), drag: 2.5, g: 4 });
      } else {
        this.api.spawn(p.x, p.y, p.z, d.x * s + R() * 1.2, d.y * s + R() * 1.2, d.z * s + R() * 1.2,
          { life: 0.28 + Math.random() * 0.15, s0: 0.35 * kuat, s1: 0.1, a: 0.9, c: col(0xfff0b0), c1: col(0xff4a10), drag: 3 });
      }
    }
    if (!busa && Math.random() < 0.6) this.asap.spawn(p.x + d.x * 0.8, p.y + d.y * 0.8, p.z + d.z * 0.8, d.x * 2 + R(), d.y * 2 + R() + 0.5, d.z * 2 + R(),
      { life: 1.4, s0: 0.3, s1: 1.4, a: 0.4, c: col(0xbbbbbb), c1: col(0xeeeeee), drag: 1.2, g: -0.5 });
  }
  ledak(p, besar = 1) {
    for (let i = 0; i < 70 * besar; i++) {
      const d = new THREE.Vector3(R(), R() + 0.25, R()).normalize().multiplyScalar(4 + Math.random() * 9 * besar);
      this.api.spawn(p.x, p.y, p.z, d.x, d.y, d.z, { life: 0.5 + Math.random() * 0.5, s0: 0.9 * besar, s1: 0.2, c: col(0xfff2b0),
        c1: col(0xff3b00), drag: 3.5, g: 2 });
    }
    for (let i = 0; i < 40 * besar; i++) {
      const d = new THREE.Vector3(R(), R() + 0.3, R()).normalize().multiplyScalar(2 + Math.random() * 4 * besar);
      this.asap.spawn(p.x, p.y, p.z, d.x, d.y, d.z, { life: 1.6 + Math.random(), s0: 0.6 * besar, s1: 3.2 * besar, a: 0.55,
        c: col(0x3a3330), c1: col(0x9a948e), drag: 2, g: -0.6 });
    }
    this.serpihan(p, 0xb07840, 18 * besar, 7 * besar);
  }
  cipratan(p, kuat = 1) {
    for (let i = 0; i < 60 * kuat; i++) {
      const a = Math.random() * Math.PI * 2, s = 1 + Math.random() * 3 * kuat;
      this.asap.spawn(p.x, 0.05, p.z, Math.cos(a) * s, 3 + Math.random() * 6 * kuat, Math.sin(a) * s,
        { life: 0.9 + Math.random() * 0.5, s0: 0.25, s1: 0.5, a: 0.9, c: col(0xffffff), c1: col(0xbfefff), drag: 0.6, g: 12 });
    }
  }
  kilau(p, warna = 0xffe680, n = 30) {
    for (let i = 0; i < n; i++) {
      const d = new THREE.Vector3(R(), R(), R()).normalize().multiplyScalar(2 + Math.random() * 3);
      this.api.spawn(p.x, p.y, p.z, d.x, d.y, d.z, { life: 0.7, s0: 0.35, s1: 0.05, c: col(warna), c1: col(0xffffff), drag: 3 });
    }
  }
  konfeti(p, n = 160) {
    const warna = [0xff4d6d, 0xffc93c, 0x4dd4ff, 0x9b6bff, 0x5be37d, 0xffffff];
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, s = 2 + Math.random() * 5;
      const c = col(warna[i % warna.length]);
      this.konfetiK.spawn(p.x + R(), p.y, p.z + R(), Math.cos(a) * s, 6 + Math.random() * 7, Math.sin(a) * s,
        { life: 2.5 + Math.random() * 1.5, s0: 0.16, s1: 0.16, c, drag: 1.4, g: 5 });
    }
  }
  serpihan(p, warna, n = 10, kuat = 4) {
    for (let i = 0; i < n; i++) {
      if (this.serpih.length >= 300) this.serpih.shift();
      this.serpih.push({ p: new THREE.Vector3(p.x + R() * 0.4, p.y + R() * 0.4, p.z + R() * 0.4),
        v: new THREE.Vector3(R() * kuat, Math.random() * kuat, R() * kuat), r: new THREE.Euler(Math.random() * 6, Math.random() * 6, 0),
        w: new THREE.Vector3(R() * 12, R() * 12, R() * 12), s: 0.05 + Math.random() * 0.1, umur: 2 + Math.random(), c: warna });
    }
  }
  update(dt, tinggi) {
    this.asap.update(dt); this.api.update(dt); this.konfetiK.update(dt);
    const m = this.serpihMesh, d = this._d;
    let n = 0;
    this.serpih = this.serpih.filter(s => (s.umur -= dt) > 0);
    for (const s of this.serpih) {
      s.v.y -= 9.8 * dt;
      s.p.addScaledVector(s.v, dt);
      const lantai = tinggi ? tinggi(s.p.x, s.p.z) + s.s / 2 : -10;
      if (s.p.y < lantai) { s.p.y = lantai; s.v.multiplyScalar(0.4); s.v.y = Math.abs(s.v.y) * 0.3; s.w.multiplyScalar(0.5); }
      s.r.x += s.w.x * dt; s.r.y += s.w.y * dt; s.r.z += s.w.z * dt;
      d.position.copy(s.p); d.rotation.copy(s.r); d.scale.setScalar(s.s * Math.min(1, s.umur * 2)); d.updateMatrix();
      m.setMatrixAt(n, d.matrix); m.setColorAt(n, this._c.set(s.c));
      n++;
    }
    m.count = n;
    m.instanceMatrix.needsUpdate = true;
    if (m.instanceColor) m.instanceColor.needsUpdate = true;
  }
}
