// Rekam & putar ulang perjalanan. Yang direkam: posisi/rotasi tiap bagian + peti, status (api, payung, magnet, balon),
// dan peristiwa (ledakan, patah, cebur). Rekaman terbaik tiap level disimpan di IndexedDB.
import * as THREE from 'three';
import { PARTS, buatModel } from './parts.js';
import { buatRobot } from './robot.js';

export const FPS_REKAM = 30;
const STRIDE = 11;     // pos3 quat4 status1 balon3
const HILANG = -1000;  // tinggi peti yang sudah pecah (disembunyikan saat diputar ulang)

export class Perekam {
  constructor(kendaraan, dunia, design) {
    this.k = kendaraan; this.d = dunia; this.design = JSON.parse(JSON.stringify(design));
    this.nPart = kendaraan.parts.length;
    this.nPeti = dunia.dinamis.length;
    this.frames = [];
    this.events = [];
    this.acc = 0; this.t = 0;
  }
  rekam(dt) {
    this.t += dt; this.acc += dt;
    if (this.acc < 1 / FPS_REKAM) return;
    this.acc -= 1 / FPS_REKAM;
    const k = this.k, f = new Float32Array(this.nPart * STRIDE + this.nPeti * 7);
    let o = 0;
    const v = new THREE.Vector3();
    for (const p of k.parts) {
      const m = p.mesh;
      f[o] = m.position.x; f[o + 1] = m.position.y; f[o + 2] = m.position.z;
      f[o + 3] = m.quaternion.x; f[o + 4] = m.quaternion.y; f[o + 5] = m.quaternion.z; f[o + 6] = m.quaternion.w;
      let st = m.visible ? 1 : 0;
      if (p.nyala) st |= 2;
      if (p.t === 'payung' && k.payungBuka) st |= 4;
      if (p.t === 'magnet' && k.magnetNyala) st |= 8;
      if (p.t === 'balon' && p.dilepas) st |= 16;
      f[o + 7] = st;
      if (p.t === 'balon') {
        const b = p.terbang || m.userData.anim.balon;
        b.getWorldPosition(v);
        f[o + 8] = v.x; f[o + 9] = v.y; f[o + 10] = v.z;
      }
      o += STRIDE;
    }
    for (const d of this.d.dinamis) {
      f[o] = d.mesh.position.x; f[o + 1] = d.mesh.visible ? d.mesh.position.y : HILANG; f[o + 2] = d.mesh.position.z;
      f[o + 3] = d.mesh.quaternion.x; f[o + 4] = d.mesh.quaternion.y; f[o + 5] = d.mesh.quaternion.z; f[o + 6] = d.mesh.quaternion.w;
      o += 7;
    }
    this.frames.push(f);
  }
  peristiwa(jenis, p) { this.events.push({ t: this.t, jenis, p: [p.x, p.y, p.z] }); }
  hasil(level, waktu) {
    const n = this.frames.length, L = n ? this.frames[0].length : 0;
    const all = new Float32Array(n * L);
    this.frames.forEach((f, i) => all.set(f, i * L));
    return { level, waktu, design: this.design, n, L, nPart: this.nPart, nPeti: this.nPeti, data: all, events: this.events };
  }
}

export class Pemutar {
  constructor(scene, rek, dunia) {
    this.scene = scene; this.rek = rek; this.dunia = dunia;
    this.grup = new THREE.Group();
    scene.add(this.grup);
    this.meshes = [];
    const cells = rek.design.cells.filter(c => PARTS[c.t]);
    for (const c of cells) {
      const m = buatModel(c.t, c.r, c.x * 7 + c.y * 3 + c.z);
      m.userData.t = c.t;
      if (c.t === 'balon') {     // balon dipisah dari bagian supaya posisinya bisa diatur langsung
        const b = m.userData.anim.balon; m.remove(b); this.grup.add(b); m.userData.balonLepas = b;
        m.userData.anim.tali.visible = false;
      }
      if (c.t === 'kursi') { const r = buatRobot(); r.position.set(-0.02, -0.12, 0); m.add(r); m.userData.robot = r; }
      if (c.t === 'roda' || c.t === 'rodaB') m.userData.roda = true;
      this.grup.add(m);
      this.meshes.push(m);
    }
    this.t = 0;
    this.selesai = false;
    this.evIdx = 0;
  }
  get durasi() { return this.rek.n / FPS_REKAM; }
  frame(t, fx, suara) {
    const R = this.rek;
    const fi = Math.min(R.n - 1, Math.max(0, t * FPS_REKAM));
    const i0 = Math.floor(fi), i1 = Math.min(R.n - 1, i0 + 1), a = fi - i0;
    const A = R.data.subarray(i0 * R.L, i0 * R.L + R.L), B = R.data.subarray(i1 * R.L, i1 * R.L + R.L);
    const qa = new THREE.Quaternion(), qb = new THREE.Quaternion();
    let o = 0;
    this.meshes.forEach((m) => {
      m.position.set(A[o] + (B[o] - A[o]) * a, A[o + 1] + (B[o + 1] - A[o + 1]) * a, A[o + 2] + (B[o + 2] - A[o + 2]) * a);
      qa.set(A[o + 3], A[o + 4], A[o + 5], A[o + 6]); qb.set(B[o + 3], B[o + 4], B[o + 5], B[o + 6]);
      m.quaternion.slerpQuaternions(qa, qb, a);
      const st = A[o + 7];
      m.visible = !!(st & 1);
      const an = m.userData.anim;
      if (an.api) an.api.visible = !!(st & 2);
      if (an.tutup) { const s = (st & 4) ? 1 : 0.05; an.tutup.scale.setScalar(s); an.tutup.visible = s > 0.1; an.kuncup.visible = s < 0.5; }
      if (an.medan) { an.medan.visible = !!(st & 8); an.medan.scale.setScalar(0.6 + ((t * 2.5) % 1) * 1.2); }
      if (m.userData.balonLepas) m.userData.balonLepas.position.set(A[o + 8] + (B[o + 8] - A[o + 8]) * a, A[o + 9] + (B[o + 9] - A[o + 9]) * a,
        A[o + 10] + (B[o + 10] - A[o + 10]) * a);
      if (m.userData.robot) m.userData.robot.userData.update(t, 1 / 60, false, 0.5);
      if (an.rotor) an.rotor.rotation.y += 0.5;
      if (an.kipas) an.kipas.rotation.x += 0.5;
      o += 11;
    });
    const din = this.dunia ? this.dunia.dinamis : [];
    for (let k = 0; k < R.nPeti && k < din.length; k++) {
      const m = din[k].mesh;
      const hilang = A[o + 1] < HILANG / 2, hilangB = B[o + 1] < HILANG / 2;
      if (hilang && m.visible) fx.serpihan(m.position, 0xb07840, 7, 5);       // peti pecah
      m.visible = !hilang;
      if (!hilang) {
        const b = hilangB ? 0 : a;
        m.position.set(A[o] + (B[o] - A[o]) * b, A[o + 1] + (B[o + 1] - A[o + 1]) * b, A[o + 2] + (B[o + 2] - A[o + 2]) * b);
        qa.set(A[o + 3], A[o + 4], A[o + 5], A[o + 6]); qb.set(B[o + 3], B[o + 4], B[o + 5], B[o + 6]);
        m.quaternion.slerpQuaternions(qa, qb, b);
      }
      o += 7;
    }
    // peristiwa
    while (this.evIdx < R.events.length && R.events[this.evIdx].t <= t) {
      const e = R.events[this.evIdx++];
      const p = new THREE.Vector3(...e.p);
      if (e.jenis === 'ledak') { fx.ledak(p, 1.2); suara.main('ledak'); }
      else if (e.jenis === 'cebur') { fx.cipratan(p, 1.2); suara.main('cebur'); }
      else if (e.jenis === 'patah') { fx.serpihan(p, 0xb07840, 8, 3); suara.main('kayu'); }
      else if (e.jenis === 'bintang') { fx.kilau(p); suara.main('bintang'); }
    }
  }
  // posisi kursi (kamera mengikuti)
  posKursi() { const i = this.rek.design.cells.filter(c => PARTS[c.t]).findIndex(c => c.t === 'kursi'); return (this.meshes[i] || this.meshes[0]).position; }
  waktuPeristiwaDekat(t) { return this.rek.events.some(e => (e.jenis === 'ledak' || e.jenis === 'patah') && t >= e.t - 0.15 && t < e.t + 0.8); }
  dispose() { this.scene.remove(this.grup); }
}

// ------------------------------------------------------------------ IndexedDB kecil
function db() {
  return new Promise((ok, gagal) => {
    const r = indexedDB.open('retro-racing', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('replay');
    r.onsuccess = () => ok(r.result);
    r.onerror = () => gagal(r.error);
  });
}
export async function simpanRekaman(kunci, rek) {
  try { const d = await db(); await new Promise((ok, g) => { const tx = d.transaction('replay', 'readwrite'); tx.objectStore('replay').put(rek, kunci); tx.oncomplete = ok; tx.onerror = () => g(tx.error); }); }
  catch (e) { console.warn('rekaman tidak tersimpan', e); }
}
export async function muatRekaman(kunci) {
  try { const d = await db(); return await new Promise((ok, g) => { const r = d.transaction('replay').objectStore('replay').get(kunci); r.onsuccess = () => ok(r.result || null); r.onerror = () => g(r.error); }); }
  catch (e) { return null; }
}
