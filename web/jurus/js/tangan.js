// Tangan 3D bergaya: satu permukaan mulus (bukan susunan kapsul) yang dibentuk dari medan jarak (SDF),
// lalu ditekuk mengikuti 21 titik tangan pemain. Tato cahaya digambar di shader dan menyala saat tenaga diisi.
import * as THREE from 'three';
import { POSE, titikPose, PANGKAL, RUAS } from './pose.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const RAD = [[0.0118, 0.0098, 0.0088, 0.0076], [0.0122, 0.0101, 0.0090, 0.0078], [0.0117, 0.0096, 0.0086, 0.0074], [0.0104, 0.0084, 0.0075, 0.0066]];
const RAD_J = [0.0165, 0.0128, 0.0112, 0.0092];
const TULANG = 16;                                   // 0 = telapak, 1..3 jempol, 4..15 jari

// pose istirahat untuk membentuk permukaan: jari direnggangkan supaya tidak menyatu
const ISTIRAHAT = titikPose({ j: POSE.telapak.j, f: [[-13, 3, 3, 3, 0], [-3, 3, 3, 3, 0], [7, 3, 3, 3, 0], [18, 3, 3, 3, 0]] }).map(p => V(...p));
const RANTAI = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]];

function kapsul(p, a, b, ra, rb, gepeng = 1) {       // jarak ke kapsul mengerucut
  const abx = b.x - a.x, aby = b.y - a.y, abz = b.z - a.z;
  const px = p.x - a.x, py = p.y - a.y, pz = p.z - a.z;
  const t = Math.max(0, Math.min(1, (px * abx + py * aby + pz * abz) / (abx * abx + aby * aby + abz * abz)));
  const dx = px - abx * t, dy = py - aby * t, dz = (pz - abz * t) * gepeng;
  return Math.sqrt(dx * dx + dy * dy + dz * dz) - (ra + (rb - ra) * t);
}
const smin = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * 0.25; };

function jarakJari(p, f) {
  const c = RANTAI[f], r = f === 0 ? RAD_J : RAD[f - 1];
  let d = kapsul(p, ISTIRAHAT[c[0]], ISTIRAHAT[c[1]], r[0], r[1]);
  d = smin(d, kapsul(p, ISTIRAHAT[c[1]], ISTIRAHAT[c[2]], r[1], r[2]), 0.004);
  return smin(d, kapsul(p, ISTIRAHAT[c[2]], ISTIRAHAT[c[3]], r[2], r[3]), 0.004);
}
const LENGAN = [V(0, -0.012, 0), V(0.002, -0.17, 0.004)];
function jarakTelapak(p) {
  const w = ISTIRAHAT[0], o = V();
  let d = 1;
  for (const [i, r] of [[5, 0.0150], [9, 0.0158], [13, 0.0150], [17, 0.0136]]) {
    o.lerpVectors(w, ISTIRAHAT[i], 0.16);
    d = smin(d, kapsul(p, o, ISTIRAHAT[i], 0.0172, r, 1.05), 0.012);
  }
  d = smin(d, kapsul(p, ISTIRAHAT[1], ISTIRAHAT[2], 0.0185, 0.0128), 0.016);        // pangkal jempol
  d = smin(d, kapsul(p, LENGAN[0], LENGAN[1], 0.0205, 0.0300, 1.22), 0.016);
  return d;
}
function jarak(p) {
  let j = 1;
  for (let f = 0; f < 5; f++) j = Math.min(j, jarakJari(p, f));
  return smin(jarakTelapak(p), j, 0.010);
}

const halus = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

let BENTUK = null;
function bentukTangan(sel = 0.0026) {               // surface nets: isi grid jarak, sambungkan jadi permukaan
  if (BENTUK) return BENTUK;
  const lo = V(-0.128, -0.150, -0.040), hi = V(0.098, 0.216, 0.036);
  const nx = Math.ceil((hi.x - lo.x) / sel), ny = Math.ceil((hi.y - lo.y) / sel), nz = Math.ceil((hi.z - lo.z) / sel);
  const G = new Float32Array(nx * ny * nz), id = (x, y, z) => x + nx * (y + ny * z), p = V();
  for (let z = 0; z < nz; z++) for (let y = 0; y < ny; y++) for (let x = 0; x < nx; x++)
    G[id(x, y, z)] = jarak(p.set(lo.x + x * sel, lo.y + y * sel, lo.z + z * sel));
  const titik = [], idx = [], peta = new Int32Array(nx * ny * nz).fill(-1);
  for (let z = 0; z < nz - 1; z++) for (let y = 0; y < ny - 1; y++) for (let x = 0; x < nx - 1; x++) {
    let ax = 0, ay = 0, az = 0, n = 0;
    const s = []; let topeng = 0;
    for (let k = 0; k < 8; k++) { const v = G[id(x + (k & 1), y + (k >> 1 & 1), z + (k >> 2))]; s.push(v); if (v < 0) topeng |= 1 << k; }
    if (topeng === 0 || topeng === 255) continue;
    for (let a = 0; a < 8; a++) for (const sb of [1, 2, 4]) {
      const b = a | sb; if (b === a || (s[a] < 0) === (s[b] < 0)) continue;
      const t = s[a] / (s[a] - s[b]);
      ax += (a & 1) + (sb === 1 ? t : 0); ay += (a >> 1 & 1) + (sb === 2 ? t : 0); az += (a >> 2) + (sb === 4 ? t : 0); n++;
    }
    peta[id(x, y, z)] = titik.length;
    titik.push(V(lo.x + (x + ax / n) * sel, lo.y + (y + ay / n) * sel, lo.z + (z + az / n) * sel));
  }
  const segi = (a, b, c, d, balik) => { if (a < 0 || b < 0 || c < 0 || d < 0) return; if (balik) idx.push(a, c, b, a, d, c); else idx.push(a, b, c, a, c, d); };
  for (let z = 1; z < nz - 1; z++) for (let y = 1; y < ny - 1; y++) for (let x = 1; x < nx - 1; x++) {
    const v = G[id(x, y, z)] < 0;
    if (v !== (G[id(x + 1, y, z)] < 0)) segi(peta[id(x, y - 1, z - 1)], peta[id(x, y, z - 1)], peta[id(x, y, z)], peta[id(x, y - 1, z)], !v);
    if (v !== (G[id(x, y + 1, z)] < 0)) segi(peta[id(x - 1, y, z - 1)], peta[id(x - 1, y, z)], peta[id(x, y, z)], peta[id(x, y, z - 1)], !v);
    if (v !== (G[id(x, y, z + 1)] < 0)) segi(peta[id(x - 1, y - 1, z)], peta[id(x, y - 1, z)], peta[id(x, y, z)], peta[id(x - 1, y, z)], !v);
  }
  const N = titik.length, pos = new Float32Array(N * 3), nor = new Float32Array(N * 3), aI = new Float32Array(N * 4), aW = new Float32Array(N * 4), aJ = new Float32Array(N * 4);
  const e = 0.0008, q = V(), d1 = V(), d2 = V();
  titik.forEach((t, i) => {
    t.toArray(pos, i * 3);
    const g = V(jarak(q.copy(t).setX(t.x + e)) - jarak(q.copy(t).setX(t.x - e)), jarak(q.copy(t).setY(t.y + e)) - jarak(q.copy(t).setY(t.y - e)), jarak(q.copy(t).setZ(t.z + e)) - jarak(q.copy(t).setZ(t.z - e))).normalize();
    g.toArray(nor, i * 3);
    let f = 0, df = 1;
    for (let k = 0; k < 5; k++) { const d = jarakJari(t, k); if (d < df) { df = d; f = k; } }
    const c = RANTAI[f].map(k => ISTIRAHAT[k]), tl = 1 + f * 3;
    d1.subVectors(c[1], c[0]).normalize(); d2.subVectors(c[2], c[1]).normalize();
    const d3 = V().subVectors(c[3], c[2]).normalize();
    const dekat = 1 - halus(0.001, 0.012, df);
    const w0 = f === 0 ? 0.020 : 0.009;
    const s0 = halus(-w0, w0, q.subVectors(t, c[0]).dot(d1)) * dekat;
    const s1 = halus(-0.0065, 0.0065, q.subVectors(t, c[1]).dot(V().addVectors(d1, d2).normalize()));
    const s2 = halus(-0.0055, 0.0055, q.subVectors(t, c[2]).dot(V().addVectors(d2, d3).normalize()));
    aI.set([0, tl, tl + 1, tl + 2], i * 4);
    aW.set([1 - s0, s0 * (1 - s1), s0 * s1 * (1 - s2), s0 * s1 * s2], i * 4);
    // data gambar: jari ke-, jarak sepanjang jari 0..1, geser samping dari sumbu jari (m), kedekatan ke jari
    const L = [c[0].distanceTo(c[1]), c[1].distanceTo(c[2]), c[2].distanceTo(c[3])], LT = L[0] + L[1] + L[2];
    let best = 9, along = 0, sisi = 0, o = 0;
    for (let k = 0; k < 3; k++) {
      const ab = V().subVectors(c[k + 1], c[k]), h = q.subVectors(t, c[k]).dot(ab) / ab.lengthSq(), hh = Math.max(k ? 0 : -1, Math.min(k === 2 ? 1.6 : 1, h));
      const dd = V().copy(c[k]).addScaledVector(ab, hh).distanceTo(t);
      if (dd < best) { best = dd; along = (o + hh * L[k]) / LT; sisi = (t.x - c[k].x - ab.x * hh) * (ab.y / ab.length()) - (t.y - c[k].y - ab.y * hh) * (ab.x / ab.length()); }
      o += L[k];
    }
    aJ.set([f, along, sisi, s0], i * 4);
  });
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setAttribute('normal', new THREE.BufferAttribute(nor, 3));
  geo.setAttribute('aTulang', new THREE.BufferAttribute(aI, 4));
  geo.setAttribute('aBobot', new THREE.BufferAttribute(aW, 4));
  geo.setAttribute('aJari', new THREE.BufferAttribute(aJ, 4));
  geo.setIndex(idx);
  // pastikan segitiga menghadap keluar
  const A = titik[idx[0]], B = titik[idx[1]], C = titik[idx[2]];
  const n = V().subVectors(B, A).cross(V().subVectors(C, A));
  if (n.dot(V(nor[idx[0] * 3], nor[idx[0] * 3 + 1], nor[idx[0] * 3 + 2])) < 0) { for (let i = 0; i < idx.length; i += 3) [idx[i + 1], idx[i + 2]] = [idx[i + 2], idx[i + 1]]; geo.setIndex(idx); }
  geo.boundingSphere = new THREE.Sphere(V(0, 0.04, 0), 0.4);
  return (BENTUK = geo);
}

const VERT_KEPALA = /* glsl */`
  attribute vec4 aTulang, aBobot, aJari;
  uniform mat4 uTulang[${TULANG}];
  varying vec3 vRest, vNRest; varying vec4 vJari;
  mat4 tulang() { return uTulang[int(aTulang.x)] * aBobot.x + uTulang[int(aTulang.y)] * aBobot.y + uTulang[int(aTulang.z)] * aBobot.z + uTulang[int(aTulang.w)] * aBobot.w; }
`;
const FRAG_UMUM = /* glsl */`
  varying vec3 vRest, vNRest; varying vec4 vJari;
  uniform vec3 uKulit, uKain, uTepi, uCahaya; uniform float uDaya, uWaktu, uKilap, uBalik, uPotong; uniform sampler2D uLogo;
  float hs(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); }
  float ns(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hs(i), hs(i + vec2(1, 0)), f.x), mix(hs(i + vec2(0, 1)), hs(i + vec2(1, 1)), f.x), f.y); }
  float garis(float d, float w) { return 1. - smoothstep(w * .45, w, abs(d)); }
  float cincin(vec2 p, float r, float w) { return garis(length(p) - r, w); }
`;
// Dua gaya. Tiap gaya mengisi: warna (vec3), kasar, logam, tato (0..1 = garis yang menyala)
const GAYA = {
  kosmik: /* glsl */`
    if (vRest.y < -uPotong) discard;                    // orang ketiga: sisanya digantikan lengan hoodie
    float punggung = smoothstep(.05, .45, vNRest.z), jariA = step(.5, vJari.w), al = vJari.y;
    // sarung tangan tanpa ujung jari: kain sampai ruas pertama
    float batas = vJari.x < .5 ? .52 : .40;
    float kain = 1. - smoothstep(batas - .012, batas + .012, jariA * al);
    float keliman = jariA * (garis(al - batas + .035, .022));
    float tenun = .92 + .08 * sin(vRest.x * 2600.) * sin(vRest.y * 2600.);
    warna = mix(uKulit, uKain * tenun, kain);
    warna = mix(warna, uTepi, keliman * .9);
    // kuku
    float kuku = jariA * punggung * smoothstep(.86, .885, al) * (1. - smoothstep(1.0, 1.02, al)) * (1. - smoothstep(.0045, .0056, abs(vJari.z)));
    warna = mix(warna, mix(uKulit, vec3(1., .93, .86), .55), kuku);
    kasar = mix(.55, .86, kain); kasar = mix(kasar, .25, kuku);
    // logo di punggung tangan (tangan kiri dicermin, jadi gambarnya dibalik lagi) + garis cahaya di tiap jari
    vec2 q = vRest.xy - vec2(-.0002, .0515), uvL = vec2(q.x * uBalik, q.y) / .057 + .5; vec2 lg = texture2D(uLogo, uvL).rg * step(abs(uvL.x - .5), .5) * step(abs(uvL.y - .5), .5) * (1. - jariA) * punggung;
    warna = mix(warna, vec3(.88, .010, .004), lg.r); warna = mix(warna, vec3(.86, .86, .84), lg.g); logo = max(lg.r, lg.g);
    float t = 0., titikB = 0.;
    for (int i = 0; i < 3; i++) { float a = .16 + float(i) * .27; titikB += (1. - smoothstep(.0016, .0024, length(vec2(vJari.z, (al - a) * .092)))); }
    t += jariA * (garis(vJari.z, .0011) * step(.02, al) * step(al, .80) * .9 + titikB);
    tato = clamp(t, 0., 1.) * punggung;
    // cincin perak di jari tengah dan jempol
    float cp = jariA * (step(abs(vJari.x - 2.), .1) * garis(al - .53, .034) + step(vJari.x, .1) * garis(al - .66, .030)); cp = clamp(cp * 1.6, 0., 1.); warna = mix(warna, vec3(.80, .82, .86), cp); logam = cp * .8; kasar = mix(kasar, .28, cp);
    // gelang
    float g = garis(vRest.y + .012, .0045); warna = mix(warna, uTepi, g); logam = max(logam, g * .85); kasar = mix(kasar, .32, g);
  `,
  ninja: /* glsl */`
    if (vRest.y < -.066) discard;                       // sisanya tertutup lengan baju
    float punggung = smoothstep(.05, .45, vNRest.z), jariA = step(.5, vJari.w), al = vJari.y;
    // perban melilit telapak dan pangkal jari
    float batas = vJari.x < .5 ? .50 : .60;
    float perban = 1. - smoothstep(batas - .01, batas + .01, jariA * al);
    float lil = jariA > .5 ? al * 9. + vJari.z * 60. : (vRest.y * 78. + vRest.x * 22. * sign(vNRest.z));
    float alur = fract(lil), pita = smoothstep(0., .10, alur) * (1. - smoothstep(.93, 1., alur));
    float usang = ns(vRest.xy * 900.) * .10 + ns(vRest.xy * 120.) * .10;
    vec3 kainP = uKain * (.80 + .20 * pita - usang * .8) * (.94 + .06 * sin(vRest.x * 3200.));
    float lengan = 1. - smoothstep(-.022, -.018, vRest.y);
    warna = mix(uKulit, kainP, perban);
    // pelat besi di punggung tangan
    vec2 q = vRest.xy - vec2(.005, .054);
    vec2 k = abs(q) - vec2(.0215, .0185); float kotak = length(max(k, 0.)) + min(max(k.x, k.y), 0.) - .004;
    float pelat = (1. - smoothstep(0., .0006, kotak)) * punggung * (1. - jariA);
    float goresan = ns(vec2(vRest.x * 260., vRest.y * 1500.)) * .22;
    warna = mix(warna, vec3(.50, .53, .55) - goresan * .5, pelat);
    warna = mix(warna, uTepi, garis(kotak + .0022, .0012) * pelat * .8);
    float paku = 0.; for (int i = 0; i < 4; i++) { vec2 s = vec2(i < 2 ? -1. : 1., i == 0 || i == 2 ? -1. : 1.); paku += 1. - smoothstep(.0013, .0020, length(q - s * vec2(.0205, .0175))); }
    warna = mix(warna, vec3(.25, .26, .28), paku * pelat);
    logam = pelat * .75; kasar = mix(mix(.55, .92, perban), .38, pelat);
    float kuku = jariA * punggung * smoothstep(.86, .885, al) * (1. - smoothstep(1.0, 1.02, al)) * (1. - smoothstep(.0045, .0056, abs(vJari.z)));
    warna = mix(warna, mix(uKulit, vec3(1., .93, .86), .55), kuku);
    warna = mix(warna, uKain * .45, lengan * .0);
    // lambang pusaran daun tiga di pelat + urat tenaga di jari
    float r = length(q), a = atan(q.y, q.x);
    float t = garis(sin(a * 3. + r * 330. - uWaktu * .8), .34) * step(r, .0135) * step(.0030, r) + cincin(q, .0152, .0013);
    t *= pelat;
    t += jariA * punggung * garis(vJari.z + sin(al * 46.) * .0011, .0010) * step(.62, al) * step(al, .86);
    t += (1. - pelat) * (1. - jariA) * punggung * garis(sin(lil * 6.2831), .06) * .25;
    tato = clamp(t, 0., 1.);
  `,
};

export class Tangan3D {
  constructor(gaya, warna, sisi, logo = null) {
    this.sisi = sisi;
    this.grup = new THREE.Group();
    this.kulit = new THREE.Group();                 // dicermin untuk tangan kiri
    if (sisi === 'kiri') this.kulit.scale.x = -1;
    this.grup.add(this.kulit);
    this.u = { uTulang: { value: Array.from({ length: TULANG }, () => new THREE.Matrix4()) }, uDaya: { value: 0 }, uWaktu: { value: 0 }, uKilap: { value: 0 },
      uCahaya: { value: new THREE.Color(warna.cahaya) }, uKulit: { value: new THREE.Color(warna.kulit) }, uKain: { value: new THREE.Color(warna.kain) }, uTepi: { value: new THREE.Color(warna.tepi) }, uLogo: { value: logo }, uBalik: { value: sisi === 'kiri' ? -1 : 1 }, uPotong: { value: 1 } };
    const mat = new THREE.MeshStandardMaterial({ roughness: 0.7, metalness: 0 });
    mat.onBeforeCompile = s => {
      Object.assign(s.uniforms, this.u);
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\n' + VERT_KEPALA)
        .replace('#include <beginnormal_vertex>', 'mat4 mT = tulang(); vRest = position; vNRest = normal; vJari = aJari; vec3 objectNormal = normalize(mat3(mT) * normal);')
        .replace('#include <begin_vertex>', 'vec3 transformed = (mT * vec4(position, 1.)).xyz;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\n' + FRAG_UMUM)
        .replace('#include <color_fragment>', `vec3 warna = uKulit; float kasar = .6, logam = 0., tato = 0., logo = 0.; ${GAYA[gaya]} diffuseColor.rgb = warna;`)
        .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = kasar;')
        .replace('#include <metalnessmap_fragment>', 'float metalnessFactor = logam;')
        .replace('#include <emissivemap_fragment>', `
          float tepiC = pow(1. - max(dot(normalize(vNormal), normalize(vViewPosition)), 0.), 2.6);
          float alir = .72 + .28 * sin(vRest.y * 190. - uWaktu * 7.);
          totalEmissiveRadiance += uCahaya * (tato * (.10 + uDaya * 2.1 * alir) + logo * uDaya * 1.9 * alir) + warna * logo * .22 + (uCahaya * tepiC * (.05 + uDaya * .38) + uCahaya * uKilap * (.05 + 1.1 * tepiC + .8 * tato)) * ${gaya === 'ninja' ? '.36' : '1.'};`);
    };
    mat.customProgramCacheKey = () => 'tangan-' + gaya;
    this.mesh = new THREE.Mesh(bentukTangan(), mat);
    this.mesh.frustumCulled = false;
    this.kulit.add(this.mesh);
    this._lengan(gaya, warna);
    // rangka pose istirahat
    this.balik = this._rangka(ISTIRAHAT).map(m => m.clone().invert());
    this.sendi = Array.from({ length: 21 }, () => V());          // posisi sendi dalam ruang grup (untuk menempelkan efek)
    this.arah = V(0, 1, 0);
    this.atur(titikPose(POSE.santai));
  }

  _lengan(gaya, warna) {
    // lengan baju: kerucut lembut dengan lipatan, dari pergelangan ke arah siku
    const seg = gaya === 'kosmik' ? 40 : 28, bar = gaya === 'kosmik' ? 30 : 14, pos = [], idx = [], uv = [];
    for (let j = 0; j <= bar; j++) for (let i = 0; i <= seg; i++) {
      const t = j / bar, a = i / seg * Math.PI * 2;
      // hoodie: manset rib yang pas di pergelangan, lalu kain menggembung dan berlipat di atasnya
      const kb = halus(0.15, 0.27, t), r = gaya === 'kosmik' ? 0.0385 + kb * (0.025 + 0.012 * t) + kb * (Math.sin(t * 34 + Math.sin(a * 2) * 1.6) * 0.0030 * (1 - t * 0.6) + Math.sin(a * 4 + t * 11) * 0.0020)
        : 0.041 + t * 0.022 + Math.sin(a * 5 + t * 9) * 0.0022 * (0.3 + t) + Math.sin(a * 3 - t * 5) * 0.0018;
      pos.push(Math.cos(a) * r, -0.040 - t * 0.34, Math.sin(a) * r * 0.86); uv.push(i / seg, t);
      if (j < bar && i < seg) { const k = j * (seg + 1) + i; idx.push(k, k + 1, k + seg + 1, k + 1, k + seg + 2, k + seg + 1); }
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
    const m = new THREE.MeshStandardMaterial({ color: warna.lengan, roughness: 0.92, side: THREE.DoubleSide });
    const susun = badan => s => {                       // badan = lengan orang ketiga, cahayanya disamakan dengan kain badan
      s.uniforms.uLogo = this.u.uLogo; s.uniforms.uBalik = this.u.uBalik; s.uniforms.uTepi = this.u.uTepi; s.uniforms.uCahaya = this.u.uCahaya; s.uniforms.uDaya = this.u.uDaya;
      s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vK;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvK = uv;');
      s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec2 vK; uniform vec3 uTepi, uCahaya; uniform float uDaya, uBalik; uniform sampler2D uLogo;')
        .replace('#include <color_fragment>', gaya === 'kosmik'
          ? `float rib = 1. - smoothstep(.155, .175, vK.y); diffuseColor.rgb *= 1. - rib * (.08 + .34 * smoothstep(.25, .6, abs(fract(vK.x * 34.) - .5) * 2.)); diffuseColor.rgb *= 1. - .45 * smoothstep(.012, .0, abs(vK.y - .168));
             vec2 lb = abs(vec2(vK.x - .25, vK.y - .275)) - vec2(.060, .030); float label = step(max(lb.x, lb.y), 0.), tulis = texture2D(uLogo, vec2((.25 - vK.x) * uBalik / .112 + .5, .115 + (.275 - vK.y) / .048 * .19)).g * label; diffuseColor.rgb = mix(diffuseColor.rgb, uTepi * (1. - tulis * .85), label); if (!gl_FrontFacing) diffuseColor.rgb *= .28;`
          : `float tali = smoothstep(.35, .5, abs(fract(vK.y * 13. + sin(vK.x * 6.2831) * .12) - .5)); diffuseColor.rgb *= 1. - tali * .45; diffuseColor.rgb = mix(diffuseColor.rgb, uTepi, step(vK.y, .03)); if (!gl_FrontFacing) diffuseColor.rgb *= .25;`)
        .replace('#include <emissivemap_fragment>', badan ? `float rm = pow(1. - clamp(abs(dot(normal, normalize(vViewPosition))), 0., 1.), 2.4); totalEmissiveRadiance += diffuseColor.rgb * .34 + vec3(${gaya === 'kosmik' ? '1., .694, .352' : '1., .879, .672'}) * rm * (.10 + .30 * smoothstep(-.2, .9, normal.y)) + uCahaya * uDaya * .08 * smoothstep(.45, 0., vK.y);`
          : gaya === 'kosmik' ? 'float tl = pow(1. - clamp(abs(dot(normalize(vNormal), normalize(vViewPosition))), 0., 1.), 2.2); totalEmissiveRadiance += diffuseColor.rgb * (.55 + tl * 1.5) + uCahaya * uDaya * (.06 * smoothstep(.25, 0., vK.y) + .10 * tl);' : 'totalEmissiveRadiance += diffuseColor.rgb * .22 + uCahaya * uDaya * .10 * smoothstep(.25, 0., vK.y);');
    };
    m.onBeforeCompile = susun(false); m.customProgramCacheKey = () => 'lengan-' + gaya; const mb = this.bahanBaju = m.clone(); mb.color.set(warna.jubah || warna.lengan); mb.onBeforeCompile = susun(true); mb.customProgramCacheKey = () => 'lengan-badan-' + gaya;
    this.lengan = new THREE.Mesh(g, m); this.lengan.frustumCulled = false; this.lengan.name = 'lengan';
    this.kulit.add(this.lengan);
  }

  // kerangka tiap tulang (posisi pangkal + arah) dari 21 titik; panjang ruas selalu tetap supaya bentuk tangan rapi
  _rangka(P) {
    const X = V().subVectors(P[17], P[5]), Y = V().add(P[5]).add(P[9]).add(P[13]).add(P[17]).multiplyScalar(0.25).sub(P[0]).normalize();
    X.addScaledVector(Y, -X.dot(Y)).normalize();
    const Z = V().crossVectors(X, Y);
    const M = [new THREE.Matrix4().makeBasis(X, Y, Z).setPosition(P[0])];
    for (const c of RANTAI) for (let k = 0; k < 3; k++) {
      const y = V().subVectors(P[c[k + 1]], P[c[k]]).normalize();
      const acuan = c === RANTAI[0] ? V().copy(X).addScaledVector(Z, 0.6) : X;
      const x = V().copy(acuan).addScaledVector(y, -acuan.dot(y));
      if (x.lengthSq() < 1e-5) x.copy(Z).cross(y); x.normalize();
      M.push(new THREE.Matrix4().makeBasis(x, y, V().crossVectors(x, y)).setPosition(P[c[k]]));
    }
    return M;
  }

  // titik: 21 titik koordinat "tubuh" apa adanya (tangan kiri dicermin di sini)
  atur(titik) {
    const m = this.sisi === 'kiri' ? -1 : 1;
    const S = titik.map(p => V(p[0] * m, p[1], p[2]));
    // telapak kaku: ambil arah dari titik, posisi pangkal jari dari bentuk dasar
    const X = V().subVectors(S[17], S[5]), Y = V().add(S[5]).add(S[9]).add(S[13]).add(S[17]).multiplyScalar(0.25).sub(S[0]).normalize();
    X.addScaledVector(Y, -X.dot(Y)).normalize();
    const T = new THREE.Matrix4().makeBasis(X, Y, V().crossVectors(X, Y));
    const T0 = this._rangka(ISTIRAHAT)[0].clone().setPosition(0, 0, 0).invert();
    T.multiply(T0);
    const P = [V()];
    RANTAI.forEach((c, f) => {
      const a = f === 0 ? V(-0.022, 0.020, -0.008) : V(...PANGKAL[f - 1]);
      P[c[0]] = a.applyMatrix4(T);
      const L = f === 0 ? [1, 2, 3].map(k => ISTIRAHAT[c[k]].distanceTo(ISTIRAHAT[c[k - 1]])) : RUAS[f - 1];
      for (let k = 0; k < 3; k++) P[c[k + 1]] = V().subVectors(S[c[k + 1]], S[c[k]]).normalize().multiplyScalar(L[k]).add(P[c[k]]);
    });
    this._rangka(P).forEach((M, i) => this.u.uTulang.value[i].multiplyMatrices(M, this.balik[i]));
    for (let i = 0; i < 21; i++) this.sendi[i].copy(P[i]).setX(P[i].x * m);
    // lengan baju mengikuti pergelangan, tapi condong ke siku (bawah-luar)
    const q = this._qLengan || (this._qLengan = new THREE.Quaternion());
    const arah = Y.clone().multiplyScalar(0.55).add(V(-0.32, 0.72, 0.0)).normalize();
    if (!this.lenganBebas) { q.setFromUnitVectors(V(0, 1, 0), arah); this.lengan.quaternion.copy(q); this.lengan.position.set(0, 0, 0); }
    this.arah.copy(Y).setX(Y.x * m);
  }
}
