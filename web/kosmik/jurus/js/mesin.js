// Mesin: renderer, pascaproses (bloom, riak ruang, bingkai benturan), kamera, gerak lambat, putaran utama.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import RAPIER from '@dimforge/rapier3d-compat';
import { Dunia, tinggi, tinggiAsli } from './dunia.js';
import { Kota } from './kota.js';
import { pegas } from './pose.js';
import { Efek } from './efek.js';

export const MUTU = {
  megah: { rumput: 84000, puing: 400, partikel: 1, bayangan: true, piksel: 1.35, msaa: 4, bloom: 1 },
  sedang: { rumput: 45000, puing: 260, partikel: 0.65, bayangan: true, piksel: 1.15, msaa: 2, bloom: 1 },
  hemat: { rumput: 17500, puing: 140, partikel: 0.35, bayangan: false, piksel: 0.85, msaa: 0, bloom: 1 },
};
const AKHIR = {
  uniforms: { tDiffuse: { value: null }, uAsp: { value: 1.6 }, uT: { value: 0 }, uRiak: { value: Array.from({ length: 4 }, () => new THREE.Vector4()) }, uLensa: { value: Array.from({ length: 2 }, () => new THREE.Vector4()) }, uKilat: { value: new THREE.Vector4() }, uBentur: { value: 0 }, uWarnaB: { value: new THREE.Color('#fff') }, uVig: { value: 0.32 }, uAb: { value: 0 }, uSurya: { value: new THREE.Vector4() }, uWarnaS: { value: new THREE.Color() }, uGaris: { value: 0 }, uPudar: { value: 0 }, uBelah: { value: new THREE.Vector4(1, 0, 0, 0) }, uSela: { value: 0 }, uWarnaBelah: { value: new THREE.Color('#fff') } },
  vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
  fragmentShader: /* glsl */`
    varying vec2 vUv; uniform sampler2D tDiffuse; uniform float uAsp, uT, uBentur, uVig, uAb, uGaris, uPudar; uniform vec4 uRiak[4], uLensa[2], uKilat, uSurya; uniform vec3 uWarnaB, uWarnaS, uWarnaBelah; uniform vec4 uBelah; uniform float uSela;
    float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
    void main() {
      vec2 uv = vUv, g = vec2(0.); vec2 as = vec2(uAsp, 1.); float celah = 9.;
      if (uBelah.w != 0. || uSela > 0.) { float d = dot((uv - .5) * as, uBelah.xy) - uBelah.z, s = d < 0. ? -1. : 1.; celah = abs(d) - uSela; uv += (vec2(-uBelah.y, uBelah.x) * s * uBelah.w - uBelah.xy * s * min(uSela, abs(d))) / as; }   // layar terbelah di satu garis: kedua sisinya bergeser berlawanan dan celahnya terbuka
      for (int i = 0; i < 4; i++) { vec4 r = uRiak[i]; if (r.w == 0.) continue; vec2 d = (uv - r.xy) * as; float l = length(d) + 1e-5, w = .035 + r.z * .22, x = (l - r.z) / w; g += d / l * exp(-x * x) * x * r.w * .06; }
      for (int i = 0; i < 2; i++) { vec4 r = uLensa[i]; if (r.w == 0.) continue; vec2 d = (uv - r.xy) * as; float l = length(d) + 1e-5; float k = smoothstep(r.z, 0., l) * r.w; float a = k * k * 1.6; mat2 m = mat2(cos(a), -sin(a), sin(a), cos(a)); g += d - m * d * (1. + k * .55); }
      uv -= g / as; uv = 1. - abs(1. - abs(uv)); vec2 ar = (uv - .5); float ab = min(uAb * .007 + length(g) * .05, .020);
      vec3 c = vec3(texture2D(tDiffuse, uv + ar * ab).r, texture2D(tDiffuse, uv).g, texture2D(tDiffuse, uv - ar * ab).b);
      if (uSurya.z > .01) { vec2 dl = (uSurya.xy - uv) / 12.; vec2 p = uv; float s = 0., w = 1.; for (int i = 0; i < 12; i++) { p += dl; vec3 q = texture2D(tDiffuse, clamp(p, .002, .998)).rgb; s += smoothstep(1.05, 2.4, max(q.r, max(q.g, q.b))) * w; w *= .90; } c += uWarnaS * s * .030 * uSurya.z; }
      if (uGaris > .01) { vec2 d = (vUv - .5) * as; float a = atan(d.y, d.x), l = length(d); float n = h(vec2(floor(a * 46.), floor(uT * 22.))); c += vec3(1.) * step(.80, n) * smoothstep(.42, .95, l) * uGaris * .55; }
      if (uBentur > .01) { float l = dot(c, vec3(.3, .55, .15)); float b = smoothstep(.30, .42, l); vec3 q = mix(uWarnaB * 1.4, vec3(.015, .02, .02), b); c = mix(c, q, uBentur); }
      c = mix(c, uKilat.rgb * 1.6, clamp(uKilat.a, 0., .94) * (1. - step(.01, uBentur))); if (celah < .06) { c = mix(c, vec3(.004), smoothstep(.0012, -.0012, celah)); c += uWarnaBelah * (exp(-abs(celah) * 420.) * 1.6 + exp(-max(celah, 0.) * 60.) * .35) * min(1., (abs(uBelah.w) + uSela) * 90.); } float v = length((vUv - .5) * vec2(1.05, 1.)); c *= 1. - uVig * smoothstep(.35, .86, v); c *= 1. - uPudar; c += (h(vUv + fract(uT)) - .5) * .012;
      gl_FragColor = vec4(c, 1.);
      #include <tonemapping_fragment>
      #include <colorspace_fragment>
    }`,
};
// lampu kilat yang sedang padam dilewati: tanpa ini tiap piksel tetap menghitung semuanya
THREE.ShaderChunk.lights_fragment_begin = THREE.ShaderChunk.lights_fragment_begin.replace(/(getPointLightInfo\([\s\S]*?)\n(\s*)RE_Direct\(/, '$1\n$2if (directLight.visible) RE_Direct(');

export class Mesin {
  constructor(kanvas, tema, mutu = 'megah') {
    this.R = RAPIER; this.namaMutu = mutu; const Q = MUTU[mutu]; this.renderer = new THREE.WebGLRenderer({ canvas: kanvas, antialias: false, powerPreference: 'high-performance' });
    const r = this.renderer; r.toneMapping = THREE.ACESFilmicToneMapping; r.toneMappingExposure = 0.92; r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.info.autoReset = false;
    this.scene = new THREE.Scene(); this.kamera = new THREE.PerspectiveCamera(60, 1.6, 0.05, 900); this.scene.add(this.kamera);
    this.dunia = new Dunia(this.scene, tema, Q); this.efek = new Efek(this.scene, this.dunia, Q); this.kota = new Kota(RAPIER, this.dunia, this.scene, tema, Q);
    this.pihak = new THREE.Vector3(0, tinggi(0, 2) + 1.72, 2); this.sudut = { yaw: 0, pitch: -0.055 }; this.sudutMau = { yaw: 0, pitch: -0.055 }; this.pandang = 1; this._campur = 0; this.batasPitch = [-0.30, 0.22]; this.wSudut = 0;
    this.guncang = 0; this.fovDorong = 0; this.lambatSisa = 0; this.lambatK = 1; this.skala = 1; this.skalaMau = 1; this.waktu = 0; this.nyata = 0; this.bentur = 0; this.garis = 0; this.sebelum = []; this.tiap = []; this.jeda = false; this.batasYaw = 1.9; this.jauhBidik = 0; this.sumbat = null; this.fovGerak = 0; this.ayun = { x: 0, y: 0, roll: 0 }; this.lensa = []; this.sesudah = []; this.gelap = 0; this.gelapMau = 0; this.kurangiGerak = matchMedia('(prefers-reduced-motion: reduce)').matches;
    this._komposer(); addEventListener('resize', () => this.ukur()); this.ukur();
  }
  static async siapkan() { await RAPIER.init(); }
  _komposer() {
    const Q = MUTU[this.namaMutu]; this.komposer?.dispose?.(); const rt = new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: Q.msaa }); this.komposer = new EffectComposer(this.renderer, rt); this.komposer.addPass(new RenderPass(this.scene, this.kamera));
    // penyaring: satu piksel NaN saja akan disebarkan bloom ke seluruh layar
    this.komposer.addPass(new ShaderPass({ uniforms: { tDiffuse: { value: null } }, vertexShader: AKHIR.vertexShader, fragmentShader: 'varying vec2 vUv; uniform sampler2D tDiffuse; void main() { vec3 c = texture2D(tDiffuse, vUv).rgb; if (!(c.r >= 0. && c.g >= 0. && c.b >= 0.)) c = vec3(0.); gl_FragColor = vec4(min(c, vec3(24.)), 1.); }' }));
    this.bloom = new UnrealBloomPass(new THREE.Vector2(4, 4), 0.42, 0.55, 1.0); this.komposer.addPass(this.bloom); this.akhir = new ShaderPass(new THREE.ShaderMaterial({ ...AKHIR, uniforms: THREE.UniformsUtils.clone(AKHIR.uniforms) })); this.akhir.uniforms = this.akhir.material.uniforms; this.komposer.addPass(this.akhir);
    this.akhir.uniforms.uWarnaS.value.copy(this.dunia.u.uWarnaSurya.value);
  }
  setMutu(m) { this.namaMutu = m; const Q = MUTU[m]; this.dunia.setMutu(Q); this.kota.maks = Q.puing; this.efek.kali = Q.partikel; this.scalaPiksel = 1; this._komposer(); this.ukur(); }
  ukur() { const w = this.lebar = innerWidth || 1200, h = this.tinggi = innerHeight || 700; const p = Math.min(devicePixelRatio || 1, MUTU[this.namaMutu].piksel) * (this.scalaPiksel || 1); this.renderer.setPixelRatio(p); this.renderer.setSize(w, h, false); this.komposer.setPixelRatio(p); this.komposer.setSize(w, h); this.kamera.aspect = w / h; this.fovDasar = w / h < 0.9 ? 74 : 60; this.akhir.uniforms.uAsp.value = w / h; }

  // tanah tergerus bola berjari-jari r di (x, y, z); pohon dan batu di dalamnya tercabut dan hancur
  gali(x, y, z, r, o) {
    const g = this.dunia.gali(x, y, z, r, o), E = this.efek; for (const h of g.hilang) { if (h.pohon) { E.serpihan(h.p, 16, 11, '#6b7a35', 0.42 * h.s, { sebar: 1.6 * h.s }); E.serpihan(h.p, 7, 9, '#4b3a2b', 0.5 * h.s, { sebar: 0.8 }); E.debu(h.p, 4, 1.5, '#7c7a4a', { ukuran: 2.6 * h.s, laju: 6, atas: 0.6, umur: 1.8 }); } else E.serpihan(h.p, 8, 10, '#8b8a7c', 0.4 * h.s + 0.12); }
    return g;
  }
  kawah(x, z, r, dalam, o) { const R = (r * r + dalam * dalam) / (2 * dalam); return this.gali(x, tinggiAsli(x, z) + R - dalam, z, R, o); }   // mangkuk: jari-jari bukaan r, dalamnya `dalam`

  getar(k) { this.guncang = Math.min(1.6, Math.max(this.guncang, k)); }
  lambat(k, lama) { this.lambatK = k; this.lambatSisa = lama; }
  benturan(k = 1, warna = '#fff') { if (this.kurangiGerak) return; this.bentur = k; this.akhir.uniforms.uWarnaB.value.set(warna); }
  layar(p) { const v = _a.copy(p).project(this.kamera); return { x: v.x * 0.5 + 0.5, y: v.y * 0.5 + 0.5, depan: v.z < 1 }; }
  sinar(x, y) { const d = new THREE.Vector3(x * 2 - 1, 1 - y * 2, 0.5).unproject(this.kamera).sub(this.kamera.position).normalize(); return { asal: this.kamera.position.clone(), arah: d }; }   // x, y layar 0..1 dari kiri-atas
  titikTanah(asal, arah, maks = this.jauhBidik || 160) {
    let t = 2, t0 = 0; const p = new THREE.Vector3(), di = t => p.copy(asal).addScaledVector(arah, t); for (let i = 0; i < 260; i++) { di(t); if (p.y < tinggi(p.x, p.z)) { if (this.jauhBidik) { for (let k = 0; k < 6; k++) { const m = (t0 + t) / 2; di(m); if (p.y < tinggi(p.x, p.z)) t = m; else t0 = m; } di(t); } break; } t0 = t; t += 0.5 + t * 0.012; if (t > maks) break; } return p;   // dari ketinggian langkahnya panjang, jadi titik temunya dihaluskan
  }

  _kamera(dt) {
    const s = this.sudut, m = this.sudutMau, v = this.vSudut ||= {}; m.yaw = Math.max(-this.batasYaw, Math.min(this.batasYaw, m.yaw)); m.pitch = Math.max(this.batasPitch[0], Math.min(this.batasPitch[1], m.pitch)); this._wS = (this._wS || 18) + ((this.wSudut || 18) - (this._wS || 18)) * (1 - Math.exp(-dt * 6)); const wy = Math.max(this.wSudut || 0, this._wS); s.yaw = pegas(v, 'yaw', s.yaw, m.yaw, wy, dt); s.pitch = pegas(v, 'pitch', s.pitch, m.pitch, this.wSudut || Math.max(11, wy - 7), dt); this._campur = pegas(v, 'campur', this._campur, this.pandang === 2 ? 1 : 0, 8, dt); const c = this._campur;
    const g = this.kurangiGerak ? this.guncang * 0.25 : this.guncang, t = this.nyata; this.guncang = Math.max(0, this.guncang - dt * (0.9 + this.guncang * 1.5)); const G = this._goncang = (this._goncang || 0) + (g * g - (this._goncang || 0)) * (1 - Math.exp(-dt * 26));
    const ox = (Math.sin(t * 43) + Math.sin(t * 27 + 2)) * 0.5 * G, oy = (Math.sin(t * 38 + 1) + Math.sin(t * 29 + 4)) * 0.5 * G, nafas = Math.sin(t * 1.3) * 0.008;
    const cam = this.kamera; cam.rotation.set(s.pitch + oy * 0.035 - c * 0.045, s.yaw + ox * 0.035, ox * 0.03, 'YXZ'); const blk = _b.set(c * 0.72 + ox * 0.10, nafas + c * 0.42 + oy * 0.12, c * 2.55);
    if (this.sumbat) this._jelajahKamera(blk, cam, c, dt); blk.applyAxisAngle(_y, s.yaw); cam.position.copy(this.pihak).add(blk);
    if (this.sumbat && c > 0.02) { const y = tinggi(cam.position.x, cam.position.z) + 0.4; if (cam.position.y < y) cam.position.y = y; }
    this.fovDorong *= Math.exp(-dt * 4.5); this._fovH = (this._fovH || 0) + (this.fovDorong - (this._fovH || 0)) * (1 - Math.exp(-dt * 16)); cam.fov = this.fovDasar + this._fovH - c * 2 + this.fovGerak; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
  }
  // game yang pemainnya bergerak: ayunan langkah, kamera belakang yang mengitari pemain saat mendongak atau menunduk jauh, dan tidak masuk ke dalam dinding
  _jelajahKamera(blk, cam, c, dt) {
    const s = this.sudut, a = this.ayun; blk.x += a.x * (1 - c * 0.7); blk.y += a.y * (1 - c * 0.7); cam.rotation.z += a.roll; if (c < 0.02) return;
    const lebih = s.pitch - Math.max(-0.30, Math.min(0.30, s.pitch)); if (lebih) blk.applyAxisAngle(_x, lebih * 0.86); const lega = this.sumbat(this.pihak, _c.copy(blk).applyAxisAngle(_y, s.yaw).add(this.pihak)); this._lega = (this._lega ?? 1) + (lega - (this._lega ?? 1)) * (1 - Math.exp(-dt * (lega < (this._lega ?? 1) ? 26 : 4))); blk.multiplyScalar(this._lega);
  }
  _pasca(dt) {
    const u = this.akhir.uniforms, E = this.efek; u.uT.value = this.nyata; let i = 0; for (const d of E.distorsi) { if (i >= 4) break; const p = this.layar(d.p); if (!p.depan) continue; const L = Math.max(1, d.p.distanceTo(this.kamera.position)), k = d.umur / d.lama; u.uRiak.value[i++].set(p.x, p.y, d.r / L * 0.85 * (1 - Math.pow(1 - k, 2.5)), d.kuat * (1 - k) * (1 - k)); } for (; i < 4; i++) u.uRiak.value[i].w = 0;
    i = 0; for (const d of this.lensa) { if (i >= 2) break; const p = this.layar(d.p); if (!p.depan) continue; const L = Math.max(0.5, d.p.distanceTo(this.kamera.position)); const rl = Math.min(0.62, d.r / L * 0.9); u.uLensa.value[i++].set(p.x, p.y, rl, d.kuat * Math.min(1, 0.30 / rl + 0.12)); } for (; i < 2; i++) u.uLensa.value[i].w = 0;
    E.kilat = Math.max(0, E.kilat - dt * 2.6); u.uKilat.value.set(E.warnaKilat.r, E.warnaKilat.g, E.warnaKilat.b, (this.kurangiGerak ? 0.35 : 1) * E.kilat); this.bentur = Math.max(0, this.bentur - dt * 9); u.uBentur.value = this.bentur > 0.35 ? 1 : 0; u.uAb.value = Math.min(1.6, this.guncang * 1.1 + E.kilat); this.garis = Math.max(0, this.garis - dt * 1.8); this.gelap += (this.gelapMau - this.gelap) * (1 - Math.exp(-dt * 6)); u.uPudar.value = this.gelap; u.uGaris.value = this.kurangiGerak ? 0 : this.garis;
    const sp = this.layar(_b.copy(this.kamera.position).addScaledVector(this.dunia.arahSurya, 400)); const di = sp.depan && this.namaMutu !== 'hemat' ? Math.max(0, 1 - Math.max(Math.abs(sp.x - 0.5), Math.abs(sp.y - 0.5)) * 0.9) : 0; u.uSurya.value.set(sp.x, sp.y, di * (1 - this.dunia.u.uWilayah.value) * (1 - this.dunia.u.uGelap.value), 0);
  }
  langkah(dtN) {                                       // dtN = detik nyata
    dtN = Math.max(0, Math.min(dtN, 0.05)); this.nyata += dtN; if (this.lambatSisa > 0) { this.lambatSisa -= dtN; this.skalaMau = this.lambatK; } else this.skalaMau = 1; this.skala += (this.skalaMau - this.skala) * (1 - Math.exp(-dtN * 14)); const dt = this.jeda ? 0 : dtN * this.skala; this.waktu += dt;
    for (const f of this.sebelum) f(dt, dtN); this._kamera(dtN); for (const f of this.tiap) f(dt, dtN); this.kota.langkah(dt, this.waktu); { const c = this.kamera.position; this.dunia.u.uMata.value.set(c.x, c.z, Math.max(0, c.y - tinggi(c.x, c.z))); } this.dunia.u.uHadap.value = -this.sudut.yaw; this.dunia.langkah(dt, this.waktu); this.kota.uWil.value = this.dunia.u.uWilayah.value; this.efek.langkah(dt, this.waktu, this.kamera); this._pasca(dtN);
  }
  gambar() { this.renderer.info.reset(); this.komposer.render(); for (const f of this.sesudah) f(); }
  // belah layar pada garis lewat (x, y) dengan normal (nx, ny), satuan tinggi layar dari tengah, y ke atas; geser = sepanjang garis, sela = lebar celah
  belah(nx, ny, c, geser, sela, warna) { const u = this.akhir.uniforms; u.uBelah.value.set(nx, ny, c, geser); u.uSela.value = sela; if (warna) u.uWarnaBelah.value.set(warna); }
  mulai() {
    let lalu = performance.now(), lambatan = 0, bagus = 0; const f = now => { this._raf = requestAnimationFrame(f); if (this.berhenti) { lalu = now; return; } const d = (now - lalu) / 1000; lalu = now; const a = performance.now(); this.langkah(d); this.gambar(); this.msCPU = (this.msCPU || 8) * 0.95 + (performance.now() - a) * 0.05; if (d > 0 && d < 0.3) this.fps = (this.fps || 60) * 0.92 + 0.08 / d;
      // turunkan resolusi pelan-pelan bila berat, naikkan lagi bila longgar
      if (d < 0.3 && !document.hidden) { if (this.fps < 46) { lambatan += d; bagus = 0; } else { lambatan = 0; if (this.fps > 57) bagus += d; else bagus = 0; } if (lambatan > 0.6 && (this.scalaPiksel || 1) > 0.55) { this.scalaPiksel = (this.scalaPiksel || 1) * 0.82; lambatan = 0; this.fps = 52; this.ukur(); } else if (bagus > 9 && (this.scalaPiksel || 1) < 0.99) { this.scalaPiksel = Math.min(1, (this.scalaPiksel || 1) * 1.12); bagus = 0; this.ukur(); } } }; this._raf = requestAnimationFrame(f);
  }
  simulasi(detik, fn, hz = 60) { const n = Math.round(detik * hz); for (let i = 0; i < n; i++) { fn?.(i / hz, i); this.langkah(1 / hz); } }
}
const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _c = new THREE.Vector3(), _x = new THREE.Vector3(1, 0, 0), _y = new THREE.Vector3(0, 1, 0);
export { tinggi, tinggiAsli, THREE };
