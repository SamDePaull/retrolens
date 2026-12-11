// Pasukan musuh MECHA RAKSASA: drone, tank laba-laba, robot penghancur, penghancur raksasa, dan 2 bos
// (KEPITING BAJA, RAJA BESI). Proyektil bisa ditangkis tinju atau dipantulkan perisai. Bangkai jadi puing fisika.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const R = () => Math.random() - 0.5;
const kotak = (w, h, d, r = 0.15) => new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2.2, h / 2.2, d / 2.2));

export const JENIS = {
  drone: { nama: 'DRONE', hp: 3, r: 1.4, laju: 10, terbang: true, pegang: true },
  laba: { nama: 'LABA-LABA', hp: 6, r: 2.1, laju: 4, pegang: true },
  penghancur: { nama: 'PENGHANCUR', hp: 11, r: 2.3, laju: 3.3, pegang: false },
  raksasa: { nama: 'PENGHANCUR RAKSASA', hp: 36, r: 3.6, laju: 2.7, pegang: false },
  kepiting: { nama: 'KEPITING BAJA', hp: 150, r: 6.2, laju: 2.6, bos: true },
  raja: { nama: 'RAJA BESI', hp: 260, r: 6.8, laju: 2.2, bos: true },
  // boneka latihan: diam, tidak pernah hancur, bisa diminta menembak pelan (latihan perisai)
  boneka: { nama: 'BONEKA LATIHAN', hp: 1000, r: 2.2, laju: 0, pegang: false, latihan: true },
};

function bahan(warnaBadan = 0x434956, glow = 0xff3355) {
  return {
    badan: new THREE.MeshStandardMaterial({ color: warnaBadan, roughness: 0.45, metalness: 0.55 }),
    gelap: new THREE.MeshStandardMaterial({ color: 0x23262d, roughness: 0.6, metalness: 0.6 }),
    aksen: new THREE.MeshStandardMaterial({ color: 0x8a2be2, roughness: 0.4, metalness: 0.4 }),
    glow: new THREE.MeshStandardMaterial({ color: glow, emissive: glow, emissiveIntensity: 2.6 }),
  };
}
function m(induk, geo, mat, p, rot) {
  const o = new THREE.Mesh(geo, mat); o.position.copy(p); if (rot) o.rotation.set(...rot);
  o.castShadow = true; o.receiveShadow = true; induk.add(o); return o;
}
function J(induk, p) { const o = new THREE.Object3D(); o.position.copy(p); induk.add(o); return o; }

// ------------------------------------------------------------------ model
function buatModel(jenis, M) {
  const root = new THREE.Group(), P = {};
  if (jenis === 'drone') {
    const b = m(root, new THREE.SphereGeometry(1, 18, 12), M.badan, V()); b.scale.set(1, 0.55, 1);
    m(root, new THREE.TorusGeometry(1.0, 0.12, 8, 24), M.aksen, V(0, 0, 0), [Math.PI / 2, 0, 0]);
    P.mata = m(root, new THREE.SphereGeometry(0.32, 12, 10), M.glow, V(0, 0, 0.9));
    m(root, new THREE.CylinderGeometry(0.12, 0.12, 0.9, 8), M.gelap, V(0, -0.5, 0.4), [Math.PI / 2, 0, 0]);
    P.rotor = [];
    for (const [x, z] of [[1.3, 1.3], [-1.3, 1.3], [1.3, -1.3], [-1.3, -1.3]]) {
      m(root, kotak(0.25, 0.15, 1.9, 0.05), M.gelap, V(x / 2, 0.15, z / 2), [0, Math.atan2(x, z), 0]);
      const r = m(root, new THREE.CylinderGeometry(0.75, 0.75, 0.05, 16), new THREE.MeshStandardMaterial({ color: 0xbfc6d0, transparent: true, opacity: 0.45, metalness: 0.3 }), V(x, 0.3, z));
      P.rotor.push(r);
    }
  } else if (jenis === 'laba') {
    m(root, kotak(2.6, 0.9, 2.6, 0.3), M.badan, V(0, 1.6, 0));
    const kubah = m(root, new THREE.SphereGeometry(1.25, 18, 10, 0, Math.PI * 2, 0, Math.PI / 2), M.gelap, V(0, 2.0, 0));
    P.turet = J(root, V(0, 2.4, 0));
    m(P.turet, new THREE.CylinderGeometry(0.22, 0.22, 2.0, 10), M.badan, V(0, 0.1, 1.0), [Math.PI / 2, 0, 0]);
    P.mata = m(P.turet, new THREE.SphereGeometry(0.28, 10, 8), M.glow, V(0, 0.45, 0.95));
    P.kaki = [];
    for (const [sx, sz] of [[1, 1], [-1, 1], [1, -1], [-1, -1]]) {
      const pangkal = J(root, V(sx * 1.2, 1.6, sz * 1.2));
      const atas = J(pangkal, V()); m(atas, kotak(0.35, 0.35, 1.8, 0.1), M.gelap, V(0, 0, 0.9));
      const lutut = J(atas, V(0, 0, 1.8)); m(lutut, kotak(0.3, 2.0, 0.3, 0.1), M.badan, V(0, -1.0, 0));
      m(lutut, new THREE.SphereGeometry(0.28, 8, 6), M.aksen, V());
      pangkal.rotation.y = Math.atan2(sx, sz);
      P.kaki.push({ pangkal, atas, lutut, fase: (sx * sz > 0 ? 0 : Math.PI) });
    }
    void kubah;
  } else if (jenis === 'penghancur' || jenis === 'raksasa') {
    P.pinggul = J(root, V(0, 2.2, 0));
    m(P.pinggul, kotak(1.8, 0.7, 1.2, 0.2), M.gelap, V());
    P.badan = J(P.pinggul, V(0, 0.4, 0));
    m(P.badan, kotak(2.4, 1.9, 1.6, 0.35), M.badan, V(0, 1.0, 0));
    P.mata = m(P.badan, kotak(1.3, 0.25, 0.1, 0.05), M.glow, V(0, 1.55, 0.82));
    m(P.badan, kotak(0.9, 0.7, 0.8, 0.2), M.badan, V(0, 2.25, 0.05));
    if (jenis === 'raksasa') for (const sx of [1, -1]) m(P.badan, new THREE.ConeGeometry(0.25, 0.9, 8), M.aksen, V(sx * 0.9, 2.2, -0.2), [0, 0, sx * -0.4]);
    P.lengan = [];
    for (const sx of [1, -1]) {
      const bahu = J(P.badan, V(sx * 1.45, 1.5, 0));
      m(bahu, new THREE.SphereGeometry(0.45, 10, 8), M.gelap, V());
      m(bahu, kotak(0.6, 1.4, 0.6, 0.15), M.badan, V(0, -0.7, 0));
      const siku = J(bahu, V(0, -1.4, 0));
      m(siku, kotak(0.9, 1.3, 0.9, 0.25), M.aksen, V(0, -0.65, 0));
      m(siku, kotak(1.2, 0.9, 1.2, 0.25), M.gelap, V(0, -1.5, 0));
      P.lengan.push({ bahu, siku, sx });
    }
    P.kaki = [];
    for (const sx of [1, -1]) {
      const paha = J(P.pinggul, V(sx * 0.6, -0.2, 0));
      m(paha, kotak(0.6, 1.1, 0.7, 0.15), M.badan, V(0, -0.55, 0));
      const lutut = J(paha, V(0, -1.1, 0));
      m(lutut, kotak(0.75, 1.0, 0.95, 0.2), M.gelap, V(0, -0.5, 0.1));
      P.kaki.push({ paha, lutut });
    }
  } else if (jenis === 'kepiting') {
    P.badan = J(root, V(0, 3.4, 0));
    const cang = m(P.badan, new THREE.SphereGeometry(1, 28, 16), M.badan, V()); cang.scale.set(5.2, 1.7, 3.8);
    for (let i = -2; i <= 2; i++) m(P.badan, kotak(1.0, 0.4, 5.5, 0.15), M.aksen, V(i * 1.6, 1.4 - Math.abs(i) * 0.15, 0), [0, 0, i * -0.12]);
    P.ventilasi = [];
    for (const x of [-2.6, -1.3, 0, 1.3, 2.6]) P.ventilasi.push(m(P.badan, new THREE.CylinderGeometry(0.35, 0.35, 0.4, 10), M.glow, V(x, 1.55, -1.6)));
    P.mata = [];
    for (const sx of [1, -1]) {
      const tangkai = J(P.badan, V(sx * 1.0, 1.0, 3.2));
      m(tangkai, new THREE.CylinderGeometry(0.15, 0.2, 1.6, 8), M.gelap, V(0, 0.8, 0));
      P.mata.push(m(tangkai, new THREE.SphereGeometry(0.42, 12, 10), M.glow, V(0, 1.7, 0)));
    }
    P.capit = [];
    for (const sx of [1, -1]) {
      const bahu = J(P.badan, V(sx * 3.6, -0.3, 2.6));
      m(bahu, kotak(1.0, 1.0, 3.2, 0.3), M.badan, V(0, 0, 1.6));
      const siku = J(bahu, V(0, 0, 3.2));
      m(siku, kotak(1.8, 1.4, 2.6, 0.4), M.aksen, V(0, 0, 1.2));
      const jepit = J(siku, V(0, 0.2, 2.4));
      m(jepit, kotak(0.6, 0.6, 2.2, 0.2), M.gelap, V(0, 0.45, 1.0));
      const bawah = J(siku, V(0, -0.3, 2.4));
      m(bawah, kotak(0.6, 0.6, 2.0, 0.2), M.gelap, V(0, -0.2, 0.9));
      bahu.rotation.y = sx * -0.35;
      P.capit.push({ bahu, siku, jepit, bawah, sx });
    }
    P.kaki = [];
    for (const sx of [1, -1]) for (const z of [-2.2, 0, 2.0]) {
      const pangkal = J(P.badan, V(sx * 4.2, -0.4, z));
      const atas = J(pangkal, V()); m(atas, kotak(0.45, 0.45, 2.6, 0.12), M.gelap, V(0, 0, 1.3));
      const lutut = J(atas, V(0, 0, 2.6)); m(lutut, kotak(0.4, 3.4, 0.4, 0.12), M.badan, V(0, -1.7, 0));
      pangkal.rotation.y = Math.atan2(sx, z * 0.25);
      P.kaki.push({ pangkal, atas, lutut, fase: (z + (sx > 0 ? 0 : 1.5)) });
    }
  } else if (jenis === 'raja') {
    P.pinggul = J(root, V(0, 4.2, 0));
    m(P.pinggul, kotak(4.4, 1.6, 3.0, 0.5), M.gelap, V());
    P.badan = J(P.pinggul, V(0, 0.8, 0));
    m(P.badan, kotak(7.5, 5.2, 4.4, 1.0), M.badan, V(0, 2.8, 0));
    m(P.badan, kotak(6.0, 2.2, 0.6, 0.3), M.aksen, V(0, 3.9, 2.2));
    P.inti = m(P.badan, new THREE.CylinderGeometry(0.95, 0.95, 0.5, 24), M.glow, V(0, 2.8, 2.35), [Math.PI / 2, 0, 0]);
    P.kepala = J(P.badan, V(0, 5.6, 0.6));
    m(P.kepala, kotak(2.4, 1.8, 2.2, 0.5), M.gelap, V(0, 0.7, 0));
    P.mata = m(P.kepala, kotak(1.8, 0.35, 0.12, 0.08), M.glow, V(0, 0.85, 1.12));
    for (const sx of [1, -1]) m(P.kepala, new THREE.ConeGeometry(0.4, 2.2, 10), M.aksen, V(sx * 1.4, 2.0, -0.2), [0.3, 0, sx * -0.6]);
    for (const sx of [1, -1]) for (const z of [-1.0, 0.4]) m(P.badan, new THREE.ConeGeometry(0.5, 1.8, 10), M.aksen, V(sx * 2.6, 5.6, z), [0, 0, sx * -0.3]);
    P.peluncur = [];
    for (const sx of [1, -1]) P.peluncur.push(m(P.badan, kotak(1.6, 1.6, 1.2, 0.2), M.gelap, V(sx * 2.4, 4.6, -2.6)));
    P.lengan = [];
    for (const sx of [1, -1]) {
      const bahu = J(P.badan, V(sx * 4.4, 4.2, 0));
      m(bahu, new THREE.SphereGeometry(1.3, 14, 10), M.gelap, V());
      m(bahu, kotak(1.8, 4.2, 1.8, 0.5), M.badan, V(0, -2.1, 0));
      const siku = J(bahu, V(0, -4.2, 0));
      m(siku, kotak(2.2, 3.6, 2.2, 0.6), M.aksen, V(0, -1.8, 0));
      m(siku, kotak(3.0, 2.4, 3.0, 0.6), M.gelap, V(0, -4.2, 0));
      P.lengan.push({ bahu, siku, sx });
    }
    P.kaki = [];
    for (const sx of [1, -1]) {
      const paha = J(P.pinggul, V(sx * 1.6, -0.6, 0));
      m(paha, kotak(1.8, 2.0, 2.0, 0.4), M.badan, V(0, -1.0, 0));
      const lutut = J(paha, V(0, -2.0, 0));
      m(lutut, kotak(2.2, 1.8, 2.8, 0.5), M.gelap, V(0, -0.8, 0.3));
      P.kaki.push({ paha, lutut });
    }
  } else if (jenis === 'boneka') {
    // tiang + badan empuk bergaris sasaran, berporos di tanah supaya bisa bergoyang saat dipukul
    P.tubuh = J(root, V());
    const putih = new THREE.MeshStandardMaterial({ color: 0xf2efe6, roughness: 0.8 });
    const merah = new THREE.MeshStandardMaterial({ color: 0xe8423a, roughness: 0.7 });
    m(root, new THREE.CylinderGeometry(1.7, 2.0, 0.6, 20), M.gelap, V(0, 0.3, 0));
    m(P.tubuh, new THREE.CylinderGeometry(0.35, 0.35, 2.2, 10), M.badan, V(0, 1.4, 0));
    m(P.tubuh, new THREE.CapsuleGeometry(1.45, 2.4, 6, 16), putih, V(0, 3.9, 0));
    for (const [y, rr, mat] of [[3.9, 1.0, merah], [3.9, 0.62, putih], [3.9, 0.28, merah]]) {
      m(P.tubuh, new THREE.CircleGeometry(rr, 24), mat, V(0, y, 1.47));
    }
    m(P.tubuh, new THREE.SphereGeometry(1.0, 18, 14), putih, V(0, 6.6, 0));
    P.mata = m(P.tubuh, kotak(1.1, 0.22, 0.1, 0.05), M.glow, V(0, 6.75, 0.92));
    for (const sx of [1, -1]) m(P.tubuh, kotak(1.4, 0.5, 0.5, 0.2), M.badan, V(sx * 1.9, 4.6, 0), [0, 0, sx * 0.4]);
    P.goyang = { x: 0, z: 0, vx: 0, vz: 0 };
  }
  root.traverse(o => { if (o.isMesh) { o.castShadow = true; } });
  return { root, P };
}

// ------------------------------------------------------------------ proyektil
const GEO_PELURU = new THREE.CapsuleGeometry(0.22, 1.0, 4, 8).rotateX(Math.PI / 2);
const GEO_BOLA = new THREE.SphereGeometry(0.55, 12, 10);
const GEO_RUDAL = new THREE.CylinderGeometry(0.25, 0.3, 1.6, 8).rotateX(Math.PI / 2);

// ==================================================================================================
export class Pasukan {
  constructor(app) {
    this.app = app;
    this.musuh = []; this.peluru = []; this.bangkai = []; this.terlempar = [];
    this.idBerikut = 1;
    this.matPeluru = {
      musuh: new THREE.MeshBasicMaterial({ color: new THREE.Color(3, 0.5, 0.6) }),
      pantul: new THREE.MeshBasicMaterial({ color: new THREE.Color(0.6, 2.4, 3) }),
      meriam: new THREE.MeshStandardMaterial({ color: 0x2a2d33, emissive: 0xff5a1f, emissiveIntensity: 1.2 }),
      gelembung: new THREE.MeshStandardMaterial({ color: 0x9a5bff, emissive: 0xb07aff, emissiveIntensity: 1.6, transparent: true, opacity: 0.85 }),
      rudal: new THREE.MeshStandardMaterial({ color: 0xd8dce3, metalness: 0.5, roughness: 0.4 }),
    };
    this.cincin = [];   // gelombang kejut bos
    this.sinarBos = null;
  }

  get bos() { return this.musuh.find(m => !m.mati && m.def.bos) || null; }
  hidup() { return this.musuh.filter(m => !m.mati).length; }

  spawn(jenis, pos, o = {}) {
    const def = JENIS[jenis];
    const M = jenis === 'raja' ? bahan(0x3b3f4c, 0xff2a2a) : jenis === 'kepiting' ? bahan(0x7a3b2e, 0x66f0ff) : jenis === 'boneka' ? bahan(0x8a7a5c, 0x4fe3ff) : bahan(jenis === 'raksasa' ? 0x2f3540 : 0x434956);
    if (jenis === 'kepiting') M.aksen.color.set(0xd06a3a);
    if (jenis === 'raja') M.aksen.color.set(0x8a1f2a);
    const { root, P } = buatModel(jenis, M);
    const skala = o.skala || 1;
    root.scale.setScalar(skala);
    root.position.copy(pos);
    this.app.scene.add(root);
    const mu = { id: this.idBerikut++, jenis, def, M, root, P, pos: pos.clone(), vel: V(), yaw: Math.PI, hp: def.hp * (o.hpKali || 1), hpMaks: def.hp * (o.hpKali || 1),
      r: def.r * skala, t: Math.random() * 10, cd: 1.5 + Math.random() * 2, keadaan: 'datang', kilat: 0, pusing: 0, mati: false, sasaran: null,
      tinggi: def.terbang ? 7 + Math.random() * 4 : 0, fase: Math.random() * 6, pola: 0, polaT: 3, dipegang: null, dilempar: null, skala };
    if (def.terbang) mu.pos.y = pos.y || 22;
    this.musuh.push(mu);
    if (def.bos) this.app.onBosDatang?.(mu);
    return mu;
  }

  // ---------------------------------------------------------------- pemain menyerang
  pukul(p, r, v, kuat, mecha, id) {
    let n = 0;
    for (const mu of this.musuh) {
      if (mu.mati || mu.dipegang) continue;
      const c = this.pusat(mu);
      // musuh darat dianggap tabung dari tanah sampai kepala: tinju dari atas tetap kena
      const y = mu.def.terbang ? c.y : clamp(p.y, mu.pos.y + 0.3, c.y + mu.r * 0.8);
      if (Math.hypot(p.x - c.x, p.y - y, p.z - c.z) > r + mu.r) continue;
      const kunci = id + mu.id;
      if ((mecha.jeda.get(kunci) || 0) > mecha.t) continue;
      mecha.jeda.set(kunci, mecha.t + 0.3);
      const dmg = 1 + 4.5 * kuat;
      const arah = v.clone().normalize();
      this.lukai(mu, dmg, arah, mecha, 'tinju', kuat);
      n++;
    }
    return n;
  }

  pusat(mu, out = V()) {
    const h = { drone: 0, laba: 1.8, penghancur: 3.2, raksasa: 3.2, kepiting: 3.4, raja: 8, boneka: 3.9 }[mu.jenis] * mu.skala;
    return out.copy(mu.pos).setY(mu.def.terbang ? mu.pos.y : mu.pos.y + h);
  }

  lukai(mu, dmg, arah, sumber, jenis = 'tinju', kuat = 0.5) {
    if (mu.mati) return;
    mu.hp -= dmg;
    mu.kilat = 1;
    const c = this.pusat(mu);
    if (jenis !== 'sinar') {
      this.app.fx.percik(c, 0xffd27a, 14 + kuat * 20, 1 + kuat * 0.5);
      const ringan = mu.def.bos ? 0.08 : mu.jenis === 'raksasa' ? 0.35 : 1;
      if (arah) mu.vel.addScaledVector(V(arah.x, mu.def.terbang ? arah.y : 0, arah.z), (6 + 18 * kuat) * ringan);
      mu.pusing = Math.max(mu.pusing, mu.def.bos ? 0.1 : 0.5 + kuat * 0.6);
      this.app.suara?.main(mu.def.bos ? 'pukulBesi' : 'pukul');
    }
    this.app.onMusuhKena?.(mu, dmg, jenis);
    if (mu.def.latihan) mu.hp = mu.hpMaks;
    if (mu.hp <= 0) this.matikan(mu, sumber);
  }

  sinar(asal, arah, maks) {
    let best = null;
    for (const mu of this.musuh) {
      if (mu.mati) continue;
      const c = this.pusat(mu);
      const oc = V().subVectors(c, asal);
      const t = oc.dot(arah);
      if (t < 0 || t > maks) continue;
      const d2 = oc.lengthSq() - t * t, r = mu.r * 1.1;
      if (d2 > r * r) continue;
      const tt = t - Math.sqrt(r * r - d2);
      if (!best || tt < best.t) best = { t: Math.max(0, tt), musuh: mu };
    }
    return best;
  }

  adaDekat(p, r) { return this.musuh.some(mu => !mu.mati && !mu.dipegang && this.pusat(mu).distanceTo(p) < r + mu.r); }

  cariPegang(p, r) {
    let best = null, bd = r;
    for (const mu of this.musuh) {
      if (mu.mati || mu.dipegang || !mu.def.pegang) continue;
      const d = this.pusat(mu).distanceTo(p) - mu.r * 0.5;
      if (d < bd) { bd = d; best = mu; }
    }
    return best;
  }

  lempar(mu, v, mecha) {
    mu.dipegang = null;
    mu.dilempar = { mecha, t: 0 };
    mu.vel.copy(v);
    mu.pusing = 3;
  }

  injak(p, r, mecha) {
    for (const mu of this.musuh) {
      if (mu.mati || mu.def.terbang && mu.pos.y > 2 || mu.def.bos) continue;
      if (Math.hypot(mu.pos.x - p.x, mu.pos.z - p.z) < r + mu.r * 0.6) this.lukai(mu, 3, V(mu.pos.x - p.x, 0, mu.pos.z - p.z).normalize(), mecha, 'injak', 0.5);
    }
  }

  gelombang(p, r, dmg, mecha) {
    for (const mu of this.musuh) {
      if (mu.mati) continue;
      if (mu.def.terbang && mu.pos.y > 4) continue;
      const d = Math.hypot(mu.pos.x - p.x, mu.pos.z - p.z);
      if (d > r + mu.r) continue;
      this.lukai(mu, dmg * (1 - d / (r + mu.r)) + 1, V(mu.pos.x - p.x, 0.3, mu.pos.z - p.z).normalize(), mecha, 'gelombang', 0.8);
    }
  }

  ledakan(p, rad, kuat, sumber) {
    for (const mu of this.musuh) {
      if (mu.mati) continue;
      const c = this.pusat(mu);
      const d = c.distanceTo(p);
      if (d > rad + mu.r) continue;
      const f = 1 - Math.max(0, d - mu.r) / rad;
      this.lukai(mu, (4 + 9 * kuat) * f, c.clone().sub(p).normalize(), sumber, 'ledak', kuat);
    }
  }

  // benda yang dilempar/ditinju mecha (mobil, puing): melukai musuh yang ditabrak
  catatLemparan(body, mecha, kuat) {
    const ada = this.terlempar.find(t => t.body === body);
    if (ada) { ada.t = 0; ada.kuat = Math.max(ada.kuat, kuat); return; }
    this.terlempar.push({ body, mecha, kuat, t: 0, kena: new Set() });
  }

  matikan(mu, sumber) {
    if (mu.mati) return;
    mu.mati = true;
    if (mu.dipegang) { const m = mu.dipegang; for (const s of ['L', 'R']) if (m.pegang[s] && m.pegang[s].musuh === mu) m.pegang[s] = null; mu.dipegang = null; }
    const c = this.pusat(mu);
    const besar = { drone: 0.7, laba: 1, penghancur: 1.2, raksasa: 1.8, kepiting: 2.5, raja: 3 }[mu.jenis];
    if (mu.def.bos) {
      mu.ledakBos = 0; mu.ledakBosT = 0; // urutan ledakan beruntun di update
      this.app.onBosKalah?.(mu);
    } else {
      this.app.fx.ledak(c, besar);
      this.app.fx.cincin(V(c.x, 0.3, c.z), 6 * besar, 0xffa040, 0.5);
      this.app.suara?.main(besar > 1.1 ? 'ledak' : 'ledakKecil');
      this.buatBangkai(mu, c, besar);
      this.app.scene.remove(mu.root);
    }
    this.app.onMusuhMati?.(mu, sumber);
  }

  buatBangkai(mu, c, besar) {
    const { R: RA, world } = this.app;
    const n = Math.round(3 + besar * 2);
    for (let i = 0; i < n; i++) {
      const s = V(0.5 + Math.random() * 0.9, 0.4 + Math.random() * 0.6, 0.5 + Math.random() * 0.9).multiplyScalar(Math.min(1.6, 0.6 + besar * 0.4));
      const mesh = new THREE.Mesh(kotak(s.x * 2, s.y * 2, s.z * 2, 0.1), Math.random() < 0.5 ? mu.M.badan : mu.M.gelap);
      mesh.castShadow = true;
      this.app.scene.add(mesh);
      const p = c.clone().add(V(R() * 2, R() * 2 + 0.5, R() * 2));
      const body = world.createRigidBody(RA.RigidBodyDesc.dynamic().setTranslation(p.x, Math.max(0.6, p.y), p.z)
        .setLinvel(R() * 14, 6 + Math.random() * 8, R() * 14).setAngvel({ x: R() * 10, y: R() * 10, z: R() * 10 }));
      const col = world.createCollider(RA.ColliderDesc.cuboid(s.x, s.y, s.z).setDensity(0.8).setFriction(0.7), body);
      this.app.info.set(col.handle, { jenis: 'puing' });
      this.bangkai.push({ body, col, mesh, t: 0 });
    }
    while (this.bangkai.length > 70) {
      const b = this.bangkai.find(b => !this.app.mechaPegang?.(b.body));
      if (!b) break;
      this.buangBangkai(b);
    }
  }

  buangBangkai(b) {
    const i = this.bangkai.indexOf(b);
    if (i >= 0) this.bangkai.splice(i, 1);
    this.app.info.delete(b.col.handle);
    this.app.world.removeRigidBody(b.body);
    this.app.scene.remove(b.mesh);
    b.mesh.geometry.dispose();
  }

  // ---------------------------------------------------------------- tembakan musuh
  tembak(jenis, dari, ke, o = {}) {
    const p = { jenis, pos: dari.clone(), vel: V(), r: 0.55, dmg: 4, pemilik: 'musuh', umur: 0, sasaran: o.sasaran || null, keGedung: !!o.keGedung };
    if (jenis === 'peluru') {
      p.vel = ke.clone().sub(dari).normalize().multiplyScalar(o.laju || 30); p.r = 0.5; p.dmg = 4;
      p.mesh = new THREE.Mesh(GEO_PELURU, this.matPeluru.musuh);
    } else if (jenis === 'meriam' || jenis === 'gelembung') {
      const T = o.waktu || 1.6, g = 18;
      p.vel = V((ke.x - dari.x) / T, (ke.y - dari.y + 0.5 * g * T * T) / T, (ke.z - dari.z) / T);
      p.g = g; p.r = jenis === 'meriam' ? 0.7 : 0.65; p.dmg = jenis === 'meriam' ? 6 : 3.5;
      p.mesh = new THREE.Mesh(GEO_BOLA, jenis === 'meriam' ? this.matPeluru.meriam : this.matPeluru.gelembung);
      if (jenis === 'gelembung') p.mesh.scale.setScalar(1.2);
    } else if (jenis === 'rudal') {
      const arah = ke.clone().sub(dari).normalize();
      p.vel = arah.add(V(R() * 0.8, 0.9, R() * 0.8)).normalize().multiplyScalar(20); p.r = 0.6; p.dmg = 5;
      p.mesh = new THREE.Mesh(GEO_RUDAL, this.matPeluru.rudal);
    }
    p.mesh.position.copy(p.pos);
    this.app.scene.add(p.mesh);
    this.peluru.push(p);
    this.app.suara?.main(jenis === 'peluru' ? 'tembak' : jenis === 'rudal' ? 'rudal' : 'meriam');
    return p;
  }

  // ---------------------------------------------------------------- per langkah
  update(dt) {
    const app = this.app;
    const mechas = app.mechas ? app.mechas() : [];
    const mecha = mechas.find(m => !m.mati) || mechas[0];
    for (const mu of this.musuh) {
      if (mu.mati) { if (mu.def.bos && mu.ledakBos !== undefined) this.ledakanBos(mu, dt); continue; }
      mu.t += dt;
      mu.kilat = Math.max(0, mu.kilat - dt * 5);
      mu.pusing = Math.max(0, mu.pusing - dt);
      const k = mu.kilat;
      mu.M.badan.emissive.setRGB(k, k, k); mu.M.badan.emissiveIntensity = k > 0 ? 0.9 : 0;
      if (mu.dipegang) { this.animasi(mu, dt, 0); mu.root.position.copy(mu.pos); mu.root.rotation.x += dt * 6; continue; }
      if (mu.dilempar) { this.terbangLempar(mu, dt); continue; }
      if (!mecha) { this.animasi(mu, dt, 0); continue; }
      if (mu.jenis === 'drone') this.otakDrone(mu, dt, mecha);
      else if (mu.jenis === 'laba') this.otakLaba(mu, dt, mecha);
      else if (mu.jenis === 'penghancur' || mu.jenis === 'raksasa') this.otakPenghancur(mu, dt, mecha);
      else if (mu.jenis === 'kepiting') this.otakKepiting(mu, dt, mecha);
      else if (mu.jenis === 'raja') this.otakRaja(mu, dt, mecha);
      else if (mu.jenis === 'boneka') this.otakBoneka(mu, dt, mecha);
      mu.root.position.copy(mu.pos);
      mu.root.rotation.y += angDiff(mu.root.rotation.y, mu.yaw) * Math.min(1, dt * (mu.def.bos ? 2 : 5));
    }
    this.updatePeluru(dt, mechas);
    this.updateCincin(dt, mechas);
    // bangkai & benda terlempar
    for (const b of this.bangkai) {
      if (!b.body.isValid || b.body.isValid()) {
        const t = b.body.translation(), r = b.body.rotation();
        b.mesh.position.set(t.x, t.y, t.z); b.mesh.quaternion.set(r.x, r.y, r.z, r.w);
      }
    }
    for (const lt of this.terlempar) {
      lt.t += dt;
      if (!lt.body.isEnabled() || lt.body.isKinematic()) continue;
      const v = lt.body.linvel(), kec = Math.hypot(v.x, v.y, v.z);
      if (kec < 8) continue;
      const t = lt.body.translation(), p = V(t.x, t.y, t.z);
      for (const mu of this.musuh) {
        if (mu.mati || lt.kena.has(mu.id) || mu.dipegang) continue;
        if (this.pusat(mu).distanceTo(p) < mu.r + 2.0) {
          lt.kena.add(mu.id);
          this.lukai(mu, Math.min(14, 2 + kec * 0.25) * (0.6 + lt.kuat * 0.5), V(v.x, v.y, v.z).normalize(), lt.mecha, 'lempar', 0.8);
          app.onLemparKena?.(lt, mu);
        }
      }
    }
    this.terlempar = this.terlempar.filter(lt => lt.t < 5);
  }

  animasi(mu, dt, kec) {
    const P = mu.P;
    if (P.rotor) for (const r of P.rotor) r.rotation.y += dt * 30;
    if (P.kaki && (mu.jenis === 'laba' || mu.jenis === 'kepiting')) {
      mu.fase += dt * (1 + kec * 1.6);
      for (const kk of P.kaki) {
        const ph = mu.fase * 2.2 + kk.fase;
        kk.atas.rotation.x = -0.5 + Math.max(0, Math.sin(ph)) * 0.35 * Math.min(1, kec);
        kk.lutut.rotation.x = 0.5 - Math.max(0, Math.sin(ph)) * 0.2 * Math.min(1, kec);
        kk.pangkal.rotation.z = Math.cos(ph) * 0.12 * Math.min(1, kec);
      }
    }
    if (P.kaki && (mu.jenis === 'penghancur' || mu.jenis === 'raksasa' || mu.jenis === 'raja')) {
      mu.fase += dt * kec * (mu.jenis === 'raja' ? 0.5 : 1.3);
      P.kaki.forEach((kk, i) => { const ph = mu.fase + i * Math.PI; kk.paha.rotation.x = Math.sin(ph) * 0.5 * Math.min(1, kec / 2); kk.lutut.rotation.x = Math.max(0, -Math.sin(ph)) * 0.6 * Math.min(1, kec / 2); });
      P.pinggul.position.y = (mu.jenis === 'raja' ? 4.2 : 2.2) - Math.abs(Math.sin(mu.fase)) * 0.15 * Math.min(1, kec);
    }
  }

  gerakTanah(mu, ke, dt, laju) {
    const d = V(ke.x - mu.pos.x, 0, ke.z - mu.pos.z);
    const L = d.length();
    const ingin = L > 0.5 ? d.multiplyScalar(laju / L) : V();
    if (mu.pusing > 0) ingin.multiplyScalar(0);
    mu.vel.x += (ingin.x - mu.vel.x) * Math.min(1, dt * (mu.pusing > 0 ? 1.5 : 4));
    mu.vel.z += (ingin.z - mu.vel.z) * Math.min(1, dt * (mu.pusing > 0 ? 1.5 : 4));
    mu.pos.x += mu.vel.x * dt; mu.pos.z += mu.vel.z * dt;
    if (mu.pos.y > 0) { mu.vel.y -= 18 * dt; mu.pos.y = Math.max(0, mu.pos.y + mu.vel.y * dt); } else { mu.vel.y = 0; mu.pos.y = 0; }
    mu.terhalang = !!(this.app.kota && !mu.def.bos && laju > 0 && this.app.kota.blokir(mu.pos, mu.r * 0.8));
    if (this.app.kota && !mu.def.bos && laju === 0) this.app.kota.blokir(mu.pos, mu.r * 0.8);
    // jangan masuk ke badan mecha (supaya tetap bisa ditinju)
    for (const m of (this.app.mechas ? this.app.mechas() : [])) {
      if (m.mati) continue;
      const dx = mu.pos.x - m.pos.x, dz = mu.pos.z - m.pos.z, Ld = Math.hypot(dx, dz), min = 2.8 + mu.r * 0.8;
      if (Ld < min && Ld > 1e-3) { mu.pos.x = m.pos.x + dx / Ld * min; mu.pos.z = m.pos.z + dz / Ld * min; }
    }
    if (L > 0.5 && mu.pusing <= 0) mu.yaw = Math.atan2(d.x, d.z);
    return L;
  }

  pilihSasaranGedung(mu) {
    const kota = this.app.kota;
    if (!kota) return null;
    const dari = mu.pos.clone().lerp(V(0, 0, 10), 0.6);
    return kota.sasaran(dari, 90, true);
  }

  // ---------------- DRONE: melayang di depan mecha, menembak mecha atau gedung
  otakDrone(mu, dt, mecha) {
    if (!mu.titik || (mu.gantiT = (mu.gantiT || 0) - dt) <= 0) {
      const sud = (Math.random() - 0.5) * 2.0, jarak = 8 + Math.random() * 9;
      mu.titik = V(mecha.pos.x + Math.sin(sud) * jarak, 7 + Math.random() * 4.5, mecha.pos.z + Math.cos(sud) * jarak);
      mu.gantiT = 3 + Math.random() * 3;
      mu.keGedung = Math.random() < 0.35;
    }
    const ingin = mu.titik.clone().sub(mu.pos);
    const L = ingin.length();
    ingin.multiplyScalar(Math.min(mu.def.laju, L * 1.2) / Math.max(0.1, L));
    if (mu.pusing > 0) ingin.multiplyScalar(0.1);
    mu.vel.lerp(ingin, Math.min(1, dt * (mu.pusing > 0 ? 1 : 2.5)));
    mu.pos.addScaledVector(mu.vel, dt);
    mu.pos.y = Math.max(2, mu.pos.y + Math.sin(mu.t * 2.3) * dt * 0.8);
    const ke = mecha.pusatDada();
    mu.yaw = Math.atan2(ke.x - mu.pos.x, ke.z - mu.pos.z);
    mu.root.rotation.z = clamp(-mu.vel.x * 0.04, -0.4, 0.4);
    this.animasi(mu, dt, 1);
    mu.cd -= dt;
    if (mu.cd <= 0 && mu.pusing <= 0 && L < 12) {
      mu.cd = 2.4 + Math.random() * 1.6;
      let sas = ke.clone().add(V(R() * 2, R() * 2, R() * 2));
      if (mu.keGedung) { const s = this.pilihSasaranGedung(mu); if (s) sas = s.pos; }
      this.tembak('peluru', mu.pos.clone().add(V(0, -0.5, 0)), sas, { keGedung: mu.keGedung });
    }
  }

  // ---------------- LABA-LABA: berjalan ke gedung, menembakkan meriam melengkung
  otakLaba(mu, dt, mecha) {
    const dekatMecha = Math.hypot(mecha.pos.x - mu.pos.x, mecha.pos.z - mu.pos.z) < 22;
    if (!mu.sasaran || (mu.sasaran.b && mu.sasaran.b.keadaan !== 0) || (mu.gantiT = (mu.gantiT || 6) - dt) <= 0) {
      mu.sasaran = this.pilihSasaranGedung(mu); mu.gantiT = 8;
    }
    const tgt = dekatMecha || !mu.sasaran ? mecha.pos : mu.sasaran.pos;
    const L = Math.hypot(tgt.x - mu.pos.x, tgt.z - mu.pos.z);
    let kec = 0;
    const berhenti = dekatMecha ? 8 : 15;   // mendekati mecha sampai jarak tinju; gedung ditembak dari jauh
    if (L > berhenti) { this.gerakTanah(mu, tgt, dt, mu.def.laju); kec = 1; } else { this.gerakTanah(mu, mu.pos, dt, 0); mu.yaw = Math.atan2(tgt.x - mu.pos.x, tgt.z - mu.pos.z); }
    this.animasi(mu, dt, kec);
    if (mu.P.turet) mu.P.turet.rotation.y = Math.sin(mu.t * 0.7) * 0.2;
    mu.cd -= dt;
    if (mu.cd <= 0 && L < 24 && mu.pusing <= 0) {
      mu.cd = 3.2 + Math.random() * 1.5;
      const ke = dekatMecha || !mu.sasaran ? mecha.pusatDada().add(V(R() * 3, 0, R() * 3)) : mu.sasaran.pos.clone();
      this.tembak('meriam', mu.pos.clone().add(V(0, 3, 0)), ke, { waktu: 1.2 + L / 30, keGedung: !dekatMecha });
    }
  }

  // ---------------- PENGHANCUR: berjalan ke gedung lalu memukulnya; melawan mecha kalau dekat
  otakPenghancur(mu, dt, mecha) {
    const kota = this.app.kota;
    const dMecha = Math.hypot(mecha.pos.x - mu.pos.x, mecha.pos.z - mu.pos.z);
    // mengejar mecha tapi terhalang gedung: hancurkan gedung penghalang itu dulu
    mu.halangT = mu.mengejar && mu.terhalang ? (mu.halangT || 0) + dt : Math.max(0, (mu.halangT || 0) - dt * 0.5);
    if (mu.halangT > 1.5 && kota && !mu.dobrak) { mu.dobrak = kota.gedungTerdekat(mu.pos); mu.dobrakT = 15; mu.gedung = mu.dobrak; mu.incar = null; }
    if (mu.dobrak && (!mu.dobrak.berdiri || (mu.dobrakT -= dt) <= 0)) { mu.dobrak = null; mu.halangT = 0; }
    const lawanMecha = dMecha < 11 * mu.skala && !mu.dobrak;
    mu.mengejar = lawanMecha;
    if (!lawanMecha && (!mu.gedung || !mu.gedung.berdiri)) { mu.gedung = kota ? kota.gedungTerdekat(mu.pos.clone().lerp(V(0, 0, 10), 0.5), true) : null; mu.incar = null; }
    let tujuan = mecha.pos, jarakSerang = 5.5 * mu.skala + mecha.def.d.dadaW * 0.3, lihat = mecha.pos;
    if (!lawanMecha && mu.gedung) {
      // incar balok dasar yang masih utuh, berdiri di luar sisi terdekatnya (bukan memukul udara di bagian yang sudah hancur)
      if (!mu.incar || mu.incar.b.keadaan !== 0) { mu.incar = kota.incaranDasar(mu.gedung, mu.pos, mu.r * 0.8 + 0.4); mu.kejarT = 0; }
      if (mu.incar) { tujuan = mu.incar.titik; lihat = mu.incar.b.pos; jarakSerang = 1.2; }
      else { mu.gedung = null; tujuan = mu.pos; }
    }
    let L = Math.hypot(tujuan.x - mu.pos.x, tujuan.z - mu.pos.z);
    // macet (terhalang gedung lain): pukul saja kalau balok cukup dekat, kalau tidak cari gedung lain
    if (mu.incar && !lawanMecha && L > jarakSerang && (mu.kejarT = (mu.kejarT || 0) + dt) > 7) {
      if (Math.hypot(lihat.x - mu.pos.x, lihat.z - mu.pos.z) < mu.r + 6) L = 0;
      else { mu.gedung = kota.gedungTerdekat(V(mu.pos.x + R() * 40, 0, mu.pos.z - 10 + R() * 20), true); mu.incar = null; mu.kejarT = 0; }
    }
    let kec = 0;
    if (L > jarakSerang && !mu.ayun) { this.gerakTanah(mu, tujuan, dt, mu.def.laju); kec = 2.5; }
    else { this.gerakTanah(mu, mu.pos, dt, 0); mu.yaw = Math.atan2(lihat.x - mu.pos.x, lihat.z - mu.pos.z); }
    this.animasi(mu, dt, kec);
    // ayunan lengan
    mu.cd -= dt;
    if (!mu.ayun && mu.cd <= 0 && L <= jarakSerang + 0.5 && mu.pusing <= 0) { mu.ayun = { t: 0, ke: lawanMecha ? 'mecha' : 'gedung', kena: false }; }
    const lg = mu.P.lengan;
    if (mu.ayun) {
      const a = mu.ayun; a.t += dt;
      const naik = a.t < 0.55 ? a.t / 0.55 : Math.max(0, 1 - (a.t - 0.55) / 0.15);
      for (const l of lg) { l.bahu.rotation.x = -2.4 * naik; l.siku.rotation.x = -0.6 * naik; }
      if (a.t > 0.62 && !a.kena) {
        a.kena = true;
        const depan = V(Math.sin(mu.yaw), 0, Math.cos(mu.yaw));
        const titik = a.ke === 'gedung' && mu.incar ? mu.incar.b.pos.clone().setY(1.6 * mu.skala)
          : mu.pos.clone().addScaledVector(depan, mu.r + 1.2).setY(2.5 * mu.skala);
        this.app.fx.debu(titik.clone().setY(0.3), 6, 1);
        this.app.suara?.main('hantam');
        if (a.ke === 'mecha') {
          if (mecha.jarakBadan(titik).d < 3.5 * mu.skala) mecha.kena(mu.jenis === 'raksasa' ? 10 : 5, titik, 'hantam');
        } else if (kota) {
          kota.ledak(titik, mu.jenis === 'raksasa' ? 4 : 2.8, 0.8, 'musuh');
          this.app.guncang?.(0.15);
        }
      }
      if (a.t > 1.0) { mu.ayun = null; mu.cd = 1.6 + Math.random() * 0.9; }
    } else {
      for (const l of lg) { l.bahu.rotation.x = Math.sin(mu.fase + (l.sx > 0 ? Math.PI : 0)) * 0.4 * Math.min(1, kec / 2); l.siku.rotation.x = -0.3; }
    }
  }

  // ---------------- BONEKA LATIHAN: diam di tempat, bergoyang saat dipukul, menembak pelan kalau mu.menembak
  otakBoneka(mu, dt, mecha) {
    const g = mu.P.goyang;
    // dorongan pukulan → goyangan pegas (posisi tetap)
    const a = -mu.root.rotation.y, ca = Math.cos(a), sa = Math.sin(a);
    g.vx += (mu.vel.x * ca + mu.vel.z * sa) * 0.06; g.vz += (-mu.vel.x * sa + mu.vel.z * ca) * 0.06;
    mu.vel.set(0, 0, 0);
    g.vx += (-g.x * 40 - g.vx * 5) * dt; g.vz += (-g.z * 40 - g.vz * 5) * dt;
    g.x = clamp(g.x + g.vx * dt, -0.6, 0.6); g.z = clamp(g.z + g.vz * dt, -0.6, 0.6);
    mu.P.tubuh.rotation.set(g.z, 0, -g.x);
    if (mu.rumah) mu.pos.copy(mu.rumah); else mu.rumah = mu.pos.clone();
    mu.yaw = Math.atan2(mecha.pos.x - mu.pos.x, mecha.pos.z - mu.pos.z);
    if (mu.menembak) {
      mu.cd -= dt;
      mu.M.glow.emissiveIntensity = mu.cd < 0.7 ? 2.6 + (0.7 - mu.cd) * 9 : 2.6;   // mata menyala = mau menembak
      if (mu.cd <= 0) {
        mu.cd = 2.6;
        const dari = mu.P.mata.getWorldPosition(V()).add(V(0, 0.2, 0));
        this.tembak('peluru', dari, mecha.pusatDada(), { laju: 15 });
      }
    } else mu.M.glow.emissiveIntensity = 2.6;
  }

  // ---------------- BOS: KEPITING BAJA
  otakKepiting(mu, dt, mecha) {
    const ke = mecha.pos;
    const L = Math.hypot(ke.x - mu.pos.x, ke.z - mu.pos.z);
    mu.polaT -= dt;
    const P = mu.P;
    let kec = 0;
    if (!mu.aksi) {
      if (L > 12) { this.gerakTanah(mu, ke, dt, mu.def.laju); kec = 1; }
      else {
        // geser menyamping
        const samping = V(Math.cos(mu.yaw), 0, -Math.sin(mu.yaw)).multiplyScalar(Math.sin(mu.t * 0.6) * 3 + mu.pos.x * -0.1);
        this.gerakTanah(mu, mu.pos.clone().add(samping), dt, 2); kec = 0.6;
        mu.yaw = Math.atan2(ke.x - mu.pos.x, ke.z - mu.pos.z);
      }
      if (mu.polaT <= 0) {
        const pilihan = L < 14 ? ['capit', 'rudal', 'capit', 'gelembung'] : ['rudal', 'gelembung', 'maju'];
        mu.aksi = { jenis: pilihan[mu.pola++ % pilihan.length], t: 0, sudah: 0 };
        if (mu.aksi.jenis === 'maju') { mu.aksi = null; mu.polaT = 2.5; }
      }
    } else {
      this.gerakTanah(mu, mu.pos, dt, 0);
      const a = mu.aksi; a.t += dt;
      if (a.jenis === 'rudal') {
        const kedip = a.t < 1.0 ? (Math.sin(a.t * 30) > 0 ? 6 : 1.5) : 2.6;
        mu.M.glow.emissiveIntensity = kedip;
        if (a.t > 1.0 && a.sudah < 6 && a.t > 1.0 + a.sudah * 0.18) {
          const v = P.ventilasi[a.sudah % P.ventilasi.length].getWorldPosition(V());
          const keGedung = a.sudah >= 4;
          let sas = mecha.pusatDada();
          if (keGedung) { const s = this.pilihSasaranGedung(mu); if (s) sas = s.pos; }
          this.tembak('rudal', v, sas, { sasaran: keGedung ? null : mecha, keGedung }).posTuju = sas;
          a.sudah++;
        }
        if (a.t > 2.4) this.selesaiAksi(mu, 3);
      } else if (a.jenis === 'gelembung') {
        if (a.t > 0.5 && a.sudah < 7 && a.t > 0.5 + a.sudah * 0.14) {
          const sud = (a.sudah - 3) * 0.3;
          const sas = mecha.pos.clone().add(V(Math.sin(mu.yaw + sud) * 4 + R() * 4, 0, R() * 6));
          this.tembak('gelembung', mu.pos.clone().add(V(0, 5, 0)), sas, { waktu: 1.4 });
          a.sudah++;
        }
        if (a.t > 2.2) this.selesaiAksi(mu, 3.5);
      } else if (a.jenis === 'capit') {
        const naik = a.t < 0.8 ? a.t / 0.8 : Math.max(0, 1 - (a.t - 0.8) / 0.15);
        for (const c of P.capit) { c.bahu.rotation.x = -0.9 * naik; c.jepit.rotation.x = -0.5 * naik; c.bawah.rotation.x = 0.4 * naik; }
        mu.M.glow.emissiveIntensity = a.t < 0.8 ? 2.6 + naik * 4 : 2.6;
        if (a.t > 0.85 && !a.sudah) {
          a.sudah = 1;
          const depan = V(Math.sin(mu.yaw), 0, Math.cos(mu.yaw));
          const titik = mu.pos.clone().addScaledVector(depan, 9).setY(4);
          this.app.fx.debu(titik.clone().setY(0.3), 12, 1.5);
          this.app.suara?.main('hantam');
          this.app.guncang?.(0.6);
          if (mecha.jarakBadan(titik).d < 4.5) mecha.kena(12, titik, 'capit');
        }
        if (a.t > 1.3) this.selesaiAksi(mu, 2.5);
      }
    }
    // panggil drone sekali saat setengah nyawa
    if (!mu.panggil && mu.hp < mu.hpMaks * 0.5) {
      mu.panggil = true;
      for (let i = 0; i < 3; i++) this.spawn('drone', mu.pos.clone().add(V((i - 1) * 6, 14, 4)));
      this.app.onPesan?.('KEPITING MEMANGGIL DRONE!');
    }
    this.animasi(mu, dt, kec);
    if (!mu.aksi) for (const c of P.capit) { c.bahu.rotation.x = Math.sin(mu.t * 1.5 + c.sx) * 0.1; c.jepit.rotation.x = -0.15 - Math.abs(Math.sin(mu.t * 2.5)) * 0.2; }
  }

  selesaiAksi(mu, jeda) { mu.aksi = null; mu.polaT = jeda; mu.M.glow.emissiveIntensity = 2.6; }

  // ---------------- BOS: RAJA BESI
  otakRaja(mu, dt, mecha) {
    const ke = mecha.pos;
    const L = Math.hypot(ke.x - mu.pos.x, ke.z - mu.pos.z);
    mu.polaT -= dt;
    const P = mu.P;
    let kec = 0;
    const lengan = P.lengan;
    if (!mu.aksi) {
      if (L > 19) { this.gerakTanah(mu, ke, dt, mu.def.laju); kec = 2; } else { this.gerakTanah(mu, mu.pos, dt, 0); mu.yaw = Math.atan2(ke.x - mu.pos.x, ke.z - mu.pos.z); }
      for (const l of lengan) { l.bahu.rotation.x = Math.sin(mu.fase + (l.sx > 0 ? Math.PI : 0)) * 0.3 * Math.min(1, kec); l.siku.rotation.x = -0.25; l.bahu.rotation.z = 0; }
      if (mu.polaT <= 0) {
        const urutan = ['hentak', 'rudal', 'sinar', 'hentak', 'sinar', 'rudal'];
        mu.aksi = { jenis: urutan[mu.pola++ % urutan.length], t: 0, sudah: 0 };
      }
    } else {
      this.gerakTanah(mu, mu.pos, dt, 0);
      mu.yaw = Math.atan2(ke.x - mu.pos.x, ke.z - mu.pos.z);
      const a = mu.aksi; a.t += dt;
      if (a.jenis === 'hentak') {
        const naik = a.t < 1.1 ? a.t / 1.1 : Math.max(0, 1 - (a.t - 1.1) / 0.12);
        for (const l of lengan) { l.bahu.rotation.x = -2.9 * naik; l.siku.rotation.x = -0.3 * naik; }
        if (a.t > 1.2 && !a.sudah) {
          a.sudah = 1;
          const depan = V(Math.sin(mu.yaw), 0, Math.cos(mu.yaw));
          const titik = mu.pos.clone().addScaledVector(depan, 5).setY(0.3);
          this.app.fx.debuBesar(titik, 7);
          this.app.fx.cincin(titik, 36, 0xffb070, 1.5);
          this.cincin.push({ p: titik, r: 0, maks: 36, laju: 24, kena: new Set(), dmg: 12 });
          this.app.suara?.main('hentakBesar');
          this.app.guncang?.(1);
          this.app.kota?.robohkan(titik, 14, null);
        }
        if (a.t > 2.0) this.selesaiAksi(mu, 2.5);
      } else if (a.jenis === 'rudal') {
        for (const pl of P.peluncur) pl.rotation.x = -0.5 * Math.min(1, a.t * 2);
        if (a.t > 0.8 && a.sudah < 8 && a.t > 0.8 + a.sudah * 0.16) {
          const pl = P.peluncur[a.sudah % 2].getWorldPosition(V()).add(V(0, 1, 0));
          const keGedung = a.sudah % 3 === 2;
          let sas = mecha.pusatDada();
          if (keGedung) { const s = this.pilihSasaranGedung(mu); if (s) sas = s.pos; }
          this.tembak('rudal', pl, sas, { sasaran: keGedung ? null : mecha, keGedung }).posTuju = sas;
          a.sudah++;
        }
        if (a.t > 2.6) { for (const pl of P.peluncur) pl.rotation.x = 0; this.selesaiAksi(mu, 2.5); }
      } else if (a.jenis === 'sinar') {
        // mengisi (inti menyala), lalu menyapu sinar dari dada ke kiri-kanan
        mu.M.glow.emissiveIntensity = a.t < 1.3 ? 2.6 + a.t * 5 : 8;
        if (a.t < 1.3) { if (Math.random() < 0.6) this.app.fx.energi(P.inti.getWorldPosition(V()), 0xff4040, null); }
        else if (a.t < 3.6) {
          const k = (a.t - 1.3) / 2.3;
          const sudut = mu.yaw + (k - 0.5) * 0.9 * (a.arah || (a.arah = Math.random() < 0.5 ? 1 : -1));
          const asal = P.inti.getWorldPosition(V());
          const tujuan = V(mu.pos.x + Math.sin(sudut) * 60, 1.5, mu.pos.z + Math.cos(sudut) * 60);
          const arah = tujuan.sub(asal).normalize();
          this.sinarBosTembak(mu, asal, arah, dt, mecha);
        } else { this.sembunyikanSinarBos(); this.selesaiAksi(mu, 3); }
        for (const l of lengan) { l.bahu.rotation.x = -0.5; l.bahu.rotation.z = l.sx * 0.5; }
      }
    }
    // memanggil bala bantuan saat nyawa 66% dan 33%
    for (const [batas, kunci] of [[0.66, 'p1'], [0.33, 'p2']]) {
      if (!mu[kunci] && mu.hp < mu.hpMaks * batas) {
        mu[kunci] = true;
        this.spawn('drone', mu.pos.clone().add(V(-8, 16, 6))); this.spawn('drone', mu.pos.clone().add(V(8, 16, 6)));
        this.spawn('laba', mu.pos.clone().add(V(-10, 0, 8))); this.spawn('laba', mu.pos.clone().add(V(10, 0, 8)));
        this.app.onPesan?.('RAJA BESI MEMANGGIL PASUKAN!');
      }
    }
    this.animasi(mu, dt, kec);
  }

  sinarBosTembak(mu, asal, arah, dt, mecha) {
    const app = this.app;
    if (!this.sinarBos) {
      const g = new THREE.Group();
      const inti = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 1, 12, 1, true), new THREE.MeshBasicMaterial({ color: new THREE.Color(3.5, 1.4, 1.4), fog: false }));
      const luar = new THREE.Mesh(new THREE.CylinderGeometry(1.6, 1.6, 1, 16, 1, true), new THREE.MeshBasicMaterial({ color: new THREE.Color(2.5, 0.2, 0.3), transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
      inti.position.y = 0.5; luar.position.y = 0.5; g.add(inti, luar);
      app.scene.add(g);
      this.sinarBos = g;
    }
    let jarak = 80;
    if (arah.y < -0.01) jarak = Math.min(jarak, (asal.y - 0.2) / -arah.y);
    // mecha / perisai
    let kenaMecha = null;
    for (const m of (app.mechas ? app.mechas() : [])) {
      if (m.mati) continue;
      const t = rayMecha(asal, arah, m, jarak);
      if (t !== null && t < jarak) { jarak = t; kenaMecha = m; }
    }
    // gedung
    const ray = new app.R.Ray({ x: asal.x, y: asal.y, z: asal.z }, { x: arah.x, y: arah.y, z: arah.z });
    const hit = app.world.castRay(ray, jarak, true, undefined, undefined, undefined, undefined, (col) => { const inf = app.info.get(col.handle); return !!(inf && (inf.jenis === 'balok' || inf.jenis === 'mobil')); });
    let kenaGedung = null;
    if (hit && hit.timeOfImpact < jarak) { jarak = hit.timeOfImpact; kenaGedung = hit.collider; kenaMecha = null; }
    const ujung = asal.clone().addScaledVector(arah, jarak);
    if (kenaMecha) { const h = kenaMecha.kena(16 * dt, ujung, 'sinar'); if (h === 'perisai') kenaMecha.uPerisai.uHit.value = 1; }
    if (kenaGedung) {
      const inf = app.info.get(kenaGedung.handle);
      if (inf && inf.jenis === 'balok') { const b = app.kota.balok[inf.i]; b.panas = (b.panas || 0) + dt; if (b.panas > 0.15) app.kota.hancurkan(inf.i, arah.clone().multiplyScalar(50).add(V(0, 15, 0)), 'musuh'); }
    }
    if (Math.random() < 0.8) app.fx.percik(ujung, 0xff5040, 3, 1);
    const g = this.sinarBos;
    g.visible = true;
    g.position.copy(asal);
    g.quaternion.setFromUnitVectors(V(0, 1, 0), arah);
    const kd = 1 + Math.sin(mu.t * 50) * 0.15;
    g.scale.set(kd, jarak, kd);
    app.suara?.sinarBos(true);
  }
  sembunyikanSinarBos() { if (this.sinarBos) this.sinarBos.visible = false; this.app.suara?.sinarBos(false); }

  ledakanBos(mu, dt) {
    mu.ledakBosT += dt;
    if (mu.ledakBos < 8 && mu.ledakBosT > mu.ledakBos * 0.28) {
      const c = this.pusat(mu).add(V(R() * mu.r * 1.4, R() * mu.r, R() * mu.r * 1.2));
      this.app.fx.ledak(c, 1.3);
      this.app.suara?.main('ledak');
      this.app.guncang?.(0.5);
      mu.ledakBos++;
      mu.root.rotation.z = R() * 0.1; mu.root.position.y = -mu.ledakBos * 0.15;
    } else if (mu.ledakBos >= 8 && !mu.selesai) {
      mu.selesai = true;
      const c = this.pusat(mu);
      this.app.fx.ledak(c, 4);
      this.app.fx.cincin(V(c.x, 0.3, c.z), 40, 0xffc070, 1.2);
      this.app.fx.debuBesar(V(c.x, 0, c.z), 12);
      this.app.suara?.main('ledakBesar');
      this.app.guncang?.(1.2);
      this.buatBangkai(mu, c, 3);
      this.app.scene.remove(mu.root);
      this.sembunyikanSinarBos();
      this.app.onBosHancur?.(mu);
    }
  }

  terbangLempar(mu, dt) {
    const L = mu.dilempar;
    L.t += dt;
    mu.vel.y -= 20 * dt;
    mu.pos.addScaledVector(mu.vel, dt);
    mu.root.position.copy(mu.pos);
    mu.root.rotation.x += dt * 9; mu.root.rotation.z += dt * 5;
    this.animasi(mu, dt, 0);
    let tabrak = mu.pos.y < 0.3 && L.t > 0.1;
    let korban = null;
    for (const o of this.musuh) {
      if (o === mu || o.mati || o.dipegang) continue;
      if (this.pusat(o).distanceTo(this.pusat(mu)) < o.r + mu.r) { tabrak = true; korban = o; break; }
    }
    if (!tabrak && this.app.kota) {
      const p = this.pusat(mu);
      this.app.world.intersectionsWithShape({ x: p.x, y: p.y, z: p.z }, { x: 0, y: 0, z: 0, w: 1 }, new this.app.R.Ball(mu.r * 0.8), (col) => {
        const inf = this.app.info.get(col.handle);
        if (inf && (inf.jenis === 'balok' || inf.jenis === 'mobil')) { tabrak = true; return false; }
        return true;
      });
    }
    if (tabrak || L.t > 4) {
      const p = this.pusat(mu);
      if (korban) this.lukai(korban, 8, mu.vel.clone().normalize(), L.mecha, 'lempar', 1);
      this.app.ledakan?.(p, 4.5, 0.9, L.mecha, 'lempar');
      if (!mu.mati) this.matikan(mu, L.mecha);
    }
  }

  updatePeluru(dt, mechas) {
    const app = this.app;
    const sisa = [];
    for (const p of this.peluru) {
      p.umur += dt;
      if (p.g) p.vel.y -= p.g * dt;
      if (p.jenis === 'rudal') {
        const tuju = p.pemilik !== 'musuh' ? this.terdekat(p.pos)?.pos : (p.sasaran && !p.sasaran.mati ? p.sasaran.pusatDada() : p.posTuju);
        if (tuju && p.umur > 0.35) {
          const ingin = tuju.clone().sub(p.pos).normalize().multiplyScalar(p.vel.length() + dt * 6);
          p.vel.lerp(ingin, Math.min(1, dt * (p.pemilik !== 'musuh' ? 4 : 1.7)));
        }
        if (Math.random() < 0.7) app.fx.jejak(p.pos, 0x8a8a8a, 0.7);
      }
      if (p.jenis === 'meriam' && Math.random() < 0.5) app.fx.jejak(p.pos, 0x555555, 0.5);
      p.pos.addScaledVector(p.vel, dt);
      p.mesh.position.copy(p.pos);
      if (p.jenis !== 'meriam' && p.jenis !== 'gelembung') p.mesh.quaternion.setFromUnitVectors(V(0, 0, 1), p.vel.clone().normalize());
      let ledak = false, korbanMecha = null;
      if (p.pemilik === 'musuh') {
        for (const m of mechas) {
          if (m.mati) continue;
          // pantul perisai
          if (m.dalamPerisai(p.pos)) { this.pantulkan(p, m, 'perisai'); m.uPerisai.uHit.value = 1; break; }
          // tangkis dengan tinju yang sedang melesat
          let ditangkis = false;
          for (const pm of m.pemukul) {
            if (pm.jenis !== 'tinju') continue;
            const pk = m.prevPukul[pm.id];
            if (!pk || pk.distanceTo(p.pos) > pm.r + p.r + 0.6) continue;
            if (m.roket[pm.s].keadaan !== 'siap' && m.roket[pm.s].keadaan !== 'isi') continue;
            const kec = m.kecPemukul ? m.kecPemukul(pm) : 10;
            if (kec > 7) { ditangkis = true; break; }
          }
          if (ditangkis) { this.pantulkan(p, m, 'tinju'); break; }
          const h = m.jarakBadan(p.pos);
          if (h.d < p.r) { korbanMecha = m; ledak = true; break; }
        }
      } else {
        for (const mu of this.musuh) {
          if (mu.mati || mu.dipegang) continue;
          if (this.pusat(mu).distanceTo(p.pos) < mu.r + p.r) { this.lukai(mu, p.dmg * (mu.def.bos ? 0.8 : 1.6), p.vel.clone().normalize(), p.pemilik, 'pantul', 0.8); ledak = true; break; }
        }
      }
      if (!ledak && p.pos.y < 0.3) ledak = true;
      let kenaGedung = false;
      if (!ledak && p.umur > 0.1) {
        app.world.intersectionsWithShape({ x: p.pos.x, y: p.pos.y, z: p.pos.z }, { x: 0, y: 0, z: 0, w: 1 }, new app.R.Ball(p.r), (col) => {
          const inf = app.info.get(col.handle);
          if (inf && (inf.jenis === 'balok' || inf.jenis === 'mobil')) { kenaGedung = true; ledak = true; p.kenaInf = inf; return false; }
          return true;
        });
      }
      if (ledak || p.umur > 7) {
        if (ledak) this.ledakPeluru(p, korbanMecha, kenaGedung);
        app.scene.remove(p.mesh);
      } else sisa.push(p);
    }
    this.peluru = sisa;
  }

  pantulkan(p, m, cara) {
    const t = this.terdekat(p.pos);
    const kec = Math.max(30, p.vel.length() * 1.3);
    if (t) p.vel = this.pusat(t).sub(p.pos).normalize().multiplyScalar(kec);
    else p.vel.multiplyScalar(-1.2);
    p.g = 0;
    p.pemilik = m;
    p.umur = 0;
    p.mesh.material = this.matPeluru.pantul;
    this.app.fx.kilau(p.pos, m.warna.glow, 16, 1.2);
    this.app.suara?.main(cara === 'perisai' ? 'tangkisPerisai' : 'tangkis');
    this.app.onTangkis?.(m, cara);
  }

  ledakPeluru(p, korban, kenaGedung) {
    const app = this.app;
    const besar = p.jenis === 'peluru' ? 0.35 : p.jenis === 'gelembung' ? 0.7 : 0.8;
    app.fx.ledak(p.pos, besar);
    app.suara?.main(p.jenis === 'peluru' ? 'letup' : 'ledakKecil');
    if (korban) korban.kena(p.dmg, p.pos, p.jenis);
    if (p.jenis === 'peluru') {
      if (kenaGedung && p.kenaInf && p.kenaInf.jenis === 'balok' && Math.random() < 0.45) app.kota.hancurkan(p.kenaInf.i, p.vel.clone().normalize().multiplyScalar(30), 'musuh');
    } else {
      const rad = p.jenis === 'rudal' ? 3.2 : 3.4;
      if (p.pemilik !== 'musuh') this.ledakan(p.pos, rad + 1, 0.45, p.pemilik);
      app.kota?.ledak(p.pos, rad, 0.7, p.pemilik === 'musuh' ? 'musuh' : 'pantul');
      for (const m of (app.mechas ? app.mechas() : [])) {
        if (m === korban || m.mati) continue;
        const h = m.jarakBadan(p.pos);
        if (h.d < rad * 0.6 && p.pemilik === 'musuh') m.kena(p.dmg * 0.5, p.pos, p.jenis);
      }
    }
  }

  updateCincin(dt, mechas) {
    for (const c of this.cincin) {
      c.r += c.laju * dt;
      for (const m of mechas) {
        if (m.mati || c.kena.has(m)) continue;
        const d = Math.hypot(m.pos.x - c.p.x, m.pos.z - c.p.z);
        if (Math.abs(d - c.r) < 2.2) {
          c.kena.add(m);
          // perisai yang menyala menahan gelombang kejut
          const h = m.kena(c.dmg, m.perisaiAktif ? m.perisai.getWorldPosition(V()) : m.pos.clone().setY(1), 'gelombang');
          if (h === 'kena') m.dorongan(V(m.pos.x - c.p.x, 0, m.pos.z - c.p.z).normalize().multiplyScalar(9));
        }
      }
    }
    this.cincin = this.cincin.filter(c => c.r < c.maks);
  }

  terdekat(p, maks = 1e9) {
    let best = null, bd = maks;
    for (const mu of this.musuh) {
      if (mu.mati || mu.dipegang || mu.dilempar) continue;
      const d = this.pusat(mu).distanceTo(p);
      if (d < bd) { bd = d; best = mu; }
    }
    return best;
  }

  // musuh terdekat di kerucut depan (untuk tinju roket)
  dalamKerucut(p, arah, sudut = 0.7, maks = 70) {
    let best = null, bd = maks;
    const a = arah.clone().normalize();
    for (const mu of this.musuh) {
      if (mu.mati || mu.dipegang) continue;
      const c = this.pusat(mu), d = c.clone().sub(p), L = d.length();
      if (L > bd || d.normalize().dot(a) < Math.cos(sudut)) continue;
      bd = L; best = c;
    }
    return best;
  }

  dispose() {
    for (const mu of this.musuh) this.app.scene.remove(mu.root);
    for (const p of this.peluru) this.app.scene.remove(p.mesh);
    for (const b of [...this.bangkai]) { this.app.info.delete(b.col.handle); this.app.world.removeRigidBody(b.body); this.app.scene.remove(b.mesh); }
    if (this.sinarBos) this.app.scene.remove(this.sinarBos);
    this.app.suara?.sinarBos(false);
    this.musuh = []; this.peluru = []; this.bangkai = []; this.terlempar = []; this.cincin = [];
  }
}

function angDiff(a, b) { let d = b - a; while (d > Math.PI) d -= Math.PI * 2; while (d < -Math.PI) d += Math.PI * 2; return d; }

function rayMecha(asal, arah, m, maks) {
  if (m.perisaiAktif) {
    const c = m.perisai.getWorldPosition(V());
    const oc = V().subVectors(c, asal);
    const t = oc.dot(arah);
    if (t > 0 && t < maks) {
      const d2 = oc.lengthSq() - t * t;
      if (d2 < 6.5 * 6.5) return Math.max(0, t - Math.sqrt(6.5 * 6.5 - d2));
    }
  }
  let best = null;
  for (const sg of m.segmen) {
    const c = V().addVectors(sg.a, sg.b).multiplyScalar(0.5);
    const r = sg.r + sg.a.distanceTo(sg.b) * 0.5;
    const oc = V().subVectors(c, asal);
    const t = oc.dot(arah);
    if (t < 0 || t > maks) continue;
    const d2 = oc.lengthSq() - t * t;
    if (d2 > r * r) continue;
    const tt = t - Math.sqrt(r * r - d2);
    if (best === null || tt < best) best = Math.max(0, tt);
  }
  return best;
}
