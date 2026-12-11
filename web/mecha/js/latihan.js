// LATIHAN MECHA RAKSASA: belajar tiap gerakan satu per satu dengan boneka latihan. Tiap langkah menunggu gerakan yang benar.
// Modul ini memegang urutan langkah + panel petunjuk; main.js menyediakan dunia (mecha, boneka, kota) lewat objek c.
import * as THREE from 'three';
import { TEKS_LATIHAN, pikto, tombol } from './panduan.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const $ = id => document.getElementById(id);

export const URUTAN = ['posisi', 'tinju', 'kiri', 'kanan', 'maju', 'mundur', 'sinar', 'perisai', 'roket', 'angkat', 'lempar'];
const N_TINJU = 5, N_PERISAI = 2, LAMA_SINAR = 1.5, LAMA_DIAM = 2;

// sasaran langkah gerak: sumbu, batas yang harus dilewati, arah (+1 / -1)
// boneka di (-5, 5): gerak dilakukan di sisi kiri layar (+X) supaya mecha tidak menabrak boneka
const GERAK = { kiri: ['x', 6, 1], kanan: ['x', 2, -1], maju: ['z', 6, 1], mundur: ['z', -1, -1] };

const LANGKAH = {
  posisi: {
    // kalibrasi lama dibuang: mecha diam sampai posisi badan benar
    mulai(L) { L.st.t = 0; for (const pm of L.c.pelacak.pemain) pm.kal = null; },
    cek(L, dt) {
      const p = L.c.pelacak;
      const ok = p.terlihat(0) && !p.peringatan.length;
      if (!ok) { L.st.t = 0; return 0; }
      // kumpulkan data kalibrasi hanya sejak posisi benar (frame yang salah tidak ikut dirata-rata)
      if (L.st.t === 0) p.mulaiKalibrasi();
      L.st.t += dt;
      if (L.st.t >= LAMA_DIAM) { p.selesaiKalibrasi(); return 1; }
      return L.st.t / LAMA_DIAM;
    },
  },
  tinju: {
    mulai(L) { L.ev.tinju = 0; },
    cek(L) { return L.ev.tinju / N_TINJU; },
    hitung: L => `${Math.min(N_TINJU, L.ev.tinju)} / ${N_TINJU}`,
  },
  sinar: {
    mulai(L) { L.st.t = 0; },
    cek(L, dt) { if (L.c.mecha().sinarAktif) L.st.t += dt; return L.st.t / LAMA_SINAR; },
  },
  perisai: {
    mulai(L) { L.ev.perisai = 0; const b = L.c.boneka(); if (b) { b.menembak = true; b.cd = 1.2; } },
    cek(L) { return L.ev.perisai / N_PERISAI; },
    akhir(L) { const b = L.c.boneka(); if (b) b.menembak = false; },
    hitung: L => `${Math.min(N_PERISAI, L.ev.perisai)} / ${N_PERISAI}`,
  },
  roket: {
    mulai(L) { L.ev.roket = 0; },
    cek(L) {
      if (L.ev.roket > 0) return 1;
      const k = L.c.kendali();
      return k && k.gestur ? Math.max(k.gestur.isiL || 0, k.gestur.isiR || 0) * 0.8 : 0;
    },
  },
  angkat: {
    mulai(L) { L.taruhMobil(); },
    cek(L) {
      const m = L.c.mecha();
      if (m.pegang.L || m.pegang.R) return 1;
      // tangan yang baru meluncurkan roket tidak bisa memegang sampai terisi: percepat isi ulang
      for (const s of ['L', 'R']) if (m.roket[s].keadaan === 'isi') m.roket[s].cd = Math.min(m.roket[s].cd, 0.05);
      L.jagaMobil();
      return 0;
    },
    lanjutCepat: true,
  },
  lempar: {
    mulai(L) { L.st.pegang = false; L.st.t = 0; },
    cek(L, dt) {
      const m = L.c.mecha();
      if (m.pegang.L || m.pegang.R) { L.st.pegang = true; return 0.4; }
      if (L.st.pegang) return 1;
      // mobil terlepas sebelum langkah ini: ulangi ANGKAT
      if ((L.st.t += dt) > 0.4) { L.c.toast('Mobil terlepas. Angkat lagi!', 1.6); L.ke(URUTAN.indexOf('angkat')); }
      return 0;
    },
  },
};
for (const id of Object.keys(GERAK)) {
  const [sb, batas, arah] = GERAK[id];
  LANGKAH[id] = {
    mulai(L) {
      const p = L.c.mecha().pos;
      L.st.awal = p[sb];
      L.penanda(sb === 'x' ? V(batas + arah * 0.8, 0, p.z) : V(p.x, 0, batas + arah * 0.8));
    },
    cek(L) {
      const v = L.c.mecha().pos[sb];
      if ((v - batas) * arah >= 0) return 1;
      const jarak = (batas - L.st.awal) * arah;
      return jarak <= 0 ? 1 : clamp((v - L.st.awal) * arah / jarak, 0, 0.99);
    },
  };
}

export class Latihan {
  // c: { pelacak, scene, kota(), mecha(), boneka(), kendali(), kamera(), nyalakanKamera(), aksi(nama), toast(msg, lama), suara }
  constructor(c) {
    this.c = c;
    this.fase = 'pilih';           // pilih | langkah | bagus | selesai
    this.i = -1;
    this.ev = { tinju: 0, perisai: 0, roket: 0 };
    this.st = {};
    this.bagusT = 0;
    this.progres = 0;
    this.mesh = null; this.mobil = null;
    this.el = $('latihan');
    this.el.onclick = (e) => { const a = e.target.closest('[data-a]'); if (a) this.tekan(a.dataset.a); };
    this.kunciRender = '';
  }

  get daftar() { return this.denganKamera ? URUTAN : URUTAN.filter(id => id !== 'posisi'); }
  get id() { return URUTAN[this.i]; }

  mulai() {
    this.el.classList.remove('hidden');
    if (this.c.kamera()) { this.denganKamera = true; this.ke(0); }
    else { this.fase = 'pilih'; this.render(); }
  }

  tekan(a) {
    this.c.suara?.main('klik');
    if (a === 'kamera') {
      this.fase = 'tunggu'; this.render();
      this.c.nyalakanKamera().then((ok) => {
        if (this.fase !== 'tunggu') return;
        this.denganKamera = !!ok;
        this.ke(ok ? 0 : 1);
      });
    } else if (a === 'keyboard') { this.denganKamera = false; this.ke(1); }
    else if (a === 'lewati') this.berikut();
    else this.c.aksi(a);         // keluar | kampanye | ulang | menu
  }

  ke(i) {
    const lama = LANGKAH[this.id];
    if (this.fase === 'langkah' && lama?.akhir) lama.akhir(this);
    this.hapusPenanda();
    if (i >= URUTAN.length) { this.selesai(); return; }
    if (URUTAN[i] === 'posisi' && !this.denganKamera) i++;
    this.i = i; this.st = {}; this.progres = 0;
    this.fase = 'langkah';
    LANGKAH[this.id].mulai?.(this);
    this.render();
  }

  berikut() { this.ke(this.i + 1); }

  selesai() {
    this.fase = 'selesai'; this.i = URUTAN.length;
    this.c.suara?.main('menang');
    this.c.selesai?.();
    this.render();
  }

  // ---------------------------------------------------------------- per langkah simulasi
  update(dt) {
    const m = this.c.mecha();
    if (!m) return;
    // latihan: mecha tidak bisa kalah, energi selalu penuh
    m.hp = m.hpMaks; m.energi = 100;
    if (this.mesh) { this.mesh.rotation.y += dt * 1.5; const s = 1 + Math.sin(performance.now() / 180) * 0.06; this.mesh.children[0].scale.set(s, s, 1); }
    if (this.fase === 'bagus') {
      if ((this.bagusT -= dt) <= 0) this.berikut();
      return;
    }
    if (this.fase !== 'langkah') return;
    const L = LANGKAH[this.id];
    const i = this.i;
    this.progres = clamp(L.cek(this, dt), 0, 1);
    if (this.i !== i || this.fase !== 'langkah') return;     // cek() bisa memindah langkah
    if (this.progres >= 1) {
      this.c.suara?.main('bintang');
      if (L.akhir) L.akhir(this);
      this.hapusPenanda();
      if (L.lanjutCepat) { this.kilatBagus(); this.berikut(); return; }
      this.fase = 'bagus'; this.bagusT = 1.1;
      this.render();
    }
  }

  // kejadian dari permainan
  kena(mu, dmg, jenis) { if (mu.jenis === 'boneka' && jenis === 'tinju') this.ev.tinju++; }
  tangkis(cara) { if (cara === 'perisai') this.ev.perisai++; }
  roket() { this.ev.roket++; }

  // ---------------------------------------------------------------- penanda tanah & mobil latihan
  penanda(p) {
    this.hapusPenanda();
    const g = new THREE.Group();
    const bahan = new THREE.MeshBasicMaterial({ color: 0xffd23a, transparent: true, opacity: 0.9, depthWrite: false, side: THREE.DoubleSide });
    const cincin = new THREE.Mesh(new THREE.RingGeometry(2.2, 3.0, 48), bahan);
    cincin.rotation.x = -Math.PI / 2;
    const bahanTiang = new THREE.MeshBasicMaterial({ color: 0xffd23a, transparent: true, opacity: 0.16, depthWrite: false, side: THREE.DoubleSide });
    const tiang = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 2.6, 7, 32, 1, true), bahanTiang);
    tiang.position.y = 3.5;
    const wrap = new THREE.Group(); wrap.add(cincin);
    g.add(wrap, tiang);
    g.position.set(p.x, 0.09, p.z);
    this.c.scene.add(g);
    this.mesh = g;
    return g;
  }

  hapusPenanda() {
    if (!this.mesh) return;
    this.c.scene.remove(this.mesh);
    this.mesh.traverse(o => { if (o.isMesh) { o.geometry.dispose(); o.material.dispose(); } });
    this.mesh = null;
  }

  // taruh mobil utuh terdekat di samping kanan mecha, dalam jangkauan tangan yang diturunkan
  taruhMobil() {
    const m = this.c.mecha(), kota = this.c.kota();
    if (!m || !kota) return;
    const dipegang = new Set([m.pegang.L?.body, m.pegang.R?.body]);
    const calon = kota.mobil.filter(mb => !mb.meledak && !dipegang.has(mb.body));
    if (!calon.length) return;
    const pos = mb => { const t = mb.body.translation(); return Math.hypot(t.x - m.pos.x, t.z - m.pos.z); };
    const mb = calon.sort((a, b) => pos(a) - pos(b))[0];
    const depan = m.depan, kanan = V(-depan.z, 0, depan.x);
    const bahu = m.rangka.bahu.R.getWorldPosition(V());
    const p = V(bahu.x, 0.05, bahu.z).addScaledVector(kanan, 2.6).addScaledVector(depan, 1.4);
    const q = new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), m.yaw);
    const R = this.c.app.R;
    if (mb.body.bodyType?.() !== R.RigidBodyType.Dynamic) mb.body.setBodyType(R.RigidBodyType.Dynamic, true);
    mb.body.setTranslation({ x: p.x, y: p.y, z: p.z }, true);
    mb.body.setRotation({ x: q.x, y: q.y, z: q.z, w: q.w }, true);
    mb.body.setLinvel({ x: 0, y: 0, z: 0 }, true);
    mb.body.setAngvel({ x: 0, y: 0, z: 0 }, true);
    mb.g.position.copy(p); mb.g.quaternion.copy(q);
    this.mobil = mb;
    this.penanda(p);
    this.c.fx?.debu(p.clone(), 6, 0.8);
  }

  jagaMobil() {
    const m = this.c.mecha(), mb = this.mobil;
    if (!mb) return this.taruhMobil();
    const t = mb.body.translation();
    if (this.mesh) this.mesh.position.set(t.x, 0.09, t.z);
    if (mb.meledak || Math.hypot(t.x - m.pos.x, t.z - m.pos.z) > 13 || t.y < -2) this.taruhMobil();
  }

  kilatBagus() {
    const b = this.el.querySelector('.lt-bagus');
    if (!b) return;
    b.classList.remove('show'); void b.offsetWidth; b.classList.add('show');
  }

  buang() {
    if (LANGKAH[this.id]?.akhir && this.fase === 'langkah') LANGKAH[this.id].akhir(this);
    this.hapusPenanda();
    this.fase = 'mati';
    this.el.classList.add('hidden');
    this.el.innerHTML = '';
    this.el.onclick = null;
  }

  // ---------------------------------------------------------------- panel
  render() {
    const kam = this.c.kamera();
    this.kunciRender = this.fase + this.i + kam;
    const el = this.el;
    if (this.fase === 'pilih' || this.fase === 'tunggu') {
      el.innerHTML = `<div class="lt-no">LATIHAN</div>
        <div class="lt-judul">PILIH CARA MAIN</div>
        <div class="lt-teks">Kamu bisa mengendalikan mecha dengan gerak badan (kamera) atau dengan keyboard.</div>
        <div class="lt-pilih">
          <button class="btn biru" data-a="kamera" ${this.fase === 'tunggu' ? 'disabled' : ''}>${this.fase === 'tunggu' ? 'MEMBUKA KAMERA...' : 'PAKAI KAMERA (GERAK BADAN)'}</button>
          <button class="btn" data-a="keyboard" ${this.fase === 'tunggu' ? 'disabled' : ''}>PAKAI KEYBOARD</button>
        </div>
        <div class="lt-tombol"><button class="btn kecil" data-a="keluar">KELUAR</button></div>`;
      return;
    }
    if (this.fase === 'selesai') {
      el.innerHTML = `<div class="lt-no">LATIHAN</div>
        <div class="lt-judul besar">LATIHAN SELESAI!</div>
        <div class="lt-teks">Kamu sudah bisa semua gerakan. Saatnya melindungi kota!</div>
        <div class="lt-pilih">
          <button class="btn besar" data-a="kampanye">MULAI KAMPANYE</button>
          <button class="btn" data-a="ulang">ULANGI LATIHAN</button>
          <button class="btn kecil" data-a="menu">MENU</button>
        </div>`;
      return;
    }
    const T = TEKS_LATIHAN[this.id];
    const daftar = this.daftar, no = daftar.indexOf(this.id) + 1;
    const gambar = kam ? pikto(T.ikon, (T.ikon === 'roket' || T.ikon === 'angkat' || T.ikon === 'lempar') ? 'lebar' : '') : `<div class="lt-kunci">${tombol(T.kunci || [], T.tahan)}</div>`;
    const teks = kam ? T.k : (T.b || T.k);
    el.innerHTML = `<div class="lt-no">LATIHAN ${no} / ${daftar.length}</div>
      <div class="lt-gambar">${gambar}</div>
      <div class="lt-judul">${T.judul}</div>
      <div class="lt-teks">${teks}</div>
      <div class="lt-awas hidden"></div>
      <div class="lt-maju"><div class="lt-bar"><i></i></div><span class="lt-hitung"></span></div>
      <div class="lt-tombol"><button class="btn kecil" data-a="lewati">LEWATI</button><button class="btn kecil" data-a="keluar">KELUAR</button></div>
      <div class="lt-bagus${this.fase === 'bagus' ? ' tetap' : ''}">BAGUS!</div>`;
    this.elBar = el.querySelector('.lt-bar i'); this.elHitung = el.querySelector('.lt-hitung'); this.elAwas = el.querySelector('.lt-awas');
    this.tulis();
  }

  // bagian panel yang berubah tiap frame
  tulis() {
    if (this.kunciRender !== this.fase + this.i + this.c.kamera()) this.render();
    if (this.fase !== 'langkah' && this.fase !== 'bagus') return;
    const L = LANGKAH[this.id];
    const w = (this.fase === 'bagus' ? 100 : this.progres * 100).toFixed(0) + '%';
    if (this.elBar && this.elBar._w !== w) { this.elBar._w = w; this.elBar.style.width = w; }
    const h = L.hitung ? L.hitung(this) : '';
    if (this.elHitung && this.elHitung._t !== h) { this.elHitung._t = h; this.elHitung.textContent = h; }
    const per = this.c.kamera() ? this.c.pelacak.peringatan : [];
    const a = per.length ? per[0].teks : '';
    if (this.elAwas && this.elAwas._t !== a) { this.elAwas._t = a; this.elAwas.textContent = a; this.elAwas.classList.toggle('hidden', !a); }
  }
}
