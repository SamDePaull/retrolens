// Kendaraan rakitan: tiap kelompok blok yang menempel = satu benda kaku (Rapier), roda & pegas/engsel = sambungan.
// Tabrakan keras melepas blok (kendaraan bisa patah jadi beberapa bagian). Semua bagian punya model 3D sendiri.
import * as THREE from 'three';
import { C, DIRS, PARTS, buatModel } from './parts.js';
import { buatRobot } from './robot.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const key = (x, y, z) => `${x},${y},${z}`;
const SUMBU_Z = V(0, 0, 1), SUMBU_Y = V(0, 1, 0), SUMBU_X = V(1, 0, 0);
const GESEK_RODA = 1.5;

// angka pengaturan (dicoba di pengujian)
export const ATUR = {
  torsiMesin: 130,       // N·m per mesin (dibagi ke roda yang terhubung)
  putaranMaks: 30,       // rad/s roda kecil pada 1 mesin (kecepatan puncak ~11 m/s)
  rem: 40,
  belokLaju: 1.5,        // laju belok sasaran saat setir penuh (rad/s) ...
  belokSamping: 5,       // ... dibatasi percepatan samping (m/s^2) supaya tidak terguling di kecepatan tinggi
  belokAmanGuling: 0.55, // ... dan paling banyak 55% ambang terguling kendaraan itu (mobil tinggi/sempit)
  belokRespon: 15,       // penguat P pengendali laju belok (1/s)
  belokIntegral: 6,      // penguat I (x momen gesek, per rad/s per detik)
  belokTorsiMaks: 40,    // batas torsi belok di tanah (x massa)
  condong: 2.4,          // torsi condong (x massa)
  kuatSkala: 1.0,        // pengali kekuatan blok
  sayapAngkat: 1.0, sayapRedam: 7, sayapHambat: 0.1,
  payungRedam: 40, payungDatar: 0.12,  // payung: redam jatuh kuat, laju datar hanya sedikit
  magnetGaya: 3600, magnetJangkau: 6,
  tntRadius: 0.75, tntDorong: 5.5,   // TNT hanya menghancurkan bagian yang bersebelahan (jarak sel 0,6 m)
  suspKaku: 260, suspRedam: 0.45, suspTurun: 0.12, suspNaik: 0.1,   // suspensi roda (kaku x beban per roda)
  reaksi: 0.35,          // bagian torsi roda yang membalik ke rangka (besar = mudah jungkit)
  seimbangW: 3.2, seimbangZeta: 0.9,   // penyeimbang saat semua roda melayang: frekuensi (rad/s) & redaman
  condongSudut: 0.6,     // condong penuh di udara = jungkit 0,6 rad (~34 derajat)
  balonRedam: 4,         // hambatan udara per balon (N per (m/s)^2)
};

const vec = (a) => V(a.x, a.y, a.z);

export class Kendaraan {
  constructor(app, design, origin) {
    this.app = app;
    const { R, world, scene } = app;
    this.R = R; this.world = world; this.scene = scene;
    this.parts = [];
    this.byKey = new Map();
    this.byCollider = new Map();
    this.bodies = new Set();
    this.joints = [];          // {jenis, a(part), b(part), joint}
    this.t = 0;
    this.lepasBaru = 0;        // jumlah bagian lepas baru-baru ini (untuk gerak lambat)
    this.event = [];           // peristiwa untuk efek/suara: {jenis, p}
    this.magnetNyala = false;
    this.payungBuka = false;
    this.selesai = false;
    const [GX, GY, GZ] = design.grid;
    this.origin = origin.clone();
    let id = 0;
    for (const c of design.cells) {
      const def = PARTS[c.t];
      if (!def) continue;
      const local = V((c.x - (GX - 1) / 2) * C, c.y * C + C / 2, (c.z - (GZ - 1) / 2) * C);
      const p = { id: id++, t: c.t, def, x: c.x, y: c.y, z: c.z, r: c.r ?? 2, local, body: null, col: null, lepas: false, hancur: false,
        bahan: def.bakar ?? 0, nyala: false, dilepas: false, mesh: buatModel(c.t, c.r, c.x * 7 + c.y * 3 + c.z), edges: new Set() };
      this.parts.push(p);
      this.byKey.set(key(c.x, c.y, c.z), p);
      scene.add(p.mesh);
    }
    this.massa = this.parts.reduce((s, p) => s + p.def.massa, 0) + 6;
    // sambungan kaku antar blok bertetangga
    const blok = (p) => p && p.def.jenis === 'blok';
    for (const p of this.parts) {
      if (p.def.jenis === 'blok') {
        for (const [dx, dy, dz] of [[1, 0, 0], [0, 1, 0], [0, 0, 1]]) {
          const q = this.byKey.get(key(p.x + dx, p.y + dy, p.z + dz));
          if (blok(q)) { p.edges.add(q); q.edges.add(p); }
        }
      } else if (p.def.jenis === 'sambung') {
        const d = DIRS[p.r];
        const alas = this.byKey.get(key(p.x - d[0], p.y - d[1], p.z - d[2]));
        if (blok(alas)) { p.edges.add(alas); alas.edges.add(p); }
      }
    }
    // kelompok kaku -> benda
    const sisa = new Set(this.parts.filter(p => p.def.jenis !== 'roda'));
    while (sisa.size) {
      const awal = sisa.values().next().value;
      const grup = this.telusur(awal);
      grup.forEach(p => sisa.delete(p));
      this.buatBenda(grup, this.origin, new THREE.Quaternion(), V(), V());
    }
    // roda (bersuspensi: tiap roda boleh naik-turun sedikit supaya keempatnya tetap menapak)
    this.nRoda = this.parts.filter(p => p.def.jenis === 'roda').length;
    for (const p of this.parts.filter(p => p.def.jenis === 'roda')) this.buatRoda(p);
    // pegas & engsel
    for (const p of this.parts.filter(p => p.def.jenis === 'sambung')) this.sambungkan(p);
    this.kursi = this.parts.find(p => p.t === 'kursi');
    if (this.kursi) {
      this.robot = buatRobot();
      this.robot.position.set(-0.02, -0.12, 0);
      this.kursi.mesh.add(this.robot);
    }
    this.nPegas = this.parts.filter(p => p.t === 'pegas').length;
    this.pusatZ = this.parts.reduce((s, p) => s + p.local.z, 0) / Math.max(1, this.parts.length);
    for (const j of this.joints) if (j.jenis === 'pegas') this.aturPegas(j);
  }

  telusur(awal) {
    const grup = new Set([awal]);
    const st = [awal];
    while (st.length) for (const q of st.pop().edges) if (!grup.has(q)) { grup.add(q); st.push(q); }
    return [...grup];
  }

  // Benda kaku untuk sekelompok blok. Asal benda = asal kendaraan (offset lokal tiap blok tetap).
  buatBenda(grup, pos, rot, linCom, ang) {
    const R = this.R;
    const desc = R.RigidBodyDesc.dynamic().setTranslation(pos.x, pos.y, pos.z).setRotation({ x: rot.x, y: rot.y, z: rot.z, w: rot.w })
      .setLinearDamping(0.04).setAngularDamping(0.25).setCcdEnabled(grup.length <= 2);
    const body = this.world.createRigidBody(desc);
    this.bodies.add(body);
    for (const p of grup) this.pasangCollider(p, body);
    body.setLinvel({ x: linCom.x, y: linCom.y, z: linCom.z }, true);
    body.setAngvel({ x: ang.x, y: ang.y, z: ang.z }, true);
    return body;
  }

  ukuranCollider(p) {
    const h = C / 2 * 0.96;
    switch (p.t) {
      case 'sayap': return [h, C * 0.06, h];
      case 'balon': return [C * 0.18, C * 0.12, C * 0.18];
      case 'roket': case 'soda': case 'baling': case 'kipas': case 'payung': return [C * 0.34, C * 0.34, C * 0.34];
      case 'pegas': case 'engsel': return [C * 0.32, C * 0.32, C * 0.32];
      case 'kursi': return [h, C * 0.32, h];
      default: return [h, h, h];
    }
  }

  pasangCollider(p, body) {
    const R = this.R;
    const [hx, hy, hz] = this.ukuranCollider(p);
    const vol = 8 * hx * hy * hz;
    let massa = p.def.massa + (p.t === 'kursi' ? 6 : 0);
    const kuat = p.def.kuat * ATUR.kuatSkala * Math.max(0.4, this.massa / 95);   // gaya tabrakan sebanding massa
    const off = p.t === 'kursi' ? V(0, -C * 0.12, 0) : V();
    const cd = R.ColliderDesc.cuboid(hx, hy, hz).setTranslation(p.local.x + off.x, p.local.y + off.y, p.local.z + off.z)
      .setDensity(massa / vol).setFriction(0.7).setRestitution(0.08)
      .setActiveEvents(R.ActiveEvents.CONTACT_FORCE_EVENTS).setContactForceEventThreshold(kuat);
    const col = this.world.createCollider(cd, body);
    if (p.col) this.byCollider.delete(p.col.handle);
    p.col = col; p.body = body;
    this.byCollider.set(col.handle, p);
  }

  cariTempelRoda(p) {
    for (const [dx, dy, dz] of [[0, 0, 1], [0, 0, -1], [0, 1, 0], [1, 0, 0], [-1, 0, 0], [0, -1, 0]]) {
      const q = this.byKey.get(key(p.x + dx, p.y + dy, p.z + dz));
      if (q && q.def.jenis === 'blok' && !q.lepas) return q;
    }
    return null;
  }

  buatRoda(p) {
    const R = this.R;
    const o = this.origin;
    const body = this.world.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(o.x + p.local.x, o.y + p.local.y, o.z + p.local.z)
      .setCcdEnabled(true).setAngularDamping(0.05).setLinearDamping(0.02));
    this.bodies.add(body);
    const r = p.def.r, w = p.t === 'roda' ? 0.2 : 0.28;
    const s = Math.SQRT1_2;
    const cd = R.ColliderDesc.cylinder(w / 2, r).setRotation({ x: s, y: 0, z: 0, w: s })
      .setDensity(p.def.massa / (Math.PI * r * r * w)).setFriction(GESEK_RODA).setRestitution(0.12)
      .setActiveEvents(R.ActiveEvents.CONTACT_FORCE_EVENTS)
      .setContactForceEventThreshold(p.def.kuat * ATUR.kuatSkala * Math.max(0.4, this.massa / 95));
    const col = this.world.createCollider(cd, body);
    p.col = col; p.body = body; p.wheelBody = body;
    this.byCollider.set(col.handle, p);
    const tempel = this.cariTempelRoda(p);
    if (tempel) {
      p.tempel = tempel;
      p.sendi = { jenis: 'roda', a: tempel, b: p };
      this.buatSendi(p.sendi);
    }
  }

  // anchor dalam ruang lokal tiap benda; semua benda kendaraan memakai bingkai yang sama dengan bingkai kendaraan awal
  buatSendi(j) {
    const R = this.R;
    const A = j.a.body, B = j.b.body;
    if (!A || !B || A === B) return null;
    let data;
    if (j.jenis === 'roda') {
      // sendi generik: sumbu-X sendi = sumbu putar roda (z kendaraan) -> bebas berputar (AngX) & naik-turun (LinY = atas kendaraan)
      const M = R.JointAxesMask;
      data = R.JointData.generic(vec(j.b.local), { x: 0, y: 0, z: 0 }, { x: 0, y: 0, z: 1 }, M.LinX | M.LinZ | M.AngY | M.AngZ);
    } else {
      const d = V(...DIRS[j.a.r]);
      const titik = j.a.local.clone().addScaledVector(d, C / 2);
      if (j.jenis === 'pegas') data = R.JointData.prismatic(vec(titik), vec(titik), vec(d));
      else {
        const sumbu = SUMBU_Z.clone().applyQuaternion(new THREE.Quaternion().setFromUnitVectors(SUMBU_Y, d));
        data = R.JointData.revolute(vec(j.a.local), vec(j.a.local), vec(sumbu));
      }
    }
    j.joint = this.world.createImpulseJoint(data, A, B, true);
    j.joint.setContactsEnabled(false);
    if (j.jenis === 'pegas') this.aturPegas(j);
    if (j.jenis === 'roda') this.aturSuspensi(j);
    if (!this.joints.includes(j)) this.joints.push(j);
    return j.joint;
  }

  aturPegas(j) {
    if (!j.joint) return;
    const n = Math.max(1, this.nPegas || 1);
    const k = 260 * this.massa / n, dmp = 2 * Math.sqrt(k * this.massa / n) * 0.35;
    j.joint.setLimits(-0.2, 0.06);
    j.joint.configureMotorPosition(0, k, dmp);
  }

  // pegas-peredam roda (sumbu LinY sendi generik). Kelas JS sendi generik belum punya setLimits/motor,
  // jadi dipanggil lewat set sendi mentah (fungsi yang sama dipakai kelas sendi revolute/prismatic).
  aturSuspensi(j) {
    if (!j.joint) return;
    const R = this.R, raw = this.world.impulseJoints.raw, h = j.joint.handle, ax = R.JointAxis.LinY;
    const m = this.massa / Math.max(2, this.nRoda || 4);          // beban per roda
    const k = m * ATUR.suspKaku, c = 2 * ATUR.suspRedam * Math.sqrt(k * m);
    raw.jointConfigureMotorModel(h, ax, R.MotorModel.ForceBased);
    raw.jointSetLimits(h, ax, -ATUR.suspTurun, ATUR.suspNaik);
    raw.jointConfigureMotorPosition(h, ax, -ATUR.suspTurun * 0.8, k, c);
  }

  sambungkan(p) {
    const d = DIRS[p.r];
    const atas = this.byKey.get(key(p.x + d[0], p.y + d[1], p.z + d[2]));
    if (!atas || atas.def.jenis !== 'blok' || atas.body === p.body) return;
    this.buatSendi({ jenis: p.t, a: p, b: atas });
  }

  // ------------------------------------------------------------------ fisika per langkah
  tubuhPos(p, out = V()) {
    const t = p.body.translation(), q = p.body.rotation();
    if (p.def.jenis === 'roda') return out.set(t.x, t.y, t.z);
    return out.copy(p.local).applyQuaternion(this._q.set(q.x, q.y, q.z, q.w)).add(this._v.set(t.x, t.y, t.z));
  }
  rotBenda(body, out = new THREE.Quaternion()) { const q = body.rotation(); return out.set(q.x, q.y, q.z, q.w); }

  // pusat massa dunia (dihitung sendiri dari bagian yang menempel)
  comBenda(body) {
    const c = V(); let m = 0;
    const tmp = V();
    for (const p of this.parts) if (p.body === body && p.col && !p.hancur) { this.tubuhPos(p, tmp); c.addScaledVector(tmp, p.def.massa); m += p.def.massa; }
    return m ? c.multiplyScalar(1 / m) : vec(body.translation());
  }
  kecTitik(body, titik, out = V()) {
    const lv = body.linvel(), av = body.angvel();
    const com = body.__com || this.comBenda(body);
    const r = this._w.copy(titik).sub(com);
    return out.set(lv.x, lv.y, lv.z).add(this._u.set(av.x, av.y, av.z).cross(r));
  }

  rakitan() {     // benda-benda yang tersambung lewat sendi (untuk membagi tenaga mesin)
    const nb = new Map();
    for (const b of this.bodies) nb.set(b, new Set());
    for (const j of this.joints) if (j.joint && j.a.body && j.b.body) { nb.get(j.a.body)?.add(j.b.body); nb.get(j.b.body)?.add(j.a.body); }
    const grup = new Map();
    for (const b of this.bodies) {
      if (grup.has(b)) continue;
      const g = { bodies: new Set([b]), mesin: 0 };
      const st = [b];
      while (st.length) for (const q of nb.get(st.pop()) || []) if (!g.bodies.has(q)) { g.bodies.add(q); st.push(q); }
      for (const q of g.bodies) grup.set(q, g);
    }
    for (const p of this.parts) if (p.t === 'mesin' && !p.hancur) { const g = grup.get(p.body); if (g) g.mesin++; }
    return grup;
  }

  langkah(dt, inp) {
    this._q = this._q || new THREE.Quaternion(); this._v = this._v || V(); this._w = this._w || V(); this._u = this._u || V(); this._ia = this._ia || V();
    this.t += dt;
    for (const b of this.bodies) { b.resetForces(true); b.resetTorques(true); b.__com = null; }
    for (const b of this.bodies) b.__com = this.comBenda(b);
    const grup = this.rakitan();
    const gas = inp.gas || 0, rem = inp.rem || 0, belok = inp.belok || 0, condong = inp.condong || 0;
    const tmp = V(), arah = V(), q = new THREE.Quaternion();
    // roda
    const rodaPer = new Map();
    for (const p of this.parts) if (p.def.jenis === 'roda' && this.rodaTerpasang(p)) {
      const g = grup.get(p.body);
      rodaPer.set(g, (rodaPer.get(g) || 0) + 1);
    }
    for (const p of this.parts) {
      if (p.def.jenis !== 'roda' || !this.rodaTerpasang(p)) continue;
      const ch = p.tempel.body;
      const g = grup.get(p.body);
      const n = g ? g.mesin : 0;
      const rq = this.rotBenda(ch, q);
      const sumbu = tmp.copy(SUMBU_Z).applyQuaternion(rq);
      const wr = p.body.angvel(), wc = ch.angvel();
      const putar = -((wr.x - wc.x) * sumbu.x + (wr.y - wc.y) * sumbu.y + (wr.z - wc.z) * sumbu.z);   // + = maju
      let tau = 0;
      const sisi = Math.sign(p.local.z - (this.pusatZ ?? 0));
      if (n > 0) {
        const nRoda = rodaPer.get(g) || 1;
        const maks = ATUR.putaranMaks * (0.36 / p.def.r) * (1 + 0.18 * (n - 1));
        const T = ATUR.torsiMesin * n / nRoda * (p.t === 'rodaB' ? 1.35 : 1);
        const faktorBelok = 1 - belok * sisi * 0.55;
        // torsi penuh sampai 60% putaran maks, lalu turun ke nol di putaran maks
        if (gas > 0) tau += T * gas * faktorBelok * Math.max(0, Math.min(1, (1 - putar / maks) * 2.5));
        if (rem > 0 && putar < 3) tau -= T * 0.6 * rem * Math.max(0, 1 + putar / (maks * 0.4));   // mundur pelan
      }
      if (rem > 0 && putar > 0) tau -= Math.min(ATUR.rem * rem, putar * 8);
      if (tau !== 0) {
        p.body.addTorque({ x: -sumbu.x * tau, y: -sumbu.y * tau, z: -sumbu.z * tau }, true);
        const kr = tau * ATUR.reaksi;
        ch.addTorque({ x: sumbu.x * kr, y: sumbu.y * kr, z: sumbu.z * kr }, true);
      }
      p.putar = putar;
    }
    // benda utama (yang ada kursinya): belok & condong
    const utama = this.kursi && this.kursi.body;
    const g = utama ? grup.get(utama) : null;
    const rq = utama ? this.rotBenda(utama, q) : null;
    const kontak = g ? this.kontakRoda(g, rq) : null;
    this.melayang = kontak ? kontak.melayang : false;
    this.lamaMelayang = this.melayang ? (this.lamaMelayang || 0) + dt : 0;
    if (utama) {
      let m = 0;
      for (const p of this.parts) if (g && g.bodies.has(p.body) && !p.hancur) m += p.def.massa;
      if (belok && g) {
        // setir = laju belok sasaran (bukan torsi tetap), supaya mobil ringan/berat & pendek/panjang terasa sama.
        // Di tanah roda harus digeser ke samping (rangka tidak punya roda depan yang berbelok), jadi torsinya =
        // perkiraan momen gesek samping roda + koreksi; di udara cukup koreksi kecil.
        const atas = tmp.copy(SUMBU_Y).applyQuaternion(rq);
        const av = utama.angvel(), lv = utama.linvel();
        const wy = av.x * atas.x + av.y * atas.y + av.z * atas.z;
        const v = Math.hypot(lv.x, lv.z);
        // di tanah dibatasi percepatan samping (mobil tinggi belok lebih pelan); di udara/menggantung tidak bisa terguling
        const aMaks = Math.min(ATUR.belokSamping, ATUR.belokAmanGuling * (kontak.aGuling ?? 99));
        const sasaran = -belok * (this.melayang ? ATUR.belokLaju * 0.6 : Math.min(ATUR.belokLaju, aMaks / Math.max(0.1, v)));
        const Iy = this._ia.copy(atas).applyMatrix3(this.inersiaGrup(g.bodies)).dot(atas);
        const e = sasaran - wy;
        let T;
        if (this.melayang) T = Math.max(-Iy * 4, Math.min(Iy * 4, Iy * ATUR.belokRespon * e));
        else {
          // suku integral "mempelajari" besar gesek sebenarnya; dibatasi perkiraan momen gesek supaya tidak kebablasan
          const F = kontak.momenGesek;
          this.belokI = Math.max(-F, Math.min(F, (this.belokI || 0) + F * ATUR.belokIntegral * e * dt));
          const maks = ATUR.belokTorsiMaks * m;
          T = Math.max(-maks, Math.min(maks, Iy * ATUR.belokRespon * e + this.belokI));
        }
        utama.addTorque({ x: atas.x * T, y: atas.y * T, z: atas.z * T }, true);
      } else this.belokI = 0;
      if (condong && !this.melayang) {
        const samping = tmp.copy(SUMBU_Z).applyQuaternion(rq);
        const k = condong * ATUR.condong * m;
        utama.addTorque({ x: samping.x * k, y: samping.y * k, z: samping.z * k }, true);
      }
      // melayang: tegakkan & redam jungkir supaya lompatan tidak selalu mendarat menukik/terbalik.
      // Dihitung sebagai percepatan sudut x tensor inersia seluruh rangkaian (rangka + roda), jadi terasa sama
      // untuk mobil pendek maupun panjang. Condong di udara = sudut jungkit sasaran (bukan torsi).
      // Redaman putaran langsung aktif (juga sebagian saat lebih dari separuh roda sudah lepas tanah, mis. di
      // bibir papan miring); pegas penegak masuk perlahan supaya gundukan kecil tidak terasa menyentak.
      const redam = this.melayang ? Math.min(1, 0.5 + this.lamaMelayang / 0.1) : Math.max(0, ((kontak?.fraksiUdara || 0) - 0.4) / 0.6) * 0.5;
      if (redam > 0 && g) {
        const atas = V(0, 1, 0).applyQuaternion(rq);
        const sasaran = SUMBU_Y.clone();
        const maju = V(1, 0, 0).applyQuaternion(rq); maju.y = 0;
        if (condong && maju.lengthSq() > 0.01) sasaran.applyAxisAngle(V(-maju.z, 0, maju.x).normalize(), condong * ATUR.condongSudut);
        const sumbu = atas.cross(sasaran);                             // |sumbu| = sin(sudut ke sasaran)
        const av = utama.angvel();
        const w = V(av.x, av.y, av.z);
        w.addScaledVector(SUMBU_Y, -w.y);                              // hanya jungkit & guling, bukan arah hadap
        const wn = ATUR.seimbangW;
        const pegas = this.melayang ? Math.min(1, Math.max(0, this.lamaMelayang - 0.05) / 0.25) : 0;
        const alfa = sumbu.multiplyScalar(wn * wn * pegas).addScaledVector(w, -2 * ATUR.seimbangZeta * wn * redam);
        if (alfa.length() > 30) alfa.setLength(30);
        const T = alfa.applyMatrix3(this.inersiaGrup(g.bodies));
        utama.addTorque({ x: T.x, y: T.y, z: T.z }, true);
      }
    }
    // bagian bertenaga & melayang
    this.apiNyala = false;
    for (const p of this.parts) {
      if (p.hancur || !p.body) continue;
      const def = p.def;
      if (p.t === 'roket' || p.t === 'soda') {
        if (p.t === 'roket') p.nyala = !!inp.roket && p.bahan > 0;
        else if (inp.roket && p.bahan > 0) p.nyala = true;
        if (p.nyala) {
          p.bahan -= dt;
          if (p.bahan <= 0) { p.nyala = false; p.bahan = 0; }
          this.dorong(p, arah.set(...DIRS[p.r]), def.gaya);
          this.apiNyala = true;
        }
      } else if ((p.t === 'baling' || p.t === 'kipas') && gas > 0) {
        this.dorong(p, arah.set(...DIRS[p.r]), def.gaya * gas);
      } else if (p.t === 'balon' && !p.dilepas) {
        // gaya angkat + hambatan udara balon (kecepatan naik/terbang jadi terbatas, tidak terus bertambah)
        const pos = this.tubuhPos(p, tmp);
        const titik = V(pos.x, pos.y + 0.3, pos.z);
        const v = this.kecTitik(p.body, titik, V());
        const c = ATUR.balonRedam * v.length();
        p.body.addForceAtPoint({ x: -v.x * c, y: def.gaya - v.y * c, z: -v.z * c }, vec(titik), true);
      } else if (p.t === 'sayap') {
        const pos = this.tubuhPos(p, V());
        const rq = this.rotBenda(p.body, q);
        const n = V(0, 1, 0).applyQuaternion(rq), f = V(1, 0, 0).applyQuaternion(rq);
        const v = this.kecTitik(p.body, pos, V());
        const vf = Math.max(0, v.dot(f)), vn = v.dot(n);
        const F = Math.min(900, ATUR.sayapAngkat * vf * vf) - Math.sign(vn) * Math.min(1200, ATUR.sayapRedam * vn * vn);
        const Fh = -ATUR.sayapHambat * vf * vf;     // hambatan: sayap tidak membuat kendaraan menanjak tanpa batas
        p.body.addForceAtPoint({ x: n.x * F + f.x * Fh, y: n.y * F + f.y * Fh, z: n.z * F + f.z * Fh }, vec(pos), true);
      } else if (p.t === 'payung' && this.payungBuka) {
        const rq = this.rotBenda(p.body, q);
        const pos = this.tubuhPos(p, V()).add(V(0, 0.9, 0).applyQuaternion(rq));
        const v = this.kecTitik(p.body, pos, V());
        const s = v.length();
        if (s > 0.01) {
          // hambatan tegak (jatuh) penuh, hambatan mendatar kecil: kendaraan turun pelan tapi tetap melaju
          const k = ATUR.payungRedam, kd = k * ATUR.payungDatar;
          const F = V(-v.x * s * kd, -v.y * s * k, -v.z * s * kd);
          if (F.length() > 3000) F.setLength(3000);
          p.body.addForce(vec(F), true);            // di titik berat: payung tidak membalik kendaraan
        }
      } else if (p.t === 'magnet' && this.magnetNyala && this.app.dunia) {
        const pos = this.tubuhPos(p, V());
        let best = null, bd = ATUR.magnetJangkau;
        for (const b of this.app.dunia.besi) {
          const cp = titikTerdekatOBB(pos, b);
          const d = cp.distanceTo(pos);
          if (d < bd) { bd = d; best = cp; }
        }
        p.tarik = best;
        if (best) {
          const k = Math.pow(1 - bd / ATUR.magnetJangkau, 1.2);
          const dir = best.clone().sub(pos).normalize().multiplyScalar(ATUR.magnetGaya * k);
          p.body.addForceAtPoint(vec(dir), vec(pos), true);
        }
      }
    }
  }

  rodaTerpasang(p) { return p.tempel && !p.lepas && !p.tempel.hancur && p.sendi && p.sendi.joint; }

  // Sinar ke bawah dari tiap roda rakitan berkursi. melayang = punya roda tapi tidak satu pun menapak.
  // momenGesek = perkiraan momen gesek samping yang menahan rangka berputar (untuk setir):
  // jumlah (beban roda x koefisien gesek permukaan x jarak maju-mundur roda ke titik berat).
  kontakRoda(g, rq) {
    const R = this.R, CR = R.CoefficientCombineRule;
    if (!this._sinar) { this._sinar = new R.Ray({ x: 0, y: 0, z: 0 }, { x: 0, y: -1, z: 0 }); this._bukanKita = (c) => !this.byCollider.has(c.handle); }
    const hasil = this._kontak || (this._kontak = { melayang: false, momenGesek: 0 });
    const maju = (this._maju || (this._maju = V())).set(1, 0, 0).applyQuaternion(rq);
    maju.y = 0;
    const lm = maju.length();
    if (lm > 1e-3) maju.multiplyScalar(1 / lm);
    let m = 0, cx = 0, cy = 0, cz = 0;
    for (const b of g.bodies) { const bm = b.mass(), w = b.worldCom(); cx += w.x * bm; cy += w.y * bm; cz += w.z * bm; m += bm; }
    if (m) { cx /= m; cy /= m; cz /= m; }
    let ada = 0, napak = 0, jumlah = 0, lebar = 0, dasar = 0;
    for (const p of this.parts) {
      if (p.def.jenis !== 'roda' || !this.rodaTerpasang(p) || !g.bodies.has(p.body)) continue;
      ada++;
      const t = p.body.translation();
      this._sinar.origin = { x: t.x, y: t.y, z: t.z };
      const hit = this.world.castRay(this._sinar, p.def.r + 0.3, true, undefined, undefined, undefined, undefined, this._bukanKita);
      if (!hit) continue;
      napak++;
      const c = hit.collider, mg = c.friction(), aturan = c.frictionCombineRule();
      const mu = aturan === CR.Min ? Math.min(GESEK_RODA, mg) : aturan === CR.Multiply ? GESEK_RODA * mg
        : aturan === CR.Max ? Math.max(GESEK_RODA, mg) : (GESEK_RODA + mg) / 2;
      jumlah += mu * Math.abs((t.x - cx) * maju.x + (t.z - cz) * maju.z);
      lebar += Math.abs(-(t.x - cx) * maju.z + (t.z - cz) * maju.x);
      dasar += t.y - p.def.r;
    }
    hasil.melayang = ada > 0 && napak === 0;
    hasil.fraksiUdara = ada ? 1 - napak / ada : 0;
    hasil.momenGesek = napak ? m * 9.81 / napak * jumlah : 0;
    // ambang terguling saat menikung: g x (setengah lebar tapak roda) / tinggi titik berat di atas tanah
    if (napak) hasil.aGuling = 9.81 * (lebar / napak) / Math.max(0.2, cy - dasar / napak);
    return hasil;
  }

  // tensor inersia (koordinat dunia) sekumpulan benda di sekitar titik berat bersamanya
  inersiaGrup(bodies) {
    const I = this._I || (this._I = new THREE.Matrix3());
    const e = I.elements.fill(0);                // kolom-mayor; simetris, jadi urutan tidak masalah
    const c = this._ci || (this._ci = V()); c.set(0, 0, 0);
    let m = 0;
    for (const b of bodies) { const bm = b.mass(), w = b.worldCom(); c.x += w.x * bm; c.y += w.y * bm; c.z += w.z * bm; m += bm; }
    if (!m) return I.identity();
    c.multiplyScalar(1 / m);
    const q = this._qi || (this._qi = new THREE.Quaternion()), ql = this._qli || (this._qli = new THREE.Quaternion());
    const M = this._Mi || (this._Mi = new THREE.Matrix4()), r = M.elements;
    for (const b of bodies) {
      const bm = b.mass(), w = b.worldCom(), pi = b.principalInertia(), pf = b.principalInertiaLocalFrame(), br = b.rotation();
      M.makeRotationFromQuaternion(q.set(br.x, br.y, br.z, br.w).multiply(ql.set(pf.x, pf.y, pf.z, pf.w)));
      const d = [pi.x, pi.y, pi.z], o = [w.x - c.x, w.y - c.y, w.z - c.z], o2 = o[0] * o[0] + o[1] * o[1] + o[2] * o[2];
      for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) {
        let s = 0;
        for (let k = 0; k < 3; k++) s += r[k * 4 + i] * d[k] * r[k * 4 + j];    // R diag(I) R^T
        e[j * 3 + i] += s + bm * ((i === j ? o2 : 0) - o[i] * o[j]);      // + sumbu sejajar
      }
    }
    return I;
  }

  dorong(p, d, F) {
    const rq = this.rotBenda(p.body, this._q);
    const dir = d.clone().applyQuaternion(rq).multiplyScalar(F);
    const pos = this.tubuhPos(p, V());
    p.body.addForceAtPoint(vec(dir), vec(pos), true);
  }

  // ------------------------------------------------------------------ aksi
  aksi(jenis) {
    if (jenis === 'balon') {
      const b = this.parts.find(p => p.t === 'balon' && !p.dilepas && !p.hancur);
      if (b) { b.dilepas = true; this.event.push({ jenis: 'pop', p: this.tubuhPos(b, V()).add(V(0, 1.15, 0)), part: b }); return true; }
      return false;
    }
    if (jenis === 'payung') {
      if (!this.parts.some(p => p.t === 'payung' && !p.hancur)) return false;
      this.payungBuka = !this.payungBuka; this.event.push({ jenis: 'payung' }); return true;
    }
    if (jenis === 'magnet') {
      if (!this.parts.some(p => p.t === 'magnet' && !p.hancur)) return false;
      this.magnetNyala = !this.magnetNyala; this.event.push({ jenis: 'magnet', on: this.magnetNyala }); return true;
    }
    if (jenis === 'tnt') {
      const t = this.parts.find(p => p.t === 'tnt' && !p.hancur);
      if (t) { this.ledakkan(t); return true; }
      return false;
    }
    return false;
  }

  // cubit satu tangan: lepas balon (kalau ada), buka/tutup payung, nyala/mati magnet
  // (balon didahulukan dari payung: setelah semua balon lepas, cubit berikutnya membuka payung)
  aksiUmum() {
    let ok = this.aksi('magnet');
    if (this.parts.some(p => p.t === 'balon' && !p.dilepas && !p.hancur)) ok = this.aksi('balon') || ok;
    else ok = this.aksi('payung') || ok;
    return ok;
  }

  ledakkan(t) {
    const pos = this.tubuhPos(t, V());
    t.hancur = true;
    this.lepas(t, true);
    this.hapusCollider(t);
    t.mesh.visible = false;
    // bagian yang menempel langsung ikut pecah jadi serpihan (bukan puing yang bisa tertabrak lagi);
    // roda & kursi hanya terlepas, TNT lain menyusul meledak
    for (const p of this.parts) {
      if (p.hancur || !p.body || p === t || p.t === 'tnt') continue;
      if (this.tubuhPos(p, V()).distanceTo(pos) >= ATUR.tntRadius) continue;
      if (p.def.jenis === 'roda' || p.t === 'kursi') this.lepas(p);
      else {
        const pp = this.tubuhPos(p, V());
        p.hancur = true;
        this.lepas(p, true);
        this.hapusCollider(p);
        p.mesh.visible = false;
        this.event.push({ jenis: 'patah', p: pp, t: p.t });
      }
    }
    this.event.push({ jenis: 'ledak', p: pos });
    this.app.ledakan(pos, 5, ATUR.tntDorong);
    this.lepasBaru += 6;
    // TNT lain di dekatnya ikut meledak
    for (const p of this.parts) if (p.t === 'tnt' && !p.hancur && this.tubuhPos(p, V()).distanceTo(pos) < 2.5) setTimeout(() => !p.hancur && this.ledakkan(p), 120);
  }

  hapusCollider(p) {
    if (!p.col) return;
    this.byCollider.delete(p.col.handle);
    this.world.removeCollider(p.col, true);
    p.col = null;
  }

  // tabrakan keras pada collider -> lepas
  tabrak(h, gaya) {
    const p = this.byCollider.get(h);
    if (p) p.gayaMaks = Math.max(p.gayaMaks || 0, gaya);
    if (!p || p.hancur || this.t < 0.5 || this.selesai || ATUR.tanpaPatah) return;
    if (p.t === 'tnt') { this.ledakkan(p); return; }
    if (p.def.jenis === 'roda') {
      if (p.sendi && p.sendi.joint) {
        this.world.removeImpulseJoint(p.sendi.joint, true); p.sendi.joint = null; p.lepas = true;
        this.event.push({ jenis: 'patah', p: this.tubuhPos(p, V()), t: p.t });
        this.lepasBaru++;
      }
      return;
    }
    if (p.edges.size === 0 && !this.joints.some(j => j.joint && (j.a === p || j.b === p))) return;
    this.lepas(p);
    this.event.push({ jenis: 'patah', p: this.tubuhPos(p, V()), t: p.t });
    this.lepasBaru++;
  }

  // putuskan semua sambungan kaku bagian p, lalu bagi benda lamanya bila terbelah
  lepas(p, diam = false) {
    if (p.lepas && p.edges.size === 0) return;
    p.lepas = true;
    const body = p.body;
    const tetangga = [...p.edges];
    for (const q of tetangga) q.edges.delete(p);
    p.edges.clear();
    // sendi yang menempel pada p: roda yang ditempel, pegas/engsel
    for (const j of this.joints) {
      if (!j.joint) continue;
      if (j.a === p || j.b === p) {
        this.world.removeImpulseJoint(j.joint, true); j.joint = null;
        if (j.jenis === 'roda') j.b.lepas = true;
      }
    }
    if (body) this.belah(body);
  }

  belah(body) {
    const anggota = this.parts.filter(p => p.body === body && p.col && p.def.jenis !== 'roda');
    if (anggota.length <= 1) return;
    const sisa = new Set(anggota), grup = [];
    while (sisa.size) {
      const g = this.telusur(sisa.values().next().value).filter(q => q.body === body && q.col);
      g.forEach(q => sisa.delete(q));
      grup.push(g);
    }
    if (grup.length <= 1) return;
    grup.sort((a, b) => b.length - a.length);
    const t = body.translation(), rq = this.rotBenda(body);
    const pos = V(t.x, t.y, t.z);
    const com0 = this.comBenda(body);
    const lv = body.linvel(), av = body.angvel();
    const w = V(av.x, av.y, av.z);
    for (const g of grup.slice(1)) {
      // pusat massa grup baru -> kecepatannya = kecepatan titik itu pada benda lama
      const c = V(); let m = 0;
      for (const q of g) { c.addScaledVector(this.tubuhPos(q, V()), q.def.massa); m += q.def.massa; }
      c.multiplyScalar(1 / m);
      const vlin = V(lv.x, lv.y, lv.z).add(w.clone().cross(c.clone().sub(com0)));
      for (const q of g) { this.byCollider.delete(q.col.handle); this.world.removeCollider(q.col, false); q.col = null; }
      const nb = this.buatBenda(g, pos, rq, vlin, w);
      void nb;
    }
    // buat ulang sendi yang bendanya berubah
    for (const j of this.joints) {
      if (!j.joint) continue;
      const A = j.a.body, B = j.b.body;
      if (j.joint.body1().handle !== A.handle || j.joint.body2().handle !== B.handle) {
        this.world.removeImpulseJoint(j.joint, true); j.joint = null;
        if (A !== B) this.buatSendi(j);
      }
    }
    for (const b of [...this.bodies]) {
      if (!this.parts.some(p => p.body === b && p.col)) { this.world.removeRigidBody(b); this.bodies.delete(b); }
    }
  }

  // ------------------------------------------------------------------ tampilan
  sinkron(t, dt, inp) {
    const q = new THREE.Quaternion(), tmp = V();
    for (const p of this.parts) {
      if (!p.body || p.hancur) continue;
      const b = p.body;
      const tr = b.translation(), r = b.rotation();
      q.set(r.x, r.y, r.z, r.w);
      if (p.def.jenis === 'roda') { p.mesh.position.set(tr.x, tr.y, tr.z); p.mesh.quaternion.copy(q); }
      else { p.mesh.position.copy(p.local).applyQuaternion(q).add(tmp.set(tr.x, tr.y, tr.z)); p.mesh.quaternion.copy(q); }
      const a = p.mesh.userData.anim;
      if (p.t === 'roket' || p.t === 'soda') {
        a.api.visible = p.nyala;
        if (p.nyala) a.api.scale.setScalar(0.85 + Math.random() * 0.3);
      } else if (p.t === 'baling') {
        a.rotor.rotation.y += dt * (4 + 40 * (inp.gas || 0));
      } else if (p.t === 'kipas') {
        a.kipas.rotation.x += dt * (3 + 36 * (inp.gas || 0));
      } else if (p.t === 'mesin') {
        const g = inp.gas || 0;
        a.goyang.position.set((Math.random() - 0.5) * 0.012 * (0.3 + g), (Math.random() - 0.5) * 0.012 * (0.3 + g), 0);
      } else if (p.t === 'payung') {
        const tuju = this.payungBuka ? 1 : 0.05;
        const s = a.tutup.scale.x + (tuju - a.tutup.scale.x) * Math.min(1, dt * 8);
        a.tutup.scale.setScalar(s); a.tutup.visible = s > 0.08; a.kuncup.visible = s < 0.5;
      } else if (p.t === 'magnet') {
        a.medan.visible = this.magnetNyala;
        if (this.magnetNyala) { const s = 0.6 + ((t * 2.5) % 1) * 1.2; a.medan.scale.setScalar(s); a.medan.material.opacity = 0.35 * (1 - ((t * 2.5) % 1)); }
      } else if (p.t === 'balon') {
        if (p.dilepas) {
          if (!p.terbang) {    // balon terbang lepas ke langit
            p.terbang = a.balon;
            const wp = a.balon.getWorldPosition(V());
            this.scene.attach(a.balon);
            a.balon.position.copy(wp);
            a.tali.visible = false;
            p.terbangV = 3;
          }
        } else {
          // balon selalu di atas titik ikatnya (arah atas dunia), tali mengikuti
          const ikat = tmp.copy(p.mesh.position);
          const target = V(ikat.x, ikat.y + 1.15, ikat.z);
          const lokal = p.mesh.worldToLocal(target.clone());
          a.balon.position.lerp(lokal, Math.min(1, dt * 10));
          a.balon.quaternion.copy(q.clone().invert());
          const pos = a.tali.geometry.attributes.position;
          pos.setXYZ(1, a.balon.position.x, a.balon.position.y - 0.42, a.balon.position.z);
          pos.needsUpdate = true;
        }
      } else if (p.t === 'pegas' || p.t === 'engsel') {
        const j = this.joints.find(j => j.a === p);
        if (j && j.joint) {
          const n = j.b;
          const harap = n.local.clone().applyQuaternion(q).add(tmp.set(tr.x, tr.y, tr.z));
          const nyata = this.tubuhPos(n, V());
          const d = V(...DIRS[p.r]).applyQuaternion(q);
          if (p.t === 'pegas') {
            const off = Math.max(-0.2, Math.min(0.08, nyata.sub(harap).dot(d)));
            a.atas.position.y = off;
            const k = (C * 0.96 * 0.8 + off) / (C * 0.96 * 0.8);
            a.coil.scale.y = k;
            a.coil.position.y = C * 0.96 * 0.4 * (k - 1);
          } else {
            const qb = this.rotBenda(n.body);
            const rel = q.clone().invert().multiply(qb);
            const sumbuL = SUMBU_Z.clone().applyQuaternion(new THREE.Quaternion().setFromUnitVectors(SUMBU_Y, V(...DIRS[p.r])));
            const ang = 2 * Math.atan2(rel.x * sumbuL.x + rel.y * sumbuL.y + rel.z * sumbuL.z, rel.w);
            a.atas.rotation.z = ang;
          }
        }
      }
    }
    // balon yang sudah lepas terbang ke atas lalu hilang
    for (const p of this.parts) if (p.terbang) {
      p.terbangV += dt * 2;
      p.terbang.position.y += p.terbangV * dt;
      p.terbang.position.x += Math.sin(t * 2 + p.id) * dt * 0.5;
      if (p.terbang.position.y > 80) { this.scene.remove(p.terbang); p.terbang = null; }
    }
    if (this.robot) this.robot.userData.update(t, dt, this.terbang, inp.gas || 0);
  }

  // posisi kursi (untuk kamera, finis, dll.)
  posKursi(out = V()) { return this.kursi && this.kursi.body ? (this._q = this._q || new THREE.Quaternion(), this._v = this._v || V(), this.tubuhPos(this.kursi, out)) : out.copy(this.origin); }
  kecKursi() { const v = this.kursi?.body?.linvel(); return v ? V(v.x, v.y, v.z) : V(); }
  rotKursi() { return this.kursi?.body ? this.rotBenda(this.kursi.body) : new THREE.Quaternion(); }

  dispose() {
    for (const p of this.parts) { this.scene.remove(p.mesh); if (p.terbang) this.scene.remove(p.terbang); }
    for (const j of this.joints) if (j.joint) { try { this.world.removeImpulseJoint(j.joint, false); } catch (e) { /* sudah hilang */ } }
    for (const b of this.bodies) this.world.removeRigidBody(b);
    this.bodies.clear(); this.joints = []; this.parts = [];
  }
}

// titik terdekat pada balok berorientasi (permukaan besi) dari titik p
export function titikTerdekatOBB(p, b) {
  const qi = b.q.clone().invert();
  const l = p.clone().sub(b.c).applyQuaternion(qi);
  l.x = Math.max(-b.h.x, Math.min(b.h.x, l.x));
  l.y = Math.max(-b.h.y, Math.min(b.h.y, l.y));
  l.z = Math.max(-b.h.z, Math.min(b.h.z, l.z));
  return l.applyQuaternion(b.q).add(b.c);
}
