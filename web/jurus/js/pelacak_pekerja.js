// Pekerja latar: MediaPipe berjalan di sini supaya permainan tidak ikut tersendat saat tangan dilacak.
let lm = null;
const lapor = (teks, k) => postMessage({ jenis: 'maju', teks, k });

async function unduh(url, kira) {
  const r = await fetch(url); if (!r.ok) throw new Error('Model tangan tidak bisa dimuat (' + r.status + ')');
  if (!r.body?.getReader) return new Uint8Array(await r.arrayBuffer());
  const baca = r.body.getReader(), bagian = []; let n = 0;
  for (;;) { const { done, value } = await baca.read(); if (done) break; bagian.push(value); n += value.length; lapor('Memuat model tangan...', 0.25 + 0.55 * Math.min(1, n / kira)); }
  const semua = new Uint8Array(n); let o = 0; for (const b of bagian) { semua.set(b, o); o += b.length; } return semua;
}

onmessage = async e => {
  const d = e.data;
  if (d.jenis === 'siapkan') {
    try {
      const { FilesetResolver, HandLandmarker } = await import(d.aset.pustaka);
      const set = d.aset.pemuatModul ? { wasmLoaderPath: d.aset.pemuatModul, wasmBinaryPath: d.aset.binerModul } : await FilesetResolver.forVisionTasks(d.aset.wasm, true);
      const model = await unduh(d.aset.model, 7.82e6); lapor('Menyiapkan model...', 0.85);
      const opsi = delegate => ({ baseOptions: { modelAssetBuffer: model.slice(), delegate }, runningMode: 'VIDEO', numHands: 2, ...d.ambang });
      try { lm = await HandLandmarker.createFromOptions(set, opsi(d.aset.delegasi || 'CPU')); } catch (x) { lm = await HandLandmarker.createFromOptions(set, opsi(d.aset.delegasi === 'GPU' ? 'CPU' : 'GPU')); }
      postMessage({ jenis: 'siap' });
    } catch (x) { postMessage({ jenis: 'gagal', pesan: String(x?.message || x) }); }
  } else if (d.jenis === 'bingkai') {
    const a = performance.now(); let r = null; try { r = lm.detectForVideo(d.bmp, d.t); } catch (x) { postMessage({ jenis: 'galat', pesan: String(x?.message || x) }); }
    const aspek = d.bmp.width / d.bmp.height; d.bmp.close();
    postMessage({ jenis: 'hasil', t: d.t, aspek, lama: performance.now() - a, r: r && { landmarks: r.landmarks, worldLandmarks: r.worldLandmarks, handedness: r.handedness || r.handednesses } });
  }
};
