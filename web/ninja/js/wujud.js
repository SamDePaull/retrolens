// Wujud jurus ENAM SEGEL: bola tenaga di tangan, cap segel, sambaran petir, sabit angin, ombak, tinju batu, dan kembar bayangan.
import { V, tinggi, THREE } from 'jurus/permainan.js';
import { DERAU3 } from 'jurus/efek.js';

const rnd = (a, b) => a + Math.random() * (b - a);
const PRA = { transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor };

// Bidang yang selalu menghadap kamera. jenis 0..5 = unsur jurus, 6 = cap segel. Warna datar bertingkat dengan garis tepi tinta.
const FRAG = /* glsl */`
  varying vec2 vUv; uniform float uT, k, uA; uniform int jenis; uniform vec3 c;
  ${DERAU3}
  void main() {
    vec2 q = vUv * 2. - 1.; float r = length(q), a = atan(q.y, q.x); if (r > 1.) discard; vec3 w = vec3(0.); float al = 0.; vec3 tinta = vec3(.05, .06, .09);
    if (jenis == 0) { float n = n31(vec3(q * 2.6 + vec2(0., -uT * 4.2), uT * 1.3)) * .65 + n31(vec3(q * 6. + vec2(0., -uT * 7.), uT)) * .35; float f = 1. - length((q + vec2(0., .22)) * vec2(1.35 + max(q.y, 0.) * 1.0, 1.05)) + (n - .5) * .85; al = step(.08, f); w = mix(vec3(.42, .05, .01), vec3(1.25, .26, .03), step(.16, f)); w = mix(w, vec3(1.9, .72, .10), step(.36, f)); w = mix(w, vec3(2.8, 2.2, 1.1), step(.58, f)); }
    else if (jenis == 1) { float g = floor(uT * 22.); for (int i = 0; i < 4; i++) { float fi = float(i), n = n31(vec3(cos(a + fi) * 2.2, sin(a + fi) * 2.2, g * 3.7 + fi * 9.)), n2 = n31(vec3(cos(a) * 7., sin(a) * 7., g + fi * 5.)); float R = .26 + fi * .13 + (n - .5) * .55 + (n2 - .5) * .22; float d = abs(r - R); al = max(al, 1. - smoothstep(.035, .055, d)); w = max(w, mix(vec3(1.5, 1.0, .12), vec3(3.2, 3., 2.), 1. - smoothstep(.0, .022, d)) * (1. - smoothstep(.026, .036, d))); } float s = 1. - smoothstep(.13, .16, r); w = max(w, vec3(3.2, 3., 2.1) * s); al = max(al, 1. - smoothstep(.17, .19, r)); w += tinta * al * .4; }
    else if (jenis == 2) { float l = log(r + .05); float s = sin(a * 3. + l * 5.5 - uT * 13.) * .5 + .5, s2 = sin(a * 5. + l * 8. - uT * 19.) * .5 + .5; float pita = smoothstep(.10, .22, r) * (1. - smoothstep(.72, .96, r)); float m = step(.66, s * (.7 + .3 * pita)) * pita, m2 = step(.86, s2) * pita; al = max(step(.58, s) * pita * .85, m2); w = mix(vec3(.10, .42, .36), c * 1.1, step(.66, s)); w = mix(w, vec3(1.5, 1.7, 1.6), max(step(.90, s), m2)); al = max(al, 1. - smoothstep(.10, .13, r)); w = mix(w, vec3(1.7, 1.9, 1.8), 1. - smoothstep(.09, .11, r)); al *= step(.02, m + m2 + step(.58, s) + 1. - smoothstep(.10, .13, r)); }
    else if (jenis == 3) { float R = .60 + sin(a * 4. + uT * 6.) * .025 + sin(a * 7. - uT * 9.) * .02; float d = R - r; al = step(0., d); float y = q.y + sin(q.x * 5. + uT * 5.) * .07; w = mix(vec3(.04, .20, .46), vec3(.08, .42, .80), step(-.12, y)); w = mix(w, vec3(.30, .74, 1.0), step(.18, y + n31(vec3(q * 5., uT * 2.)) * .16)); w = mix(w, vec3(1.5, 1.7, 1.8), step(length((q - vec2(-.20, .28)) * vec2(1., 1.7)), .11)); w = mix(w, vec3(1.3, 1.6, 1.8), step(d, .045) * al); for (int i = 0; i < 6; i++) { float s = uT * (1.6 + float(i) * .22) + float(i) * 1.047; vec2 p = vec2(cos(s), sin(s) * .82) * (.80 + .05 * sin(uT * 4. + float(i))); float t = length(q - p); al = max(al, step(t, .075)); w = mix(w, vec3(.45, .85, 1.25), step(t, .075)); w = mix(w, vec3(1.7), step(length(q - p - vec2(-.02, .025)), .026)); } }
    else if (jenis == 4) { for (int i = 0; i < 8; i++) { float fi = float(i), s = uT * (.9 + mod(fi, 3.) * .5) + fi * .785, R = .40 + mod(fi * 3., 4.) * .13; vec2 p = q - vec2(cos(s), sin(s) * .9) * R; float t = s * 2.; p = mat2(cos(t), -sin(t), sin(t), cos(t)) * p; float b = .085 + mod(fi * 7., 5.) * .016, d = max(abs(p.x) * .9 + abs(p.y) * .55, abs(p.y)); al = max(al, step(d, b + .018)); float muka = step(d, b); vec3 bt = mix(vec3(.34, .22, .12), vec3(.86, .60, .34), step(0., p.y + p.x * .5)); w = mix(w, tinta, step(d, b + .018) * (1. - muka)); w = mix(w, bt, muka); } float s = exp(-r * r * 16.); w += vec3(1.6, .86, .28) * s; al = max(al, s * .9); }
    else if (jenis == 5) { float l = log(r + .06); float n = n31(vec3(cos(a + l * 2.2 - uT * 2.4) * 2.4, sin(a + l * 2.2 - uT * 2.4) * 2.4, uT * .8)); float f = 1. - r + (n - .5) * .9; al = smoothstep(.20, .26, f); w = mix(vec3(.36, .26, .72), vec3(.035, .03, .07), smoothstep(.26, .40, f)); w += vec3(.62, .46, 1.3) * smoothstep(.60, .64, sin(a * 2. + l * 6. - uT * 6.) * .5 + .5) * step(.36, f) * .42; }
    else { float cincin = max(1. - smoothstep(.018, .034, abs(r - .86)), 1. - smoothstep(.008, .020, abs(r - .74))); float gg = step(.72, fract(a * 3.8197)) * step(.74, r) * step(r, .86); al = max(cincin, gg) * (1. - k) * smoothstep(0., .1, k); w = c; }
    gl_FragColor = vec4(w * al * uA, al * uA); }`;
export function cakram(m, jenis, warna) {
  const mat = new THREE.ShaderMaterial({ uniforms: { uT: m.efek.u.uT, k: { value: 0 }, uA: { value: 1 }, jenis: { value: jenis }, c: { value: new THREE.Color(warna) } }, vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: FRAG, ...PRA });
  const o = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat); o.frustumCulled = false; o.renderOrder = 7; o.u = mat.uniforms; return o;
}

// Sambaran petir: pita bergerigi yang menghadap kamera, lengkap dengan cabangnya
export function kilatan(m, a, b, { lebar = 0.6, warna = '#ffd83a', lama = 0.34, cabang = 5, goyang = 0.16 } = {}) {
  const E = m.efek, pos = [], uv = [], idx = [], mata = m.kamera.position;
  const jalur = (p, q, g, n) => { let P = [p.clone(), q.clone()]; for (let l = 0; l < n; l++) { const Q = [P[0]]; for (let i = 1; i < P.length; i++) { const t = V().addVectors(P[i - 1], P[i]).multiplyScalar(0.5); t.x += rnd(-g, g); t.y += rnd(-g, g) * 0.35; t.z += rnd(-g, g); Q.push(t, P[i]); } P = Q; g *= 0.54; } return P; };
  const pita = (P, w0, w1) => { const o0 = pos.length / 3; P.forEach((p, i) => { const t = V().subVectors(P[Math.min(P.length - 1, i + 1)], P[Math.max(0, i - 1)]), s = t.cross(V().subVectors(mata, p)).normalize(), k = i / (P.length - 1), w = w0 + (w1 - w0) * k; for (const x of [-1, 1]) { pos.push(p.x + s.x * w * x, p.y + s.y * w * x, p.z + s.z * w * x); uv.push(x * 0.5 + 0.5, k); } if (i) { const o = o0 + i * 2; idx.push(o - 2, o - 1, o, o - 1, o + 1, o); } }); };
  const L = a.distanceTo(b), U = jalur(a, b, L * goyang, 6); pita(U, lebar * 1.15, lebar * 0.8);
  for (let i = 0; i < cabang; i++) { const s = U[Math.floor(rnd(0.12, 0.8) * U.length)], e = V().subVectors(b, a).multiplyScalar(rnd(0.12, 0.30)).add(s).add(V(rnd(-1, 1), rnd(-0.2, 0.3), rnd(-1, 1)).multiplyScalar(L * 0.17)); pita(jalur(s, e, L * 0.05, 4), lebar * 0.5, lebar * 0.06); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.sekali = true;
  const mt = new THREE.ShaderMaterial({ uniforms: { k: { value: 0 }, c: { value: new THREE.Color(warna) } }, vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: 'varying vec2 vUv; uniform float k; uniform vec3 c; void main() { float d = abs(vUv.x * 2. - 1.); float hidup = step(fract(k * 4.) , .78) * (1. - k * k); float inti = 1. - smoothstep(.20, .34, d), tubuh = 1. - smoothstep(.50, .62, d); float pendar = pow(1. - d, 2.) * .5; vec3 w = mix(c * 2.6, vec3(9., 8.6, 7.), inti); float al = max(tubuh, pendar) * hidup; gl_FragColor = vec4(w * al, al * tubuh); }', ...PRA });
  const o = new THREE.Mesh(g, mt); o.frustumCulled = false; o.renderOrder = 9; return E.putar(o, lama, k => { mt.uniforms.k.value = k; });
}

// Sabit angin: bilah melengkung setipis kertas dengan garis-garis kuas di belakangnya
export function sabit(m) {
  const mt = new THREE.ShaderMaterial({ uniforms: { uT: m.efek.u.uT, uA: { value: 1 } }, vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }', fragmentShader: `varying vec2 vUv; uniform float uT, uA; ${DERAU3}
    void main() { vec2 q = vUv * 2. - 1.; float x = abs(q.x); float dpn = .86 - x * x * 1.05, d = dpn - q.y; if (d < 0.) discard; float tb = .30 * (1. - x * x) + .015; float g = n31(vec3(q.x * 34., floor(uT * 18.), 2.)), g2 = n31(vec3(q.x * 11., uT * 6., 7.));
      float bilah = 1. - smoothstep(tb * .82, tb, d), tepi = 1. - smoothstep(.018, .034, d); float ekor = step(.52, g * .6 + g2 * .5) * exp(-(d - tb) * 2.6) * step(tb, d) * (1. - x); vec3 w = mix(vec3(.24, .78, .66), vec3(1.0, 1.5, 1.35), smoothstep(tb, 0., d)); w = mix(w, vec3(2.8), tepi); w = mix(w, vec3(.03, .20, .20), (1. - smoothstep(.0, .035, abs(d - tb))) * .8); w = mix(w, vec3(.90, 1.10, 1.02), step(tb, d));
      float al = max(bilah * .94, ekor * .46) * uA; gl_FragColor = vec4(w * al, al); }`, ...PRA });
  const o = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mt); o.frustumCulled = false; o.renderOrder = 8; o.u = mt.uniforms; return o;
}

// Ombak: dinding air dengan garis alur seperti cukilan kayu dan buih bergerigi di puncaknya
export function ombak(m) {
  const g = new THREE.PlaneGeometry(1, 1, 72, 26), mt = new THREE.ShaderMaterial({ uniforms: { uT: m.efek.u.uT, H: { value: 6 }, W: { value: 14 }, tr: { value: 0 }, uSurya: m.dunia.u.uSurya, uKabut: m.dunia.u.uKabut }, side: THREE.DoubleSide,
    vertexShader: DERAU3 + `uniform float uT, H, W, tr; varying vec2 vQ; varying vec3 vP; varying float vJ;
      void main() { float u = uv.x * 2. - 1., v = uv.y; float tp = 1. - pow(abs(u), 3.2), rk = n31(vec3(u * 3.2, uT * .9, 1.)); float h = H * tr * (.28 + .72 * tp) * (.74 + rk * .52); float y, z; if (v < .72) { float s = v / .72; y = h * sin(s * 1.5708); z = -h * 1.25 * pow(1. - s, 1.35); } else { float s = (v - .72) / .28; y = h * (1. - .34 * s * s); z = h * .62 * sin(s * 1.5708); }
        y += (n31(vec3(u * 9., v * 5. - uT * 2.6, 3.)) - .5) * h * .11 - .8 * (1. - tr); vec4 w = modelMatrix * vec4(u * W, y, z, 1.); vQ = vec2(u, v); vP = w.xyz; vec4 mv = viewMatrix * w; vJ = -mv.z; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: DERAU3 + `uniform float uT, W, H; uniform vec3 uSurya, uKabut; varying vec2 vQ; varying vec3 vP; varying float vJ;
      void main() { float u = vQ.x * W, v = vQ.y; vec3 n = normalize(cross(dFdx(vP), dFdy(vP))); float l = abs(dot(n, uSurya)); float g = n31(vec3(u * .55, v * 4. - uT * 1.5, 5.)), g2 = n31(vec3(u * 1.9, v * 9. - uT * 3., 9.)); float ujung = 1. - smoothstep(.0, .22, 1. - v) * 1.; if (v > .90 - .06 * sin(u * 2.1 + uT * 3.) && g2 < .36 + (v - .9) * 3.2) discard;
        float t = v + g * .22 + l * .10; vec3 c = mix(vec3(.02, .13, .33), vec3(.03, .29, .56), step(.34, t)); c = mix(c, vec3(.08, .50, .74), step(.62, t)); c = mix(c, vec3(.36, .78, .88), step(.86, t)); float alur = fract(v * 7.5 + g * 1.7 - uT * .9 + sin(u * .8) * .18); float garis = smoothstep(.0, .05, alur) * (1. - smoothstep(.13, .18, alur)); c = mix(c, vec3(.86, .95, .97), garis * (.30 + .60 * smoothstep(.15, .8, v)) * step(.30, g2)); float buih = step(.74 - g2 * .26 + .05 * sin(u * 1.7 + uT * 2.), v) + step(1. - .05 - g2 * .07, abs(vQ.x)) + step(v, .035 + g2 * .05); c = mix(c, vec3(.80, .87, .88), clamp(buih, 0., 1.)); c *= .86 + l * .34; c = mix(c, uKabut, 1. - exp(-vJ * vJ * .00003)); gl_FragColor = vec4(c, 1.); }` });
  const o = new THREE.Mesh(g, mt); o.frustumCulled = false; o.u = mt.uniforms; return o;
}

// Lidah api: tabung menyala dari telapak ke sasaran, melebar dan meliuk, warnanya datar bertingkat
export function lidah(m) {
  const g = new THREE.CylinderGeometry(1, 1, 1, 30, 56, true); g.translate(0, 0.5, 0); const mt = new THREE.ShaderMaterial({ uniforms: { uT: m.efek.u.uT, L: { value: 30 }, R: { value: 3 }, depan: { value: 0 }, ekor: { value: 0 } }, side: THREE.DoubleSide,
    vertexShader: DERAU3 + `uniform float uT, L, R, depan, ekor; varying float vS; varying vec3 vA; varying float vF;
      void main() { float v = mix(ekor, depan, uv.y); vS = v; float a = uv.x * 6.2832, lk = v * L; float r = mix(.05, R, pow(v, .85)) * (.55 + .95 * n31(vec3(cos(a) * 1.8, sin(a) * 1.8 + lk * .16 - uT * 6., 2.))); r *= smoothstep(0., .16, depan - v) * .85 + .15; vec2 o = vec2(sin(lk * .24 - uT * 14.), cos(lk * .19 - uT * 12.)) * R * .42 * v * (1. - v * .5);
        vec3 p = vec3(cos(a) * r + o.x, lk, sin(a) * r + o.y); vA = vec3(cos(a), sin(a), lk); vec4 mv = modelViewMatrix * vec4(p, 1.); vec3 n = normalMatrix * vec3(cos(a), 0., sin(a)); vF = abs(dot(normalize(n), normalize(-mv.xyz))); gl_Position = projectionMatrix * mv; }`,
    fragmentShader: DERAU3 + `uniform float uT, L, depan, ekor; varying float vS; varying vec3 vA; varying float vF;
      void main() { float sk = 1. / (.25 + vS * 1.2); float z = log(vA.z + 1.5) * 9.; float n = n31(vec3(vA.xy * 2.2, z * .55 - uT * 8.)) * .58 + n31(vec3(vA.xy * 5.5, z * 1.3 - uT * 14.)) * .42; float ujung = smoothstep(0., .22, depan - vS), pangkal = ekor > .001 ? smoothstep(0., .14, vS - ekor) : 1.;
        if (vF * 1.4 + (1. - n) * .62 < .58) discard; if (n > .30 + .62 * ujung * pangkal) discard;
        float p = vF * .72 + (1. - n) * .92 - vS * .10; vec3 c = mix(vec3(.62, .06, .01), vec3(1.5, .30, .03), step(.62, p)); c = mix(c, vec3(1.9, .74, .09), step(.80, p)); c = mix(c, vec3(2.2, 1.45, .38), step(.97, p)); c = mix(c, vec3(2.3, 2.1, 1.35), step(1.13, p)); gl_FragColor = vec4(c, 1.); }` });
  const o = new THREE.Mesh(g, mt); o.frustumCulled = false; o.u = mt.uniforms; return o;
}

// Batu kasar: kotak/kerucut yang titiknya digeser derau, muka datar, dengan retakan menyala samar
let _matBatu; const benih = (x, y, z) => { const s = Math.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453; return s - Math.floor(s); };
const matBatu = m => _matBatu || (_matBatu = (() => { const t = new THREE.MeshStandardMaterial({ color: '#94765a', roughness: 0.95, flatShading: true }); t.bersama = true; t.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vO;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvO = position;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vO;' + DERAU3).replace('#include <color_fragment>', 'float b1 = n31(vO * .9), b2 = n31(vO * 3.7); diffuseColor.rgb *= .62 + .34 * step(.45, b1) + .22 * b2; diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.30, .42, .16), step(.66, n31(vO * .55 + 9.)) * .55);').replace('#include <emissivemap_fragment>', 'float rt = abs(n31(vO * .55 + 4.) - .5); totalEmissiveRadiance += vec3(1.6, .60, .12) * (1. - smoothstep(.004, .016, rt)) * step(.5, n31(vO * .35 + 2.)) * .9;'); }; t.customProgramCacheKey = () => 'batu-ninja'; return t; })());
function kasar(g, k) { const n = g.index ? g.toNonIndexed() : g, P = n.attributes.position; for (let i = 0; i < P.count; i++) { const x = P.getX(i), y = P.getY(i), z = P.getZ(i), q = v => Math.round(v * 50); P.setXYZ(i, x + (benih(q(x), q(y), q(z)) - 0.5) * k, y + (benih(q(y), q(z), q(x)) - 0.5) * k, z + (benih(q(z), q(x), q(y)) - 0.5) * k); } n.computeVertexNormals(); return n; }
export function tinjuBatu(m) {
  const G = new THREE.Group(), mt = matBatu(m), T = (w, h, d, x, y, z, rx = 0, rz = 0, k = 0.42) => { const o = new THREE.Mesh(kasar(new THREE.BoxGeometry(w, h, d, 3, 3, 3), k), mt); o.position.set(x, y, z); o.rotation.set(rx, 0, rz); o.castShadow = true; o.geometry.sekali = true; G.add(o); };
  T(4.6, 9, 4.2, 0, 3.6, 0); T(5.4, 4, 4.8, 0, 8.4, 0); T(7.4, 5.0, 4.6, 0, 12.2, -0.5);                         // lengan, pergelangan, telapak
  for (let i = 0; i < 4; i++) { const x = -2.95 + i * 1.97, h = [0, 0.5, 0.3, -0.45][i]; T(1.52, 2.2, 4.6, x, 15.8 + h, 0.9, 0.12, 0, 0.26); T(1.50, 3.4, 1.7, x, 14.2 + h, 3.5, -0.08, 0, 0.26); T(1.42, 1.5, 1.4, x, 12.2 + h, 3.3, 0.2, 0, 0.22); }
  T(2.1, 1.9, 5.0, -4.0, 11.6, 1.6, 0, 0.3, 0.3); T(4.6, 1.7, 1.9, -1.5, 10.9, 4.3, 0, -0.16, 0.3); return G;    // jempol menyilang di depan
}
export function dudaBatu(m, h) { const g = kasar(new THREE.ConeGeometry(h * 0.36, h, 6, 4), h * 0.13); g.translate(0, h * 0.42, 0); g.sekali = true; const o = new THREE.Mesh(g, matBatu(m)); o.castShadow = true; return o; }

// Kembar bayangan: tiruan pendekar dari tinta, tepinya berpendar ungu
const gLengan = new THREE.CapsuleGeometry(0.062, 0.52, 4, 10), gKepal = new THREE.SphereGeometry(0.085, 12, 9);   // dipakai bersama semua kembaran
export function kembaran(m, badan) {
  const u = { uT: m.efek.u.uT, k: { value: 0 }, uSurya: m.dunia.u.uSurya }, mt = new THREE.ShaderMaterial({ uniforms: u, side: THREE.DoubleSide, vertexShader: 'varying vec3 vN, vW, vL; void main() { vL = position; vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; vN = normalize(mat3(modelMatrix) * normal); gl_Position = projectionMatrix * viewMatrix * w; }', fragmentShader: DERAU3 + 'varying vec3 vN, vW, vL; uniform float uT, k; uniform vec3 uSurya; void main() { float n = n31(vW * 5. + vec3(0., -uT * 1.4, 0.)) * .6 + n31(vW * 13.) * .4; if (n < k * 1.4 - .15) discard; vec3 v = normalize(cameraPosition - vW), nn = normalize(vN); if (dot(nn, v) < 0.) nn = -nn; float r = 1. - max(dot(nn, v), 0.); float s = max(dot(nn, uSurya), 0.); vec3 c = mix(vec3(.012, .012, .030), vec3(.040, .036, .085), step(.35, s)); c = mix(c, vec3(.50, .36, 1.10), smoothstep(.70, .80, r)); c += vec3(.7, .5, 1.6) * (1. - smoothstep(.0, .09, n - k * 1.4 + .15)) * step(.01, k); gl_FragColor = vec4(c, 1.); }' });
  const G = new THREE.Group(), B = badan.clone(true); B.position.set(0, 0, 0); B.rotation.set(0, 0, 0); B.visible = true; B.traverse(o => { if (o.isMesh) { o.material = mt; o.castShadow = true; o.visible = true; } }); G.add(B); G.lengan = [];
  for (const s of [-1, 1]) { const L = new THREE.Group(); L.position.set(s * 0.21, 1.40, -0.02); const a = new THREE.Mesh(gLengan, mt); a.position.y = -0.28; const t = new THREE.Mesh(gKepal, mt); t.position.y = -0.62; L.add(a, t); a.castShadow = t.castShadow = true; G.add(L); G.lengan.push(L); } G.u = u; G.mt = mt; return G;
}
export { V, tinggi, THREE, rnd };
