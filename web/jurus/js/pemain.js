// Pendekar: dua tangan 3D, badan (sudut pandang kedua), dan penerjemah masukan (kamera / tetikus / sentuh) menjadi segel, bidikan, lepasan.
import * as THREE from 'three';
import { Tangan3D } from './tangan.js';
import { POSE, titikPose, campurPose, putar, kenali } from './pose.js';
import { tinggi } from './dunia.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), jepit = (x, a, b) => Math.min(b, Math.max(a, x)), halus = (a, b, x) => { const t = jepit((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const SKALA = 1.28, DALAM = 0.66;

export class Pemain {
  // alias: bentuk mentah -> segel permainan, mis. { bulan: 'jentik' }
  constructor(mesin, { gaya, warna, alias = {}, aktif = [] }) {
    this.sinar = gaya === 'ninja' ? 0.07 : 0.20;   // balutan putih mudah silau
    this.m = mesin; this.gaya = gaya; this.alias = alias; this.aktif = new Set(aktif); this.sumber = 'tikus'; this.t = 0; this.izinLepas = null; this.tunggu = { ganti: 0.20, baru: 0.10 };   // izinLepas(tangan): game boleh menahan pelepasan; tunggu: detik sebelum segel baru diakui
    this.tikus = { x: 0.5, y: 0.45, tahan: null, hidup: true, lepas: false };
    this.tangan = {}; for (const sisi of ['kanan', 'kiri']) {
      const model = new Tangan3D(gaya, warna, sisi); mesin.scene.add(model.grup); const lampu = new THREE.PointLight('#fff', 0, 5, 1.8); mesin.scene.add(lampu);
      this.tangan[sisi] = { sisi, model, lampu, hadir: 0, ada: false, hilang: 9, px: sisi === 'kanan' ? 0.72 : 0.28, py: 1.2, ukuran: 0.2, segel: null, kandidat: null, tKand: 0, sejak: 0, lepas: false, tunda: 0, bidik: { x: 0.5, y: 0.42 }, ulur: 0, vUlur: 0, isi: 0, warna: new THREE.Color(warna.cahaya), pose: campurPose(POSE.santai, POSE.santai, 0), titik: titikPose(POSE.santai), riwayat: [], ujung: V(), telapak: V(), rot: { yaw: 0, pitch: 0, roll: 0 }, hasil: null, goyang: Math.random() * 9 };
    }
    this._badan(gaya, warna);
  }
  setWarna(k, v) { for (const h of Object.values(this.tangan)) h.model.u[k].value.set(v); if (k === 'uKulit' && this.matKulit) this.matKulit.color.set(v); }
  tampilkan(v) { this.sembunyi = !v; }

  // ------------------------------------------------------------------ masukan
  segelDari(m) { const s = this.alias[m] || m; return this.aktif.has(s) ? s : null; }

  dariKamera(daftar, dt) {
    const ada = { kanan: null, kiri: null }; for (const d of daftar) ada[d.sisi] = d;
    for (const sisi of ['kanan', 'kiri']) {
      const h = this.tangan[sisi], d = ada[sisi]; h.lepas = false; h.tunda = Math.max(0, h.tunda - dt);
      if (!d) { h.hilang += dt; h.ada = h.hilang < 0.35; if (h.hilang > 0.12 && h.segel && h.tumbuh > 1.10 && h.sejak > 0.3 && (!this.izinLepas || this.izinLepas(h))) this._lepas(h); if (h.hilang > 0.45) { h.segel = null; h.kandidat = null; h.hasil = null; h.riwayat = []; } continue; }
      if (h.hilang > 0.45) { h.riwayat = []; h.px = d.lm[9].x; h.py = d.lm[9].y; } h.hilang = 0; h.ada = true; if (!h.halus || h.hadir < 0.05 || h.halus.length !== 21) h.halus = d.dunia.map(p => [...p]); else { const kh = 1 - Math.exp(-dt * 30); h.halus.forEach((p, i) => { for (let a = 0; a < 3; a++) p[a] += (d.dunia[i][a] - p[a]) * kh; }); } h.titik = h.halus; const L = d.lm, A = d.aspek;
      const jr = (a, b) => Math.hypot((L[a].x - L[b].x) * A, L[a].y - L[b].y), uk = Math.max(jr(0, 9), jr(5, 17) * 1.62, jr(0, 5)); const cx = (L[0].x + L[5].x + L[9].x + L[13].x + L[17].x) / 5, cy = (L[0].y + L[5].y + L[9].y + L[13].y + L[17].y) / 5;
      const kp = 1 - Math.exp(-dt * 26); h.px += (cx - h.px) * kp; h.py += (cy - h.py) * kp; h.ukuran += (uk - h.ukuran) * kp; const k = h.hasil = kenali(d.dunia, h.hasil, L, A), s = this.segelDari(k.segel); h.mentah = k.segel;
      // arah tangan: letak telapak + kemiringan jari
      const gx = (L[9].x - L[0].x) * A / uk, gy = (L[9].y - L[0].y) / uk; h.bidikMau = { x: jepit(0.5 + (cx - 0.5) * 1.55 + gx * 0.17, 0.02, 0.98), y: jepit(0.40 + (cy - 0.56) * 1.45 + (gy + 0.95) * 0.20, 0.03, 0.93) };
      const b = 1 - Math.exp(-dt * (h.segel ? 9 : 14)); h.bidik.x += (h.bidikMau.x - h.bidik.x) * b; h.bidik.y += (h.bidikMau.y - h.bidik.y) * b;
      // dorongan ke depan = tangan membesar cepat di kamera
      h.riwayat.push([this.t, uk]); while (h.riwayat.length > 2 && this.t - h.riwayat[0][0] > 0.30) h.riwayat.shift(); const kecil = Math.min(...h.riwayat.map(r => r[1])); h.tumbuh = uk / kecil;
      const baru = d.no !== h.noLalu; h.noLalu = d.no; if (s === h.kandidat) { h.tKand += dt; if (baru) h.nKand++; } else { h.kandidat = s; h.tKand = 0; h.nKand = 1; h.mentahSejak = this.t; }
      if (h.segel) h.sejak += dt;
      if (h.segel && h.sejak > 0.22 && h.tunda <= 0 && (!this.izinLepas || this.izinLepas(h))) {
        const terbuka = k.segel === 'telapak' || (h.segel === 'jentik' && (k.segel === 'telunjuk' || k.segel === 'tiga' || k.segel === 'dua'));
        if (h.tumbuh > 1.19 || (h.segel !== 'telapak' && terbuka && h.tKand > 0.045 && h.nKand > 1)) { this._lepas(h); continue; }
      }
      const sabar = !s ? 0.30 : h.segel ? this.tunggu.ganti : this.tunggu.baru; if (s !== h.segel && h.tKand > sabar && h.nKand > 1 && h.tunda <= 0) { h.segel = s; h.sejak = 0; h.riwayat = [[this.t, uk]]; }
    }
  }
  _lepas(h) { h.lepas = true; h.segelLepas = h.segel; h.tunda = 0.55; h.riwayat = []; h.vUlur = 7; h.tumbuh = 1; h.segel = null; h.sejak = 0; h.kandidat = null; h.tKand = 0; }

  // tetikus / sentuh / papan ketik: tangan kanan memainkan pose, tangan kiri menemani
  dariTikus(dt) {
    const K = this.tikus, h = this.tangan.kanan, k = this.tangan.kiri; h.lepas = k.lepas = false; h.tunda = Math.max(0, h.tunda - dt); h.ada = true; k.ada = true; h.hilang = k.hilang = 0;
    if (K.tahan && h.segel !== K.tahan && h.tunda <= 0) { h.segel = K.tahan; h.sejak = 0; } else if (K.tahan && h.segel) h.sejak += dt;
    if (!K.tahan && h.segel) { if (h.sejak > 0.08) this._lepas(h); else h.segel = null; h.tunda = 0.28; }
    const mau = h.segel ? POSE[h.segel] : h.ulur > 0.35 ? (this.gaya === 'ninja' ? POSE.telapak : POSE[h.segelLepas] || POSE.telapak) : POSE.santai; h.pose = campurPose(h.pose, mau, 1 - Math.exp(-dt * 17)); k.pose = campurPose(k.pose, this.poseKiri ? POSE[this.poseKiri] : h.segel === 'silang' ? POSE.kepal : POSE.santai, 1 - Math.exp(-dt * 9));
    const t = this.t, tel = h.segel ? 1 : 0; h.rot.yaw += ((-0.10 - (K.x - 0.5) * 0.5 + (h.segel === 'jentik' || h.segel === 'bulan' ? 0.55 : 0)) - h.rot.yaw) * (1 - Math.exp(-dt * 10)); h.rot.pitch += ((-0.12 - (0.45 - K.y) * 0.3) - h.rot.pitch) * (1 - Math.exp(-dt * 10)); h.rot.roll += ((-(K.x - 0.5) * 0.5 + 0.06 * (1 - tel)) - h.rot.roll) * (1 - Math.exp(-dt * 10));
    h.titik = putar(titikPose(h.pose), h.rot.yaw + Math.sin(t * 1.1) * 0.03, h.rot.pitch + Math.sin(t * 1.7) * 0.02, h.rot.roll); k.titik = putar(titikPose(k.pose).map(p => [-p[0], p[1], p[2]]), 0.25 + Math.sin(t * 0.9 + 2) * 0.03, -0.15, 0.14 + Math.sin(t * 1.3 + 1) * 0.02);
    const c = 1 - Math.exp(-dt * 12), tx = 0.64 + (K.x - 0.5) * 0.42 - tel * 0.05, ty = 0.70 + (K.y - 0.5) * 0.22 - tel * 0.06; h.px += (tx - h.px) * c; h.py += (ty - h.py) * c; k.px += ((this.poseKiri ? 0.36 : 0.24) + (K.x - 0.5) * 0.06 - k.px) * c; k.py += ((this.poseKiri ? 0.68 : 0.82) - k.py) * c; h.ukuran = k.ukuran = 0.24; h.bidik.x += (K.x - h.bidik.x) * (1 - Math.exp(-dt * 30)); h.bidik.y += (K.y - h.bidik.y) * (1 - Math.exp(-dt * 30));
  }

  // ------------------------------------------------------------------ menempatkan tangan & badan
  langkah(dt, dtN) {
    this.t += dtN; const cam = this.m.kamera, c = this.m._campur, a = cam.aspect, tf = Math.tan(cam.fov * Math.PI / 360);
    for (const h of Object.values(this.tangan)) {
      const g = h.model.grup, arahX = h.sisi === 'kanan' ? 1 : -1; h.hadir += ((h.ada && !this.sembunyi && !(this.sembunyiKiri && h.sisi === 'kiri') ? 1 : 0) - h.hadir) * (1 - Math.exp(-dtN * 9)); g.visible = h.hadir > 0.02; h.vUlur += (-h.ulur * 95 - h.vUlur * 11) * dtN; h.ulur += h.vUlur * dtN; const U = jepit(h.ulur, -0.15, 1);
      h.model.atur(h.titik); const S = h.model.sendi, u = h.model.u; u.uWaktu.value = this.t; u.uDaya.value += (h.isi - u.uDaya.value) * (1 - Math.exp(-dtN * 12)); u.uKilap.value = Math.max(0, u.uKilap.value - dtN * 3); u.uCahaya.value.lerp(h.warna, 1 - Math.exp(-dtN * 10));
      // sudut pandang pertama: menempel pada kamera, digeser ke bawah supaya bidikan tidak tertutup
      const D = DALAM * (this.sumber === 'kamera' ? jepit(Math.pow(h.ukuran / 0.27, 0.55), 0.78, 1.28) : 1) + U * 0.30, sempit = jepit(a / 1.35, 0.55, 1), sx = 0.5 + (h.px - 0.5) * 0.98, sy = 0.30 + h.py * 0.60 + (1 - h.hadir) * 0.55, gt = h.isi > 0.85 ? (h.isi - 0.85) * 0.022 : 0;
      const depan = _a.set((sx * 2 - 1) * tf * a * D + Math.sin(this.t * 47) * gt, (1 - sy * 2) * tf * D + Math.sin(this.t * 1.4 + h.goyang) * 0.004 + Math.sin(this.t * 53) * gt, -D); const q1 = _q1.copy(cam.quaternion), miring = _q2.setFromEuler(_e.set(-U * 0.85, -arahX * U * 0.10, 0)); depan.applyQuaternion(cam.quaternion).add(cam.position); q1.multiply(miring);
      // sudut pandang kedua: di depan dada pendekar
      const B = this.badan, dada = _b.set(arahX * (arahX > 0 ? 0.43 : 0.40) + (h.px - 0.5 - arahX * 0.16) * 0.95, 1.50 - (h.py - 0.55) * 0.80 - (1 - h.hadir) * 0.4, -0.42 - U * 0.26).applyMatrix4(B.matrixWorld), q3 = _q3.copy(B.quaternion).multiply(miring);
      const sk = SKALA * sempit * (1 + (1.42 - 1) * c); g.scale.setScalar(sk); g.quaternion.copy(q1).slerp(q3, c); g.position.copy(depan).lerp(dada, c); const pus = _c.addVectors(S[0], S[9]).multiplyScalar(0.5 * sk).applyQuaternion(g.quaternion); g.position.sub(pus); g.updateMatrixWorld(true);
      h.telapak.addVectors(S[0], S[9]).add(S[5]).add(S[17]).multiplyScalar(0.25); h.telapak.z -= 0.05; g.localToWorld(h.telapak);
      const s = h.segel || h.segelLepas; if (s === 'telunjuk') h.ujung.copy(S[8]).y += 0.028; else if (s === 'dua') h.ujung.addVectors(S[8], S[12]).multiplyScalar(0.5).y += 0.030; else if (s === 'silang') h.ujung.addVectors(S[8], S[12]).multiplyScalar(0.5).y += 0.03; else if (s === 'jentik') { h.ujung.addVectors(S[4], S[8]).multiplyScalar(0.5); h.ujung.y += 0.035; h.ujung.z -= 0.03; } else { h.ujung.addVectors(S[0], S[9]).multiplyScalar(0.5); h.ujung.z -= 0.09; h.ujung.y += 0.05; } g.localToWorld(h.ujung);
      h.lampu.position.copy(h.ujung).addScaledVector(_c.set(0, 0, 1).applyQuaternion(cam.quaternion), 0.12); h.lampu.color.copy(h.warna); h.lampu.intensity = h.isi * this.sinar * (0.85 + 0.15 * Math.sin(this.t * 31)) * h.hadir;
      this._lengan(h, dada, c);
    }
    this._gerakBadan(dtN, c);
  }

  // ------------------------------------------------------------------ badan
  _badan(gaya, W) {
    const B = this.badan = new THREE.Group(); this.m.scene.add(B); const kain = new THREE.MeshStandardMaterial({ color: W.jubah || W.lengan, roughness: 0.92, side: THREE.DoubleSide }), kain2 = new THREE.MeshStandardMaterial({ color: W.kain2 || W.kain, roughness: 0.9, side: THREE.DoubleSide }), emas = new THREE.MeshStandardMaterial({ color: W.tepi, roughness: 0.4, metalness: gaya === 'kosmik' ? 0.7 : 0.1 }), rambut = new THREE.MeshStandardMaterial({ color: W.rambut || '#1a1d22', roughness: 0.72, flatShading: true }); this.matKulit = new THREE.MeshStandardMaterial({ color: W.kulit, roughness: 0.65 });
    this.uB = { uW: { value: 0 }, uG: { value: 0 } }; const lambai = (m, atas, kuat) => { m.onBeforeCompile = s => { Object.assign(s.uniforms, this.uB); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nuniform float uW, uG;').replace('#include <begin_vertex>', `#include <begin_vertex>\nfloat lk = max(0., ${atas.toFixed(2)} - position.y); transformed.z += (sin(uW * 2.3 + position.x * 5. + position.y * 3.) * .10 + .16 + uG * .5) * lk * ${kuat.toFixed(2)}; transformed.x += sin(uW * 1.7 + position.y * 4.) * .06 * lk * ${kuat.toFixed(2)};`); }; m.customProgramCacheKey = () => 'lambai' + atas + kuat; return m; };
    const T = (g, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; B.add(o); return o; }, L = (p, n = 20) => new THREE.LatheGeometry(p.map(q => new THREE.Vector2(...q)), n);
    const tubuh = L([[0.0, 0.84], [0.165, 0.86], [0.158, 1.0], [0.185, 1.16], [0.215, 1.32], [0.20, 1.42], [0.11, 1.49], [0.065, 1.52]]); tubuh.scale(1, 1, 0.72); T(tubuh, kain);
    T(new THREE.CylinderGeometry(0.052, 0.06, 0.12, 12), this.matKulit, 0, 1.54, 0); const kepala = new THREE.SphereGeometry(0.108, 20, 16); kepala.scale(0.92, 1.12, 1); T(kepala, this.matKulit, 0, 1.67, -0.01); for (const s of [-1, 1]) T(new THREE.CylinderGeometry(0.075, 0.055, 0.86, 10), kain2, s * 0.09, 0.43, 0);
    if (gaya === 'kosmik') {
      const jubah = L([[0.17, 1.02], [0.20, 0.86], [0.27, 0.6], [0.35, 0.32], [0.41, 0.12]], 28); jubah.scale(1, 1, 0.82); T(jubah, lambai(kain.clone(), 0.98, 0.7)); T(new THREE.TorusGeometry(0.168, 0.022, 8, 24).rotateX(Math.PI / 2).scale(1, 1, 0.75), emas, 0, 1.0, 0); const kerah = new THREE.CylinderGeometry(0.105, 0.085, 0.13, 18, 1, true, 0.5, 5.3); T(kerah, kain, 0, 1.555, 0.005); T(new THREE.TorusGeometry(0.105, 0.007, 6, 24, 5.3).rotateX(Math.PI / 2).rotateY(-1.05), emas, 0, 1.62, 0.005);
      const rb = new THREE.SphereGeometry(0.122, 20, 16); rb.scale(0.98, 1.08, 1.04); T(rb, rambut, 0, 1.685, 0.018);
      // caping: kerucut lebar dengan pita emas, tanda pendekar
      const cp = L([[0.0, 0.185], [0.05, 0.160], [0.17, 0.090], [0.275, 0.020], [0.315, 0.0], [0.300, -0.006], [0.0, 0.060]], 40); const mc = new THREE.MeshStandardMaterial({ color: W.caping || '#3b6067', roughness: 0.8, side: THREE.DoubleSide }); mc.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vC;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvC = position;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vC;').replace('#include <color_fragment>', 'float rc = length(vC.xz), ac = atan(vC.z, vC.x); diffuseColor.rgb *= .78 + .22 * step(.5, fract(ac * 11.14)); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.72, .50, .16), max(step(.292, rc), step(abs(rc - .19), .006)));'); }; mc.customProgramCacheKey = () => 'caping';
      const cap = T(cp, mc, 0, 1.745, 0.01); cap.rotation.x = 0.13; for (const x of [-1, 1]) { const pt = new THREE.PlaneGeometry(0.045, 0.52, 2, 12); pt.translate(0, -0.26, 0); T(pt, lambai(new THREE.MeshStandardMaterial({ color: W.tepi, roughness: 0.7, side: THREE.DoubleSide }), 0, 2.2 + x * 0.25), x * 0.045, 1.66, 0.155); }
      const mt = L([[0.095, 1.515], [0.17, 1.475], [0.265, 1.40], [0.318, 1.28], [0.335, 1.19]], 32); mt.scale(1, 1, 0.80); const mantel = kain2.clone(); mantel.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vC;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvC = position;'); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vC;').replace('#include <color_fragment>', 'float ac = atan(vC.z / .8, vC.x); float gg = step(vC.y, 1.206) + step(abs(vC.y - 1.232 - .012 * step(.5, fract(ac * 6.366))), .004); diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.72, .50, .16), clamp(gg, 0., 1.));'); }; mantel.customProgramCacheKey = () => 'mantel'; T(mt, mantel);
      const cm = new THREE.MeshBasicMaterial({ color: new THREE.Color(W.tepi).multiplyScalar(1.6), side: THREE.DoubleSide }); this.cincin = new THREE.Group(); for (const [r, w] of [[0.40, 0.007], [0.34, 0.004]]) this.cincin.add(new THREE.Mesh(new THREE.RingGeometry(r, r + w, 64), cm)); for (let i = 0; i < 12; i++) { const m = new THREE.Mesh(new THREE.CircleGeometry(i % 3 ? 0.007 : 0.016, 10), cm); m.position.set(Math.cos(i / 12 * 6.283) * 0.40, Math.sin(i / 12 * 6.283) * 0.40, 0.002); this.cincin.add(m); } this.cincin.position.set(0, 1.42, 0.27); B.add(this.cincin);
    } else {
      const rok = L([[0.166, 1.0], [0.20, 0.86], [0.24, 0.68]], 24); rok.scale(1, 1, 0.8); T(rok, lambai(kain.clone(), 0.95, 0.5)); T(new THREE.TorusGeometry(0.168, 0.028, 8, 24).rotateX(Math.PI / 2).scale(1, 1.3, 0.75), emas, 0, 0.99, 0); const tdg = new THREE.SphereGeometry(0.142, 20, 16, 0, 6.283, 0, 2.2); tdg.scale(0.98, 1.12, 1.05); T(tdg, kain, 0, 1.68, 0.022); T(new THREE.ConeGeometry(0.075, 0.14, 8).rotateX(1.9), kain, 0, 1.74, 0.15); const sy = new THREE.TorusGeometry(0.092, 0.042, 8, 20); sy.rotateX(Math.PI / 2); T(sy, emas, 0, 1.535, 0.005);
      for (const s of [-1, 1]) { const g = new THREE.PlaneGeometry(0.10, 0.86, 2, 14); g.translate(0, -0.43, 0); T(g, lambai(new THREE.MeshStandardMaterial({ color: W.tepi, roughness: 0.9, side: THREE.DoubleSide }), 0, 1.6 + s * 0.2), s * 0.045, 1.53, 0.10); }
      const gl = new THREE.CylinderGeometry(0.062, 0.062, 0.52, 16); gl.rotateZ(Math.PI / 2 - 0.35); T(gl, new THREE.MeshStandardMaterial({ color: '#d9c79a', roughness: 0.9 }), 0, 1.18, 0.20); for (const s of [-1, 1]) { const g = new THREE.CylinderGeometry(0.072, 0.072, 0.04, 16); g.rotateZ(Math.PI / 2 - 0.35); T(g, emas, s * 0.25, 1.18 + s * 0.09, 0.20); }
    }
    const rim = new THREE.Color(gaya === 'kosmik' ? '#ffd9a0' : '#fff1d6'), poles = m => { if (m.isMeshBasicMaterial || m.userData.poles) return; m.userData.poles = true; const lama = m.onBeforeCompile, kunci = m.customProgramCacheKey?.() || ''; m.onBeforeCompile = (s, r) => { lama?.call(m, s, r); s.uniforms.uRim = { value: rim }; s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nuniform vec3 uRim;').replace('#include <emissivemap_fragment>', 'float rm = pow(1. - clamp(dot(normal, normalize(vViewPosition)), 0., 1.), 2.4); totalEmissiveRadiance += diffuseColor.rgb * .34 + uRim * rm * (.10 + .30 * smoothstep(-.2, .9, normal.y));'); }; m.customProgramCacheKey = () => 'poles' + kunci.length + kunci.slice(-24); };
    this.lenganAtas = {}; for (const s of ['kanan', 'kiri']) { const g = new THREE.CylinderGeometry(0.066, 0.112, 1, 14, 1); g.translate(0, -0.5, 0); const o = new THREE.Mesh(g, kain); o.castShadow = true; this.m.scene.add(o); const sk = new THREE.SphereGeometry(0.114, 14, 10); sk.scale(1, 2.5, 1); sk.translate(0, -1, 0); o.add(new THREE.Mesh(sk, kain)); this.lenganAtas[s] = o; const b = new THREE.Mesh(new THREE.SphereGeometry(0.085, 14, 10), kain); B.add(b); b.position.set((s === 'kanan' ? 1 : -1) * 0.185, 1.40, 0); }
    B.traverse(o => { if (o.material) poles(o.material); }); poles(kain);
  }
  _lengan(h, dada, c) {
    const M = h.model, L = this.lenganAtas[h.sisi], x = h.sisi === 'kanan' ? 1 : -1; if (c < 0.02) { M.lenganBebas = false; L.visible = false; return; } L.visible = h.hadir > 0.05;
    const bahu = _d.set(x * 0.20, 1.40, 0).applyMatrix4(this.badan.matrixWorld), per = _f.setFromMatrixPosition(M.grup.matrixWorld), ar = _g.subVectors(per, bahu), d = Math.min(ar.length(), 0.68), siku = _h.addVectors(bahu, per).multiplyScalar(0.5); const t = Math.sqrt(Math.max(0, 0.36 * 0.36 - d * d / 4)); siku.add(_c.set(x * 0.55, -0.85, 0.15).applyQuaternion(this.badan.quaternion).normalize().multiplyScalar(t + 0.03));
    L.position.copy(bahu); L.quaternion.setFromUnitVectors(_y.set(0, -1, 0), _c.subVectors(siku, bahu).normalize()); L.scale.set(1, bahu.distanceTo(siku) + 0.05, 1);
    M.lenganBebas = true; const q = _q4.setFromUnitVectors(_y.set(0, -1, 0), _c.subVectors(siku, per).applyQuaternion(_q5.copy(M.grup.quaternion).invert()).normalize()); if (x < 0) { q.y *= -1; q.z *= -1; } M.lengan.quaternion.slerp(q, c); M.lengan.scale.set(1 - c * 0.12, 1 - c * 0.46, 1 - c * 0.12);
  }
  _gerakBadan(dt, c) {
    const B = this.badan, P = this.m.pihak; B.visible = c > 0.35 && !this.sembunyi; B.position.set(P.x, tinggi(P.x, P.z) - 0.02, P.z); B.rotation.y = this.m.sudut.yaw * 0.9; B.updateMatrixWorld(true); this.uB.uW.value = this.t; const g = Math.max(this.tangan.kanan.isi, this.tangan.kiri.isi); this.uB.uG.value += (g - this.uB.uG.value) * (1 - Math.exp(-dt * 5)); if (this.cincin) { this.cincin.rotation.z += dt * (0.25 + g * 3); this.cincin.scale.setScalar(1 + g * 0.18); }
  }
}
const _a = V(), _b = V(), _c = V(), _d = V(), _f = V(), _g = V(), _h = V(), _y = V(), _q1 = new THREE.Quaternion(), _q2 = new THREE.Quaternion(), _q3 = new THREE.Quaternion(), _q4 = new THREE.Quaternion(), _q5 = new THREE.Quaternion(), _e = new THREE.Euler();
export { V, jepit, halus };
