// Bola energi, ledakan + gelombang kejut, tali cahaya & cambuk.
import * as THREE from 'three';
import { TEX } from './circles.js';

const NOISE = /* glsl */`
  float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float noise(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z); }
  float fbm(vec3 p) { float s = 0.0, a = 0.5; for (int i = 0; i < 4; i++) { s += a * noise(p); p *= 2.1; a *= 0.5; } return s; }
`;

const tmpV = new THREE.Vector3(), tmpP = new THREE.Vector3();

export class EnergyBall {
  constructor(scene, color) {
    this.uni = { uTime: { value: 0 }, uColor: { value: new THREE.Color(color) }, uCharge: { value: 0 } };
    this.mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 48), new THREE.ShaderMaterial({
      uniforms: this.uni, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
      vertexShader: `varying vec3 vN; varying vec3 vP; varying vec3 vV;
        void main(){ vN = normalize(normalMatrix * normal); vP = position; vec4 mv = modelViewMatrix * vec4(position, 1.0);
          vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }`,
      fragmentShader: NOISE + `uniform float uTime; uniform vec3 uColor; uniform float uCharge;
        varying vec3 vN; varying vec3 vP; varying vec3 vV;
        void main(){
          float f = 1.0 - max(dot(vN, vV), 0.0);
          float n = fbm(vP * 2.5 + vec3(0.0, uTime * 1.6, uTime * 0.7));
          float veins = pow(1.0 - abs(n - 0.5) * 2.0, 6.0);
          vec3 c = uColor * (0.4 + 2.2 * veins) + vec3(1.0, 0.95, 0.85) * pow(1.0 - f, 4.0) * 1.6;
          c += uColor * pow(f, 2.5) * 3.0;
          gl_FragColor = vec4(c * (0.22 + 0.3 * uCharge), 1.0);
        }`,
    }));
    this.mesh.renderOrder = 8;
    this.halo = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.MeshBasicMaterial({
      map: TEX.glow, color: new THREE.Color(color).multiplyScalar(1.4), transparent: true, blending: THREE.AdditiveBlending,
      depthWrite: false, depthTest: false }));
    this.halo.renderOrder = 7;
    scene.add(this.mesh, this.halo);
    this.pos = new THREE.Vector3();
    this.vel = new THREE.Vector3();
    this.charge = 0;
    this.state = 'isi';     // isi (dikepal) / terbang / habis
    this.age = 0;
    this.radius = 0.5;
  }

  update(dt, t, sparks, color, camera) {
    this.age += dt;
    if (this.state === 'terbang') {
      this.pos.addScaledVector(this.vel, dt);
      this.vel.multiplyScalar(Math.pow(0.6, dt));
    }
    const r = this.radius * (0.15 + 0.85 * this.charge) * (1 + 0.06 * Math.sin(t * 18));
    this.mesh.position.copy(this.pos);
    this.mesh.scale.setScalar(Math.max(r, 1e-3));
    this.mesh.rotation.y = t * 0.8;
    this.halo.position.copy(this.pos);
    this.halo.quaternion.copy(camera.quaternion);
    this.halo.scale.setScalar(r * 4.5);
    this.halo.material.opacity = 0.18 + 0.17 * this.charge;
    this.uni.uTime.value = t;
    this.uni.uCharge.value = this.charge;
    // percikan mengorbit & tersedot masuk saat mengisi
    const n = Math.floor((this.state === 'terbang' ? 1500 : 900) * dt * (0.3 + this.charge));
    for (let i = 0; i < n; i++) {
      tmpV.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize();
      if (this.state === 'terbang') {
        tmpP.copy(this.pos).addScaledVector(tmpV, r * 0.9);
        const v = tmpV.multiplyScalar(0.8).addScaledVector(this.vel, -0.25);
        sparks.emit(tmpP, v, color, 0.3 + Math.random() * 0.4, 1.2, 2.5, 0.5, 0.3, 0);
      } else {
        tmpP.copy(this.pos).addScaledVector(tmpV, r * (2.2 + Math.random() * 1.5));
        const v = tmpV.clone().multiplyScalar(-r * 3.5);
        v.add(new THREE.Vector3(-tmpV.y, tmpV.x, 0).multiplyScalar(r * 3));
        sparks.emit(tmpP, v, color, 0.35, 0.8, 0.5, 0, 0.1, 0);
      }
    }
  }

  dispose(scene) { scene.remove(this.mesh, this.halo); this.mesh.geometry.dispose(); }
}

export function explode(sparks, pos, color, power = 1) {
  const c = new THREE.Color();
  const n = Math.floor(6500 * power);
  for (let i = 0; i < n; i++) {
    tmpV.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize();
    const sp = (3.5 + Math.pow(Math.random(), 0.6) * 11) * power;
    const k = Math.random();
    c.copy(color).lerp(new THREE.Color(1, 1, 1), k < 0.12 ? 0.7 : 0).multiplyScalar(0.18 + Math.random() * 0.3);
    sparks.emit(pos, tmpV.clone().multiplyScalar(sp), c, 0.6 + Math.random() * 1.3, 0.8 + Math.random() * 1.4, 1.4, 2.5,
      Math.random() < 0.3 ? 1.2 : 0.2, 0);
  }
}

export class Shockwave {
  constructor(scene, pos, color, size = 1) {
    this.mesh = new THREE.Mesh(new THREE.RingGeometry(0.8, 1, 96), new THREE.MeshBasicMaterial({
      color: new THREE.Color(color).multiplyScalar(1.3), transparent: true, blending: THREE.AdditiveBlending,
      depthWrite: false, depthTest: false }));
    this.mesh.position.copy(pos);
    this.mesh.renderOrder = 9;
    scene.add(this.mesh);
    this.age = 0;
    this.size = size;
  }
  update(dt) {
    this.age += dt;
    const k = this.age / 0.7;
    this.mesh.scale.setScalar(0.2 + k * 6 * this.size);
    this.mesh.material.opacity = Math.max(0, 1 - k);
    return k < 1;
  }
  dispose(scene) { scene.remove(this.mesh); this.mesh.geometry.dispose(); }
}

// ------------------------------------------------------------------ tali & cambuk (rantai verlet)
const RIBBON_VERT = /* glsl */`
  attribute float aT; varying float vT; varying float vS;
  attribute float aSide;
  void main(){ vT = aT; vS = aSide; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }
`;
const RIBBON_FRAG = /* glsl */`
  uniform float uTime; uniform vec3 uColor; uniform float uAlpha;
  varying float vT; varying float vS;
  void main(){
    float core = exp(-vS * vS * 9.0);
    float flow = 0.55 + 0.45 * sin(vT * 40.0 - uTime * 14.0);
    vec3 c = uColor * (core * 2.5 * flow + 0.3) + vec3(1.0) * pow(core, 6.0) * 1.8;
    gl_FragColor = vec4(c * uAlpha, 1.0);
  }
`;

export class Rope {
  constructor(scene, n = 34, color = 0x66ccff) {
    this.n = n;
    this.p = Array.from({ length: n }, () => new THREE.Vector3());
    this.o = Array.from({ length: n }, () => new THREE.Vector3());
    const g = new THREE.BufferGeometry();
    this.pos = new Float32Array(n * 2 * 3);
    const aT = new Float32Array(n * 2), aSide = new Float32Array(n * 2), idx = [];
    for (let i = 0; i < n; i++) {
      aT[i * 2] = aT[i * 2 + 1] = i / (n - 1);
      aSide[i * 2] = -1; aSide[i * 2 + 1] = 1;
      if (i < n - 1) idx.push(i * 2, i * 2 + 1, i * 2 + 2, i * 2 + 1, i * 2 + 3, i * 2 + 2);
    }
    g.setAttribute('position', new THREE.BufferAttribute(this.pos, 3));
    g.setAttribute('aT', new THREE.BufferAttribute(aT, 1));
    g.setAttribute('aSide', new THREE.BufferAttribute(aSide, 1));
    g.setIndex(idx);
    this.uni = { uTime: { value: 0 }, uColor: { value: new THREE.Color(color) }, uAlpha: { value: 0 } };
    this.mesh = new THREE.Mesh(g, new THREE.ShaderMaterial({ vertexShader: RIBBON_VERT, fragmentShader: RIBBON_FRAG,
      uniforms: this.uni, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
      side: THREE.DoubleSide }));
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 9;
    scene.add(this.mesh);
    this.alive = false;
    this.k = 0;
    this.tipSpeed = 0;
  }

  // a: titik pegangan; b: ujung lain (null = cambuk, ujungnya bebas); length: panjang tali
  update(dt, t, a, b, length, width, sparks, color, active) {
    this.k += ((active ? 1 : 0) - this.k) * Math.min(1, dt * 8);
    this.uni.uAlpha.value = this.k;
    this.uni.uTime.value = t;
    this.mesh.visible = this.k > 0.02;
    if (!active && !this.mesh.visible) { this.alive = false; return; }
    const n = this.n, P = this.p, O = this.o;
    if (!this.alive && active) {
      for (let i = 0; i < n; i++) {
        P[i].copy(a).lerp(b || a.clone().add(new THREE.Vector3(0, -length, 0)), i / (n - 1));
        O[i].copy(P[i]);
      }
      this.alive = true;
    }
    const seg = length / (n - 1);
    const steps = 2;
    const h = dt / steps;
    const tipBefore = P[n - 1].clone();
    for (let s = 0; s < steps; s++) {
      for (let i = 0; i < n; i++) {           // integrasi verlet + gravitasi
        const v = P[i].clone().sub(O[i]).multiplyScalar(0.985);
        O[i].copy(P[i]);
        P[i].add(v).add(new THREE.Vector3(0, -28 * h * h, 0));
      }
      if (active) { P[0].copy(a); if (b) P[n - 1].copy(b); }
      for (let it = 0; it < 12; it++) {       // jaga panjang tiap ruas
        for (let i = 0; i < n - 1; i++) {
          const d = P[i + 1].clone().sub(P[i]);
          const L = d.length() || 1e-6;
          const diff = (L - seg) / L * 0.5;
          if (i === 0 && active) P[i + 1].addScaledVector(d, -diff * 2);
          else if (i + 1 === n - 1 && b && active) P[i].addScaledVector(d, diff * 2);
          else { P[i].addScaledVector(d, diff); P[i + 1].addScaledVector(d, -diff); }
        }
        if (active) { P[0].copy(a); if (b) P[n - 1].copy(b); }
      }
    }
    this.tipSpeed = P[n - 1].distanceTo(tipBefore) / Math.max(dt, 1e-3);
    // pita menghadap kamera
    for (let i = 0; i < n; i++) {
      const prev = P[Math.max(0, i - 1)], next = P[Math.min(n - 1, i + 1)];
      const dx = next.x - prev.x, dy = next.y - prev.y;
      const L = Math.hypot(dx, dy) || 1;
      const w = width * (b ? 1 : 1 - 0.7 * i / (n - 1)) * (0.8 + 0.2 * Math.sin(t * 20 + i));
      const nx = -dy / L * w, ny = dx / L * w;
      this.pos.set([P[i].x + nx, P[i].y + ny, P[i].z, P[i].x - nx, P[i].y - ny, P[i].z], i * 6);
    }
    this.mesh.geometry.attributes.position.needsUpdate = true;
    if (active) {                               // percikan listrik sepanjang tali
      const m = Math.floor(900 * dt);
      for (let i = 0; i < m; i++) {
        const j = Math.floor(Math.random() * n);
        tmpV.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).multiplyScalar(2.5);
        sparks.emit(P[j], tmpV, color, 0.25 + Math.random() * 0.3, 0.6, 2.0, 1.0, 0.6, 0);
      }
    }
  }

  tip() { return this.p[this.n - 1]; }
  dispose(scene) { scene.remove(this.mesh); this.mesh.geometry.dispose(); }
}
