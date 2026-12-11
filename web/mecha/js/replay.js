// Putar ulang MECHA RAKSASA: merekam N detik terakhir semua "aktor" (objek 3D, balok gedung instans) + peristiwa
// (efek partikel & suara), lalu memutarnya kembali dengan interpolasi. Aktor yang muncul belakangan tersembunyi sebelum waktunya.
import * as THREE from 'three';

const N = 11;   // terlihat, posisi(3), rotasi(4), skala(3)
const _q1 = new THREE.Quaternion(), _q2 = new THREE.Quaternion();

export class Perekam {
  constructor(fps = 25, detik = 10) {
    this.fps = fps; this.maks = Math.round(fps * detik);
    this.aktor = []; this.frames = []; this.peristiwaL = [];
    this.t = 0; this.akum = 0; this.aktif = true;
  }

  // objek three.js biasa (transform lokal)
  obj(o, opsi = {}) {
    const induk = opsi.induk || null;
    const a = {
      o, induk,
      baca(b, i) { b[i] = o.visible && (o.parent || !induk) ? 1 : 0; b[i + 1] = o.position.x; b[i + 2] = o.position.y; b[i + 3] = o.position.z;
        b[i + 4] = o.quaternion.x; b[i + 5] = o.quaternion.y; b[i + 6] = o.quaternion.z; b[i + 7] = o.quaternion.w; b[i + 8] = o.scale.x; b[i + 9] = o.scale.y; b[i + 10] = o.scale.z; },
      tulis(A, i, B, j, k) {
        o.visible = A[i] > 0.5;
        if (!o.visible) return;
        o.position.set(A[i + 1] + (B[j + 1] - A[i + 1]) * k, A[i + 2] + (B[j + 2] - A[i + 2]) * k, A[i + 3] + (B[j + 3] - A[i + 3]) * k);
        _q1.set(A[i + 4], A[i + 5], A[i + 6], A[i + 7]); _q2.set(B[j + 4], B[j + 5], B[j + 6], B[j + 7]);
        o.quaternion.copy(_q1).slerp(_q2, k);
        o.scale.set(A[i + 8] + (B[j + 8] - A[i + 8]) * k, A[i + 9] + (B[j + 9] - A[i + 9]) * k, A[i + 10] + (B[j + 10] - A[i + 10]) * k);
      },
      sebelum() { o.visible = opsi.awalTerlihat ?? false; if (opsi.awal) opsi.awal(o); },
    };
    this.aktor.push(a);
    return a;
  }

  // aktor khusus (mis. balok gedung instans): fungsi baca/tulis sendiri
  khusus(baca, tulis, sebelum) { const a = { baca, tulis, sebelum }; this.aktor.push(a); return a; }

  rekam(dt) {
    if (!this.aktif) return;
    this.t += dt; this.akum += dt;
    const langkah = 1 / this.fps;
    if (this.akum < langkah) return;
    this.akum -= langkah;
    if (this.akum > langkah) this.akum = 0;
    this.ambilFrame();
  }

  ambilFrame() {
    const n = this.aktor.length, buf = new Float32Array(n * N);
    for (let i = 0; i < n; i++) this.aktor[i].baca(buf, i * N);
    this.frames.push({ t: this.t, n, buf });
    if (this.frames.length > this.maks) this.frames.shift();
    const t0 = this.frames[0].t;
    if (this.peristiwaL.length && this.peristiwaL[0].t < t0) this.peristiwaL = this.peristiwaL.filter(e => e.t >= t0);
  }

  peristiwa(nama, args, besar = false) { if (this.aktif) this.peristiwaL.push({ t: this.t, nama, args, besar }); }

  potong() {
    if (this.frames.length < 2) return null;
    this.ambilFrame();
    const f = this.frames.slice();
    return { frames: f, aktor: this.aktor.slice(), peristiwa: this.peristiwaL.slice(), t0: f[0].t, durasi: f[f.length - 1].t - f[0].t };
  }
}

export class Pemutar {
  constructor(rek, scene, jalankan) {
    this.rek = rek; this.scene = scene; this.jalankan = jalankan;
    this.durasi = rek.durasi;
    this.tLalu = -1; this.idxE = 0;
    this.ditambah = [];
  }

  mulai() {
    const A = this.rek.aktor;
    // simpan keadaan sekarang supaya bisa dikembalikan setelah selesai
    this.simpan = new Float32Array(A.length * N);
    for (let i = 0; i < A.length; i++) A[i].baca(this.simpan, i * N);
    // objek yang sudah dikeluarkan dari scene (musuh hancur, peluru meledak) dimasukkan lagi sementara
    for (const a of A) if (a.o && !a.o.parent && a.induk) { a.induk.add(a.o); this.ditambah.push(a.o); }
    this.tLalu = -1; this.idxE = 0;
    this.frame(0);
  }

  frame(t) {
    const F = this.rek.frames, A = this.rek.aktor;
    const tt = this.rek.t0 + Math.max(0, Math.min(this.durasi, t));
    let i = 0;
    while (i < F.length - 2 && F[i + 1].t < tt) i++;
    const fa = F[i], fb = F[Math.min(F.length - 1, i + 1)];
    const k = fb.t > fa.t ? Math.max(0, Math.min(1, (tt - fa.t) / (fb.t - fa.t))) : 0;
    for (let a = 0; a < A.length; a++) {
      if (a >= fa.n) { A[a].sebelum(); continue; }
      const jb = a < fb.n ? fb.buf : fa.buf;
      A[a].tulis(fa.buf, a * N, jb, a * N, k);
    }
    // peristiwa (efek & suara) yang terjadi sejak frame sebelumnya
    const E = this.rek.peristiwa;
    while (this.idxE < E.length && E[this.idxE].t <= tt) {
      if (E[this.idxE].t > this.rek.t0 + this.tLalu) this.jalankan(E[this.idxE]);
      this.idxE++;
    }
    this.tLalu = tt - this.rek.t0;
  }

  // apakah ada peristiwa besar di sekitar waktu t (untuk gerak lambat)
  besarDekat(t) {
    const tt = this.rek.t0 + t;
    return this.rek.peristiwa.some(e => e.besar && Math.abs(e.t - tt) < 0.6);
  }

  selesai() {
    const A = this.rek.aktor;
    for (let i = 0; i < A.length; i++) A[i].tulis(this.simpan, i * N, this.simpan, i * N, 0);
    for (const o of this.ditambah) if (o.parent) o.parent.remove(o);
    this.ditambah = [];
  }
}
