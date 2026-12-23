// Dunia: padang rumput berangin, langit, gunung, pohon, cahaya. Pemain berdiri di gundukan (0, 0) dan memandang ke -z.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

export const TEMA = {
  senja: {                               // matahari rendah, langit hijau-tua ke jingga
    matahari: [-0.66, 0.235, -0.71], warnaSurya: '#ffb469', kuatSurya: 4.6, langitAtas: '#0e3440', langitTengah: '#3f7f7c', langitBawah: '#f7b375', cahayaLangit: '#8fc4c0', cahayaTanah: '#6b5a34', kuatLangit: 1.55,
    kabut: '#d59a70', kuatKabut: 0.0042, rumputAkar: '#24391f', rumputUjung: '#b9a552', rumputKilau: '#ffd98c', tanah: '#4a5228', gunung: ['#c98d6c', '#8d7c6f', '#4f6866', '#2f4c4c'], awan: '#ffd0a0', awanGelap: '#6d7f7c', bintang: 0.55, bulan: 1, daun: ['#4d6b34', '#7a7a35', '#a3752f'],
  },
  pagi: {                                // pagi cerah berkabut di lembah bambu
    matahari: [0.52, 0.50, 0.36], warnaSurya: '#fff0cf', kuatSurya: 4.4, langitAtas: '#2f86b8', langitTengah: '#8ccbdc', langitBawah: '#f2f0dc', cahayaLangit: '#c4e6f0', cahayaTanah: '#7d8a4a', kuatLangit: 1.7,
    kabut: '#d3e4df', kuatKabut: 0.0052, rumputAkar: '#1f5a2c', rumputUjung: '#a9cf57', rumputKilau: '#f4ffc0', tanah: '#4c7a35', gunung: ['#bcd4d6', '#8fb6b8', '#5f9390', '#3c7360'], awan: '#ffffff', awanGelap: '#b9cfd8', bintang: 0, bulan: 0, daun: ['#5d9a3c', '#7fb547', '#3f7f3f'],
  },
};

const GLSL_TINGGI = /* glsl */`
  float tinggi(vec2 p) {
    float d = length(vec2(p.x, p.y + 60.));
    float t = smoothstep(78., 200., d);
    float bk = sin(p.x * .045 + 1.3) * cos(p.y * .05) * .5 + sin(p.x * .11 + p.y * .07) * .22;
    float bukit = t * (15. + 10. * sin(p.x * .021 + 2.) * cos(p.y * .018) + 5. * sin(p.x * .05 + p.y * .03));
    return bk + bukit + 3.6 * exp(-(p.x * p.x + (p.y - 2.) * (p.y - 2.)) / 190.);
  }`;
const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
export function tinggi(x, z) {
  const d = Math.hypot(x, z + 60), t = ss(78, 200, d);
  const bk = Math.sin(x * 0.045 + 1.3) * Math.cos(z * 0.05) * 0.5 + Math.sin(x * 0.11 + z * 0.07) * 0.22;
  const bukit = t * (15 + 10 * Math.sin(x * 0.021 + 2) * Math.cos(z * 0.018) + 5 * Math.sin(x * 0.05 + z * 0.03));
  return bk + bukit + 3.6 * Math.exp(-(x * x + (z - 2) * (z - 2)) / 190);
}

const GLSL_DERAU = /* glsl */`
  float hs(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float ns(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hs(i), hs(i + vec2(1, 0)), f.x), mix(hs(i + vec2(0, 1)), hs(i + vec2(1, 1)), f.x), f.y); }
  float fbm(vec2 p) { float a = .5, s = 0.; for (int i = 0; i < 5; i++) { s += a * ns(p); p = p * 2.03 + 17.; a *= .5; } return s; }`;

const _w1 = new THREE.Color(), _w2 = new THREE.Color();
const LUAS = { x0: -120, z0: -190, w: 240, h: 220 };      // daerah peta bekas hangus

export class Dunia {
  constructor(scene, tema, mutu) {
    this.scene = scene; this.T = TEMA[tema]; this.namaTema = tema;
    const W = v => new THREE.Color(v), T = this.T;
    this.arahSurya = new THREE.Vector3(...T.matahari).normalize();
    this.u = {
      uWaktu: { value: 0 }, uSurya: { value: this.arahSurya }, uWarnaSurya: { value: W(T.warnaSurya) }, uAtas: { value: W(T.langitAtas) }, uTengah: { value: W(T.langitTengah) }, uBawah: { value: W(T.langitBawah) },
      uAwan: { value: W(T.awan) }, uAwanGelap: { value: W(T.awanGelap) }, uBintang: { value: T.bintang }, uBulan: { value: T.bulan }, uKabut: { value: W(T.kabut) }, uKuatKabut: { value: T.kuatKabut },
      uAkar: { value: W(T.rumputAkar) }, uUjung: { value: W(T.rumputUjung) }, uKilau: { value: W(T.rumputKilau) }, uTanah: { value: W(T.tanah) },
      uHadap: { value: 0 }, uGelombang: { value: Array.from({ length: 6 }, () => new THREE.Vector4(0, 0, 0, 0)) },   // x, z, jari-jari, kuat (gelombang kejut)
      uSedot: { value: Array.from({ length: 3 }, () => new THREE.Vector4(0, 0, 1, 0)) },       // x, z, jari-jari, kuat (tarikan)
      uBekas: { value: null }, uWilayah: { value: 0 }, uGelap: { value: 0 }, uWarnaGelap: { value: new THREE.Color('#fff') }, uAngin: { value: 1 }, uTerang: { value: new THREE.Vector4(0, 0, 0, 0) }, uWarnaTerang: { value: new THREE.Color('#fff') },
    };
    this.gelombang = []; this.gelapMau = 0; this.warnaGelapMau = new THREE.Color('#fff'); this._kabut0 = W(T.kabut);
    this._bekas();
    this._cahaya();
    this._langit();
    this._tanah();
    this._rumput(mutu.rumput);
    this._gunung();
    this._hiasan();
  }

  _bekas() {
    const n = this.nB = 256;
    this.dB = new Uint8Array(n * n * 4);
    this.tB = new THREE.DataTexture(this.dB, n, n); this.tB.magFilter = this.tB.minFilter = THREE.LinearFilter; this.tB.needsUpdate = true;
    this.u.uBekas.value = this.tB; this._pulih = 0;
  }
  // tandai tanah: hangus (r) dan rebah (g)
  bakar(x, z, r, hangus = 1, rebah = 1) {
    const n = this.nB, cx = (x - LUAS.x0) / LUAS.w * n, cz = (z - LUAS.z0) / LUAS.h * n, rx = r * 1.25 / LUAS.w * n, rz = r * 1.25 / LUAS.h * n;
    for (let j = Math.max(0, Math.floor(cz - rz)); j <= Math.min(n - 1, cz + rz); j++) for (let i = Math.max(0, Math.floor(cx - rx)); i <= Math.min(n - 1, cx + rx); i++) {
      const dx = (i + 0.5 - cx) / rx, dz = (j + 0.5 - cz) / rz, a = Math.atan2(dz, dx);
      const d = Math.hypot(dx, dz) * 1.25 * (1 + 0.13 * Math.sin(a * 5 + x) + 0.08 * Math.sin(a * 11 + z));
      const k = (j * n + i) * 4;
      this.dB[k] = Math.max(this.dB[k], 255 * hangus * (1 - ss(0.45, 1, d)));
      this.dB[k + 1] = Math.max(this.dB[k + 1], 255 * rebah * (1 - ss(0.7, 1.25, d)));
    }
    this.tB.needsUpdate = true;
  }
  hangusDi(x, z) { const n = this.nB, i = Math.floor((x - LUAS.x0) / LUAS.w * n), j = Math.floor((z - LUAS.z0) / LUAS.h * n); return i < 0 || j < 0 || i >= n || j >= n ? 0 : this.dB[(j * n + i) * 4] / 255; }
  bersihkan() { this.dB.fill(0); this.tB.needsUpdate = true; }

  _cahaya() {
    const T = this.T;
    this.langitCahaya = new THREE.HemisphereLight(T.cahayaLangit, T.cahayaTanah, T.kuatLangit);
    this.surya = new THREE.DirectionalLight(T.warnaSurya, T.kuatSurya);
    this.surya.position.copy(this.arahSurya).multiplyScalar(140).add(new THREE.Vector3(0, 0, -52)); this.surya.target.position.set(0, 0, -52);
    this.surya.castShadow = true;
    const c = this.surya.shadow.camera; c.left = -72; c.right = 72; c.top = 62; c.bottom = -58; c.near = 10; c.far = 290;
    this.surya.shadow.mapSize.set(2048, 2048); this.surya.shadow.bias = -0.0006; this.surya.shadow.normalBias = 0.06;
    this.scene.add(this.langitCahaya, this.surya, this.surya.target);
    this.scene.fog = new THREE.FogExp2(T.kabut, T.kuatKabut);
  }

  _langit() {
    const m = this.matLangit = new THREE.ShaderMaterial({
      uniforms: this.u, side: THREE.BackSide, depthWrite: false, depthTest: false, fog: false,
      vertexShader: 'varying vec3 vA; void main(){ vA = position; vec4 p = projectionMatrix * mat4(mat3(modelViewMatrix)) * vec4(position, 1.); gl_Position = p.xyww; }',
      fragmentShader: /* glsl */`
        varying vec3 vA; uniform vec3 uAtas, uTengah, uBawah, uSurya, uWarnaSurya, uAwan, uAwanGelap; uniform vec3 uWarnaGelap; uniform float uWaktu, uBintang, uBulan, uWilayah, uGelap;
        ${GLSL_DERAU}
        float bintang(vec3 d, float skala, float ambang) {
          vec2 p = vec2(atan(d.z, d.x) * 1.5915, asin(clamp(d.y, -1., 1.)) * 1.5915) * skala; vec2 i = floor(p), f = fract(p) - .5; float h = hs(i);
          vec2 g = vec2(hs(i + 3.1), hs(i + 7.7)) * .6 - .3; float l = length(f - g);
          return step(ambang, h) * smoothstep(.11, .0, l) * (.6 + .4 * sin(uWaktu * (1. + h * 3.) + h * 40.)); }
        vec3 galaksi(vec3 d, vec3 pus, float uk, float miring, vec3 wr) {   // spiral dua lengan yang dilihat miring
          vec3 ex = normalize(cross(pus, vec3(0., 1., 0.))), ey = cross(ex, pus); vec2 q = vec2(dot(d, ex), dot(d, ey)) / uk; if (dot(d, pus) < 0. || dot(q, q) > 2.2) return vec3(0.);
          float cm = cos(miring), sm = sin(miring); q = mat2(cm, -sm, sm, cm) * q; q.y *= 2.5; float r = length(q), a = atan(q.y, q.x);
          float lengan = pow(.5 + .5 * cos(a * 2. + log(r + .04) * 5.5 - uWaktu * .10), 2.2), n = ns(q * 7. + 3.) * .6 + ns(q * 17.) * .4; float t = exp(-r * 2.9) * (1. - smoothstep(1.0, 1.45, r));
          return wr * t * (.30 + lengan * (.6 + n * 1.5)) * 2.4 + vec3(.95, .92, 1.) * t * lengan * step(.86, hs(floor(q * 46.))) * 1.6 + vec3(1., .90, .86) * exp(-r * r * 46.) * 2.6; }
        void main() {
          vec3 d = normalize(vA); float h = max(d.y, 0.); float s = max(dot(d, uSurya), 0.);
          vec3 c = mix(uBawah, uTengah, smoothstep(.0, .26, h)); c = mix(c, uAtas, smoothstep(.14, .72, h));
          c += uWarnaSurya * (pow(s, 5.) * .22 + pow(s, 42.) * .55) ;
          // bulan raksasa bercincin, pucat, di sisi lain langit
          if (uBulan > .0) {
            vec3 m = normalize(vec3(.47, .36, -.80)); vec3 mx = normalize(cross(vec3(0, 1, 0), m)), my = cross(m, mx);
            vec2 q = vec2(dot(d, mx), dot(d, my)) / .165; float r = length(q); float depan = step(0., dot(d, m));
            float piring = 1. - smoothstep(.985, 1.0, r); vec3 nrm = vec3(q, sqrt(max(0., 1. - r * r)));
            float terang = clamp(dot(nrm, normalize(vec3(-.75, -.35, .42))), 0., 1.); float kawah = fbm(q * 2.6 + 4.) * .5 + fbm(q * 7.) * .22;
            vec3 wm = mix(vec3(.93, .90, .80), vec3(.62, .70, .68), kawah) * (terang * 1.05 + .05);
            c = mix(c, c * .75 + wm * .75, piring * depan * .92);
            vec2 q2 = mat2(.94, -.34, .34, .94) * q; q2.y *= 4.6; float rr = length(q2); float belakang = step(0., q2.y) * piring;
            float cc = smoothstep(1.32, 1.36, rr) * (1. - smoothstep(2.14, 2.2, rr)) * (.45 + .55 * step(.35, fract(rr * 5.5 + .2))) * (1. - belakang);
            c += vec3(.95, .83, .60) * cc * depan * .34;
          }
          // bintang
          float g = smoothstep(.12, .7, h); c += vec3(1., .96, .86) * (bintang(d, 26., .86) * 1.1 + bintang(d, 60., .9) * .5) * g * uBintang;
          // awan pita (fbm yang ditarik mendatar)
          vec2 uv = d.xz / (h + .14); float a = fbm(uv * vec2(.75, 1.7) + vec2(uWaktu * .006, 0.)); float a2 = fbm(uv * vec2(1.6, 4.2) - vec2(uWaktu * .010, 3.));
          float aw = smoothstep(.50, .80, a * .72 + a2 * .34) * smoothstep(.015, .16, h) * (1. - smoothstep(.65, 1., h) * .6);
          float kena = smoothstep(.45, .85, a2 + s * .35); c = mix(c, mix(uAwanGelap, uAwan, kena) * (1. + s * s * .5), aw * .78);
          // langit yang menggelap selagi jurus diisi: awan dan cakrawala tersisa sebagai bayangan berwarna jurus
          if (uGelap > .001) {
            float L = dot(c, vec3(.30, .52, .18)); vec3 g = vec3(.006, .008, .016) + uWarnaGelap * (.020 + L * .085 + aw * kena * .17 + pow(max(1. - h, 0.), 7.) * .10 + pow(s, 6.) * .08);
            g += vec3(.85, .92, 1.) * bintang(d, 38., .80) * smoothstep(.04, .4, h) * (1. - aw) * .55; c = mix(c, g, uGelap);
          }
          // wilayah: ruang hampa ungu-biru dengan galaksi, kepingan melayang, dan hujan bintang
          if (uWilayah > .001) {
            float el = asin(clamp(d.y, -1., 1.)), az = atan(d.x, -d.z);
            vec3 w = mix(vec3(.030, .022, .105), vec3(.006, .006, .030), smoothstep(-.1, .8, d.y));
            float neb = fbm(vec2(az * 1.7 + 3., el * 3. + uWaktu * .02) + fbm(vec2(az * 3., el * 4. - uWaktu * .03)) * 1.4);
            w += mix(vec3(.10, .16, .95), vec3(.46, .16, .95), smoothstep(.35, .75, fbm(vec2(az * 1.2 - 5., el * 2.)))) * smoothstep(.50, 1.0, neb) * .42;
            w += vec3(.62, .55, 1.) * exp(-pow((el - .045 - neb * .07) / .055, 2.)) * smoothstep(.36, .82, neb) * .62;   // awan terang di cakrawala
            w += vec3(.92, .93, 1.) * (bintang(d, 22., .72) * 2.2 + bintang(d, 48., .72) * 1.2 + bintang(d, 90., .8) * .7);
            w += galaksi(d, normalize(vec3(-.52, .36, -.86)), .27, .50, vec3(.40, .32, 1.)) + galaksi(d, normalize(vec3(.50, .33, -.86)), .25, -.62, vec3(.62, .32, 1.)) + galaksi(d, normalize(vec3(-.13, .19, -1.)), .08, .2, vec3(.36, .50, 1.));
            for (int i = 0; i < 2; i++) { float fi = float(i); vec2 p = vec2(az * (3.4 + fi * 2.6) + fi * 3.7, el * (3.6 + fi * 2.8) + uWaktu * (.035 + fi * .02)); vec2 n = floor(p), f = fract(p) - .5; float h1 = hs(n + fi * 17.), h2 = hs(n + 5.3);
              if (h1 > .56 && el > .10) { f.x += f.y * (h2 - .5) * .7; vec2 u = vec2(.10 + h2 * .13, .16 + h1 * .15), k = u - abs(f - (vec2(h2, h1) - .5) * .25); float dalam = min(k.x, k.y); float kaca = step(0., dalam), rim = kaca * (1. - smoothstep(.0, .022, dalam));
                w = mix(w, w * .55 + vec3(.16, .13, .52) * (.35 + fbm(p * 5.) * .9) + vec3(.9, .9, 1.) * step(.93, hs(floor(p * 34.))) * .55, kaca * .85); w += vec3(.50, .44, 1.) * rim * (.45 + .55 * h2); } }
            float kol = floor(az * 46.), hk = hs(vec2(kol, 3.)); float jt = fract(el * 1.1 + uWaktu * (.16 + hk * .30) + hk * 9.); w += vec3(.66, .62, 1.) * step(.70, hk) * exp(-abs(fract(az * 46.) - .5) * 12.) * pow(jt, 9.) * 1.5 * smoothstep(.02, .12, el);   // hujan bintang
            vec3 pus = normalize(vec3(0., .375, -.927)); float rp = acos(clamp(dot(d, pus), -1., 1.)), dz = az, atasnya = step(asin(pus.y), el);
            w += vec3(.50, .44, 1.) * exp(-abs(dz) * 120.) * (.30 + .70 * atasnya) * .7 * smoothstep(.02, .3, el);       // berkas tegak dari bintang puncak
            float inti = 1. - smoothstep(.052, .057, rp); w = mix(w + vec3(.78, .74, 1.) * exp(-max(rp - .055, 0.) * 46.) * 2.2 + vec3(.45, .36, 1.) * (exp(-max(rp - .055, 0.) * 9.) * .22 + exp(-pow((rp - .115) / .004, 2.)) * .7), vec3(0.), inti);
            float batas = smoothstep(-.15, .15, uWilayah * 3.6 - 1.7 - d.y - fbm(vec2(az * 4., el * 4.)) * .5);
            c = mix(c, w, clamp(batas, 0., 1.)) + vec3(.55, .45, 1.) * batas * (1. - batas) * 3.;
          }
          gl_FragColor = vec4(c, 1.); }`,
    });
    const g = new THREE.Mesh(new THREE.SphereGeometry(1, 48, 32), m); g.frustumCulled = false; g.renderOrder = -10; this.langit = g; this.scene.add(g);
  }

  _tanah() {
    const n = 220, w = 560, g = new THREE.PlaneGeometry(w, w, n, n); g.rotateX(-Math.PI / 2); g.translate(0, 0, -70);
    const p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, tinggi(p.getX(i), p.getZ(i)) - 0.03);
    g.computeVertexNormals();
    const m = new THREE.MeshStandardMaterial({ roughness: 1, color: '#fff' });
    m.onBeforeCompile = s => {
      Object.assign(s.uniforms, this.u);
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vD;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvD = position;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec3 vD; uniform vec3 uAkar, uUjung, uTanah; uniform sampler2D uBekas; uniform float uWilayah;\n${GLSL_DERAU}`)
        .replace('#include <color_fragment>', `
          vec2 q = vD.xz; float jauh = smoothstep(18., 95., length(q)); float besar = fbm(q * .035), kecil = ns(q * vec2(2.2, 1.1)), guratan = ns(vec2(q.x * 3.4, q.y * .5));
          vec3 rum = mix(uTanah, mix(uTanah, uUjung, .75), clamp(besar * 1.2 - .1 + guratan * .25, 0., 1.)); rum = mix(mix(uAkar, uTanah, .55 + kecil * .35), rum, .35 + jauh * .65);
          vec4 bk = texture2D(uBekas, (q - vec2(${LUAS.x0}., ${LUAS.z0}.)) / vec2(${LUAS.w}., ${LUAS.h}.)); float hg = clamp(bk.r * 1.25 - ns(q * 1.7) * .28, 0., 1.);
          vec3 tanahK = mix(vec3(.16, .115, .07), vec3(.055, .045, .035), smoothstep(.35, .95, hg)) * (.75 + .5 * ns(q * 5.));
          diffuseColor.rgb = mix(rum, tanahK, smoothstep(.12, .5, hg)); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.05, .04, .15) * (.5 + besar), uWilayah * .85);`)
        .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += vec3(1., .32, .06) * smoothstep(.93, 1., bk.r) * smoothstep(.62, .85, ns(q * 2.6)) * .0;');
    };
    this.tanah = new THREE.Mesh(g, m); this.tanah.receiveShadow = true; this.scene.add(this.tanah);
  }

  _rumput(jumlah) {
    // satu helai: 4 ruas, ditanam ribuan kali; lebih rapat di dekat pemain
    const seg = 4, pos = [], idx = [];
    for (let i = 0; i < seg; i++) { const t = i / seg; pos.push(-0.5 * (1 - t * 0.75), t, 0, 0.5 * (1 - t * 0.75), t, 0); }
    pos.push(0, 1, 0);
    for (let i = 0; i < seg - 1; i++) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
    idx.push(seg * 2 - 2, seg * 2 - 1, seg * 2);
    const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setIndex(idx);
    const A = new Float32Array(jumlah * 4), B = new Float32Array(jumlah * 3); let n = 0; const R = this._acak(7);
    while (n < jumlah) {
      // r = jarak dari pemain. Tiap helai mengisi busur di depan pandangan (dekat kaki busurnya lebih lebar) dan berpindah sisi di luar layar saat pandangan berputar
      const dekat = R() < 0.08, r = dekat ? 0.25 + 10 * Math.pow(R(), 0.8) : 0.9 + 113 * Math.pow(R(), 1.55), a = (R() - 0.5) * 12;
      const lebar = 1 + r * 0.028;
      A.set([a, r, R() * 6.283, (0.42 + R() * 0.42 + (R() > 0.93 ? 0.35 : 0)) * (r > 40 ? 1.25 : 1)], n * 4); B.set([0.042 * lebar * (0.7 + R() * 0.6), R(), R()], n * 3); n++;
    }
    g.setAttribute('aTempat', new THREE.InstancedBufferAttribute(A, 4)); g.setAttribute('aLain', new THREE.InstancedBufferAttribute(B, 3)); g.instanceCount = jumlah;
    const m = this.matRumput = new THREE.ShaderMaterial({
      uniforms: this.u, side: THREE.DoubleSide,
      vertexShader: /* glsl */`
        attribute vec4 aTempat; attribute vec3 aLain; uniform float uWaktu, uAngin, uWilayah, uHadap; uniform vec4 uGelombang[6]; uniform vec4 uSedot[3]; uniform sampler2D uBekas;
        varying float vTi, vAcak, vHangus, vAwan; varying vec3 vP, vN;
        ${GLSL_TINGGI} ${GLSL_DERAU}
        void main() {
          float busur = mix(3.8, 2.5, smoothstep(6., 13., aTempat.y)), sdt = aTempat.x + busur * floor((uHadap - aTempat.x) / busur + .5); vec2 o = vec2(sin(sdt) * aTempat.y, 2. - cos(sdt) * aTempat.y); float t = position.y; vTi = t; vAcak = aLain.y; float y0 = tinggi(o);
          vec4 bk = texture2D(uBekas, (o - vec2(${LUAS.x0}., ${LUAS.z0}.)) / vec2(${LUAS.w}., ${LUAS.h}.)); vHangus = bk.r;
          float tg = aTempat.w * (.75 + .6 * ns(o * .09)) * (1. - smoothstep(.35, .85, bk.r) * .93);
          float c = cos(aTempat.z), s = sin(aTempat.z); vec2 sisi = vec2(c, s);
          // angin: hembusan besar berjalan + getar kecil
          float hemb = ns(o * .055 + vec2(uWaktu * .55, -uWaktu * .32)); vAwan = hemb; vec2 lengkung = vec2(.75, .35) * (hemb * hemb * 1.35 + .05) * uAngin; lengkung += .10 * vec2(sin(uWaktu * 3.1 + o.x * 1.7 + aLain.z * 6.), cos(uWaktu * 2.7 + o.y * 1.9)) * uAngin;
          lengkung += (aLain.yz - .5) * .55;
          for (int i = 0; i < 6; i++) { vec2 d = o - uGelombang[i].xy; float l = length(d) + .001; float k = exp(-pow((l - uGelombang[i].z) / (2.2 + uGelombang[i].z * .10), 2.)); lengkung += d / l * k * uGelombang[i].w * 1.9; }
          for (int i = 0; i < 3; i++) { vec2 d = uSedot[i].xy - o; float l = length(d) + .001; float k = uSedot[i].w * smoothstep(uSedot[i].z, 0., l); lengkung += (d / l + vec2(-d.y, d.x) / l * .7) * k * 1.7 * (1. + .25 * sin(uWaktu * 21. + l)); }
          lengkung += normalize(aLain.yz - .5 + .001) * bk.g * 1.2;
          float L = length(lengkung); lengkung *= min(L, 1.55) / max(L, .001); float a2 = min(L, 1.55);
          vec3 p = vec3(o.x, y0, o.y); p.xz += sisi * position.x * aLain.x * (1. + uWilayah * .2); p.xz += lengkung * t * t * tg * .85; p.y += t * tg * (1. - .42 * a2 * t); vP = p; vN = normalize(vec3(lengkung.x * .5 - s * .6, 1., lengkung.y * .5 + c * .6));
          gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.); }`,
      fragmentShader: /* glsl */`
        varying float vTi, vAcak, vHangus, vAwan; varying vec3 vP, vN; uniform vec3 uAkar, uUjung, uKilau, uSurya, uWarnaSurya, uKabut, uWarnaTerang; uniform vec3 uWarnaGelap; uniform float uKuatKabut, uWilayah, uGelap; uniform vec4 uTerang;
        void main() {
          float vT = clamp(vTi, 0., 1.); vec3 V = normalize(vP - cameraPosition); float jr = length(vP - cameraPosition);
          vec3 c = mix(uAkar, uUjung, pow(vT, 1.25) * (.72 + vAcak * .4)); c = mix(c, uKilau, smoothstep(.55, 1., vT) * smoothstep(.45, .85, vAwan) * .55);
          float tembus = pow(max(dot(V, uSurya), 0.), 4.) * vT; c += uWarnaSurya * uUjung * tembus * 1.15; c *= .62 + .55 * vT;
          c = mix(c, vec3(.07, .055, .04) * (1. + vAcak), smoothstep(.15, .6, vHangus));
          c *= 1. - uGelap * .90; c += uWarnaGelap * uGelap * vT * (.020 + vAcak * .030);
          c = mix(c, vec3(.020, .016, .070) * (.4 + vT) + vec3(.20, .15, .78) * vT * vT * (.18 + vAcak * .32), uWilayah * .92);
          float lt = uTerang.w * exp(-dot(vP - uTerang.xyz, vP - uTerang.xyz) / 420.); c += uWarnaTerang * lt * (.25 + vT) * .9;
          float f = 1. - exp(-pow(uKuatKabut * jr, 2.) * 1.); c = mix(c, uKabut, f); gl_FragColor = vec4(c, 1.); }`,
    });
    this.rumput = new THREE.Mesh(g, m); this.rumput.frustumCulled = false; this.scene.add(this.rumput); this.jumlahRumput = jumlah;
  }
  setMutu(mutu) { this.rumput.geometry.instanceCount = Math.min(this.jumlahRumput, mutu.rumput); this.surya.castShadow = mutu.bayangan; this.jumlahBunga = Math.round(450 + 2950 * mutu.rumput / 84000); this.bunga?.geometry.setDrawRange(0, this.jumlahBunga); }

  _acak(benih) { let s = benih * 9301 + 49297; return () => (s = (s * 16807) % 2147483647) / 2147483647; }

  _gunung() {
    // lapisan siluet berkabut: makin jauh makin pucat
    const T = this.T, grup = new THREE.Group(); this.gunungMat = [];
    const lapis = [[430, 118, 0.013, 3.1], [380, 84, 0.019, 8.2], [330, 56, 0.026, 1.4], [285, 34, 0.04, 5.5]];
    lapis.forEach(([r, t, f, b], k) => {
      const n = 260, pos = [], idx = [], tt = [];
      for (let i = 0; i <= n; i++) {
        const a = -Math.PI * 1.02 + i / n * Math.PI * 2.04, s = a * r;
        let h = 0, amp = 1, fr = f; for (let o = 0; o < 5; o++) { h += amp * (1 - Math.abs(Math.sin(s * fr + b * (o + 1)))); amp *= 0.46; fr *= 2.13; }
        const y = t * (0.24 + 0.46 * h) * (0.72 + 0.28 * Math.cos(a * 2 + b));
        pos.push(Math.sin(a) * r, -14, -70 - Math.cos(a) * r, Math.sin(a) * r, y, -70 - Math.cos(a) * r); tt.push(0, 1);
        if (i < n) { const j = i * 2; idx.push(j, j + 2, j + 1, j + 1, j + 2, j + 3); }
      }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('aT', new THREE.Float32BufferAttribute(tt, 1)); g.setIndex(idx);
      const m = new THREE.ShaderMaterial({ uniforms: { ...this.u, uC: { value: new THREE.Color(T.gunung[k]) } }, side: THREE.DoubleSide, vertexShader: 'attribute float aT; varying float vT; varying vec3 vP; void main(){ vT = aT; vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
        fragmentShader: `varying float vT; varying vec3 vP; uniform vec3 uC, uKabut, uWarnaSurya, uSurya; uniform float uWilayah, uGelap; void main(){ vec3 d = normalize(vP - cameraPosition); float s = pow(max(dot(d, uSurya), 0.), 6.); vec3 c = mix(uKabut, uC, smoothstep(-6., ${(t * 0.62).toFixed(1)}, vP.y)); c += uWarnaSurya * s * .28; c = mix(c, uKabut * .55, uGelap * .92); c = mix(c, vec3(.022, .016, .075), uWilayah * .92); gl_FragColor = vec4(c, 1.); }` });
      const M = new THREE.Mesh(g, m); M.frustumCulled = false; grup.add(M);
    });
    this.scene.add(grup);
  }

  _hiasan() {
    // pohon (atau bambu) di pinggir padang, batu, bunga liar
    const R = this._acak(this.namaTema === 'pagi' ? 21 : 13), T = this.T, D = new THREE.Object3D();
    const daunMat = new THREE.MeshStandardMaterial({ roughness: 1, flatShading: true }), batangMat = new THREE.MeshStandardMaterial({ roughness: 1, color: this.namaTema === 'pagi' ? '#7d9a45' : '#4b3a2b' });
    const goyang = m => { m.onBeforeCompile = s => { s.uniforms.uWaktu = this.u.uWaktu; s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uWaktu;').replace('#include <begin_vertex>', '#include <begin_vertex>\n#ifdef USE_INSTANCING\nfloat ph = instanceMatrix[3].x * .3 + instanceMatrix[3].z * .2; transformed.x += sin(uWaktu * 1.3 + ph) * .035 * max(position.y, 0.); transformed.z += cos(uWaktu * 1.1 + ph) * .025 * max(position.y, 0.);\n#endif'); }; m.customProgramCacheKey = () => 'goyang'; };
    goyang(daunMat);
    let gDaun, gBatang;
    const gumpal = (x, y, z, r, d = 1) => { const g = new THREE.IcosahedronGeometry(r, d), p = g.attributes.position; for (let i = 0; i < p.count; i++) { const v = new THREE.Vector3().fromBufferAttribute(p, i), k = 1 + 0.16 * Math.sin(v.x * 5 + v.y * 7 + v.z * 3 + r * 10); p.setXYZ(i, v.x * k, v.y * k * 0.82, v.z * k); } g.translate(x, y, z); return g; };
    if (this.namaTema === 'pagi') {
      const bt = [], dn = [];
      for (let i = 0; i < 7; i++) { const a = i / 7 * 6.28, r = 0.3 + (i % 3) * 0.28, h = 7 + (i * 37 % 5), g = new THREE.CylinderGeometry(0.055, 0.085, h, 6); g.translate(0, h / 2, 0); g.rotateZ(Math.cos(a) * 0.07); g.rotateX(Math.sin(a) * 0.07); g.translate(Math.cos(a) * r, 0, Math.sin(a) * r); bt.push(g);
        for (let k = 0; k < 9; k++) { const q = new THREE.ConeGeometry(0.13, 1.5, 3); q.rotateZ(1.9 + Math.sin(k * 3 + i) * 0.5); q.rotateY(k * 2.4 + i); q.translate(Math.cos(a) * (r + h * 0.05) + Math.cos(k * 2.4 + i) * 0.5, h * (0.48 + k * 0.06), Math.sin(a) * (r + h * 0.05) - Math.sin(k * 2.4 + i) * 0.5); dn.push(q); } }
      gBatang = mergeGeometries(bt.map(g => g.toNonIndexed())); gDaun = mergeGeometries(dn.map(g => g.toNonIndexed()));
    } else {
      const g = new THREE.CylinderGeometry(0.16, 0.34, 3.4, 7); g.translate(0, 1.7, 0); const c = new THREE.CylinderGeometry(0.07, 0.14, 1.9, 5); c.rotateZ(-0.8); c.translate(0.75, 3.1, 0);
      gBatang = mergeGeometries([g.toNonIndexed(), c.toNonIndexed()]); gDaun = mergeGeometries([gumpal(0, 4.5, 0, 1.75), gumpal(1.35, 4.1, 0.3, 1.15), gumpal(-1.2, 4.0, -0.3, 1.25), gumpal(0.2, 5.6, -0.4, 1.15), gumpal(-0.3, 4.0, 1.1, 1.0)]);
    }
    gBatang.computeVertexNormals(); gDaun.computeVertexNormals();
    const tempat = [];
    while (tempat.length < 96) {
      const a = (R() - 0.5) * 4.4, r = 62 + R() * 120, x = Math.sin(a) * r * 0.95, z = -40 - Math.cos(a) * r * 0.9;
      if (Math.abs(x) < 58 && z < 0 && z > -118) continue;
      if (Math.hypot(x, z) < 26) continue;
      tempat.push([x, z, (this.namaTema === 'pagi' ? 1.15 : 1.35) * (0.8 + R() * 0.9)]);
    }
    for (let i = 0; i < 30; i++) { const a = (i % 2 ? 1 : -1) * (1.75 + R() * 1.15), r = 48 + R() * 80; tempat.push([Math.sin(a) * r, 2 - Math.cos(a) * r, (this.namaTema === 'pagi' ? 1.15 : 1.35) * (0.8 + R() * 0.9)]); }   // samping dan belakang, terlihat saat menoleh
    const B = new THREE.InstancedMesh(gBatang, batangMat, tempat.length), L = new THREE.InstancedMesh(gDaun, daunMat, tempat.length), w = new THREE.Color();
    tempat.forEach(([x, z, s], i) => { D.position.set(x, tinggi(x, z) - 0.15, z); D.rotation.set(0, R() * 6.28, 0); D.scale.setScalar(s); D.updateMatrix(); B.setMatrixAt(i, D.matrix); L.setMatrixAt(i, D.matrix); L.setColorAt(i, w.set(T.daun[Math.floor(R() * 3)]).multiplyScalar(0.8 + R() * 0.4)); });
    B.frustumCulled = L.frustumCulled = false; this.scene.add(B, L); this.pohon = [B, L];
    const gB = new THREE.DodecahedronGeometry(1, 0), bt = new THREE.InstancedMesh(gB, new THREE.MeshStandardMaterial({ color: '#8b8a7c', roughness: 1, flatShading: true }), 84);
    for (let i = 0; i < 84; i++) { const a = (R() - 0.5) * (i < 46 ? 2.6 : 5.4), r = 9 + R() * 95, x = Math.sin(a) * r, z = 3 - Math.cos(a) * r; D.position.set(x, tinggi(x, z) + 0.05, z); D.rotation.set(R() * 3, R() * 6, R() * 3); const s = 0.25 + R() * R() * 1.3; D.scale.set(s, s * 0.7, s * 1.2); D.updateMatrix(); bt.setMatrixAt(i, D.matrix); }
    bt.castShadow = bt.receiveShadow = true; bt.frustumCulled = false; this.scene.add(bt);
    // bunga: titik kecil yang ikut bergoyang bersama rumput
    const n = 3400, p = new Float32Array(n * 3), c = new Float32Array(n * 3), pal = (this.namaTema === 'pagi' ? ['#ffffff', '#ffd84a', '#f58fa0'] : ['#ffe9b8', '#ff9d5c', '#f4f0e0']).map(v => new THREE.Color(v));
    for (let i = 0; i < n; i++) { const a = (R() - 0.5) * 5.4, r = 3 + 62 * Math.pow(R(), 1.1), k = Math.sin(i * 0.37) * 2.5, x = Math.sin(a) * r + k, z = 3 - Math.cos(a) * r + k; p.set([x, tinggi(x, z) + 0.52 + R() * 0.28, z], i * 3); pal[Math.floor(R() * 3)].toArray(c, i * 3); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('color', new THREE.BufferAttribute(c, 3));
    const m = new THREE.ShaderMaterial({ uniforms: this.u, vertexShader: `attribute vec3 color; varying vec3 vC; varying float vJ, vH; uniform float uWaktu; uniform sampler2D uBekas; void main(){ vC = color; vec3 q = position; q.x += sin(uWaktu * 2. + position.z) * .07; vec4 bk = texture2D(uBekas, (q.xz - vec2(${LUAS.x0}., ${LUAS.z0}.)) / vec2(${LUAS.w}., ${LUAS.h}.)); vH = max(bk.r, bk.g); vec4 v = viewMatrix * vec4(q, 1.); vJ = -v.z; gl_Position = projectionMatrix * v; gl_PointSize = clamp(130. / -v.z, 1.5, 15.); }`,
      fragmentShader: 'varying vec3 vC; varying float vJ, vH; uniform vec3 uKabut; uniform float uWilayah, uGelap; void main(){ if (vH > .3) discard; vec2 q = gl_PointCoord - .5; float a = atan(q.y, q.x), r = length(q); if (r > .30 + .16 * cos(a * 5.)) discard; vec3 c = mix(vC, vec3(1., .75, .2), step(r, .12)); gl_FragColor = vec4(mix(c * (1. - max(uWilayah * .62, uGelap * .80)), uKabut, clamp(vJ / 170., 0., .7)), 1.); }' });
    const b = this.bunga = new THREE.Points(g, m); b.frustumCulled = false; this.scene.add(b); g.setDrawRange(0, this.jumlahBunga || n);
  }

  // gelombang kejut yang merebahkan rumput dan melebar
  kejut(x, z, kuat = 1, laju = 34, sampai = 50) { this.gelombang.push({ x, z, r: 0.5, kuat, laju, sampai }); if (this.gelombang.length > 6) this.gelombang.shift(); }

  // langit menggelap dan mengambil warna jurus: k 0..1. Hanya game yang memintanya; tanpa itu semuanya tetap seperti temanya.
  gelapkan(k, warna = null) { this.gelapMau = k; if (warna) this.warnaGelapMau.set(warna); }
  terangkan() { this.gelapMau = 0; if (this.u.uGelap.value) { this.u.uGelap.value = 0; this._terapGelap(); } }
  _terapGelap() {
    const T = this.T, u = this.u, g = u.uGelap.value, W = u.uWarnaGelap.value; this.surya.intensity = T.kuatSurya * (1 - 0.86 * g); this.surya.color.set(T.warnaSurya).lerp(W, 0.6 * g); this.langitCahaya.intensity = T.kuatLangit * (1 - 0.48 * g); this.langitCahaya.color.set(T.cahayaLangit).lerp(_w1.copy(W).lerp(_w2.set('#ffffff'), 0.2), 0.8 * g);
    u.uKabut.value.copy(this._kabut0).lerp(_w1.copy(W).multiplyScalar(0.085), 0.94 * g); this.scene.fog.color.copy(u.uKabut.value);
  }

  langkah(dt, waktu) {
    this.u.uWaktu.value = waktu; const uG = this.u.uGelap; if (this.gelapMau > 0 || uG.value > 0) { if (uG.value < 0.02) this.u.uWarnaGelap.value.copy(this.warnaGelapMau); else this.u.uWarnaGelap.value.lerp(this.warnaGelapMau, 1 - Math.exp(-dt * 5)); uG.value += (this.gelapMau - uG.value) * (1 - Math.exp(-dt * (this.gelapMau > uG.value ? 6 : 1.7))); if (!this.gelapMau && uG.value < 0.004) uG.value = 0; this._terapGelap(); }
    this.gelombang = this.gelombang.filter(g => (g.r += g.laju * dt) < g.sampai);
    for (let i = 0; i < 6; i++) { const g = this.gelombang[i], v = this.u.uGelombang.value[i]; if (g) v.set(g.x, g.z, g.r, g.kuat * Math.pow(1 - g.r / g.sampai, 0.8)); else v.w = 0; }
    // rumput tumbuh kembali pelan-pelan
    this._pulih += dt;
    if (this._pulih > 0.6) { this._pulih = 0; const d = this.dB; let ada = false; for (let i = 0; i < d.length; i += 4) { if (d[i] | d[i + 1]) { ada = true; if (Math.random() < 0.55 && d[i] > 0) d[i]--; if (d[i + 1] > 0) d[i + 1] = Math.max(0, d[i + 1] - 5); } } if (ada) this.tB.needsUpdate = true; }
  }
}
