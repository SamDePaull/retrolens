// Mode RAKIT: grid 3D di garis start. Klik = tempel bagian, klik kanan = lepas, R = putar arah, seret = putar kamera.
import * as THREE from 'three';
import { C, PARTS, DIRS, buatModel, arahAwal } from './parts.js';

const key = (x, y, z) => `${x},${y},${z}`;

export class Pembangun {
  constructor(app) {
    this.app = app;
    this.grup = new THREE.Group();
    this.cells = new Map();          // key -> {x,y,z,t,r, mesh, pick}
    this.pilihan = 'kayu';
    this.arah = arahAwal('kayu');
    this.aktif = false;
    this.ray = new THREE.Raycaster();
    this.mouse = new THREE.Vector2();
    this.onChange = () => {};
    this.pickMat = new THREE.MeshBasicMaterial({ visible: false });
    this.pickGeo = new THREE.BoxGeometry(C, C, C);
    const el = app.renderer.domElement;
    let turun = null;
    el.addEventListener('pointerdown', (e) => { if (this.aktif) turun = { x: e.clientX, y: e.clientY, b: e.button }; });
    el.addEventListener('pointerup', (e) => {
      if (!this.aktif || !turun) return;
      const geser = Math.hypot(e.clientX - turun.x, e.clientY - turun.y);
      if (geser < 6) { this.arahkan(e); if (turun.b === 0 && !e.shiftKey) this.tempel(); else this.lepasDiHover(); }
      turun = null;
    });
    el.addEventListener('pointermove', (e) => { if (this.aktif) { this.arahkan(e); } });
    window.addEventListener('keydown', (e) => {
      if (!this.aktif || e.target.tagName === 'INPUT') return;
      if (e.key === 'r' || e.key === 'R') this.putar();
    });
  }

  mulai(level, origin, design) {
    this.level = level;
    this.origin = origin.clone();
    [this.GX, this.GY, this.GZ] = level.grid;
    this.app.scene.add(this.grup);
    this.buatGrid();
    this.bersihkan();
    if (design) for (const c of design.cells) if (PARTS[c.t] && this.dalam(c.x, c.y, c.z)) this.taruh(c.x, c.y, c.z, c.t, c.r ?? arahAwal(c.t), true);
    this.aktif = true;
    this.grup.visible = true;
    this.pilih(this.pilihan in (level.bagian || PARTS) ? this.pilihan : Object.keys(level.bagian || PARTS)[0]);
    this.onChange();
  }

  keluar() { this.aktif = false; this.app.scene.remove(this.grup); if (this.ghost) this.ghost.visible = false; }

  buatGrid() {
    if (this.lantai) { this.grup.remove(this.lantai); this.grup.remove(this.garis); this.grup.remove(this.kotakBatas); }
    const { GX, GY, GZ } = this, o = this.origin;
    const w = GX * C, d = GZ * C;
    this.lantai = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ color: 0x2f8de4, transparent: true, opacity: 0.18,
      depthWrite: false, side: THREE.DoubleSide }));
    this.lantai.rotation.x = -Math.PI / 2;
    this.lantai.position.set(o.x, o.y + 0.002, o.z);
    this.lantai.renderOrder = 2;
    this.grup.add(this.lantai);
    const pts = [];
    for (let i = 0; i <= GX; i++) pts.push(new THREE.Vector3(-w / 2 + i * C, 0, -d / 2), new THREE.Vector3(-w / 2 + i * C, 0, d / 2));
    for (let j = 0; j <= GZ; j++) pts.push(new THREE.Vector3(-w / 2, 0, -d / 2 + j * C), new THREE.Vector3(w / 2, 0, -d / 2 + j * C));
    this.garis = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.LineBasicMaterial({ color: 0xffffff, transparent: true, opacity: 0.55 }));
    this.garis.position.set(o.x, o.y + 0.006, o.z);
    this.grup.add(this.garis);
    const kb = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(w, GY * C, d)),
      new THREE.LineDashedMaterial({ color: 0xffffff, dashSize: 0.12, gapSize: 0.08, transparent: true, opacity: 0.6 }));
    kb.computeLineDistances();
    kb.position.set(o.x, o.y + GY * C / 2, o.z);
    this.kotakBatas = kb;
    this.grup.add(kb);
  }

  dalam(x, y, z) { return x >= 0 && y >= 0 && z >= 0 && x < this.GX && y < this.GY && z < this.GZ; }
  posDunia(x, y, z) {
    return new THREE.Vector3((x - (this.GX - 1) / 2) * C, y * C + C / 2, (z - (this.GZ - 1) / 2) * C).add(this.origin);
  }

  jumlah(t) { let n = 0; for (const c of this.cells.values()) if (c.t === t) n++; return n; }
  batas(t) { const b = this.level.bagian; if (!b) return PARTS[t].maks ?? Infinity; return Math.min(b[t] ?? 0, PARTS[t].maks ?? Infinity); }
  sisa(t) { return this.batas(t) - this.jumlah(t); }

  pilih(t) {
    this.pilihan = t;
    this.arah = arahAwal(t);
    this.buatGhost();
    this.onChange();
  }

  buatGhost() {
    if (this.ghost) this.grup.remove(this.ghost);
    this.ghost = buatModel(this.pilihan, this.arah, 1);
    this.ghost.traverse(o => {
      if (o.isMesh) { o.material = o.material.clone(); o.material.transparent = true; o.material.opacity = 0.55; o.material.depthWrite = false; o.castShadow = false; }
    });
    this.ghost.visible = false;
    this.ghost.renderOrder = 3;
    this.grup.add(this.ghost);
  }

  putar() {
    const hv = this.hoverPart;
    if (hv && PARTS[hv.t].arah) {      // putar bagian yang sudah terpasang
      const L = PARTS[hv.t].arah; hv.r = L[(L.indexOf(hv.r) + 1) % L.length];
      this.grup.remove(hv.mesh);
      hv.mesh = buatModel(hv.t, hv.r, hv.x * 7 + hv.y * 3 + hv.z);
      hv.mesh.position.copy(this.posDunia(hv.x, hv.y, hv.z));
      this.grup.add(hv.mesh);
      this.app.suara?.main('klik');
      this.onChange();
      return;
    }
    const L = PARTS[this.pilihan].arah;
    if (!L) return;
    this.arah = L[(L.indexOf(this.arah) + 1) % L.length];
    this.buatGhost();
    this.app.suara?.main('klik');
    this.onChange();
  }

  arahkan(e) {
    const r = this.app.renderer.domElement.getBoundingClientRect();
    this.mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1);
    this.ray.setFromCamera(this.mouse, this.app.camera);
    const picks = [...this.cells.values()].map(c => c.pick);
    const hit = this.ray.intersectObjects(picks, false)[0];
    this.target = null; this.hoverPart = null;
    if (hit) {
      const c = hit.object.userData.cell;
      this.hoverPart = c;
      const n = hit.face.normal;
      const t = [c.x + Math.round(n.x), c.y + Math.round(n.y), c.z + Math.round(n.z)];
      if (this.dalam(...t) && !this.cells.has(key(...t))) this.target = t;
    } else {
      const pl = new THREE.Plane(new THREE.Vector3(0, 1, 0), -this.origin.y);
      const p = new THREE.Vector3();
      if (this.ray.ray.intersectPlane(pl, p)) {
        const gx = Math.floor((p.x - this.origin.x) / C + this.GX / 2), gz = Math.floor((p.z - this.origin.z) / C + this.GZ / 2);
        if (this.dalam(gx, 0, gz) && !this.cells.has(key(gx, 0, gz))) this.target = [gx, 0, gz];
      }
    }
    const g = this.ghost;
    if (this.target && g) {
      g.visible = true;
      g.position.copy(this.posDunia(...this.target));
      const ok = this.sisa(this.pilihan) > 0;
      g.traverse(o => { if (o.isMesh) o.material.opacity = ok ? 0.55 : 0.22; });
    } else if (g) g.visible = false;
    this.app.renderer.domElement.style.cursor = this.hoverPart || this.target ? 'pointer' : 'grab';
  }

  tempel() {
    if (!this.target) return;
    if (this.sisa(this.pilihan) <= 0) { this.app.toast?.(`${PARTS[this.pilihan].nama} sudah habis`); this.app.suara?.main('mentok'); return; }
    this.taruh(...this.target, this.pilihan, this.arah);
    this.app.suara?.main('pasang');
    this.target = null;
    if (this.ghost) this.ghost.visible = false;
    this.onChange();
  }

  taruh(x, y, z, t, r, diam = false) {
    const mesh = buatModel(t, r, x * 7 + y * 3 + z);
    mesh.position.copy(this.posDunia(x, y, z));
    const pick = new THREE.Mesh(this.pickGeo, this.pickMat);
    pick.position.copy(mesh.position);
    const c = { x, y, z, t, r, mesh, pick };
    pick.userData.cell = c;
    this.grup.add(mesh, pick);
    this.cells.set(key(x, y, z), c);
    if (!diam) { mesh.scale.setScalar(0.6); this.app.animasi?.(mesh); }
  }

  lepasDiHover() {
    const c = this.hoverPart;
    if (!c) return;
    this.grup.remove(c.mesh, c.pick);
    this.cells.delete(key(c.x, c.y, c.z));
    this.hoverPart = null;
    this.app.suara?.main('buang');
    this.onChange();
  }

  bersihkan() { for (const c of this.cells.values()) this.grup.remove(c.mesh, c.pick); this.cells.clear(); this.onChange(); }

  design() {
    return { grid: [this.GX, this.GY, this.GZ], cells: [...this.cells.values()].map(({ x, y, z, t, r }) => ({ x, y, z, t, r })) };
  }

  // pusat kamera rakit
  pusat() { return this.origin.clone().add(new THREE.Vector3(0, this.GY * C / 2, 0)); }
}

export { DIRS };
