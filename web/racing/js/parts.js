// Bagian kendaraan RACING TEAM: data fisika + model 3D bergaya (low-poly, warna cerah).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

export const C = 0.6;            // ukuran satu kotak grid (meter)

// arah: 0 +x (maju), 1 -x, 2 +y (atas), 3 -y, 4 +z, 5 -z
export const DIRS = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];
export const DIR_NAMA = ['MAJU', 'MUNDUR', 'ATAS', 'BAWAH', 'KANAN', 'KIRI'];

// jenis: blok (kaku, menyambung ke tetangga), roda (berputar di poros z), sambung (pegas/engsel antara dua sisi)
// arah: daftar arah yang boleh dipilih (R untuk memutar); kuat = gaya tabrakan (N, untuk kendaraan 95 kg) sebelum lepas
export const PARTS = {
  kayu:   { nama: 'KAYU', kat: 'Dasar', jenis: 'blok', massa: 7, kuat: 26000, ket: 'Rangka ringan, mudah patah' },
  besi:   { nama: 'BESI', kat: 'Dasar', jenis: 'blok', massa: 20, kuat: 80000, ket: 'Rangka berat dan kuat' },
  roda:   { nama: 'RODA KECIL', kat: 'Dasar', jenis: 'roda', massa: 5, r: 0.36, kuat: 24000, ket: 'Roda lincah' },
  rodaB:  { nama: 'RODA BESAR', kat: 'Dasar', jenis: 'roda', massa: 9, r: 0.5, kuat: 32000, ket: 'Melewati batu & bukit' },
  kursi:  { nama: 'KURSI', kat: 'Dasar', jenis: 'blok', massa: 12, kuat: 45000, maks: 1, ket: 'Tempat ROBO, wajib satu' },
  mesin:  { nama: 'MESIN', kat: 'Tenaga', jenis: 'blok', massa: 22, kuat: 50000, ket: 'Memutar semua roda (gas)' },
  roket:  { nama: 'ROKET', kat: 'Tenaga', jenis: 'blok', massa: 7, kuat: 28000, arah: [0, 2, 1, 3, 4, 5], bakar: 3.0,
            gaya: 620, ket: 'Dorongan kuat, bahan bakar 3 detik' },
  soda:   { nama: 'BOTOL SODA', kat: 'Unik', jenis: 'blok', massa: 4, kuat: 24000, arah: [0, 2, 1, 3, 4, 5], bakar: 1.1,
            gaya: 1250, ket: 'Semburan sekali pakai' },
  baling: { nama: 'BALING-BALING', kat: 'Tenaga', jenis: 'blok', massa: 7, kuat: 24000, arah: [2, 0, 1], gaya: 380,
            ket: 'Mengangkat ke atas saat gas' },
  kipas:  { nama: 'KIPAS', kat: 'Tenaga', jenis: 'blok', massa: 7, kuat: 24000, arah: [0, 1, 2, 3, 4, 5], gaya: 300,
            ket: 'Mendorong saat gas' },
  balon:  { nama: 'BALON', kat: 'Melayang', jenis: 'blok', massa: 1, kuat: 15000, gaya: 190, ket: 'Mengangkat terus, AKSI = lepas' },
  sayap:  { nama: 'SAYAP', kat: 'Melayang', jenis: 'blok', massa: 3, kuat: 20000, ket: 'Terbang melayang saat cepat' },
  payung: { nama: 'PAYUNG', kat: 'Melayang', jenis: 'blok', massa: 3, kuat: 20000, ket: 'AKSI = buka, jatuh pelan' },
  pegas:  { nama: 'PEGAS', kat: 'Unik', jenis: 'sambung', massa: 3, kuat: 40000, arah: [2, 3, 0, 1, 4, 5],
            ket: 'Peredam kejut, sambung dua sisi' },
  engsel: { nama: 'ENGSEL', kat: 'Unik', jenis: 'sambung', massa: 3, kuat: 40000, arah: [2, 3, 0, 1, 4, 5],
            ket: 'Sambungan yang bisa berayun' },
  magnet: { nama: 'MAGNET', kat: 'Unik', jenis: 'blok', massa: 10, kuat: 45000, ket: 'AKSI = tarik besi di dekatnya' },
  tnt:    { nama: 'TNT', kat: 'Unik', jenis: 'blok', massa: 6, kuat: 22000, ket: 'AKSI = DUAR! (hati-hati)' },
};
export const URUTAN = ['kayu', 'besi', 'roda', 'rodaB', 'kursi', 'mesin', 'roket', 'baling', 'kipas', 'balon', 'sayap',
  'payung', 'pegas', 'engsel', 'magnet', 'tnt', 'soda'];

export const arahAwal = t => (PARTS[t].arah ? PARTS[t].arah[0] : 2);

// ------------------------------------------------------------------ tekstur buatan (kanvas)
function kanvas(w, h, f) {
  const cv = document.createElement('canvas');
  cv.width = w; cv.height = h;
  f(cv.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(cv);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

let TEX = null;
export function tekstur() {
  if (TEX) return TEX;
  const r = rng(7);
  const kayu = kanvas(256, 256, (g, w, h) => {
    const papan = 4;
    for (let i = 0; i < papan; i++) {
      const y0 = i * h / papan;
      const base = [196 + r() * 22, 138 + r() * 18, 78 + r() * 14];
      g.fillStyle = `rgb(${base[0]},${base[1]},${base[2]})`;
      g.fillRect(0, y0, w, h / papan);
      for (let k = 0; k < 26; k++) {           // serat
        g.strokeStyle = `rgba(110,62,26,${0.08 + r() * 0.14})`;
        g.lineWidth = 1 + r() * 2;
        g.beginPath();
        const yy = y0 + r() * h / papan;
        g.moveTo(0, yy);
        for (let x = 0; x <= w; x += 32) g.lineTo(x, yy + Math.sin(x * 0.03 + k) * 2 + (r() - 0.5) * 2);
        g.stroke();
      }
      g.fillStyle = 'rgba(80,42,14,0.55)';     // celah papan
      g.fillRect(0, y0, w, 3);
      g.fillStyle = 'rgba(60,40,20,0.8)';      // paku
      for (const x of [18, w - 18]) { g.beginPath(); g.arc(x, y0 + h / papan / 2, 4, 0, 7); g.fill(); }
    }
  });
  const besi = kanvas(256, 256, (g, w, h) => {
    g.fillStyle = '#8b97a8'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 1800; i++) {
      g.fillStyle = `rgba(${r() < 0.5 ? '255,255,255' : '30,40,60'},${r() * 0.06})`;
      g.fillRect(r() * w, r() * h, 1 + r() * 30, 1);
    }
    g.strokeStyle = 'rgba(40,50,70,0.5)'; g.lineWidth = 6; g.strokeRect(8, 8, w - 16, h - 16);
    g.fillStyle = '#5d6878';
    for (const [x, y] of [[26, 26], [w - 26, 26], [26, h - 26], [w - 26, h - 26]]) {
      g.beginPath(); g.arc(x, y, 9, 0, 7); g.fill();
      g.fillStyle = 'rgba(255,255,255,0.35)'; g.beginPath(); g.arc(x - 3, y - 3, 3, 0, 7); g.fill(); g.fillStyle = '#5d6878';
    }
  });
  const tnt = kanvas(256, 256, (g, w, h) => {
    g.fillStyle = '#d7262b'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#a3161b'; for (let i = 0; i < 4; i++) g.fillRect(i * 64 + 2, 0, 6, h);
    g.fillStyle = '#f8e7c6'; g.fillRect(0, 92, w, 72);
    g.fillStyle = '#2a1206'; g.font = 'bold 66px Arial Black, Arial'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText('TNT', w / 2, 130);
  });
  const ban = kanvas(128, 32, (g, w, h) => {
    g.fillStyle = '#26272c'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#3a3c43'; for (let x = 0; x < w; x += 10) g.fillRect(x, 0, 5, h);
  });
  ban.wrapS = ban.wrapT = THREE.RepeatWrapping; ban.repeat.set(6, 1);
  for (const t of [kayu, besi]) t.wrapS = t.wrapT = THREE.RepeatWrapping;   // papan & tiang dunia memakai UV > 1
  TEX = { kayu, besi, tnt, ban };
  return TEX;
}

// ------------------------------------------------------------------ bahan (material)
let MAT = null;
export function bahan() {
  if (MAT) return MAT;
  const T = tekstur();
  const std = (o) => new THREE.MeshStandardMaterial(Object.assign({ roughness: 0.65, metalness: 0 }, o));
  MAT = {
    kayu: std({ map: T.kayu, roughness: 0.8 }),
    besi: std({ map: T.besi, metalness: 0.55, roughness: 0.42 }),
    tnt: std({ map: T.tnt, roughness: 0.6 }),
    ban: std({ map: T.ban, roughness: 0.9, color: 0xffffff }),
    velg: std({ color: 0xf2c230, metalness: 0.3, roughness: 0.35 }),
    velg2: std({ color: 0xe9eef5, metalness: 0.7, roughness: 0.3 }),
    gelap: std({ color: 0x2b2f38, roughness: 0.5, metalness: 0.4 }),
    merah: std({ color: 0xe8423a, roughness: 0.45 }),
    putih: std({ color: 0xf4f1ea, roughness: 0.4 }),
    oranye: std({ color: 0xff8a24, roughness: 0.45 }),
    biru: std({ color: 0x2f8de4, roughness: 0.4 }),
    kuning: std({ color: 0xffd23a, roughness: 0.45 }),
    hijauBotol: new THREE.MeshPhysicalMaterial({ color: 0x3fcf6e, roughness: 0.08, transmission: 0.55, thickness: 0.2,
      transparent: true, opacity: 0.9 }),
    kain: std({ color: 0xe8423a, roughness: 0.9, side: THREE.DoubleSide }),
    kain2: std({ color: 0xffffff, roughness: 0.9, side: THREE.DoubleSide }),
    perak: std({ color: 0xdfe6ee, metalness: 0.85, roughness: 0.22 }),
    api: new THREE.MeshBasicMaterial({ color: 0xffb040, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending,
      depthWrite: false }),
    api2: new THREE.MeshBasicMaterial({ color: 0xfff1b8, transparent: true, opacity: 0.95, blending: THREE.AdditiveBlending,
      depthWrite: false }),
    tali: new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.8 }),
    kursi: std({ color: 0xe8423a, roughness: 0.75 }),
    medan: new THREE.MeshBasicMaterial({ color: 0x66ccff, transparent: true, opacity: 0.25, blending: THREE.AdditiveBlending,
      depthWrite: false, side: THREE.DoubleSide }),
  };
  return MAT;
}

const BALON_WARNA = [0xff4d6d, 0xffc93c, 0x4dd4ff, 0x9b6bff, 0x5be37d, 0xff8a3d];

// Putar grup supaya sumbu "depan" lokal (+x) menghadap arah d
function hadapkan(g, d) {
  const v = new THREE.Vector3(...DIRS[d]);
  g.quaternion.setFromUnitVectors(new THREE.Vector3(1, 0, 0), v);
}
function tegakkan(g, d) {    // sumbu +y lokal menghadap arah d
  g.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(...DIRS[d]));
}

const rb = (s, r = 0.06) => new RoundedBoxGeometry(s, s, s, 3, r);
const box = (x, y, z) => new THREE.BoxGeometry(x, y, z);
const cyl = (r1, r2, h, n = 20) => new THREE.CylinderGeometry(r1, r2, h, n);
function m(geo, mat, x = 0, y = 0, z = 0) {
  const o = new THREE.Mesh(geo, mat);
  o.position.set(x, y, z);
  o.castShadow = true; o.receiveShadow = true;
  return o;
}

// Buat model satu bagian. Pusat = tengah kotak grid. userData.anim berisi bagian yang bergerak.
export function buatModel(t, arah = arahAwal(t), seed = 0) {
  const M = bahan();
  const g = new THREE.Group();
  const s = C * 0.96;
  const a = {};
  g.userData = { t, anim: a };
  switch (t) {
    case 'kayu': g.add(m(rb(s, 0.05), M.kayu)); break;
    case 'besi': g.add(m(rb(s, 0.07), M.besi)); break;
    case 'tnt': {
      g.add(m(rb(s * 0.92, 0.04), M.tnt));
      const sumbu = m(cyl(0.015, 0.015, 0.16, 6), M.gelap, 0.1, s * 0.5, 0);
      sumbu.rotation.z = 0.4; g.add(sumbu);
      a.sumbu = sumbu;
      break;
    }
    case 'roda': case 'rodaB': {
      const r = PARTS[t].r;
      const w = t === 'roda' ? 0.2 : 0.28;
      const roda = new THREE.Group();
      const ban = m(new THREE.TorusGeometry(r * 0.72, r * 0.28, 12, 28), M.ban);
      ban.scale.z = w / (r * 0.56);
      roda.add(ban);
      const velg = m(cyl(r * 0.5, r * 0.5, w * 0.8, 18), t === 'roda' ? M.velg : M.velg2);
      velg.rotation.x = Math.PI / 2; roda.add(velg);
      for (let i = 0; i < 5; i++) {
        const j = m(box(r * 0.12, r * 0.9, w * 0.5), M.gelap);
        j.rotation.z = i * Math.PI * 2 / 5; roda.add(j);
      }
      const hub = m(cyl(r * 0.16, r * 0.16, w * 1.1, 10), M.gelap);
      hub.rotation.x = Math.PI / 2; roda.add(hub);
      g.add(roda);
      a.roda = roda;
      break;
    }
    case 'kursi': {
      g.add(m(box(s, s * 0.25, s), M.kayu, 0, -s * 0.37, 0));
      g.add(m(new RoundedBoxGeometry(s * 0.8, s * 0.16, s * 0.8, 2, 0.05), M.kursi, 0, -s * 0.18, 0));
      g.add(m(new RoundedBoxGeometry(s * 0.16, s * 0.75, s * 0.8, 2, 0.05), M.kursi, -s * 0.38, s * 0.12, 0));
      break;
    }
    case 'mesin': {
      const blok = new THREE.Group();
      blok.add(m(new RoundedBoxGeometry(s * 0.95, s * 0.6, s * 0.8, 2, 0.06), M.oranye, 0, -s * 0.18, 0));
      for (let i = 0; i < 3; i++) blok.add(m(cyl(s * 0.11, s * 0.11, s * 0.35, 12), M.perak, (i - 1) * s * 0.27, s * 0.25, 0));
      const knalpot = m(cyl(s * 0.07, s * 0.09, s * 0.5, 10), M.gelap, -s * 0.42, s * 0.2, s * 0.3);
      knalpot.rotation.z = 0.5;
      blok.add(knalpot);
      blok.add(m(box(s * 0.98, s * 0.08, s * 0.98), M.gelap, 0, -s * 0.47, 0));
      g.add(blok);
      a.goyang = blok;
      a.knalpot = new THREE.Vector3(-s * 0.55, s * 0.4, s * 0.3);
      break;
    }
    case 'roket': {
      const k = new THREE.Group();
      const badan = m(cyl(s * 0.2, s * 0.2, s * 0.62, 18), M.putih); badan.rotation.z = Math.PI / 2; k.add(badan);
      const hidung = m(cyl(0.001, s * 0.2, s * 0.26, 18), M.merah, s * 0.44, 0, 0); hidung.rotation.z = -Math.PI / 2; k.add(hidung);
      const nozel = m(cyl(s * 0.13, s * 0.19, s * 0.14, 14), M.gelap, -s * 0.38, 0, 0); nozel.rotation.z = Math.PI / 2; k.add(nozel);
      for (let i = 0; i < 4; i++) {
        const sirip = m(box(s * 0.22, s * 0.03, s * 0.2), M.merah, -s * 0.22, 0, 0);
        sirip.position.set(-s * 0.22, Math.cos(i * Math.PI / 2) * s * 0.25, Math.sin(i * Math.PI / 2) * s * 0.25);
        sirip.rotation.x = i * Math.PI / 2;
        k.add(sirip);
      }
      k.add(m(box(s * 0.5, s * 0.12, s * 0.5), M.gelap, 0, -s * 0.38, 0));   // dudukan
      const api = new THREE.Group();
      const a1 = new THREE.Mesh(cyl(s * 0.17, 0.001, s * 0.9, 12), M.api); a1.rotation.z = -Math.PI / 2; a1.position.x = -s * 0.85;
      const a2 = new THREE.Mesh(cyl(s * 0.09, 0.001, s * 0.55, 10), M.api2); a2.rotation.z = -Math.PI / 2; a2.position.x = -s * 0.7;
      api.add(a1, a2); api.visible = false; k.add(api);
      hadapkan(k, arah);
      g.add(k);
      a.api = api;
      break;
    }
    case 'soda': {
      const k = new THREE.Group();
      const pts = [[0, 0], [0.16, 0], [0.18, 0.04], [0.18, 0.36], [0.12, 0.46], [0.06, 0.52], [0.06, 0.6], [0, 0.6]]
        .map(([x, y]) => new THREE.Vector2(x * s * 1.05, y * s * 1.05));
      const botol = m(new THREE.LatheGeometry(pts, 18), M.hijauBotol);
      botol.rotation.z = Math.PI / 2; botol.position.x = s * 0.3; k.add(botol);
      const tutup = m(cyl(s * 0.07, s * 0.07, s * 0.06, 12), M.merah, -s * 0.33, 0, 0); tutup.rotation.z = Math.PI / 2; k.add(tutup);
      const label = m(cyl(s * 0.19, s * 0.19, s * 0.18, 18, 1), M.merah, s * 0.05, 0, 0); label.rotation.z = Math.PI / 2; k.add(label);
      k.add(m(box(s * 0.5, s * 0.1, s * 0.4), M.gelap, 0, -s * 0.4, 0));
      const busa = new THREE.Group();
      const b1 = new THREE.Mesh(cyl(s * 0.18, 0.02, s * 0.9, 10), M.kain2); b1.rotation.z = Math.PI / 2; b1.position.x = -s * 0.8;
      busa.add(b1); busa.visible = false; k.add(busa);
      hadapkan(k, arah);
      g.add(k);
      a.api = busa;
      break;
    }
    case 'baling': {
      const k = new THREE.Group();
      k.add(m(box(s * 0.5, s * 0.12, s * 0.5), M.gelap, 0, -s * 0.42, 0));
      k.add(m(cyl(s * 0.05, s * 0.06, s * 0.75, 8), M.perak, 0, -s * 0.05, 0));
      const rotor = new THREE.Group();
      rotor.position.y = s * 0.36;
      rotor.add(m(cyl(s * 0.09, s * 0.09, s * 0.1, 12), M.merah));
      for (let i = 0; i < 3; i++) {
        const daun = m(box(s * 0.95, s * 0.025, s * 0.14), M.kuning, 0, 0, 0);
        const p = new THREE.Group(); daun.position.x = s * 0.5; daun.rotation.x = 0.25; p.add(daun);
        p.rotation.y = i * Math.PI * 2 / 3; rotor.add(p);
      }
      k.add(rotor);
      tegakkan(k, arah);
      g.add(k);
      a.rotor = rotor;
      break;
    }
    case 'kipas': {
      const k = new THREE.Group();
      k.add(m(box(s * 0.5, s * 0.12, s * 0.5), M.gelap, 0, -s * 0.42, 0));
      const cincin = m(new THREE.TorusGeometry(s * 0.36, s * 0.04, 8, 24), M.biru); cincin.rotation.y = Math.PI / 2; k.add(cincin);
      const rotor = new THREE.Group();
      for (let i = 0; i < 4; i++) {
        const daun = m(box(s * 0.04, s * 0.3, s * 0.1), M.putih, 0, s * 0.16, 0);
        daun.rotation.y = 0.5;
        const p = new THREE.Group(); p.add(daun); p.rotation.x = i * Math.PI / 2; rotor.add(p);
      }
      rotor.add(m(cyl(s * 0.07, s * 0.07, s * 0.1, 10), M.merah));
      rotor.children[rotor.children.length - 1].rotation.z = Math.PI / 2;
      k.add(rotor);
      const tiang = m(box(s * 0.06, s * 0.36, s * 0.06), M.gelap, 0, -s * 0.24, 0); k.add(tiang);
      hadapkan(k, arah);
      g.add(k);
      a.kipas = rotor;
      break;
    }
    case 'balon': {
      g.add(m(box(s * 0.3, s * 0.15, s * 0.3), M.gelap, 0, -s * 0.42, 0));
      const warna = BALON_WARNA[seed % BALON_WARNA.length];
      const bm = new THREE.MeshStandardMaterial({ color: warna, roughness: 0.25, metalness: 0.05 });
      const balon = new THREE.Group();
      const bola = m(new THREE.SphereGeometry(0.32, 22, 16), bm); bola.scale.y = 1.18; balon.add(bola);
      balon.add(m(cyl(0.03, 0.05, 0.07, 8), bm, 0, -0.4, 0));
      balon.position.y = 1.15;
      g.add(balon);
      const geo = new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, -s * 0.35, 0), new THREE.Vector3(0, 0.72, 0)]);
      const tali = new THREE.Line(geo, M.tali);
      g.add(tali);
      a.balon = balon; a.tali = tali;
      break;
    }
    case 'sayap': {
      const shape = new THREE.Shape();
      shape.moveTo(-s * 0.5, 0); shape.quadraticCurveTo(-s * 0.1, s * 0.14, s * 0.5, s * 0.02);
      shape.lineTo(s * 0.5, -s * 0.02); shape.quadraticCurveTo(0, -s * 0.03, -s * 0.5, -0.0);
      const geo = new THREE.ExtrudeGeometry(shape, { depth: s, bevelEnabled: false });
      geo.translate(0, 0, -s / 2);
      const sw = m(geo, M.putih); sw.position.y = -s * 0.05; g.add(sw);
      g.add(m(box(s * 0.98, s * 0.03, s * 0.08), M.merah, 0, -s * 0.04, s * 0.46));
      g.add(m(box(s * 0.3, s * 0.4, s * 0.12), M.gelap, -s * 0.05, -s * 0.28, 0));
      break;
    }
    case 'payung': {
      g.add(m(box(s * 0.4, s * 0.12, s * 0.4), M.gelap, 0, -s * 0.42, 0));
      g.add(m(cyl(0.025, 0.025, s * 1.1, 8), M.gelap, 0, 0.1, 0));
      const tutup = new THREE.Group();
      tutup.position.y = s * 0.55 + 0.1;
      const kubah = new THREE.Mesh(new THREE.SphereGeometry(0.95, 16, 8, 0, Math.PI * 2, 0, 1.15), M.kain);
      kubah.castShadow = true;
      kubah.position.y = -0.62;
      tutup.add(kubah);
      const garis = new THREE.Mesh(new THREE.SphereGeometry(0.952, 16, 8, 0, Math.PI * 2, 0, 1.15),
        new THREE.MeshStandardMaterial({ color: 0xffffff, wireframe: true, transparent: true, opacity: 0.35 }));
      garis.position.y = -0.62; tutup.add(garis);
      const kuncup = m(cyl(0.02, 0.13, 0.55, 10), M.kain, 0, -0.05, 0);
      g.add(tutup); g.add(kuncup);
      tutup.scale.set(0.05, 0.05, 0.05); tutup.visible = false;
      a.tutup = tutup; a.kuncup = kuncup;
      break;
    }
    case 'pegas': case 'engsel': {
      const k = new THREE.Group();
      k.add(m(box(s * 0.85, s * 0.08, s * 0.85), M.gelap, 0, -s * 0.44, 0));
      const atas = new THREE.Group();
      atas.add(m(box(s * 0.85, s * 0.08, s * 0.85), M.gelap, 0, s * 0.44, 0));
      if (t === 'pegas') {
        const pts = [];
        for (let i = 0; i <= 120; i++) {
          const u = i / 120, ang = u * Math.PI * 2 * 6;
          pts.push(new THREE.Vector3(Math.cos(ang) * s * 0.25, -s * 0.4 + u * s * 0.8, Math.sin(ang) * s * 0.25));
        }
        const coil = m(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 240, s * 0.035, 6), M.kuning);
        k.add(coil);
        a.coil = coil;
      } else {
        const pin = m(cyl(s * 0.09, s * 0.09, s * 0.9, 14), M.perak); pin.rotation.x = Math.PI / 2; k.add(pin);
        k.add(m(box(s * 0.12, s * 0.42, s * 0.7), M.kuning, 0, -s * 0.22, 0));
        atas.add(m(box(s * 0.12, s * 0.42, s * 0.5), M.oranye, 0, s * 0.22, 0));
      }
      k.add(atas);
      tegakkan(k, arah);
      g.add(k);
      a.atas = atas;
      break;
    }
    case 'magnet': {
      const k = new THREE.Group();
      const u = m(new THREE.TorusGeometry(s * 0.24, s * 0.11, 10, 20, Math.PI), M.merah); u.rotation.z = Math.PI; u.position.y = s * 0.05;
      k.add(u);
      for (const x of [-s * 0.24, s * 0.24]) {
        k.add(m(box(s * 0.22, s * 0.3, s * 0.22), M.merah, x, s * 0.2, 0));
        k.add(m(box(s * 0.23, s * 0.12, s * 0.23), M.perak, x, s * 0.4, 0));
      }
      k.add(m(box(s * 0.7, s * 0.12, s * 0.5), M.gelap, 0, -s * 0.43, 0));
      const medan = new THREE.Mesh(new THREE.SphereGeometry(1, 20, 12), M.medan.clone());
      medan.visible = false; k.add(medan);
      g.add(k);
      a.medan = medan;
      break;
    }
  }
  return g;
}
