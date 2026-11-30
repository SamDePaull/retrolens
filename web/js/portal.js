// Portal: cincin percikan api yang membuka jendela ke dunia lain (dunia dirender ke tekstur terpisah).
import * as THREE from 'three';
import { TEX } from './circles.js';

const VERT = /* glsl */`
  varying vec2 vUv; varying vec4 vClip;
  void main(){ vUv = uv; vClip = projectionMatrix * modelViewMatrix * vec4(position, 1.0); gl_Position = vClip; }
`;
const FRAG = /* glsl */`
  uniform sampler2D tMap; uniform float uOpen; uniform float uTime;
  varying vec2 vUv; varying vec4 vClip;
  void main(){
    vec2 c = vUv - 0.5;
    float r = length(c) * 2.0;
    if (r > 1.0) discard;
    vec2 s = vClip.xy / vClip.w * 0.5 + 0.5;            // ambil dari koordinat layar = jendela (paralaks)
    float edge = smoothstep(0.55, 1.0, r);
    float ang = atan(c.y, c.x);
    s += normalize(c + 1e-5) * edge * edge * 0.035 * sin(ang * 6.0 + uTime * 4.0);   // pusaran di tepi
    vec3 col = texture2D(tMap, s).rgb;
    col = col / (1.0 + col) * 0.95;                       // tone map: isi portal tidak ikut berpendar berlebihan
    col *= 1.0 - edge * 0.55;
    col += vec3(1.0, 0.45, 0.1) * pow(edge, 6.0) * 0.9;
    float a = smoothstep(1.0, 0.94, r) * uOpen;
    gl_FragColor = vec4(col * a, a);
  }
`;

export class Portal {
  constructor(scene, world, rt, windowScene) {
    this.world = world;
    this.rt = rt;
    this.group = new THREE.Group();
    this.mat = new THREE.ShaderMaterial({
      vertexShader: VERT, fragmentShader: FRAG, transparent: true, depthWrite: false, depthTest: false,
      uniforms: { tMap: { value: rt.texture }, uOpen: { value: 0 }, uTime: { value: 0 } },
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    });
    this.disc = new THREE.Mesh(new THREE.CircleGeometry(1, 128), this.mat);
    this.disc.renderOrder = 11;            // di atas percikan: percikan hanya terlihat di luar jendela
    this.ring = new THREE.Mesh(new THREE.RingGeometry(0.94, 1.06, 128), new THREE.MeshBasicMaterial({
      color: new THREE.Color(1.0, 0.45, 0.08).multiplyScalar(1.25), transparent: true, blending: THREE.AdditiveBlending,
      depthWrite: false, depthTest: false }));
    this.ring.renderOrder = 12;
    this.halo = new THREE.Mesh(new THREE.PlaneGeometry(2.8, 2.8), new THREE.MeshBasicMaterial({
      map: TEX.glow, color: new THREE.Color(1.0, 0.4, 0.05).multiplyScalar(0.7), transparent: true,
      blending: THREE.AdditiveBlending, depthWrite: false, depthTest: false }));
    this.halo.renderOrder = 2;
    this.group.add(this.halo, this.ring);
    scene.add(this.group);
    // jendela digambar SETELAH bloom (scene terpisah) supaya isi dunia tetap jernih
    this.windowScene = windowScene;
    windowScene.add(this.disc);
    this.k = 0;
    this.state = 'buka';
    this.age = 0;
    this.radius = 1;
  }

  open(pos, radius) {
    this.group.position.copy(pos);
    this.radius = radius;
    this.state = 'buka';
    this.k = 0;
  }

  close() { if (this.state !== 'tutup') this.state = 'tutup'; }

  get done() { return this.state === 'tutup' && this.k <= 0.01; }

  update(dt, t, sparks, color) {
    this.age += dt;
    const target = this.state === 'tutup' ? 0 : 1;
    this.k += (target - this.k) * Math.min(1, dt * (this.state === 'tutup' ? 7 : 3.2));
    const open = this.k;
    const R = this.radius * (open * (1 + 0.06 * Math.sin(t * 3)));
    this.group.scale.setScalar(Math.max(R, 1e-3));
    this.disc.position.copy(this.group.position);
    this.disc.scale.copy(this.group.scale).multiplyScalar(0.985);
    this.mat.uniforms.uOpen.value = Math.min(1, open * 1.2);
    this.mat.uniforms.uTime.value = t;
    this.ring.material.opacity = open;
    this.halo.material.opacity = open * 0.22;
    // Percikan api di sepanjang tepi: terlempar menyinggung lingkaran, jatuh ke bawah
    const n = Math.floor((this.state === 'tutup' ? 600 : 3600) * dt * Math.max(open, 0.3));
    const p = new THREE.Vector3(), v = new THREE.Vector3();
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2;
      const rr = R * (0.97 + Math.random() * 0.06);
      p.set(this.group.position.x + Math.cos(a) * rr, this.group.position.y + Math.sin(a) * rr, this.group.position.z);
      const sp = 1.5 + Math.random() * 3.5;
      const out = 0.8 + Math.random() * 1.6;   // condong keluar supaya tidak menutupi isi portal
      v.set(-Math.sin(a) * sp + Math.cos(a) * out, Math.cos(a) * sp + Math.sin(a) * out, (Math.random() - 0.5) * 1.5);
      const hot = Math.random();
      color.setRGB(1.0, 0.35 + 0.5 * hot, 0.05 + 0.25 * hot * hot);
      sparks.emit(p, v, color, 0.35 + Math.random() * 0.6, 0.7 + Math.random() * 0.9, 1.6, 4.5, 0.4, 0);
    }
    return open;
  }

  renderWorld(renderer, t, parallax) {
    const w = this.world;
    w.camera.aspect = this.rt.width / this.rt.height;
    w.camera.updateProjectionMatrix();
    w.update(t, parallax.x, parallax.y);
    renderer.setRenderTarget(this.rt);
    renderer.render(w.scene, w.camera);
    renderer.setRenderTarget(null);
  }

  dispose(scene) {
    scene.remove(this.group);
    this.windowScene.remove(this.disc);
    this.disc.geometry.dispose();
    this.ring.geometry.dispose();
  }
}
