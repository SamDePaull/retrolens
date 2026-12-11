// Mecha raksasa: model (3 jenis + warna), rangka sendi yang mengikuti "kendali" (pose tubuh / keyboard / CPU),
// collider kinematik yang mendorong puing, deteksi pukulan & tendangan, jurus: SINAR, PERISAI, TINJU ROKET, ANGKAT & LEMPAR.
// Bingkai lokal mecha: +Y atas, +Z depan, +X = kiri mecha (jadi lengan KIRI ada di +X).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { ZONA } from './city.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const BAWAH = V(0, -1, 0), ATAS = V(0, 1, 0), DEPAN = V(0, 0, 1);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const SISI = ['L', 'R'];
const TANDA = { L: 1, R: -1 };
const nrm = (x, y, z) => V(x, y, z).normalize();

export const MODEL = {
  garuda: { nama: 'GARUDA', ket: 'Seimbang: kuat, gesit, dan tahan banting.', hp: 100, kuat: 1, laju: 1, energi: 1,
    d: { paha: 2.5, betis: 2.4, kaki: 0.45, pinggulX: 0.95, perut: 1.3, bahuX: 2.05, bahuY: 1.95, atas: 2.4, bawah: 2.25, kepalan: 0.62,
      dadaW: 3.3, dadaH: 2.5, dadaD: 1.9, kepala: 1.0 } },
  banteng: { nama: 'BANTENG', ket: 'Berat dan sangat kuat, tapi lambat.', hp: 140, kuat: 1.35, laju: 0.8, energi: 0.85,
    d: { paha: 2.35, betis: 2.3, kaki: 0.55, pinggulX: 1.2, perut: 1.15, bahuX: 2.55, bahuY: 2.0, atas: 2.4, bawah: 2.35, kepalan: 0.8,
      dadaW: 4.1, dadaH: 2.75, dadaD: 2.4, kepala: 0.95 } },
  kilat: { nama: 'KILAT', ket: 'Ringan dan gesit, energinya cepat penuh.', hp: 80, kuat: 0.85, laju: 1.3, energi: 1.45,
    d: { paha: 2.75, betis: 2.65, kaki: 0.4, pinggulX: 0.8, perut: 1.45, bahuX: 1.75, bahuY: 1.85, atas: 2.4, bawah: 2.2, kepalan: 0.52,
      dadaW: 2.7, dadaH: 2.3, dadaD: 1.6, kepala: 0.92 } },
};
export const URUTAN_MODEL = ['garuda', 'banteng', 'kilat'];

export const WARNA = [
  { nama: 'MERAH PUTIH', utama: 0xe23b33, kedua: 0xf1f1f1, aksen: 0xffcf33, glow: 0x7fe9ff },
  { nama: 'BIRU LANGIT', utama: 0x2f86e0, kedua: 0xf1f1f1, aksen: 0xff8a1f, glow: 0x9ff3ff },
  { nama: 'HIJAU HUTAN', utama: 0x2fa35a, kedua: 0x30353f, aksen: 0xffd23a, glow: 0xb6ff6a },
  { nama: 'UNGU EMAS', utama: 0x7b4fd6, kedua: 0xe9e2ff, aksen: 0xf5c542, glow: 0xff7ae0 },
  { nama: 'ORANYE BAJA', utama: 0xff8a1f, kedua: 0x4a5568, aksen: 0x2fd1ff, glow: 0xffe27a },
  { nama: 'HITAM MALAM', utama: 0x272a33, kedua: 0x5d6575, aksen: 0xff3b5c, glow: 0xff4060 },
];

// ------------------------------------------------------------------ pose lengan bawaan (bingkai dada; sx = +1 kiri, -1 kanan)
export const POSE = {
  jaga: sx => ({ atas: nrm(0.38 * sx, -0.62, 0.62), bawah: nrm(-0.28 * sx, 0.62, 0.72) }),
  tinju: sx => ({ atas: nrm(0.06 * sx, 0.06, 1), bawah: nrm(-0.04 * sx, 0.05, 1) }),
  tarik: sx => ({ atas: nrm(0.55 * sx, -0.55, -0.62), bawah: nrm(0.05 * sx, 0.3, 1) }),
  sinar: sx => ({ atas: nrm(-0.17 * sx, 0.03, 1), bawah: nrm(-0.2 * sx, 0.03, 1) }),
  perisai: sx => ({ atas: nrm(0.25 * sx, -0.12, 0.9), bawah: nrm(-0.95 * sx, sx > 0 ? 0.32 : 0.45, 0.25) }),
  ambil: sx => ({ atas: nrm(0.12 * sx, -0.6, 0.8), bawah: nrm(0, -0.55, 0.85) }),
  angkat: sx => ({ atas: nrm(0.3 * sx, 0.45, 0.55), bawah: nrm(0, 0.95, 0.25) }),
  ancang: sx => ({ atas: nrm(0.42 * sx, 0.55, -0.55), bawah: nrm(0, 0.9, -0.35) }),
  menang: sx => ({ atas: nrm(0.5 * sx, 0.85, 0.1), bawah: nrm(0.12 * sx, 1, 0.05) }),
  lemas: sx => ({ atas: nrm(0.15 * sx, -1, 0.05), bawah: nrm(0.05 * sx, -1, 0.2) }),
};

export function kendaliKosong() {
  return { ada: false, lengan: null, kaki: null, torso: { yaw: 0, pitch: 0, roll: 0 }, gerak: { x: 0, z: 0 },
    gestur: { sinar: false, perisai: false, roketL: false, roketR: false, isiL: 0, isiR: 0 }, genggam: { L: false, R: false },
    lepas: { L: false, R: false }, tangan: { L: null, R: null }, bantu: false };
}

// ------------------------------------------------------------------ geometri & material
function kotak(w, h, d, r = 0.18) { return new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.2, h / 2.2, d / 2.2)); }
function bahanMecha(w) {
  const std = (c, o = {}) => new THREE.MeshStandardMaterial(Object.assign({ color: c, roughness: 0.42, metalness: 0.35 }, o));
  return {
    utama: std(w.utama), kedua: std(w.kedua, { roughness: 0.5, metalness: 0.25 }), gelap: std(0x262b35, { roughness: 0.55, metalness: 0.6 }),
    aksen: std(w.aksen, { roughness: 0.35, metalness: 0.45 }),
    glow: new THREE.MeshStandardMaterial({ color: w.glow, emissive: w.glow, emissiveIntensity: 2.4, roughness: 0.3 }),
  };
}

// ------------------------------------------------------------------ shader perisai (sarang lebah + fresnel)
const PERISAI_VS = `varying vec3 vN; varying vec3 vP; varying vec2 vUv;
  void main(){ vUv = uv; vN = normalize(normalMatrix*normal); vec4 mv = modelViewMatrix*vec4(position,1.); vP = -mv.xyz; gl_Position = projectionMatrix*mv; }`;
const PERISAI_FS = `uniform vec3 uC; uniform float uT; uniform float uA; uniform float uHit; varying vec3 vN; varying vec3 vP; varying vec2 vUv;
  float hex(vec2 p){ p.x *= 1.1547; p.y += mod(floor(p.x), 2.0) * 0.5; p = abs(fract(p) - 0.5); return abs(max(p.x * 1.5 + p.y, p.y * 2.0) - 1.0); }
  void main(){ float f = pow(1.0 - abs(dot(normalize(vN), normalize(vP))), 2.0);
    float h = smoothstep(0.0, 0.09, hex(vUv * vec2(26.0, 9.0) + vec2(0.0, uT * 0.3)));
    float a = (0.1 + f * 0.75 + (1.0 - h) * 0.4 + uHit * 0.6) * uA;
    a *= 0.8 + 0.2 * sin(uT * 7.0 + vUv.y * 24.0);
    gl_FragColor = vec4(uC * (1.2 + uHit * 1.5), a); }`;

// ==================================================================================================
export class Mecha {
  constructor(app, o = {}) {
    this.app = app;
    this.jenis = o.jenis || 'garuda';
    this.def = MODEL[this.jenis];
    this.warna = typeof o.warna === 'number' ? WARNA[o.warna] : (o.warna || WARNA[0]);
    this.tim = o.tim || 0;
    this.nama = o.nama || this.def.nama;
    this.pos = (o.pos || V()).clone();
    this.yaw = o.yaw || 0;
    this.vel = V();
    this.hpMaks = this.def.hp; this.hp = this.hpMaks;
    this.energi = 100;
    this.t = 0; this.fase = 0; this.langkahT = 0;
    this.mati = false; this.tumbangT = 0;
    this.sinarAktif = false; this.perisaiAktif = false; this.perisaiT = 0;
    this.roket = { L: { keadaan: 'siap', cd: 0 }, R: { keadaan: 'siap', cd: 0 } };
    this.pegang = { L: null, R: null };
    this.jeda = new Map();
    this.lawan = null;
    this.kilatKena = 0;
    this.pukulanTerakhir = 0;
    this.statistik = { pukulan: 0, kena: 0 };
    this.pengali = 1;   // pengali kerusakan yang diberikan (CPU mudah < 1)
    this.mat = bahanMecha(this.warna);
    this.buatRangka();
    this.buatModel();
    this.buatJurus();
    this.buatCollider();
    this.rangka.root.position.copy(this.pos);
    this.rangka.root.rotation.y = this.yaw;
    this.perbaruiMatriks();
    this.prevPukul = {}; this.prevLokal = {}; this.kecP = {};
    for (const p of this.pemukul) this.prevPukul[p.id] = this.posPemukul(p, V());
  }

  get depan() { return V(Math.sin(this.yaw), 0, Math.cos(this.yaw)); }
  get kanan() { return V(-Math.cos(this.yaw), 0, Math.sin(this.yaw)); }

  // ---------------------------------------------------------------- rangka
  buatRangka() {
    const d = this.def.d;
    const J = (nama, p, induk) => { const o = new THREE.Object3D(); o.name = nama; o.position.copy(p); induk.add(o); return o; };
    const root = new THREE.Group();
    this.tinggiPinggul = 0.25 + d.paha + d.betis + d.kaki;
    const pinggul = J('pinggul', V(0, this.tinggiPinggul, 0), root);
    const perut = J('perut', V(0, 0.35, 0), pinggul);
    const dada = J('dada', V(0, d.perut, 0), perut);
    const kepala = J('kepala', V(0, d.dadaH + 0.05, 0.12), dada);
    const R = { root, pinggul, perut, dada, kepala, bahu: {}, siku: {}, tangan: {}, paha: {}, lutut: {}, telapak: {} };
    for (const s of SISI) {
      const sx = TANDA[s];
      R.bahu[s] = J('bahu' + s, V(sx * d.bahuX, d.bahuY, 0), dada);
      R.siku[s] = J('siku' + s, V(0, -d.atas, 0), R.bahu[s]);
      R.tangan[s] = J('tangan' + s, V(0, -d.bawah, 0), R.siku[s]);
      R.paha[s] = J('paha' + s, V(sx * d.pinggulX, -0.25, 0), pinggul);
      R.lutut[s] = J('lutut' + s, V(0, -d.paha, 0), R.paha[s]);
      R.telapak[s] = J('telapak' + s, V(0, -d.betis, 0), R.lutut[s]);
    }
    this.rangka = R;
    this.app.scene.add(root);
    // posisi awal: jaga
    for (const s of SISI) this.aturLengan(s, POSE.jaga(TANDA[s]), 1);
  }

  // ---------------------------------------------------------------- tampilan
  buatModel() {
    const R = this.rangka, d = this.def.d, M = this.mat, j = this.jenis;
    const tempel = (induk, geo, mat, p, rot) => {
      const m = new THREE.Mesh(geo, mat); m.position.copy(p); if (rot) m.rotation.set(...rot);
      m.castShadow = true; m.receiveShadow = true; induk.add(m); return m;
    };
    const tebal = j === 'banteng' ? 1.2 : j === 'kilat' ? 0.82 : 1;
    // panggul & perut
    tempel(R.pinggul, kotak(2.4 * tebal, 0.95, 1.6 * tebal), M.kedua, V(0, 0, 0));
    tempel(R.pinggul, kotak(0.9, 0.9, 0.3, 0.1), M.utama, V(0, -0.2, 0.85 * tebal), [0.25, 0, 0]);
    for (const sx of [1, -1]) tempel(R.pinggul, kotak(0.75, 1.1, 0.25, 0.1), M.utama, V(sx * 0.95 * tebal, -0.35, 0.72 * tebal), [0.2, 0, sx * 0.12]);
    tempel(R.perut, kotak(1.6 * tebal, d.perut + 0.3, 1.25 * tebal), M.gelap, V(0, d.perut / 2, 0));
    // dada
    tempel(R.dada, kotak(d.dadaW, d.dadaH, d.dadaD, 0.35), M.utama, V(0, d.dadaH / 2, 0));
    tempel(R.dada, kotak(d.dadaW * 0.7, d.dadaH * 0.5, 0.3, 0.12), M.kedua, V(0, d.dadaH * 0.5, d.dadaD / 2), [0, 0, 0]);
    const inti = tempel(R.dada, new THREE.CylinderGeometry(0.42, 0.42, 0.25, 24), M.glow, V(0, d.dadaH * 0.52, d.dadaD / 2 + 0.17), [Math.PI / 2, 0, 0]);
    this.inti = inti;
    for (const sx of [1, -1]) tempel(R.dada, kotak(0.25, d.dadaH * 0.55, 0.2, 0.08), M.aksen, V(sx * d.dadaW * 0.28, d.dadaH * 0.55, d.dadaD / 2 + 0.12), [0, 0, sx * 0.5]);
    // ransel pendorong
    for (const sx of [1, -1]) {
      tempel(R.dada, new THREE.CylinderGeometry(0.42 * tebal, 0.5 * tebal, 1.8, 14), M.kedua, V(sx * 0.75, d.dadaH * 0.5, -d.dadaD / 2 - 0.35));
      tempel(R.dada, new THREE.ConeGeometry(0.36 * tebal, 0.4, 14), M.glow, V(sx * 0.75, d.dadaH * 0.5 - 1.05, -d.dadaD / 2 - 0.35), [Math.PI, 0, 0]);
    }
    if (j === 'kilat') for (const sx of [1, -1]) {   // sayap tipis
      tempel(R.dada, kotak(2.6, 0.12, 0.9, 0.05), M.aksen, V(sx * 1.6, d.dadaH * 0.75, -d.dadaD / 2 - 0.3), [0, sx * 0.35, sx * 0.55]);
      tempel(R.dada, kotak(2.3, 0.06, 0.12, 0.03), M.glow, V(sx * 1.6, d.dadaH * 0.75 - 0.1, -d.dadaD / 2 - 0.05), [0, sx * 0.35, sx * 0.55]);
    }
    // kepala
    const kp = d.kepala;
    tempel(R.kepala, kotak(1.3 * kp, 1.15 * kp, 1.35 * kp, 0.3), M.kedua, V(0, 0.55 * kp, 0));
    if (j === 'kilat') { for (const sx of [1, -1]) tempel(R.kepala, kotak(0.32, 0.16, 0.08, 0.04), M.glow, V(sx * 0.3 * kp, 0.62 * kp, 0.68 * kp)); }
    else tempel(R.kepala, kotak(1.05 * kp, 0.26, 0.1, 0.05), M.glow, V(0, 0.62 * kp, 0.68 * kp));
    tempel(R.kepala, kotak(0.8 * kp, 0.35, 0.3, 0.1), M.utama, V(0, 0.15, 0.6 * kp));
    if (j === 'garuda') for (const sx of [1, -1]) tempel(R.kepala, kotak(0.14, 0.95, 0.12, 0.05), M.aksen, V(sx * 0.28, 1.25 * kp, 0.55 * kp), [0, 0, sx * -0.65]);
    if (j === 'banteng') for (const sx of [1, -1]) {
      const tanduk = tempel(R.kepala, new THREE.ConeGeometry(0.22, 1.3, 10), M.aksen, V(sx * 0.85, 1.1, 0.1), [0, 0, sx * -1.05]);
      tanduk.scale.set(1, 1, 1);
    }
    if (j === 'kilat') {
      tempel(R.kepala, new THREE.CylinderGeometry(0.04, 0.07, 1.6, 6), M.gelap, V(0.35, 1.6, -0.2), [0, 0, -0.2]);
      tempel(R.kepala, new THREE.SphereGeometry(0.12, 10, 8), M.glow, V(0.5, 2.38, -0.2));
      for (const sx of [1, -1]) tempel(R.kepala, kotak(0.1, 0.7, 0.5, 0.04), M.aksen, V(sx * 0.7, 0.85, -0.05), [0.3, 0, sx * -0.4]);
    }
    // lengan
    for (const s of SISI) {
      const sx = TANDA[s];
      const bahuPad = j === 'banteng' ? kotak(1.9, 1.5, 1.9, 0.4) : j === 'kilat' ? kotak(1.1, 0.9, 1.2, 0.3) : kotak(1.55, 1.25, 1.65, 0.38);
      tempel(R.bahu[s], bahuPad, M.utama, V(sx * 0.4, 0.2, 0));
      if (j === 'banteng') for (const k of [-0.5, 0.5]) tempel(R.bahu[s], new THREE.ConeGeometry(0.2, 0.7, 8), M.aksen, V(sx * 0.6, 1.1, k));
      tempel(R.bahu[s], new THREE.SphereGeometry(0.62, 14, 10), M.gelap, V(0, 0, 0));
      tempel(R.bahu[s], kotak(0.95 * tebal, d.atas * 0.78, 0.95 * tebal), M.kedua, V(0, -d.atas / 2, 0));
      tempel(R.siku[s], new THREE.SphereGeometry(0.56 * tebal, 14, 10), M.gelap, V(0, 0, 0));
      // lengan bawah + kepalan ada dalam satu grup supaya bisa lepas (tinju roket)
      const g = new THREE.Group(); R.siku[s].add(g);
      tempel(g, kotak(1.2 * tebal, d.bawah * 0.86, 1.2 * tebal, 0.3), M.utama, V(0, -d.bawah / 2, 0));
      tempel(g, kotak(0.18, d.bawah * 0.6, 0.5, 0.06), M.aksen, V(sx * 0.62 * tebal, -d.bawah / 2, 0));
      const kepal = kotak(d.kepalan * 1.8, d.kepalan * 1.6, d.kepalan * 1.8, 0.22);
      tempel(g, kepal, M.kedua, V(0, -d.bawah - d.kepalan * 0.7, 0));
      tempel(g, kotak(d.kepalan * 1.85, 0.25, 0.4, 0.08), M.gelap, V(0, -d.bawah - d.kepalan * 1.3, 0.3));
      R['lenganBawah' + s] = g;
    }
    // kaki
    for (const s of SISI) {
      const sx = TANDA[s];
      tempel(R.paha[s], new THREE.SphereGeometry(0.6 * tebal, 14, 10), M.gelap, V(0, 0, 0));
      tempel(R.paha[s], kotak(1.1 * tebal, d.paha * 0.85, 1.2 * tebal, 0.3), M.kedua, V(0, -d.paha / 2, 0));
      tempel(R.lutut[s], new THREE.SphereGeometry(0.6 * tebal, 14, 10), M.gelap, V(0, 0, 0));
      tempel(R.lutut[s], kotak(0.9 * tebal, 0.9, 0.4, 0.15), M.utama, V(0, 0.05, 0.55 * tebal), [-0.2, 0, 0]);
      tempel(R.lutut[s], kotak(1.35 * tebal, d.betis * 0.9, 1.45 * tebal, 0.35), M.utama, V(0, -d.betis / 2, 0));
      tempel(R.lutut[s], kotak(0.2, d.betis * 0.5, 0.5, 0.06), M.aksen, V(sx * 0.7 * tebal, -d.betis / 2, 0.1));
      tempel(R.telapak[s], kotak(1.35 * tebal, d.kaki + 0.35, 2.4 * tebal, 0.25), M.kedua, V(0, -d.kaki / 2 - 0.1, 0.38));
      tempel(R.telapak[s], kotak(1.2 * tebal, 0.2, 0.5, 0.08), M.gelap, V(0, -d.kaki - 0.15, 1.45 * tebal));
    }
  }

  buatJurus() {
    const sc = this.app.scene;
    // sinar
    const glow = new THREE.Color(this.warna.glow);
    this.sinar = new THREE.Group();
    const inti = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 1, 12, 1, true), new THREE.MeshBasicMaterial({ color: new THREE.Color(3.2, 3.2, 3.2), fog: false }));
    const luar = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, 1, 16, 1, true), new THREE.MeshBasicMaterial({ color: glow.clone().multiplyScalar(2.2),
      transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
    inti.position.y = 0.5; luar.position.y = 0.5;
    this.sinar.add(inti, luar);
    this.sinarLuar = luar;
    this.sinar.visible = false;
    sc.add(this.sinar);
    this.sinarPanjang = 0;
    // perisai
    this.uPerisai = { uC: { value: glow.clone() }, uT: { value: 0 }, uA: { value: 0 }, uHit: { value: 0 } };
    const geo = new THREE.SphereGeometry(5.8, 40, 20, 0, Math.PI * 2, 0, Math.PI * 0.42);
    geo.rotateX(Math.PI / 2);
    this.perisai = new THREE.Mesh(geo, new THREE.ShaderMaterial({ vertexShader: PERISAI_VS, fragmentShader: PERISAI_FS, uniforms: this.uPerisai,
      transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, side: THREE.DoubleSide, fog: false }));
    this.perisai.position.set(0, this.tinggiPinggul + this.def.d.perut + 1.2, 1.0);
    this.perisai.visible = false;
    this.perisai.renderOrder = 7;
    this.rangka.root.add(this.perisai);
  }

  // ---------------------------------------------------------------- collider kinematik (mendorong puing & mobil)
  buatCollider() {
    const { R: RA, world } = this.app, d = this.def.d, R = this.rangka;
    this.segmen = [];
    const seg = (j, bentuk, off, bagian, panjang = 0, r = 0) => {
      const body = world.createRigidBody(RA.RigidBodyDesc.kinematicPositionBased());
      const col = world.createCollider(bentuk.setTranslation(off.x, off.y, off.z).setFriction(0.6), body);
      this.app.info.set(col.handle, { jenis: 'mecha', m: this, bagian });
      this.segmen.push({ j, body, col, off, bagian, panjang, r, a: V(), b: V() });
    };
    seg(R.dada, RA.ColliderDesc.cuboid(d.dadaW / 2, d.dadaH / 2, d.dadaD / 2), V(0, d.dadaH / 2, 0), 'badan', d.dadaH, d.dadaW * 0.45);
    seg(R.pinggul, RA.ColliderDesc.cuboid(1.2, 0.6, 0.8), V(0, 0, 0), 'badan', 1.2, 1.2);
    seg(R.kepala, RA.ColliderDesc.ball(0.75), V(0, 0.6, 0), 'kepala', 0, 0.8);
    for (const s of SISI) {
      seg(R.bahu[s], RA.ColliderDesc.capsule(d.atas / 2 - 0.45, 0.55), V(0, -d.atas / 2, 0), 'lengan', d.atas, 0.6);
      seg(R.siku[s], RA.ColliderDesc.capsule(d.bawah / 2 - 0.45, 0.62), V(0, -d.bawah / 2, 0), 'tangkis' + s, d.bawah, 0.65);
      seg(R.tangan[s], RA.ColliderDesc.ball(d.kepalan + 0.15), V(0, -d.kepalan * 0.7, 0), 'kepalan' + s, 0, d.kepalan + 0.15);
      seg(R.paha[s], RA.ColliderDesc.capsule(d.paha / 2 - 0.5, 0.6), V(0, -d.paha / 2, 0), 'kaki', d.paha, 0.62);
      seg(R.lutut[s], RA.ColliderDesc.capsule(d.betis / 2 - 0.5, 0.68), V(0, -d.betis / 2, 0), 'kaki', d.betis, 0.7);
      seg(R.telapak[s], RA.ColliderDesc.cuboid(0.68, 0.35, 1.2), V(0, -d.kaki / 2 - 0.1, 0.38), 'telapak', 0, 0.9);
    }
    // pemukul: kepalan (selalu) + telapak (saat kaki terlacak / menendang)
    this.pemukul = [];
    for (const s of SISI) {
      this.pemukul.push({ id: 'k' + s, s, j: R.tangan[s], off: V(0, -d.kepalan * 0.7, 0), r: d.kepalan + 0.2, jenis: 'tinju' });
      this.pemukul.push({ id: 't' + s, s, j: R.telapak[s], off: V(0, -0.2, 0.9), r: 0.95, jenis: 'tendang' });
    }
  }

  posPemukul(p, out) { return p.j.localToWorld(out.copy(p.off)); }

  // ---------------------------------------------------------------- sendi
  aturLengan(s, A, a) {
    const R = this.rangka, sx = TANDA[s];
    const atas = A.atas.clone(), bawah = A.bawah.clone();
    // jangan menembus badan: lengan yang menyilang ke dalam harus berada di depan dada
    if (sx * atas.x < -0.05 && atas.z < 0.4) { atas.z = Math.max(atas.z, 0.4); atas.normalize(); }
    const qA = new THREE.Quaternion().setFromUnitVectors(BAWAH, atas);
    const lokal = bawah.applyQuaternion(qA.clone().invert());
    const qB = new THREE.Quaternion().setFromUnitVectors(BAWAH, lokal.normalize());
    R.bahu[s].quaternion.slerp(qA, a);
    R.siku[s].quaternion.slerp(qB, a);
  }

  aturKaki(s, A, a) {
    const R = this.rangka;
    const qA = new THREE.Quaternion().setFromUnitVectors(BAWAH, A.atas.clone().normalize());
    const lokal = A.bawah.clone().applyQuaternion(qA.clone().invert()).normalize();
    const qB = new THREE.Quaternion().setFromUnitVectors(BAWAH, lokal);
    R.paha[s].quaternion.slerp(qA, a);
    R.lutut[s].quaternion.slerp(qB, a);
    R.telapak[s].quaternion.slerp(qA.clone().multiply(qB).invert(), a);
  }

  perbaruiMatriks() {
    this.rangka.root.updateMatrixWorld(true);
    const p = V(), q = new THREE.Quaternion(), arah = V();
    for (const sg of this.segmen) {
      sg.j.getWorldPosition(p); sg.j.getWorldQuaternion(q);
      sg.body.setNextKinematicTranslation({ x: p.x, y: p.y, z: p.z });
      sg.body.setNextKinematicRotation({ x: q.x, y: q.y, z: q.z, w: q.w });
      // ruas untuk uji tabrakan manual (proyektil, pukulan lawan)
      const pusat = sg.j.localToWorld(V().copy(sg.off));
      if (sg.bagian === 'badan') { arah.copy(ATAS).applyQuaternion(q); sg.a.copy(pusat).addScaledVector(arah, -sg.panjang * 0.4); sg.b.copy(pusat).addScaledVector(arah, sg.panjang * 0.4); }
      else if (sg.panjang > 0) { arah.copy(BAWAH).applyQuaternion(q); sg.a.copy(pusat).addScaledVector(arah, -sg.panjang * 0.4); sg.b.copy(pusat).addScaledVector(arah, sg.panjang * 0.4); }
      else { sg.a.copy(pusat); sg.b.copy(pusat); }
    }
  }

  pusatDada(out = V()) { return this.rangka.dada.localToWorld(out.set(0, this.def.d.dadaH * 0.5, 0)); }

  // jarak titik ke ruas badan terdekat → { d, sg }
  jarakBadan(p, kecuali = null) {
    let best = null, bd = 1e9;
    const ab = V(), ap = V(), c = V();
    for (const sg of this.segmen) {
      if (kecuali && kecuali(sg)) continue;
      ab.subVectors(sg.b, sg.a); ap.subVectors(p, sg.a);
      const L2 = ab.lengthSq();
      const t = L2 > 1e-6 ? clamp(ap.dot(ab) / L2, 0, 1) : 0;
      c.copy(sg.a).addScaledVector(ab, t);
      const dd = c.distanceTo(p) - sg.r;
      if (dd < bd) { bd = dd; best = sg; }
    }
    return { d: bd, sg: best };
  }

  dalamPerisai(p) {
    if (!this.perisaiAktif) return false;
    const c = this.perisai.getWorldPosition(V());
    const rel = V().subVectors(p, c);
    return rel.length() < 7.5 && rel.dot(this.depan) > -1.0;
  }

  // ---------------------------------------------------------------- langkah fisika
  langkah(dt, k) {
    this.t += dt;
    const R = this.rangka, d = this.def.d, app = this.app;
    if (!k) k = kendaliKosong();
    this.kilatKena = Math.max(0, this.kilatKena - dt * 3);
    if (this.mati) { this.langkahTumbang(dt); this.perbaruiMatriks(); return; }

    // ---- gerak
    const laju = 7.5 * this.def.laju;
    const tv = V();
    if (app.mode === 'versus') {
      tv.x = -k.gerak.x * laju;                      // geser kanan di layar = -X dunia (kamera menghadap +Z)
      tv.addScaledVector(this.depan, k.gerak.z * laju);
    } else {
      // kampanye: gerak mengikuti layar (kamera di belakang menghadap +Z), badan otomatis menghadap musuh terdekat
      tv.x = -k.gerak.x * laju; tv.z = k.gerak.z * laju;
      if (app.mode === 'kampanye') {
        const h = app.sasaranHadap ? app.sasaranHadap(this) : null;
        const ingin = h ? Math.atan2(h.x - this.pos.x, h.z - this.pos.z) : 0;
        let d = ingin - this.yaw;
        while (d > Math.PI) d -= Math.PI * 2; while (d < -Math.PI) d += Math.PI * 2;
        this.yaw += clamp(d, -dt * 2.4, dt * 2.4);
      }
    }
    if (this.sinarAktif) tv.multiplyScalar(0.35);
    this.vel.lerp(tv, 1 - Math.exp(-dt * 6));
    this.pos.addScaledVector(this.vel, dt);
    if (app.mode === 'versus') {
      this.pos.x = clamp(this.pos.x, -24, 24); this.pos.z = 0;
      if (this.lawan && !this.lawan.mati) {
        const dx = this.pos.x - this.lawan.pos.x, min = 6.2;
        if (Math.abs(dx) < min) this.pos.x = this.lawan.pos.x + Math.sign(dx || (this.tim ? 1 : -1)) * min;
        this.yaw = this.lawan.pos.x > this.pos.x ? Math.PI / 2 : -Math.PI / 2;
      }
    } else {
      this.pos.x = clamp(this.pos.x, ZONA.x0, ZONA.x1); this.pos.z = clamp(this.pos.z, ZONA.z0, ZONA.z1);
      if (app.kota) app.kota.blokir(this.pos, 2.4);
    }
    R.root.position.copy(this.pos);
    R.root.rotation.y += (this.yaw - R.root.rotation.y) * Math.min(1, dt * 8);
    const kec = Math.hypot(this.vel.x, this.vel.z);

    // ---- badan atas
    const aL = 1 - Math.exp(-dt * 18), aT = 1 - Math.exp(-dt * 9);
    const tor = k.torso || { yaw: 0, pitch: 0, roll: 0 };
    const qT = new THREE.Quaternion().setFromEuler(new THREE.Euler(clamp(tor.pitch, -0.45, 0.5), clamp(tor.yaw, -0.6, 0.6), clamp(tor.roll, -0.35, 0.35), 'YXZ'));
    R.dada.quaternion.slerp(qT, aT);
    for (const s of SISI) {
      const sx = TANDA[s];
      let A = k.lengan && k.lengan[s] ? k.lengan[s] : POSE.jaga(sx);
      if (this.pegang[s] && !(k.lengan && k.lengan[s])) A = POSE.angkat(sx);
      this.aturLengan(s, A, aL);
    }
    // kepala melihat musuh terdekat
    const lihat = app.sasaranLihat ? app.sasaranLihat(this) : null;
    const qK = new THREE.Quaternion();
    if (lihat) {
      const lok = R.dada.worldToLocal(lihat.clone());
      const yawK = clamp(Math.atan2(lok.x, lok.z), -0.8, 0.8), pitchK = clamp(-Math.atan2(lok.y - d.dadaH, Math.hypot(lok.x, lok.z)), -0.4, 0.35);
      qK.setFromEuler(new THREE.Euler(pitchK, yawK, 0, 'YXZ'));
    }
    R.kepala.quaternion.slerp(qK, 1 - Math.exp(-dt * 5));

    // ---- kaki: terlacak atau prosedural
    if (k.kaki) {
      for (const s of SISI) this.aturKaki(s, k.kaki[s], aL);
      let turun = 0;
      for (const s of SISI) { const A = k.kaki[s]; turun = Math.max(turun, -(A.atas.y * d.paha + A.bawah.y * d.betis)); }
      const ty = 0.25 + clamp(turun, d.paha + d.betis - 1.8, d.paha + d.betis) + d.kaki;
      R.pinggul.position.y += (ty - R.pinggul.position.y) * aT;
    } else {
      const amp = Math.min(1, kec / 5);
      this.fase += dt * (kec / 2.6) * Math.PI;
      const lok = V(this.vel.x, 0, this.vel.z).applyAxisAngle(ATAS, -R.root.rotation.y);
      const arah = lok.lengthSq() > 0.01 ? lok.normalize() : V(0, 0, 1);
      const sumbu = V(-arah.z, 0, arah.x);
      for (const s of SISI) {
        const ph = this.fase + (s === 'L' ? 0 : Math.PI);
        const ayun = Math.sin(ph) * 0.5 * amp;
        const tekuk = 0.12 + Math.max(0, Math.cos(ph)) * 0.85 * amp;
        const qA = new THREE.Quaternion().setFromAxisAngle(sumbu, ayun).multiply(new THREE.Quaternion().setFromAxisAngle(V(1, 0, 0), -tekuk * 0.35));
        const qB = new THREE.Quaternion().setFromAxisAngle(V(1, 0, 0), tekuk);
        R.paha[s].quaternion.slerp(qA, aL); R.lutut[s].quaternion.slerp(qB, aL);
        R.telapak[s].quaternion.slerp(qA.clone().multiply(qB).invert(), aL);
      }
      const ty = this.tinggiPinggul - 0.1 - Math.abs(Math.cos(this.fase)) * 0.18 * amp - 0.05 * Math.sin(this.t * 1.6);
      R.pinggul.position.y += (ty - R.pinggul.position.y) * aT;
      // langkah kaki: debu + getar + pohon roboh
      const langkahKe = Math.floor(this.fase / Math.PI);
      if (amp > 0.25 && langkahKe !== this.langkahT) {
        this.langkahT = langkahKe;
        const s = langkahKe % 2 ? 'R' : 'L';
        const p = R.telapak[s].getWorldPosition(V());
        app.fx.debu(p, 5, 0.8);
        app.suara?.main('langkah');
        app.guncang?.(0.12, this);
        app.kota?.robohkan(p, 2.6, this.vel.clone().normalize());
        app.pasukan?.injak(p, 2.2, this);
      }
    }
    R.perut.quaternion.slerp(new THREE.Quaternion().setFromAxisAngle(ATAS, Math.sin(this.t * 1.6) * 0.02), aT);

    this.perbaruiMatriks();
    this.pukulan(dt, k);
    this.jurus(dt, k);
    this.pegangan(dt, k);
    if (this.inti) this.mat.glow.emissiveIntensity = 2.4 + Math.sin(this.t * 4) * 0.4 + (this.sinarAktif ? 2 : 0);
    // kilat merah saat kena
    const kk = this.kilatKena;
    for (const m of [this.mat.utama, this.mat.kedua]) { m.emissive.setRGB(kk, kk * 0.15, kk * 0.1); m.emissiveIntensity = kk > 0 ? 1.4 : 0; }
  }

  // ---------------------------------------------------------------- pukulan & tendangan
  pukulan(dt, k) {
    const app = this.app, RA = app.R, p = V(), v = V();
    const rotY = this.rangka.root.rotation.y, lok = V();
    for (const pm of this.pemukul) {
      this.posPemukul(pm, p);
      this.prevPukul[pm.id].copy(p);
      // kecepatan kepalan relatif terhadap badan (jalan, terdorong, atau berputar bukan pukulan)
      lok.copy(p).sub(this.pos).applyAxisAngle(ATAS, -rotY);
      const prevL = this.prevLokal[pm.id] || (this.prevLokal[pm.id] = lok.clone());
      v.subVectors(lok, prevL).divideScalar(dt).applyAxisAngle(ATAS, rotY);
      prevL.copy(lok);
      this.kecP[pm.id] = v.length();
      if (pm.jenis === 'tinju' && this.roket[pm.s].keadaan !== 'siap' && this.roket[pm.s].keadaan !== 'isi') continue;
      if (pm.jenis === 'tendang' && !k.kaki) continue;
      if (this.pegang[pm.s] && pm.jenis === 'tinju') continue;
      const kec = v.length();
      const ambang = pm.jenis === 'tinju' ? 8 : 7;
      if (kec < ambang) continue;
      const kuat = clamp((kec - ambang) / 20, 0.15, 1) * this.def.kuat * (pm.jenis === 'tendang' ? 1.25 : 1);
      let kena = 0;
      if (app.pasukan) kena += app.pasukan.pukul(p, pm.r * 1.25, v, kuat, this, pm.id);
      // kota & benda: balok, mobil, puing
      // kumpulkan dulu (dunia fisika tidak boleh diubah di dalam callback kueri), lalu proses
      const kenaBenda = [];
      app.world.intersectionsWithShape({ x: p.x, y: p.y, z: p.z }, { x: 0, y: 0, z: 0, w: 1 }, new RA.Ball(pm.r * 1.1), (col) => {
        const info = app.info.get(col.handle);
        if (info && info.jenis !== 'mecha' && info.jenis !== 'tanah') kenaBenda.push({ info, col });
        return true;
      });
      for (const { info, col } of kenaBenda) {
        const kunci = info.jenis + (info.i ?? '');
        if ((this.jeda.get(kunci) || 0) > this.t) continue;
        this.jeda.set(kunci, this.t + 0.3);
        if (info.jenis === 'balok') { if (app.kota.pukulBalok(info.i, v, kuat)) kena++; }
        else {
          const body = col.parent();
          if (body && body.isDynamic()) {
            const m = body.mass();
            body.applyImpulse({ x: v.x * m * 0.6 * kuat, y: (v.y * 0.6 + 6) * m * kuat, z: v.z * m * 0.6 * kuat }, true);
            body.applyTorqueImpulse({ x: (Math.random() - 0.5) * m * 4, y: (Math.random() - 0.5) * m * 4, z: (Math.random() - 0.5) * m * 4 }, true);
            app.lemparan?.(body, this, 0.7 * kuat);
            kena++;
          }
        }
      }
      // lawan (versus)
      if (this.lawan && !this.lawan.mati && (this.jeda.get('lawan' + pm.id) || 0) <= this.t) {
        const L = this.lawan;
        const h = L.jarakBadan(p);
        if (h.d < pm.r) {
          this.jeda.set('lawan' + pm.id, this.t + 0.35);
          const tangkis = h.sg.bagian.startsWith('tangkis') || h.sg.bagian.startsWith('kepalan');
          const dmg = (4 + 11 * kuat) * (tangkis ? 0.2 : 1);
          const hasil = L.kena(dmg, p, tangkis ? 'tangkis' : 'tinju', this);
          if (hasil) { kena++; L.dorongan(v.clone().setY(0).normalize().multiplyScalar(tangkis ? 3 : 7 * kuat)); }
          app.efekPukul?.(p, kuat, tangkis || hasil === 'perisai' ? 'tangkis' : 'kena');
        }
      }
      // tinju ke tanah = gelombang kejut kecil
      if (pm.jenis === 'tinju' && p.y < 0.9 && v.y < -8 && (this.jeda.get('tanah' + pm.id) || 0) <= this.t) {
        this.jeda.set('tanah' + pm.id, this.t + 0.6);
        app.fx.cincin(p, 9, 0xfff0c0, 0.5);
        app.fx.debu(p, 14, 1.4);
        app.pasukan?.gelombang(p, 8, 6 * kuat, this);
        app.kota?.robohkan(p, 6, null);
        app.guncang?.(0.5, this);
        app.suara?.main('hentak');
        kena++;
      }
      if (kena) {
        this.statistik.pukulan += kena;
        this.energi = Math.min(100, this.energi + 2 * kena);
        if (!this.lawan) app.efekPukul?.(p, kuat, 'kena');
      }
    }
  }

  kecPemukul(pm) { return this.kecP[pm.id] || 0; }

  dorongan(v) { this.vel.add(v); }

  // ---------------------------------------------------------------- jurus
  jurus(dt, k) {
    const app = this.app, R = this.rangka, g = k.gestur || {};
    // energi
    const pakai = this.sinarAktif || this.perisaiAktif;
    if (!pakai) this.energi = Math.min(100, this.energi + 9 * this.def.energi * dt);
    // ---- SINAR
    const mauSinar = !!g.sinar && this.roket.L.keadaan === 'siap' && this.roket.R.keadaan === 'siap' && !this.pegang.L && !this.pegang.R;
    const bisaSinar = this.energi > (this.sinarAktif ? 0.5 : 12);
    if (mauSinar && bisaSinar) {
      if (!this.sinarAktif) app.suara?.main('sinarMulai');
      this.sinarAktif = true;
      this.energi -= 26 * dt / this.def.energi ** 0.3;
      const pL = R.tangan.L.localToWorld(V(0, -this.def.d.kepalan, 0)), pR = R.tangan.R.localToWorld(V(0, -this.def.d.kepalan, 0));
      const asal = pL.clone().add(pR).multiplyScalar(0.5);
      const fL = pL.clone().sub(R.siku.L.getWorldPosition(V())).normalize(), fR = pR.clone().sub(R.siku.R.getWorldPosition(V())).normalize();
      let arah = fL.clone().add(fR);
      if (arah.lengthSq() < 0.5 || fL.dot(fR) < 0.5) arah = this.depan.clone().add(V(0, -0.08, 0));
      arah.normalize();
      asal.addScaledVector(arah, 0.8);
      const maks = 90;
      let jarak = maks, kenaApa = null;
      // tanah
      if (arah.y < -0.01) { const tt = (asal.y - 0.2) / -arah.y; if (tt < jarak) { jarak = tt; kenaApa = { jenis: 'tanah' }; } }
      // kota
      const ray = new app.R.Ray({ x: asal.x, y: asal.y, z: asal.z }, { x: arah.x, y: arah.y, z: arah.z });
      const hit = app.world.castRay(ray, jarak, true, undefined, undefined, undefined, undefined, (col) => { const inf = app.info.get(col.handle); return !(inf && (inf.jenis === 'mecha' || inf.jenis === 'tanah')); });
      if (hit && hit.timeOfImpact < jarak) { jarak = hit.timeOfImpact; kenaApa = { jenis: 'kota', col: hit.collider }; }
      // musuh
      if (app.pasukan) { const m = app.pasukan.sinar(asal, arah, jarak); if (m && m.t < jarak) { jarak = m.t; kenaApa = { jenis: 'musuh', m: m.musuh }; } }
      // lawan
      if (this.lawan && !this.lawan.mati) {
        const t = rayKeMecha(asal, arah, this.lawan, jarak);
        if (t !== null) { jarak = t; kenaApa = { jenis: 'lawan' }; }
      }
      const ujung = asal.clone().addScaledVector(arah, jarak);
      if (kenaApa) {
        if (kenaApa.jenis === 'musuh') app.pasukan.lukai(kenaApa.m, 18 * dt * this.def.kuat, arah, this, 'sinar');
        else if (kenaApa.jenis === 'kota') {
          const inf = app.info.get(kenaApa.col.handle);
          if (inf && inf.jenis === 'balok') {
            const b = app.kota.balok[inf.i];
            b.panas = (b.panas || 0) + dt;
            if (b.panas > 0.22) app.kota.hancurkan(inf.i, arah.clone().multiplyScalar(60).add(V(0, 20, 0)), 'sinar');
          } else if (inf && inf.jenis === 'mobil') app.meledakkanMobil?.(inf.i, this);
          else { const body = kenaApa.col.parent(); if (body && body.isDynamic()) body.applyImpulse({ x: arah.x * 40 * dt, y: 20 * dt, z: arah.z * 40 * dt }, true); }
        } else if (kenaApa.jenis === 'lawan') {
          const hasil = this.lawan.kena(13 * dt * this.def.kuat, ujung, 'sinar', this);
          if (hasil === 'perisai') this.lawan.uPerisai.uHit.value = 1;
        }
        if (Math.random() < 0.7) app.fx.percik(ujung, this.warna.glow, 3, 0.8);
        if (kenaApa.jenis === 'tanah' && Math.random() < 0.3) app.fx.debu(ujung, 1, 0.8);
      }
      this.sinarPanjang = jarak;
      this.sinar.visible = true;
      this.sinar.position.copy(asal);
      this.sinar.quaternion.setFromUnitVectors(ATAS, arah);
      const kedip = 1 + Math.sin(this.t * 45) * 0.12;
      this.sinar.scale.set(kedip, jarak, kedip);
      this.sinarUjung = ujung;
      app.suara?.sinar(true);
    } else if (this.sinarAktif) {
      this.sinarAktif = false; this.sinar.visible = false; app.suara?.sinar(false);
    }
    // ---- PERISAI
    const mauPerisai = !!g.perisai && !this.sinarAktif;
    if (mauPerisai && this.energi > (this.perisaiAktif ? 0.5 : 10)) {
      if (!this.perisaiAktif) app.suara?.main('perisai');
      this.perisaiAktif = true;
      this.energi -= 18 * dt;
    } else this.perisaiAktif = false;
    this.perisaiT += (this.perisaiAktif ? 1 : -1) * dt * 7;
    this.perisaiT = clamp(this.perisaiT, 0, 1);
    this.perisai.visible = this.perisaiT > 0.01;
    this.perisai.scale.setScalar(0.4 + 0.6 * this.perisaiT);
    this.uPerisai.uA.value = this.perisaiT;
    this.uPerisai.uT.value = this.t;
    this.uPerisai.uHit.value = Math.max(0, this.uPerisai.uHit.value - dt * 3);
    // ---- TINJU ROKET
    for (const s of SISI) {
      const r = this.roket[s];
      if (g['roket' + s]) { g['roket' + s] = false; if (r.keadaan === 'siap') this.lepasRoket(s); }
      this.terbangRoket(s, dt);
    }
  }

  lepasRoket(s) {
    const app = this.app, R = this.rangka, r = this.roket[s];
    const g = R['lenganBawah' + s];
    const p = R.siku[s].getWorldPosition(V()), q = R.siku[s].getWorldQuaternion(new THREE.Quaternion());
    const arah = R.tangan[s].getWorldPosition(V()).sub(p).normalize();
    // kalau mengarah ke tanah terlalu curam, luruskan sedikit
    if (arah.y < -0.4) { arah.y = -0.4; arah.normalize(); }
    const terbang = g.clone();
    terbang.position.copy(p); terbang.quaternion.copy(q);
    app.scene.add(terbang);
    g.visible = false;
    Object.assign(r, { keadaan: 'terbang', t: 0, mesh: terbang, pos: p.clone(), vel: arah.multiplyScalar(50), meledak: false });
    app.suara?.main('roket');
    app.fx.cincin(p, 3, this.warna.glow, 0.3);
  }

  terbangRoket(s, dt) {
    const app = this.app, R = this.rangka, r = this.roket[s];
    if (r.keadaan === 'isi') { r.cd -= dt; if (r.cd <= 0) { r.keadaan = 'siap'; app.suara?.main('roketSiap'); } return; }
    if (r.keadaan !== 'terbang' && r.keadaan !== 'kembali') return;
    r.t += dt;
    const ujungKepal = V();
    if (r.keadaan === 'terbang') {
      // kejar musuh terdekat dalam kerucut depan
      const sasaran = app.sasaranRoket ? app.sasaranRoket(r.pos, r.vel, this) : null;
      if (sasaran) {
        const ingin = sasaran.clone().sub(r.pos).normalize().multiplyScalar(r.vel.length());
        r.vel.lerp(ingin, Math.min(1, dt * 3));
      }
      r.pos.addScaledVector(r.vel, dt);
      // ujung kepalan (depan) untuk uji tabrakan
      ujungKepal.copy(r.pos).addScaledVector(r.vel.clone().normalize(), this.def.d.bawah + this.def.d.kepalan);
      let ledak = r.t > 2.2 || ujungKepal.y < 0.4;
      if (!ledak && app.pasukan && app.pasukan.adaDekat(ujungKepal, 1.8)) ledak = true;
      if (!ledak && this.lawan && !this.lawan.mati && this.lawan.jarakBadan(ujungKepal).d < 1.0) ledak = true;
      if (!ledak) {
        app.world.intersectionsWithShape({ x: ujungKepal.x, y: ujungKepal.y, z: ujungKepal.z }, { x: 0, y: 0, z: 0, w: 1 }, new app.R.Ball(1.1), (col) => {
          const inf = app.info.get(col.handle);
          if (inf && (inf.jenis === 'balok' || inf.jenis === 'mobil')) { ledak = true; return false; }
          return true;
        });
      }
      const belakang = r.pos.clone().addScaledVector(r.vel.clone().normalize(), -0.3);
      app.fx.api1(belakang, r.vel.clone().normalize().negate(), 1.3);
      if (Math.random() < 0.5) app.fx.jejak(belakang, 0xaaaaaa, 0.8);
      r.mesh.position.copy(r.pos);
      r.mesh.quaternion.setFromUnitVectors(BAWAH, r.vel.clone().normalize());
      if (ledak) {
        if (r.t <= 2.2) app.ledakan?.(ujungKepal, 6, 1.25 * this.def.kuat, this, 'roket');
        r.keadaan = 'kembali'; r.t = 0;
      }
    } else {
      const siku = R.siku[s].getWorldPosition(V());
      const ke = siku.clone().sub(r.pos);
      const L = ke.length();
      r.pos.addScaledVector(ke.normalize(), Math.min(L, dt * 55));
      r.mesh.position.copy(r.pos);
      r.mesh.quaternion.slerp(R.siku[s].getWorldQuaternion(new THREE.Quaternion()), Math.min(1, dt * 8));
      if (Math.random() < 0.6) app.fx.api1(r.pos, ke.clone().normalize().negate(), 0.8);
      if (L < 1.2 || r.t > 2) {
        app.scene.remove(r.mesh);
        R['lenganBawah' + s].visible = true;
        Object.assign(r, { keadaan: 'isi', cd: 3.5, mesh: null });
        app.suara?.main('pasang');
      }
    }
  }

  // ---------------------------------------------------------------- angkat & lempar
  pegangan(dt, k) {
    const app = this.app, RA = app.R;
    for (const s of SISI) {
      const pk = this.posPemukul(this.pemukul.find(p => p.id === 'k' + s), V());
      if (k.genggam && k.genggam[s]) {
        k.genggam[s] = false;
        // dengan kamera: jangkauan 3.4 di sekitar kepalan, dan kalau tangan sudah rendah juga cari ke bawah (mobil di tanah)
        if (!this.pegang[s] && this.roket[s].keadaan === 'siap') {
          if (!this.ambil(s, pk, k.bantu ? 7 : 3.4) && !k.bantu && pk.y < 6.5) this.ambil(s, V(pk.x, 1.4, pk.z), 3.2);
        }
      }
      if (k.lepas && k.lepas[s]) { k.lepas[s] = false; if (this.pegang[s]) this.lempar(s); }
      const pg = this.pegang[s];
      if (!pg) continue;
      const qTangan = this.rangka.tangan[s].getWorldQuaternion(new THREE.Quaternion());
      const tujuan = pk.clone().add(V(0, -this.def.d.kepalan * 0.8, 0).applyQuaternion(qTangan));
      if (pg.tarik < 1) { pg.tarik = Math.min(1, pg.tarik + dt * 5); }
      if (pg.jenis === 'body') {
        if (!pg.body.isValid?.() && pg.body.isValid !== undefined) { this.pegang[s] = null; continue; }
        const t = pg.body.translation();
        const p = V(t.x, t.y, t.z).lerp(tujuan, pg.tarik);
        const q = qTangan.clone().multiply(pg.qOff);
        pg.body.setNextKinematicTranslation({ x: p.x, y: p.y, z: p.z });
        pg.body.setNextKinematicRotation({ x: q.x, y: q.y, z: q.z, w: q.w });
      } else if (pg.jenis === 'musuh') {
        if (pg.musuh.mati) { this.pegang[s] = null; continue; }
        pg.musuh.pos.lerp(tujuan, pg.tarik);
      }
      pg.prev = pg.prev || tujuan.clone();
      pg.vel = tujuan.clone().sub(pg.prev).divideScalar(dt);
      pg.prev.copy(tujuan);
    }
  }

  ambil(s, p, jangkau) {
    const app = this.app, RA = app.R;
    // musuh kecil dulu
    const m = app.pasukan?.cariPegang(p, jangkau);
    if (m) {
      m.dipegang = this;
      this.pegang[s] = { jenis: 'musuh', musuh: m, tarik: 0 };
      app.suara?.main('ambil');
      return true;
    }
    let best = null, bd = 1e9;
    app.world.intersectionsWithShape({ x: p.x, y: p.y, z: p.z }, { x: 0, y: 0, z: 0, w: 1 }, new RA.Ball(jangkau), (col) => {
      const inf = app.info.get(col.handle);
      if (!inf || !(inf.jenis === 'mobil' || inf.jenis === 'balok' || inf.jenis === 'puing')) return true;
      if (inf.jenis === 'balok' && app.kota.balok[inf.i].keadaan === 2) return true;
      const body = col.parent();
      const t = body.translation();
      const dd = Math.hypot(t.x - p.x, t.y - p.y, t.z - p.z) + (inf.jenis === 'balok' && app.kota.balok[inf.i].keadaan === 0 ? 2 : 0);
      if (dd < bd) { bd = dd; best = { inf, body }; }
      return true;
    });
    if (!best) return false;
    if (best.inf.jenis === 'balok' && app.kota.balok[best.inf.i].keadaan === 0) app.kota.hancurkan(best.inf.i, null, 'cabut');
    const body = best.body;
    body.setBodyType(RA.RigidBodyType.KinematicPositionBased, true);
    const r = body.rotation();
    const qT = this.rangka.tangan[s].getWorldQuaternion(new THREE.Quaternion());
    const qOff = qT.clone().invert().multiply(new THREE.Quaternion(r.x, r.y, r.z, r.w));
    this.pegang[s] = { jenis: 'body', body, inf: best.inf, qOff, tarik: 0 };
    app.suara?.main('ambil');
    return true;
  }

  lempar(s) {
    const app = this.app, RA = app.R, pg = this.pegang[s];
    this.pegang[s] = null;
    if (!pg) return;
    const v = (pg.vel || V()).clone();
    const L = v.length();
    if (L > 55) v.multiplyScalar(55 / L);
    // lemparan pelan tetap terlempar sedikit ke depan
    if (v.length() < 6) v.addScaledVector(this.depan, 6).add(V(0, 3, 0));
    v.multiplyScalar(1.15);
    if (pg.jenis === 'body') {
      pg.body.setBodyType(RA.RigidBodyType.Dynamic, true);
      pg.body.setLinvel({ x: v.x, y: v.y, z: v.z }, true);
      pg.body.setAngvel({ x: (Math.random() - 0.5) * 6, y: (Math.random() - 0.5) * 6, z: (Math.random() - 0.5) * 6 }, true);
      app.lemparan?.(pg.body, this, 1.2);
    } else if (pg.jenis === 'musuh') {
      app.pasukan?.lempar(pg.musuh, v, this);
    }
    app.suara?.main('lempar');
  }

  lepasSemua() { for (const s of SISI) if (this.pegang[s]) this.lempar(s); }

  // ---------------------------------------------------------------- kena serangan
  kena(dmg, pos, jenis = 'tembak', dari = null) {
    if (this.mati) return false;
    if (dari && dari !== this && dari.pengali) dmg *= dari.pengali;
    if (pos && this.dalamPerisai(pos) && jenis !== 'gelombangBawah') {
      this.uPerisai.uHit.value = 1;
      this.energi = Math.max(0, this.energi - dmg * 0.4);
      this.app.suara?.main('tangkisPerisai');
      return 'perisai';
    }
    this.hp = Math.max(0, this.hp - dmg);
    this.statistik.kena += dmg;
    this.kilatKena = Math.min(1, 0.4 + dmg / 15);
    if (pos) this.app.fx.percik(pos, 0xffc060, 10 + dmg, 1);
    this.app.guncang?.(Math.min(1, 0.2 + dmg / 15), this);
    this.app.onMechaKena?.(this, dmg, jenis);
    if (this.hp <= 0) this.tumbang();
    return 'kena';
  }

  tumbang() {
    if (this.mati) return;
    this.mati = true; this.tumbangT = 0;
    this.lepasSemua();
    this.sinarAktif = false; this.sinar.visible = false; this.perisaiAktif = false; this.perisai.visible = false;
    this.app.suara?.sinar(false);
    this.app.onMechaTumbang?.(this);
  }

  langkahTumbang(dt) {
    const R = this.rangka;
    this.tumbangT += dt;
    const k = Math.min(1, this.tumbangT / 1.6);
    const e = k * k;
    R.pinggul.position.y += (2.2 - R.pinggul.position.y) * Math.min(1, dt * 2);
    R.pinggul.quaternion.setFromAxisAngle(V(1, 0, 0), -e * 1.35);
    for (const s of SISI) this.aturLengan(s, POSE.lemas(TANDA[s]), Math.min(1, dt * 4));
    if (this.tumbangT < 1.8 && Math.random() < dt * 6) {
      const p = this.pusatDada().add(V((Math.random() - 0.5) * 3, (Math.random() - 0.5) * 4, (Math.random() - 0.5) * 3));
      this.app.fx.ledak(p, 0.6);
      this.app.suara?.main('ledakKecil');
    }
    if (this.tumbangT > 1.5 && !this.debuJatuh) { this.debuJatuh = true; this.app.fx.debuBesar(this.pos.clone().addScaledVector(this.depan, -5), 6); this.app.guncang?.(1, this); this.app.suara?.main('runtuh'); }
    for (const m of [this.mat.utama, this.mat.kedua]) { m.emissive.setRGB(0, 0, 0); m.emissiveIntensity = 0; }
    this.mat.glow.emissiveIntensity = Math.max(0, 2.4 * (1 - k * 1.2));
  }

  // ---------------------------------------------------------------- bersih-bersih
  dispose() {
    const app = this.app;
    for (const s of SISI) { const r = this.roket[s]; if (r.mesh) app.scene.remove(r.mesh); }
    for (const sg of this.segmen) { app.info.delete(sg.col.handle); app.world.removeRigidBody(sg.body); }
    app.scene.remove(this.rangka.root);
    app.scene.remove(this.sinar);
    app.suara?.sinar(false);
    this.rangka.root.traverse(o => { if (o.geometry) o.geometry.dispose(); });
    for (const m of Object.values(this.mat)) m.dispose();
  }
}

// sinar ke ruas-ruas badan mecha lawan → jarak atau null
function rayKeMecha(asal, arah, m, maks) {
  let best = null;
  const c = V();
  for (const sg of m.segmen) {
    const pusat = c.copy(sg.a).add(sg.b).multiplyScalar(0.5);
    const r = sg.r + sg.a.distanceTo(sg.b) * 0.5;
    const oc = V().subVectors(pusat, asal);
    const t = oc.dot(arah);
    if (t < 0 || t > maks) continue;
    const d2 = oc.lengthSq() - t * t;
    if (d2 > r * r) continue;
    const tt = t - Math.sqrt(r * r - d2);
    if (best === null || tt < best) best = Math.max(0, tt);
  }
  if (best !== null && m.perisaiAktif) {
    // perisai menahan di depan badan
    const c2 = m.perisai.getWorldPosition(V());
    const t = V().subVectors(c2, asal).dot(arah) - 5;
    if (t < best) return Math.max(0, t);
  }
  return best;
}

// ==================================================================================================
// Penggerak: membuat kendali dari tombol (keyboard) atau otak CPU dengan animasi lengan yang sama.
export class Penggerak {
  constructor() {
    this.k = kendaliKosong(); this.k.ada = true; this.k.bantu = true;
    this.aksi = { L: null, R: null };
    this.tahan = { sinar: 0, perisai: 0 };
    this.mau = { sinar: false, perisai: false, x: 0, z: 0 };
    this.memegang = { L: false, R: false };
    this.berikut = 'L';
    this.bidik = { L: null, R: null };   // arah ke sasaran (bingkai dada) untuk bantu bidik tinju keyboard/CPU
  }
  tinju(s) { s = s || (this.berikut = this.berikut === 'L' ? 'R' : 'L'); if (!this.aksi[s] && !this.memegang[s]) this.aksi[s] = { jenis: 'tinju', t: 0 }; }
  roket(s = 'R') { if (!this.aksi[s] && !this.memegang[s]) this.aksi[s] = { jenis: 'roket', t: 0, sudah: false }; }
  ambilLempar(s = 'R') {
    if (this.aksi[s]) return;
    this.aksi[s] = this.memegang[s] ? { jenis: 'lempar', t: 0, sudah: false } : { jenis: 'ambil', t: 0, sudah: false };
  }
  menang() { this.aksi.L = { jenis: 'menang', t: 0 }; this.aksi.R = { jenis: 'menang', t: 0 }; }

  update(dt, dipegang = null) {
    const k = this.k;
    k.gerak.x += (this.mau.x - k.gerak.x) * Math.min(1, dt * 8);
    k.gerak.z += (this.mau.z - k.gerak.z) * Math.min(1, dt * 8);
    for (const n of ['sinar', 'perisai']) this.tahan[n] = clamp(this.tahan[n] + (this.mau[n] ? 1 : -1) * dt * 7, 0, 1);
    k.gestur.sinar = this.tahan.sinar > 0.8;
    k.gestur.perisai = this.tahan.perisai > 0.8;
    if (dipegang) for (const s of SISI) this.memegang[s] = !!dipegang[s];
    k.lengan = {};
    const camp = (a, b, t) => ({ atas: a.atas.clone().lerp(b.atas, t).normalize(), bawah: a.bawah.clone().lerp(b.bawah, t).normalize() });
    const ease = t => t * t * (3 - 2 * t);
    for (const s of SISI) {
      const sx = TANDA[s];
      let A = this.memegang[s] ? POSE.angkat(sx) : POSE.jaga(sx);
      const ak = this.aksi[s];
      if (ak) {
        ak.t += dt;
        const t = ak.t;
        if (ak.jenis === 'tinju') {
          const e = t < 0.11 ? t / 0.11 : Math.max(0, 1 - (t - 0.11) / 0.22);
          if (t < 0.02 || !ak.arah) ak.arah = this.bidik[s] ? { atas: this.bidik[s].clone(), bawah: this.bidik[s].clone() } : POSE.tinju(sx);
          A = camp(POSE.jaga(sx), ak.arah, ease(e));
          if (t > 0.33) this.aksi[s] = null;
        } else if (ak.jenis === 'roket') {
          if (t < 0.4) A = camp(POSE.jaga(sx), POSE.tarik(sx), ease(t / 0.4));
          else {
            if (!ak.arah) ak.arah = this.bidik[s] ? { atas: this.bidik[s].clone(), bawah: this.bidik[s].clone() } : POSE.tinju(sx);
            if (t < 0.55) A = camp(POSE.tarik(sx), ak.arah, ease((t - 0.4) / 0.15));
            else A = camp(ak.arah, POSE.jaga(sx), ease(Math.min(1, (t - 0.55) / 0.3)));
          }
          if (t > 0.5 && !ak.sudah) { ak.sudah = true; k.gestur['roket' + s] = true; }
          if (t > 0.85) this.aksi[s] = null;
        } else if (ak.jenis === 'ambil') {
          if (t < 0.3) A = camp(POSE.jaga(sx), POSE.ambil(sx), ease(t / 0.3));
          else A = camp(POSE.ambil(sx), POSE.angkat(sx), ease(Math.min(1, (t - 0.3) / 0.35)));
          if (t > 0.28 && !ak.sudah) { ak.sudah = true; k.genggam[s] = true; }
          if (t > 0.65) this.aksi[s] = null;
        } else if (ak.jenis === 'lempar') {
          if (t < 0.18) A = camp(POSE.angkat(sx), POSE.ancang(sx), ease(t / 0.18));
          else if (t < 0.32) A = camp(POSE.ancang(sx), POSE.tinju(sx), ease((t - 0.18) / 0.14));
          else A = camp(POSE.tinju(sx), POSE.jaga(sx), ease(Math.min(1, (t - 0.32) / 0.3)));
          if (t > 0.29 && !ak.sudah) { ak.sudah = true; k.lepas[s] = true; this.memegang[s] = false; }
          if (t > 0.62) this.aksi[s] = null;
        } else if (ak.jenis === 'menang') {
          A = camp(POSE.jaga(sx), POSE.menang(sx), ease(Math.min(1, t / 0.5)));
        }
      }
      if (this.tahan.perisai > 0) A = camp(A, POSE.perisai(sx), ease(this.tahan.perisai));
      if (this.tahan.sinar > 0) A = camp(A, POSE.sinar(sx), ease(this.tahan.sinar));
      k.lengan[s] = A;
    }
    return k;
  }
}

// ==================================================================================================
// Otak CPU untuk VERSUS: maju-mundur menjaga jarak, meninju, menangkis, kadang memakai jurus.
export class OtakCPU {
  constructor(mecha, tingkat = 2) {
    this.m = mecha; this.tingkat = tingkat;
    this.p = new Penggerak();
    this.jedaSerang = 1.2; this.jedaJurus = 4; this.tahanT = 0; this.reaksi = 0;
    this.rencana = null;
  }
  update(dt) {
    const m = this.m, L = m.lawan, p = this.p, tk = this.tingkat;
    p.mau.x = 0; p.mau.z = 0;
    if (!L || m.mati) { p.mau.sinar = false; p.mau.perisai = false; return p.update(dt); }
    if (L.mati) { if (!p.aksi.L) p.menang(); p.mau.sinar = false; p.mau.perisai = false; return p.update(dt); }
    const dx = L.pos.x - m.pos.x, jarak = Math.abs(dx);
    const ingin = 7.2;
    // gerak: pemain bergeser (layar) → dunia -X; CPU pakai mau.z (maju ke arah lawan) supaya sederhana
    if (jarak > ingin + 1) p.mau.z = 1; else if (jarak < ingin - 1.2) p.mau.z = -0.7;
    if (this.tahanT > 0) { this.tahanT -= dt; if (this.tahanT <= 0) { p.mau.sinar = false; p.mau.perisai = false; } }
    // menangkis: kalau kepalan lawan melesat ke arah kita
    this.reaksi -= dt;
    const ancaman = L.prevPukul && ['kL', 'kR'].some(id => { const q = L.prevPukul[id]; return q && Math.abs(q.x - m.pos.x) < 7.5; }) && L.sinarAktif === false;
    if (ancaman && this.reaksi <= 0 && this.tahanT <= 0 && Math.random() < [0, 0.08, 0.2, 0.38][tk] && m.energi > 25) {
      p.mau.perisai = true; this.tahanT = 0.5 + Math.random() * 0.3; this.reaksi = [0, 1.5, 0.9, 0.5][tk];
    }
    if (L.sinarAktif && m.energi > 15 && Math.random() < dt * [0, 0.8, 2, 4][tk]) { p.mau.perisai = true; this.tahanT = Math.max(this.tahanT, 1.0); }
    // menyerang
    this.jedaSerang -= dt; this.jedaJurus -= dt;
    if (this.tinjuLagi > 0 && (this.tinjuLagi -= dt) <= 0) p.tinju();
    if (jarak < ingin + 1.5 && this.jedaSerang <= 0 && this.tahanT <= 0) {
      p.tinju();
      if (tk >= 2 && Math.random() < 0.45) this.tinjuLagi = 0.18;
      this.jedaSerang = [0, 1.6, 0.95, 0.55][tk] + Math.random() * 0.5;
    }
    if (this.jedaJurus <= 0 && this.tahanT <= 0) {
      const u = Math.random();
      if (jarak > 9 && m.energi > 55 && u < 0.5) { p.mau.sinar = true; this.tahanT = 1.0 + Math.random() * 0.8; }
      else if (m.roket.R.keadaan === 'siap' && u < 0.85) p.roket('R');
      this.jedaJurus = [0, 9, 6, 4][tk] + Math.random() * 3;
    }
    return p.update(dt);
  }
}
