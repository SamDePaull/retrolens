// Mesin percikan GPU: setiap percikan dihitung di shader dari (posisi awal, kecepatan, waktu lahir).
// CPU hanya menulis percikan baru ke buffer cincin. Karena posisi = fungsi waktu, memutar waktu MUNDUR
// (sihir waktu) benar-benar membuat percikan terbang kembali ke asalnya.
import * as THREE from 'three';

const VERT = /* glsl */`
  uniform float uTime;
  uniform vec2 uRes;
  uniform float uWidth;
  uniform float uStreak;
  attribute vec2 corner;          // x: 0 ekor .. 1 kepala, y: -1 .. 1 sisi
  attribute vec4 a0;              // posisi awal xyz, waktu lahir
  attribute vec4 a1;              // kecepatan xyz, umur
  attribute vec4 a2;              // warna rgb, ukuran
  attribute vec4 a3;              // hambatan, gravitasi, turbulensi, pusaran
  varying vec3 vColor;
  varying float vAlpha;
  varying vec2 vCorner;

  vec3 posAt(float t) {
    float k = a3.x;
    float f = k > 0.001 ? (1.0 - exp(-k * t)) / k : t;
    vec3 p = a0.xyz + a1.xyz * f;
    p.y -= 0.5 * a3.y * t * t;
    // turbulensi murah (tanpa tekstur)
    float tb = a3.z * t;
    p += tb * vec3(sin(p.y * 2.3 + uTime * 1.7 + a0.w * 13.0),
                   cos(p.x * 2.1 + uTime * 1.3 + a0.w * 7.0),
                   sin(p.x * 1.7 + p.y * 1.9 + a0.w * 5.0)) * 0.35;
    // pusaran mengelilingi titik awal (untuk portal & lingkaran)
    float sw = a3.w * t;
    vec2 d = p.xy - a0.xy;
    float cs = cos(sw), sn = sin(sw);
    p.xy = a0.xy + vec2(d.x * cs - d.y * sn, d.x * sn + d.y * cs);
    return p;
  }

  void main() {
    float t = uTime - a0.w;
    float life = a1.w;
    if (t < 0.0 || t > life) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
    float age = t / life;
    vec4 head = projectionMatrix * modelViewMatrix * vec4(posAt(t), 1.0);
    vec4 tail = projectionMatrix * modelViewMatrix * vec4(posAt(max(t - uStreak * (0.6 + a2.w), 0.0)), 1.0);
    vec2 hn = head.xy / head.w, tn = tail.xy / tail.w;
    vec2 dir = (hn - tn) * uRes;
    float len = length(dir);
    dir = len > 0.001 ? dir / len : vec2(1.0, 0.0);
    vec2 perp = vec2(-dir.y, dir.x);
    float w = uWidth * a2.w * (1.0 - 0.6 * age) * clamp(16.0 / head.w, 0.4, 2.2);
    vec4 base = mix(tail, head, corner.x);
    vec2 off = (perp * w * corner.y + dir * w * (corner.x - 0.5) * 1.5) / uRes * 2.0;
    gl_Position = vec4(base.xy + off * base.w, base.zw);
    vColor = a2.rgb * (1.0 + 1.4 * (1.0 - age) * (1.0 - age));   // lebih panas saat muda
    vAlpha = smoothstep(0.0, 0.04, age) * (1.0 - age);
    vCorner = corner;
  }
`;

const FRAG = /* glsl */`
  varying vec3 vColor;
  varying float vAlpha;
  varying vec2 vCorner;
  void main() {
    float side = 1.0 - vCorner.y * vCorner.y;
    float along = mix(0.25, 1.0, vCorner.x);
    float a = vAlpha * side * along;
    if (a < 0.003) discard;
    gl_FragColor = vec4(vColor * a, a);
  }
`;

export class Sparks {
  constructor(scene, capacity = 200000) {
    this.scene = scene;
    this.time = 0;
    this.build(capacity);
  }

  build(capacity) {
    if (this.mesh) {
      this.scene.remove(this.mesh);
      this.mesh.geometry.dispose();
    }
    this.cap = capacity;
    this.head = 0;
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute('corner', new THREE.Float32BufferAttribute([0, -1, 1, -1, 1, 1, 0, 1], 2));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    this.arr = [];
    for (const name of ['a0', 'a1', 'a2', 'a3']) {
      const a = new Float32Array(capacity * 4);
      if (name === 'a0') for (let i = 0; i < capacity; i++) a[i * 4 + 3] = -1e6;  // belum lahir
      const attr = new THREE.InstancedBufferAttribute(a, 4);
      attr.setUsage(THREE.DynamicDrawUsage);
      g.setAttribute(name, attr);
      this.arr.push(attr);
    }
    g.instanceCount = capacity;
    this.mat = new THREE.ShaderMaterial({
      vertexShader: VERT, fragmentShader: FRAG,
      uniforms: { uTime: { value: 0 }, uRes: { value: new THREE.Vector2(1280, 720) }, uWidth: { value: 1.25 },
                  uStreak: { value: 0.05 } },
      transparent: true, depthWrite: false, depthTest: false,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
    });
    this.mesh = new THREE.Mesh(g, this.mat);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = 10;
    this.scene.add(this.mesh);
    this.dirty = [];
  }

  // p: posisi, v: kecepatan, col: warna, life, size, drag, grav, turb, swirl
  emit(p, v, col, life = 1, size = 1, drag = 1.5, grav = 2, turb = 0, swirl = 0) {
    const i = this.head;
    this.head = (this.head + 1) % this.cap;
    const [a0, a1, a2, a3] = this.arr.map(a => a.array);
    const o = i * 4;
    a0[o] = p.x; a0[o + 1] = p.y; a0[o + 2] = p.z; a0[o + 3] = this.time;
    a1[o] = v.x; a1[o + 1] = v.y; a1[o + 2] = v.z; a1[o + 3] = life;
    a2[o] = col.r; a2[o + 1] = col.g; a2[o + 2] = col.b; a2[o + 3] = size;
    a3[o] = drag; a3[o + 1] = grav; a3[o + 2] = turb; a3[o + 3] = swirl;
    this.dirty.push(i);
  }

  update(time, w, h) {
    this.time = time;
    this.mat.uniforms.uTime.value = time;
    this.mat.uniforms.uRes.value.set(w, h);
    if (!this.dirty.length) return;
    // Kirim hanya bagian buffer yang berubah (paling banyak dua rentang karena buffer cincin)
    const d = this.dirty;
    const lo = d[0], hi = d[d.length - 1];
    for (const attr of this.arr) {
      attr.clearUpdateRanges();
      if (d.length >= this.cap) attr.addUpdateRange(0, this.cap * 4);
      else if (hi >= lo) attr.addUpdateRange(lo * 4, (hi - lo + 1) * 4);
      else { attr.addUpdateRange(lo * 4, (this.cap - lo) * 4); attr.addUpdateRange(0, (hi + 1) * 4); }
      attr.needsUpdate = true;
    }
    this.dirty = [];
  }
}
