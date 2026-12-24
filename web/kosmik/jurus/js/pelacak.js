// Pelacak tangan lewat kamera (MediaPipe Hand Landmarker). MediaPipe baru diunduh saat kamera dinyalakan.
// Pelacakan berjalan di Web Worker (pelacak_pekerja.js); kalau tidak bisa, di utas utama dengan laju dibatasi.
// Letak berkas bisa diatur dari halaman lewat window.JURUS_ASET = { wasm, pemuat, biner, pemuatModul, binerModul, model }.
const ASET = Object.assign({
  wasm: 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.2.3/wasm',
  pustaka: 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@1.2.3/vision_bundle.mjs',
  model: new URL('../../../../hand_landmarker.task', import.meta.url).href,
}, window.JURUS_ASET || {});
const paksa = new URLSearchParams(location.search).get('pelacak'); if (paksa) ASET.delegasi = paksa.toUpperCase();   // ?pelacak=cpu atau ?pelacak=gpu
const AMBANG = { minHandDetectionConfidence: 0.45, minHandPresenceConfidence: 0.4, minTrackingConfidence: 0.4 };

class SatuEuro {                       // One Euro filter: halus saat diam, sigap saat bergerak
  constructor(min, beta) { this.min = min; this.beta = beta; this.x = null; this.dx = 0; }
  a(cut, dt) { const r = 2 * Math.PI * cut * dt; return r / (r + 1); }
  f(x, dt) {
    if (this.x === null) return (this.x = x);
    this.dx += this.a(1, dt) * ((x - this.x) / dt - this.dx);
    this.x += this.a(this.min + this.beta * Math.abs(this.dx), dt) * (x - this.x);
    return this.x;
  }
}

export class Pelacak {
  constructor() { this.lm = null; this.tangan = []; this.saring = {}; this.idBaru = 1; this.potong = { sx: 1, sy: 1, ox: 0, oy: 0 }; this.tLalu = 0; }

  async siapkan(pesan) {
    if (this.lm) return;
    pesan('Memuat pelacak tangan...', 0.05);
    try { await this._pekerja(pesan); } catch (e) { console.warn('Pelacak pindah ke utas utama:', e.message || e); this.kerja?.terminate(); this.kerja = null; await this._utama(pesan); }
    pesan('Siap', 1);
  }
  _pekerja(pesan) {
    return new Promise((ok, gagal) => {
      const W = this.kerja = new Worker(new URL('./pelacak_pekerja.js', import.meta.url), { type: 'module' }); let maju = setTimeout(() => gagal(new Error('terlalu lama')), 45000);
      W.onerror = e => { clearTimeout(maju); gagal(new Error(e.message || 'pekerja gagal dimuat')); };
      W.onmessage = e => { const d = e.data;
        if (d.jenis === 'maju') { clearTimeout(maju); maju = setTimeout(() => gagal(new Error('terlalu lama')), 45000); pesan(d.teks, d.k); }
        else if (d.jenis === 'siap') { clearTimeout(maju); this.lm = W; ok(); }
        else if (d.jenis === 'gagal') { clearTimeout(maju); gagal(new Error(d.pesan)); }
        else if (d.jenis === 'galat') console.warn('Pelacak:', d.pesan);
        else if (d.jenis === 'hasil') { this.sibuk = false; this.ms = (this.ms || d.lama) * 0.9 + d.lama * 0.1; this.jumlah = (this.jumlah || 0) + 1; if (d.r) this._terjemah(d.r, d.t, d.aspek); } };
      const mutlak = Object.fromEntries(Object.entries(ASET).map(([k, v]) => [k, typeof v === 'string' && k !== 'delegasi' ? new URL(v, document.baseURI).href : v])); W.postMessage({ jenis: 'siapkan', aset: mutlak, ambang: AMBANG });
    });
  }
  async _utama(pesan) {
    const { FilesetResolver, HandLandmarker } = await import('@mediapipe/tasks-vision');
    const set = ASET.pemuat ? { wasmLoaderPath: ASET.pemuat, wasmBinaryPath: ASET.biner } : await FilesetResolver.forVisionTasks(ASET.wasm);
    pesan('Memuat model tangan...', 0.25);
    const r = await fetch(ASET.model); if (!r.ok) throw new Error('Model tangan tidak bisa dimuat (' + r.status + ')');
    const model = await this._unduh(r, 7.82e6, k => pesan('Memuat model tangan...', 0.25 + 0.55 * k)); pesan('Menyiapkan model...', 0.85);
    const opsi = delegate => ({ baseOptions: { modelAssetBuffer: model.slice(), delegate }, runningMode: 'VIDEO', numHands: 2, ...AMBANG });
    try { this.lm = await HandLandmarker.createFromOptions(set, opsi('GPU')); } catch (e) { this.lm = await HandLandmarker.createFromOptions(set, opsi('CPU')); }
  }

  async _unduh(r, kira, maju) {
    if (!r.body || !r.body.getReader) return new Uint8Array(await r.arrayBuffer());
    const baca = r.body.getReader(), bagian = []; let n = 0;
    for (;;) {
      const { done, value } = await baca.read();
      if (done) break;
      bagian.push(value); n += value.length; maju(Math.min(1, n / kira));
    }
    const semua = new Uint8Array(n); let o = 0;
    for (const b of bagian) { semua.set(b, o); o += b.length; }
    return semua;
  }

  deteksi(video, ms) {
    if (!this.lm || video.readyState < 2) return this.tangan;
    if (this.kerja) {                                  // pekerja: kirim bingkai terbaru begitu ia menganggur
      if (this.sibuk && ms - this.tKirim < 3000) return this.tangan; this.sibuk = true; this.tKirim = ms;
      createImageBitmap(video).then(bmp => this.kerja.postMessage({ jenis: 'bingkai', bmp, t: ms }, [bmp])).catch(() => { this.sibuk = false; });
      return this.tangan;
    }
    if (this.jatah && ms < this.jatah) return this.tangan; const a = performance.now(), r = this.lm.detectForVideo(video, ms), lama = performance.now() - a; this.ms = lama; this.jumlah = (this.jumlah || 0) + 1; if (lama > 12) this.jatah = ms + lama * 2.6;
    return this._terjemah(r, ms, (video.videoWidth || 4) / (video.videoHeight || 3));
  }
  _terjemah(r, ms, aspek) {
    const sisi = r.handedness || r.handednesses || [];
    const mentah = (r.landmarks || []).map((lm, i) => ({
      lm: lm.map(p => ({ x: 1 - p.x, y: p.y })),                                       // dicerminkan seperti cermin
      dunia: (r.worldLandmarks?.[i] || lm).map(p => [-p.x, -p.y, p.z]),               // ke koordinat "tubuh"
      sisi: sisi[i]?.[0]?.categoryName === 'Right' ? 'kanan' : 'kiri',                // video asli (belum dicermin): label = tangan sebenarnya
      yakin: sisi[i]?.[0]?.score ?? 0.5,
    }));
    return this.terima(mentah, ms / 1000, aspek);
  }

  // Dipakai kamera dan pengujian: cocokkan id, haluskan, jaga sisi kiri/kanan tetap stabil
  terima(mentah, t, aspek = 4 / 3) {
    const dt = Math.min(0.3, Math.max(1 / 120, t - (this.tLalu || t - 1 / 30)));
    this.tLalu = t;
    const lalu = this.tangan, pakai = new Set(), hasil = [], no = this.no = (this.no || 0) + 1;
    for (const h of mentah) {
      let baik = null, jarak = 0.3;
      for (const p of lalu) {
        if (pakai.has(p.id)) continue;
        const d = Math.hypot(h.lm[9].x - p.mentah9.x, h.lm[9].y - p.mentah9.y);
        if (d < jarak) { jarak = d; baik = p; }
      }
      const id = baik ? baik.id : this.idBaru++;
      pakai.add(id);
      const S = this.saring[id] || (this.saring[id] = {
        l: h.lm.map(() => [new SatuEuro(1.6, 7), new SatuEuro(1.6, 7)]),
        d: h.dunia.map(() => [new SatuEuro(2.2, 14), new SatuEuro(2.2, 14), new SatuEuro(1.6, 10)]), kanan: 0 });
      S.kanan = Math.max(-1.5, Math.min(1.5, S.kanan + (h.sisi === 'kanan' ? 1 : -1) * (h.yakin ?? 1) * (baik ? 0.12 : 1)));
      const m9 = { x: h.lm[9].x, y: h.lm[9].y };
      hasil.push({ id, no, mentah9: m9, aspek,
        lm: h.lm.map((p, k) => ({ x: S.l[k][0].f(p.x, dt), y: S.l[k][1].f(p.y, dt) })),
        dunia: h.dunia.map((p, k) => p.map((v, a) => S.d[k][a].f(v, dt))),
        sisi: S.kanan >= 0 ? 'kanan' : 'kiri', kanan: S.kanan });
    }
    // dua tangan tidak mungkin sama-sama kanan: yang lebih kanan di layar jadi kanan
    if (hasil.length === 2 && hasil[0].sisi === hasil[1].sisi) {
      const a = hasil[0].lm[9].x > hasil[1].lm[9].x ? 0 : 1;
      hasil[a].sisi = 'kanan'; hasil[1 - a].sisi = 'kiri';
    }
    for (const k of Object.keys(this.saring)) if (!pakai.has(+k)) delete this.saring[k];
    return (this.tangan = hasil);
  }
}
