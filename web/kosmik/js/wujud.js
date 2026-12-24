// Daftar jurus TANGAN KOSMIK dan wujud cahayanya: cakram di ujung jari, bola Hollow Purple, dan kelopak sakura.
import { THREE } from 'jurus/permainan.js';
import { DERAU3 } from 'jurus/efek.js';

// segel = bentuk tangan, rapal = seruan pembuka selagi tenaga diisi, seru = seruan saat dilepas, gelap = berapa lama langit tetap gelap sesudahnya
// tulis = [kecil, besar] untuk tulisan kuas di sisi layar; hentak = kanji raksasa selayar penuh, satu bagian demi satu; tanda = warna di menu bila warna aslinya terlalu mirip jurus lain
export const JURUS = [
  { id: 'mugen', segel: 'telepon', nama: 'Infinity (Mugen)', inggris: 'Infinity', jepang: 'Mugen', seru: 'mugen', kanji: '無下限呪術「無限」', tulis: ['無下限呪術', '無限'], baca: 'Mukagen Jujutsu: Mugen', warna: '#a5d6ff', langit: '#7fb0ee', penuh: 1.3, min: 0.12, dasar: 98, desis: 0.15, gelap: 0.7 },
  { id: 'ao', segel: 'kepal', nama: 'Blue (Ao)', inggris: 'Blue', jepang: 'Ao', rapal: 'junten', seru: 'ao', kanji: '術式順転「蒼」', tulis: ['術式順転', '蒼'], baca: 'Jutsushiki Junten: Ao', warna: '#3d93ff', penuh: 1.7, min: 0.18, dasar: 46, desis: 0.5, gelap: 5.2 },
  { id: 'aka', segel: 'telunjuk', nama: 'Red (Aka)', inggris: 'Red', jepang: 'Aka', rapal: 'hanten', seru: 'aka', kanji: '術式反転「赫」', tulis: ['術式反転', '赫'], baca: 'Jutsushiki Hanten: Aka', warna: '#ff3346', penuh: 1.4, min: 0.15, dasar: 70, desis: 0.7, gelap: 2.0 },
  { id: 'murasaki', segel: 'jentik', nama: 'Hollow Purple (Murasaki)', inggris: 'Hollow Purple', jepang: 'Murasaki', rapal: 'mantra', seru: 'murasaki', kanji: '虚式「茈」', hentak: ['虚式', '茈'], baca: 'Kyoshiki: Murasaki', warna: '#b160ff', penuh: 2.2, min: 0.35, dasar: 36, desis: 0.35, gelap: 4.4 },
  { id: 'muryo', segel: 'silang', nama: 'Unlimited Void (Muryōkūsho)', inggris: 'Unlimited Void', jepang: 'Muryōkūsho', rapal: 'ryoiki', seru: 'muryo', kanji: '領域展開「無量空処」', hentak: ['領域展開', '無量空処'], domain: true, baca: 'Ryōiki Tenkai: Muryōkūsho', warna: '#8b84ff', penuh: 1.6, min: 0.95, dasar: 55, desis: 0.2, gelap: 0.5 },
  { id: 'rakka', segel: 'mekar', nama: 'Falling Blossom Emotion', inggris: 'Falling Blossom', jepang: 'Rakka no Jō', seru: 'rakka', kanji: '秘伝「落花の情」', tulis: ['秘伝', '落花の情'], baca: 'Hiden: Rakka no Jō', warna: '#ffcf62', langit: '#6b4a22', penuh: 2.0, min: 0.2, dasar: 82, desis: 0.25, gelap: 2.2 },
  { id: 'rasio', segel: 'dua', nama: 'Ratio (Tōkaku Juhō)', inggris: 'Ratio', jepang: 'Tōkaku Juhō', seru: 'rasio', redam: 0.8, kanji: '十劃呪法', tulis: ['七対三', '十劃呪法'], baca: 'Tōkaku Juhō', warna: '#4fe6bd', langit: '#1d6a5c', penuh: 0.9, min: 0.3, dasar: 110, desis: 0.12, gelap: 1.5 },
  { id: 'kokusen', segel: 'kembar', nama: 'Black Flash (Kokusen)', inggris: 'Black Flash', jepang: 'Kokusen', seru: 'kokusen', redam: 0.9, kanji: '黒閃', tulis: ['', '黒閃'], baca: 'Kokusen', warna: '#ff1f2e', tanda: '#ffa89e', langit: '#7a0a14', penuh: 0.6, min: 0.35, dasar: 38, desis: 0.9, gelap: 1.5 },
  { id: 'meteor', segel: 'tiga', nama: 'Meteor (Goku no Ban: In)', inggris: 'Meteor', jepang: 'Goku no Ban: In', seru: 'meteor', redam: 0.6, kanji: '極ノ番「隕」', hentak: ['極ノ番', '隕'], baca: 'Goku no Ban: In', warna: '#ff8a34', penuh: 2.4, min: 0.5, dasar: 30, desis: 0.6, gelap: 6.4 },
  { id: 'kuil', segel: 'kuil', nama: 'Malevolent Shrine (Fukuma Mizushi)', inggris: 'Malevolent Shrine', jepang: 'Fukuma Mizushi', rapal: 'ryoiki', seru: 'kuil', kanji: '領域展開「伏魔御厨子」', hentak: ['領域展開', '伏魔御厨子'], domain: true, baca: 'Ryōiki Tenkai: Fukuma Mizushi', warna: '#e0162b', tanda: '#ff6458', langit: '#8a0a18', penuh: 1.6, min: 0.95, dasar: 34, desis: 0.4, gelap: 0.5 },
];
export const MANTRA = '九綱、偏光、烏と声明、表裏の間';   // dirapal selama Hollow Purple ditahan
export const NO = Object.fromEntries(JURUS.map((j, i) => [j.id, i])), rnd = (a, b) => a + Math.random() * (b - a);
export const { ao: AO, aka: AKA, murasaki: UNGU, muryo: HAMPA, rakka: EMAS, rasio: HIJAU, kokusen: KILAT, meteor: LAVA, kuil: DARAH } = Object.fromEntries(JURUS.map(j => [j.id, j.warna])), SAKURA = ['#ffb3cb', '#ffc6d8', '#ff9dbd', '#ffe0ea'];

// Cakram tenaga: satu bidang yang selalu menghadap kamera, digambar di shader menurut jenis jurus
const FRAG = /* glsl */`
  varying vec2 vUv; uniform float uT, k, uA, uB; uniform int jenis; uniform vec3 c;
  ${DERAU3}
  void main() {
    vec2 q = vUv * 2. - 1.; float r = length(q), a = atan(q.y, q.x); if (r > 1.) discard; vec3 w = vec3(0.); float al = 0.; float tepi = 1. - smoothstep(.72, 1., r);
    if (jenis == 1) {                                   // Blue: pusaran biru dengan bola berbintang di tengahnya
      float l = log(r + .02); float s = sin(a * 3. + l * 7. - uT * 10.) * .5 + .5, s2 = sin(a * 5. + l * 11. - uT * 15.) * .5 + .5; float n = n31(vec3(cos(a + l * 2. - uT * 3.) * 3., sin(a + l * 2. - uT * 3.) * 3., l * 2.)); float lg = smoothstep(.17, .28, r);
      w = c * (pow(s, 3.) * .9 + pow(s2, 5.) * .8 + n * .35) * lg * pow(1. - r, 1.3) * 3.2 + mix(c, vec3(.88, .97, 1.), .7) * exp(-pow((r - .225) / .026, 2.)) * 3.4;
      vec2 p = q / .225; float z2 = 1. - dot(p, p); if (z2 > 0.) { vec3 sp = vec3(p, sqrt(z2)); float t = uT * 1.1, ct = cos(t), st = sin(t); sp.xz = mat2(ct, -st, st, ct) * sp.xz; w += c * (.12 + pow(1. - sqrt(z2), 2.) * .9 + pow(n31(sp * 3.2 + uT * .4), 2.) * .75) + vec3(.75, .90, 1.) * step(.91, h31(floor(sp * 8.) + 5.)) * .85; }
      al = (1. - smoothstep(.18, .23, r)) + lg * pow(1. - r, 2.) * .42; }
    else if (jenis == 2) {                              // Red: inti putih panas, semburan merah, dan busur kejut
      float n = n31(vec3(cos(a) * 4., sin(a) * 4., uT * 4.)), n2 = n31(vec3(cos(a) * 11., sin(a) * 11., uT * 7.)); float sinar = pow(n * .6 + n2 * .6, 3.) * 1.9;
      w = mix(c, vec3(1., .93, .92), smoothstep(.40, .08, r)) * (exp(-r * r * 26.) * 5. + exp(-r * 5.) * 1.3) + c * sinar * pow(1. - r, 1.6) * 2.0;
      for (int i = 0; i < 2; i++) { float f = float(i), ar = a * (1. + f) + uT * (2.2 - f * 3.9); w += c * exp(-pow((r - .50 - f * .22 - n * .06) / .020, 2.)) * (.25 + 1.5 * pow(.5 + .5 * cos(ar), 3.)); } al = exp(-r * r * 20.) * .7; }
    else if (jenis == 3) {                              // Hollow Purple: bola gelap berinti putih, kulit ungu, dan petir
      float n = n31(vec3(cos(a) * 3.5, sin(a) * 3.5, uT * 1.6)), n2 = n31(vec3(cos(a) * 13., sin(a) * 13., uT * 2.6 + r * 2.)); float R = .42, dl = 1. - smoothstep(R - .015, R, r);
      vec2 g = q + (vec2(n31(vec3(q * 15., uT * 9.)), n31(vec3(q * 15. + 40., uT * 9.))) - .5) * .11;
      float urat = pow(max(0., 1. - abs(n31(vec3(g * 3.6 + 7., uT * 4.)) * .62 + n31(vec3(g * 8.5, uT * 7.)) * .38 - .5) * 2.6), 20.); float kor = step(R, r) * exp(-(r - R) * 8.5) * (.5 + pow(n * .65 + n2 * .6, 2.6) * 2.6);
      w = c * kor * 2.1 + mix(c, vec3(1.), .55) * exp(-pow((r - R) / .013, 2.)) * 2.8; w += dl * (vec3(.030, .006, .060) + c * pow(r / R, 4.) * .55 + mix(c, vec3(1.), .4) * urat * 1.5);
      w += vec3(1., .92, 1.) * exp(-r * r * 120.) * 5. + c * exp(-r * 12.) * 1.5 + mix(c, vec3(1.), .55) * urat * (1. - dl) * pow(max(0., 1. - r), 1.1) * 3.4; al = max(dl, kor * .35); }
    else if (jenis == 4) {                              // Unlimited Void: cincin yang berputar mengelilingi lubang hitam kecil
      float cr = 0.; for (int i = 0; i < 3; i++) { float f = float(i), R = .32 + f * .26, ar = a + uT * (1.2 - f * .9) * (mod(f, 2.) * 2. - 1.); cr += (1. - smoothstep(.006, .016, abs(r - R))) * step(.16, fract(ar * (2. + f) * .31831)); vec2 g = vec2(fract(ar * (6. + f * 3.) * .159155) - .5, (r - R) * 5.); g.x *= 6.283 * R / (6. + f * 3.) * 5.; cr += (1. - smoothstep(.10, .20, length(g))) * 1.8; }
      float lubang = 1. - smoothstep(.13, .145, r); w = c * cr * 1.9 + vec3(.93, .92, 1.) * exp(-pow((r - .155) / .016, 2.)) * 3. + c * exp(-max(r - .15, 0.) * 9.) * .9 * (1. - lubang); float st = max(exp(-abs(q.x) * 60. - abs(q.y) * 5.), exp(-abs(q.y) * 60. - abs(q.x) * 5.)); w += mix(c, vec3(1.), .4) * st * 2.5 * (1. - lubang); al = lubang; }
    else if (jenis == 5) {                              // Falling Blossom: bunga lima kelopak dari garis emas
      float t = a + uT * .7, bk = .5 + .5 * cos(t * 5.); float tp = .34 + .34 * pow(bk, .55) - .07 * smoothstep(.93, 1., bk); w = c * (exp(-abs(r - tp) * 60.) * 2.4 + exp(-abs(r - tp) * 12.) * .35 + exp(-abs(r - tp * .52) * 70.) * 1.1); w += vec3(1., .80, .87) * smoothstep(tp, tp * .3, r) * .22 + vec3(1., .96, .82) * exp(-r * r * 70.) * 3.; w += c * exp(-pow((r - .86) / .012, 2.)) * step(.2, fract((a - uT * .5) * 1.90986)) * 1.3; al = smoothstep(tp + .02, tp - .02, r) * .12; }
    else if (jenis == 6) {                              // Ratio: busur ukur bergaris sepuluh, tujuh ruasnya menyala
      float t = a + uT * .35, u = fract(t * .1591549), sg = t * 1.5915494, da = abs(fract(sg + .5) - .5) * .62832 * r, d5 = abs(fract(sg * 5. + .5) - .5) * .125664 * r, tujuh = step(u, .7), pinggir = min(min(u, 1. - u), abs(u - .7)) * 6.2832 * r;
      w = c * (exp(-pow((r - .74) / .014, 2.)) * 1.7 + exp(-pow((r - .42) / .009, 2.)) * .9 + smoothstep(.014, .005, da) * step(.50, r) * step(r, .74) * 1.3 + smoothstep(.009, .004, d5) * step(.66, r) * step(r, .74) * .7);
      w += c * tujuh * smoothstep(.42, .74, r) * step(r, .74) * .34 + mix(c, vec3(1.), .75) * exp(-pow(pinggir / .012, 2.)) * step(r, .86) * 1.9 + vec3(.9, 1., .97) * exp(-r * r * 190.) * 3.4 + c * exp(-r * 7.) * .5; w += c * (exp(-abs(q.x) * 90.) + exp(-abs(q.y) * 90.)) * .35 * smoothstep(1., .5, r); al = .16 * step(r, .74); }
    else if (jenis == 7) {                              // Black Flash: inti hitam bergerigi, tepi merah, petir hitam di sekelilingnya
      float n = n31(vec3(cos(a) * 3., sin(a) * 3., uT * 7.)), n2 = n31(vec3(cos(a) * 9., sin(a) * 9., uT * 13.)), R = .34 + (n - .5) * .18 + (n2 - .5) * .14, dl = 1. - smoothstep(R - .02, R, r); vec2 g = q + (vec2(n31(vec3(q * 12., uT * 15.)), n31(vec3(q * 12. + 40., uT * 15.))) - .5) * .18;
      float urat = pow(max(0., 1. - abs(n31(vec3(g * 3.2 + 3., uT * 6.)) * .6 + n31(vec3(g * 7.5, uT * 11.)) * .4 - .5) * 2.5), 14.) * (1. - dl) * smoothstep(1., .55, r), hitam = smoothstep(.42, .62, urat);
      w = c * exp(-max(r - R, 0.) * 7.) * (1. - dl) * 1.9 + mix(c, vec3(1., .86, .80), .65) * exp(-pow((r - R) / .020, 2.)) * 3.4 + mix(c, vec3(1.), .35) * smoothstep(.12, .40, urat) * 2.8; w *= 1. - hitam; w += dl * (vec3(.010, .001, .003) + c * pow(r / .45, 5.) * .5); al = max(max(dl, hitam), exp(-max(r - R, 0.) * 6.) * .45); }
    else if (jenis == 8) {                              // Meteor: batu membara yang berputar, lidah apinya menjulur ke atas
      float R = .40 + (n31(vec3(cos(a) * 3., sin(a) * 3., uT * .5)) - .5) * .06, dl = 1. - smoothstep(R - .015, R, r), z = sqrt(max(.40 * .40 - r * r, 0.)) / .40; vec3 sp = vec3(q / .40, z); float t = uT * .8, ct = cos(t), st = sin(t); vec3 s2 = sp; s2.yz = mat2(ct, -st, st, ct) * s2.yz;
      float n = n31(s2 * 2.6 + 5.), n2 = n31(s2 * 6. + 9.), retak = pow(max(0., 1. - abs(n * .62 + n2 * .38 - .5) * 7.), 2.); float n3 = n31(vec3(q.x * 5.5, q.y * 3. - uT * 4.2, uT * .8)), n4 = n31(vec3(q.x * 12., q.y * 6. - uT * 7., 3.)), api = smoothstep(.30, .85, n3 * .62 + n4 * .38 + .42 - max(r - R, 0.) * (q.y > 0. ? 1.15 : 3.4)) * (1. - dl);
      w = dl * (vec3(.17, .105, .075) * (.35 + .9 * n2) * (.25 + .75 * z) + mix(c, vec3(1., .92, .62), .45) * retak * 2.9 + c * pow(1. - z, 2.6) * 1.7) + mix(c * 1.1, vec3(1., .86, .42), api) * api * 2.3 + c * exp(-max(r - R, 0.) * 6.) * .7 * (1. - dl); al = max(dl, api * .5); }
    else if (jenis == 9) {                              // Malevolent Shrine: wajik gelap yang disilang sabetan
      float dm = abs(q.x) * 1.25 + abs(q.y), inti = 1. - smoothstep(.29, .31, dm); w = c * exp(-max(dm - .30, 0.) * 6.) * .8 * (1. - inti) + mix(c, vec3(1., .8, .75), .5) * exp(-pow((dm - .30) / .018, 2.)) * 2.6 + c * exp(-pow((dm - .20) / .010, 2.)) * 1.2;
      for (int i = 0; i < 6; i++) { float f = float(i), tt = uT * 2.6 + f * .167 * 3.7, sd = floor(tt), ft = fract(tt), th = h31(vec3(sd, f, 1.)) * 3.1416, of = (h31(vec3(sd, f, 7.)) - .5) * .8; vec2 u = vec2(cos(th), sin(th)); float s = dot(q, u), d = abs(dot(q, vec2(-u.y, u.x)) - of), ada = step(s, smoothstep(0., .22, ft) * 2.3 - 1.15) * pow(1. - ft, 1.4), tb = .022 * max(0., 1. - s * s * 1.2); w += (c * exp(-d * 30.) * .9 + vec3(1., .90, .87) * smoothstep(tb, tb * .3, d) * 2.6) * ada; }
      al = inti * .96; }
    else {                                              // Infinity: riak bening yang melebar tanpa henti
      float mk = smoothstep(.0, .25, k - r * .35), cr = 0.; for (int i = 0; i < 7; i++) { float f = float(i), R = fract(f / 7. + uT * .055), ar = a * (1. + mod(f, 2.)) + f * 1.9 + uT * (.5 + f * .08) * (mod(f, 2.) * 2. - 1.); vec2 q2 = (q - vec2(cos(f * 2.4), sin(f * 2.4)) * .07 * (1. - R)) * vec2(1. + .10 * sin(f * 1.9), 1. - .08 * sin(f * 1.9)); float d = abs(length(q2) - .14 - R * .82 - .008 * sin(a * 3. + uT * 1.4 + f * 2.)); cr += (exp(-d * 210.) * 1.5 + exp(-d * 34.) * .20) * (.22 + .78 * pow(.5 + .5 * cos(ar), 2.)) * sin(R * 3.1416); }
      w = (mix(c, vec3(1.), .30) * cr * 1.25 + c * (exp(-pow((r - .95) / .020, 2.)) * 1.5 + .030)) * mk; al = .05 * mk; tepi = 1.; }
    w = w * uB; w = w / (1. + max(w.r, max(w.g, w.b)) * .16); gl_FragColor = vec4(w * uA * tepi, al * uA); }`;
export function cakram(m, jenis, warna) {
  const mat = new THREE.ShaderMaterial({ uniforms: { uT: m.efek.u.uT, k: { value: 0 }, uA: { value: 1 }, uB: { value: 0.55 }, jenis: { value: jenis }, c: { value: new THREE.Color(warna) } }, vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: FRAG, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor });
  const o = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat); o.frustumCulled = false; o.renderOrder = 7; o.u = mat.uniforms; return o;
}

// Bola Hollow Purple di dunia: isi gelap berurat petir, inti putih, kulit pijar; dan mahkota cahaya di sekelilingnya
const GOYANG = DERAU3 + 'varying vec2 vUv; varying vec3 vP, vN, vVw; uniform float uT; void main() { vUv = uv; vP = position; float n = n31(position * 2.6 + vec3(0., uT * 1.4, uT * .6)); vec4 m = modelViewMatrix * vec4(position * (1. + (n - .5) * .09), 1.); vN = normalMatrix * normalize(position + (n - .5) * .22); vVw = -m.xyz; gl_Position = projectionMatrix * m; }';
export const bahanBola = (E, warna) => E.mat(DERAU3 + /* glsl */`uniform vec3 c; uniform float tr; void main() {
  float ct = abs(dot(normalize(vN), normalize(vVw))), f = 1. - ct, rr = sqrt(max(0., 1. - ct * ct)); vec3 d = normalize(vP), p = d * 2.4; float s = uT * .9 + d.y * 2.2, cs = cos(s), sn = sin(s); p.xz = mat2(cs, -sn, sn, cs) * p.xz;
  float a = fbm3(p + vec3(0., -uT * 1.2, 0.)), b = fbm3(p * 2.3 + a * 1.7 - vec3(uT * .8, 0., uT * .5)), urat = pow(max(0., 1. - abs(b - .5) * 2.8), 16.);
  vec3 w = vec3(.016, .004, .036) + c * pow(a, 2.6) * .60 + mix(c, vec3(1.), .30) * urat * 1.1; w += c * pow(f, 2.4) * 1.5 + mix(c, vec3(1.), .8) * pow(f, 6.) * 3.4; w += vec3(1., .92, 1.) * exp(-rr * rr * 60.) * (3.4 + .6 * sin(uT * 37.)) + c * exp(-rr * rr * 12.) * .9; gl_FragColor = vec4(w * tr, 1.); }`, { c: { value: new THREE.Color(warna) }, tr: { value: 1 } }, { campur: THREE.NormalBlending, tulis: true, sisi: THREE.FrontSide, vert: GOYANG });
export const bahanHalo = (E, warna) => E.mat(DERAU3 + /* glsl */`uniform vec3 c; uniform float tr; void main() {
  vec2 q = vUv * 2. - 1.; float r = length(q), a = atan(q.y, q.x); if (r > 1.) discard; float x = max(r - .36, 0.), n = n31(vec3(cos(a) * 3.5, sin(a) * 3.5, uT * 1.8)), n2 = n31(vec3(cos(a) * 14., sin(a) * 14., uT * 3. + r * 2.));
  vec3 w = c * exp(-x * 8.) * (.22 + pow(n * .65 + n2 * .6, 2.6) * 2.2) * 1.5 + mix(c, vec3(1.), .75) * exp(-x * 46.) * .9; vec2 g = q + (vec2(n31(vec3(q * 15., uT * 9.)), n31(vec3(q * 15. + 40., uT * 9.))) - .5) * .10;
  float urat = pow(max(0., 1. - abs(n31(vec3(g * 3.6 + 7., uT * 4.)) * .62 + n31(vec3(g * 8.5, uT * 7.)) * .38 - .5) * 2.6), 20.); w += mix(c, vec3(1.), .55) * urat * pow(1. - r, 1.2) * 3. + mix(c, vec3(1.), .5) * exp(-abs(q.y) * 38.) * exp(-abs(q.x) * 2.8) * .55; gl_FragColor = vec4(w * tr * (1. - smoothstep(.72, 1., r)), 1.); }`, { c: { value: new THREE.Color(warna) }, tr: { value: 1 } });

// Kelopak sakura: lembaran kecil yang berguling. jenis 0 = terlempar lalu melayang turun, jenis 1 = mengitari pemain
export const VERT_KELOPAK = /* glsl */`
  attribute vec4 aP0, aV, aW, aC, aX; uniform float uT; varying vec2 vUv; varying vec4 vC; varying vec3 vI;
  void main() {
    float tt = uT - aP0.w, u = tt / aV.w; if (u < 0. || u >= 1.) { gl_Position = vec4(2., 2., 2., 1.); return; }
    vUv = uv * 2. - 1.; vC = aC; float sd = aW.w; vec3 p;
    if (aW.z > .5) { float a = aX.z + tt * aX.y, r = length(aV.xz) * (1. + .14 * sin(tt * 1.7 + sd * 9.)); p = aP0.xyz + vec3(cos(a) * r, aV.y + sin(tt * 1.3 + sd * 20.) * .22, sin(a) * r); }
    else { float e = exp(-aX.x * tt); p = aP0.xyz + aV.xyz * (1. - e) / max(aX.x, .001) - vec3(0., .5 * aX.y * tt * tt, 0.) + vec3(sin(tt * 2.3 + sd * 30.), 0., cos(tt * 1.9 + sd * 17.)) * aX.w * min(tt, 2.); }
    float g1 = sd * 6.28 + tt * (1.8 + sd * 3.), g2 = sd * 17. + tt * (1.3 + sd * 2.4); vec3 x = normalize(vec3(cos(g2), sin(g2) * .7, sin(g2) * .8)), y = normalize(cross(x, vec3(sin(g1), cos(g1), .35))), n = cross(x, y);
    vI = vec3(u, dot(n, normalize(cameraPosition - p)), sd); gl_Position = projectionMatrix * viewMatrix * vec4(p + (x * position.x + y * position.y) * mix(aW.x, aW.y, u), 1.); }`;
export const FRAG_KELOPAK = /* glsl */`
  varying vec2 vUv; varying vec4 vC; varying vec3 vI;
  void main() {
    float y = clamp(vUv.y * .5 + .5, .001, .999), x = abs(vUv.x), lebar = .80 * pow(max(sin(3.0 * pow(y, .72)), .001), .8); if (x > lebar || y > 1. - .20 * max(0., 1. - x / .20)) discard;
    vec3 c = mix(vC.rgb, vec3(1., .97, .98), smoothstep(.10, .95, y) * .60) * (.62 + .48 * abs(vI.y)); c += vec3(1., .72, .30) * pow(max(0., 1. - abs(vI.y)), 3.) * .30;
    gl_FragColor = vec4(c, vC.a * smoothstep(0., .06, vI.x) * (1. - smoothstep(.80, 1., vI.x)) * smoothstep(0., .10, lebar - x + .04)); }`;
