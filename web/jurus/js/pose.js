// Pose tangan: kerangka 21 titik (urutan MediaPipe) dan pengenal bentuk tangan ("segel").
// Koordinat "tubuh": x ke kanan, y ke atas, z ke arah mata pemain; satuan meter.
// Kerangka dasar = tangan KANAN dilihat dari belakang (punggung tangan menghadap mata). Tangan kiri = cermin x.

export const PANGKAL = [[-0.026, 0.092, 0], [-0.003, 0.096, 0.002], [0.019, 0.089, 0], [0.038, 0.077, -0.004]];
export const RUAS = [[0.043, 0.027, 0.023], [0.047, 0.031, 0.025], [0.043, 0.029, 0.024], [0.034, 0.022, 0.021]];
const J_LUAR = [[-0.022, 0.020, -0.006], [-0.047, 0.045, -0.012], [-0.066, 0.071, -0.015], [-0.081, 0.094, -0.016]];
const J_TUTUP = [[-0.022, 0.020, -0.010], [-0.044, 0.046, -0.024], [-0.030, 0.066, -0.044], [-0.004, 0.071, -0.050]];
const J_CUBIT = [[-0.022, 0.020, -0.008], [-0.047, 0.047, -0.022], [-0.053, 0.079, -0.040], [-0.044, 0.105, -0.053]];
const J_RAPAT = [[-0.022, 0.020, -0.008], [-0.043, 0.046, -0.016], [-0.050, 0.074, -0.020], [-0.050, 0.099, -0.022]];

// jari: [renggang (derajat, + ke arah kelingking), tekuk pangkal, tekuk tengah, tekuk ujung, geser z]
const LURUS = (r = 0) => [r, 4, 5, 3, 0], TEKUK = [2, 82, 98, 58, 0], LONGGAR = (r = 0, k = 1) => [r, 26 * k, 38 * k, 22 * k, 0];
export const POSE = {
  santai: { j: J_LUAR, f: [LONGGAR(-6, 0.6), LONGGAR(-1, 0.75), LONGGAR(4, 0.9), LONGGAR(9, 1)] },
  telapak: { j: J_LUAR, f: [LURUS(-9), LURUS(-2), LURUS(6), LURUS(14)] },
  kepal: { j: J_TUTUP, f: [TEKUK, TEKUK, TEKUK, TEKUK] },
  telunjuk: { j: J_TUTUP, f: [LURUS(-1), TEKUK, TEKUK, TEKUK] },
  dua: { j: J_TUTUP, f: [LURUS(-9), LURUS(5), TEKUK, TEKUK] },
  silang: { j: J_TUTUP, f: [[15, 2, 6, 6, 0.004], [-13, 9, 14, 10, -0.006], TEKUK, TEKUK] },
  jentik: { j: J_CUBIT, f: [[-3, 46, 62, 34, 0], LONGGAR(2, 1.15), LONGGAR(6, 1.35), LONGGAR(10, 1.5)] },
  bulan: { j: J_CUBIT, f: [[-3, 46, 62, 34, 0], LURUS(0), LURUS(8), LURUS(17)] },
  tanduk: { j: J_TUTUP, f: [LURUS(-6), TEKUK, TEKUK, LURUS(12)] },
  tiga: { j: J_TUTUP, f: [LURUS(-10), LURUS(0), LURUS(9), TEKUK] },
  cakar: { j: [[-0.022, 0.020, -0.008], [-0.050, 0.043, -0.016], [-0.074, 0.065, -0.030], [-0.084, 0.088, -0.048]], f: [[-13, 12, 58, 40, 0], [-3, 9, 56, 40, 0], [8, 12, 58, 40, 0], [19, 16, 58, 38, 0]] },
};
POSE.mekar = POSE.telapak;                                        // dua telapak terbuka bersamaan

export function campurPose(a, b, k) {
  const m = (x, y) => x.map((v, i) => Array.isArray(v) ? m(v, y[i]) : v + (y[i] - v) * k);
  return { j: m(a.j, b.j), f: m(a.f, b.f) };
}

// pose -> 21 titik (tangan kanan)
export function titikPose(p) {
  const out = [[0, 0, 0], ...p.j.map(v => [...v])];
  for (let i = 0; i < 4; i++) {
    const [r, a1, a2, a3, dz] = p.f[i];
    const rad = Math.PI / 180, s = Math.sin(r * rad), c = Math.cos(r * rad);
    let [x, y, z] = PANGKAL[i], a = 0;
    out.push([x, y, z]);
    [a1, a2, a3].forEach((t, k) => {
      a += t * rad;
      const L = RUAS[i][k], maju = Math.cos(a) * L;
      x += s * maju; y += c * maju; z += -Math.sin(a) * L + dz * (k === 0 ? 1 : 0);
      out.push([x, y, z]);
    });
  }
  return out;
}

export function putar(P, yaw = 0, pitch = 0, roll = 0) {   // urutan: roll (z), pitch (x), yaw (y)
  const cr = Math.cos(roll), sr = Math.sin(roll), cp = Math.cos(pitch), sp = Math.sin(pitch), cy = Math.cos(yaw), sy = Math.sin(yaw);
  return P.map(([x, y, z]) => {
    let a = x * cr - y * sr, b = x * sr + y * cr, c = z;
    [b, c] = [b * cp - c * sp, b * sp + c * cp];
    [a, c] = [a * cy + c * sy, -a * sy + c * cy];
    return [a, b, c];
  });
}

const kurang = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const titik = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const pjg = a => Math.hypot(a[0], a[1], a[2]);
const jrk = (a, b) => pjg(kurang(a, b));

// Kenali segel dari 21 titik 3D (ditambah titik layar bila ada). `lalu` = hasil sebelumnya (histeresis supaya tidak berkedip).
// Ambang jari lurus diukur dari foto tangan asli: jari terbuka 0,89-0,99; jari terlipat 0,22-0,64.
// `cakar`: hanya dikenali bila game memintanya, supaya game lain tetap membaca bentuk setengah menekuk seperti semula.
export function kenali(P, lalu = null, lm = null, aspek = 4 / 3, cakar = false) {
  const s = Math.max(1e-4, jrk(P[0], P[9]));
  const arahTelapak = kurang(P[9], P[0]).map(v => v / s);
  const lurus = [], buka = [], arah = [], dariCakar = cakar && lalu && lalu.segel === 'cakar';
  for (let i = 0; i < 4; i++) {
    const a = 5 + i * 4;
    const total = jrk(P[a], P[a + 1]) + jrk(P[a + 1], P[a + 2]) + jrk(P[a + 2], P[a + 3]) + 1e-6;
    const d = kurang(P[a + 3], P[a]);
    const rasio = pjg(d) / total;
    const searah = titik(d, arahTelapak) / (pjg(d) + 1e-6);
    lurus.push(rasio); arah.push(searah);
    const sudah = lalu && lalu.buka[i];
    buka.push(rasio > (sudah ? 0.75 : 0.82) && searah > (sudah ? 0.1 : 0.25));
  }
  // cubit: jempol bertemu telunjuk / jari tengah yang belum menggulung ke telapak
  const jumpa = i => jrk(P[4], P[i]) / s;
  const jangkau = i => jrk(P[i], P[0]) / s;
  const batas = cakar ? (lalu && lalu.cubit ? 0.63 : 0.56) : lalu && lalu.cubit ? 0.56 : 0.42;   // cubitan longgar 0,55 ke bawah, cakar 0,62 ke atas
  const longgar = (lurus[1] + lurus[2] + lurus[3]) / 3;             // kepalan: tiga jari lain menggulung rapat; jentik: melengkung longgar
  const cubit = longgar > (lalu && lalu.cubit ? 0.68 : 0.72) && ((jumpa(8) < batas && jangkau(8) > 1.02) || (jumpa(12) < batas && jangkau(12) > 1.02 && !buka[0]));
  // silang: urutan ujung telunjuk & tengah bertukar terhadap pangkalnya
  let u = kurang(P[17], P[5]); const ul = pjg(u) || 1; u = u.map(v => v / ul);
  let beda = titik(kurang(P[12], P[8]), u) / s;
  if (lm) {                                  // titik layar lebih jujur soal jari yang bersilang
    const ux = (lm[17].x - lm[5].x) * aspek, uy = lm[17].y - lm[5].y, n = Math.hypot(ux, uy) || 1;
    const s2 = Math.hypot((lm[9].x - lm[0].x) * aspek, lm[9].y - lm[0].y) || 1;
    const b2 = ((lm[12].x - lm[8].x) * aspek * ux + (lm[12].y - lm[8].y) * uy) / n / s2;
    if (n / s2 > 0.35) beda = beda * 0.35 + b2 * 0.65;
  }
  const silang = beda < (lalu && lalu.segel === 'silang' ? 0.235 : 0.19);   // V sungguhan 0,27 ke atas; silang atau rapat di bawah 0,2
  const [t, g, m, k] = buka;
  let segel = 'lain';
  if (cakar && !cubit && bentukCakar(lurus, arah, jumpa(8), dariCakar)) segel = 'cakar';
  else if (cubit && g && m) segel = 'bulan';
  else if (cubit && (cakar || !(t && g))) segel = 'jentik';
  else if (!t && g && m && k) segel = 'bulan';                      // telunjuk menekuk sendiri: jempol tertutup dari kamera
  else if (t && g && m && k) segel = 'telapak';
  else if (t && g && m && !k) segel = 'tiga';
  else if (t && g && !m && !k) segel = silang ? 'silang' : 'dua';
  else if (t && !g && !m && k) segel = 'tanduk';
  else if (t && !g && !m && !k) segel = 'telunjuk';
  else if (!t && !g && !m && !k) segel = 'kepal';
  return { segel, buka, cubit, beda, lurus, s };
}

// Cakar = keempat jari sama-sama setengah menekuk, seperti menggenggam bola: di antara telapak (0,89 ke atas) dan kepalan (di bawah 0,64).
function bentukCakar(lurus, arah, jempol, sudah) {
  const rata = (lurus[0] + lurus[1] + lurus[2] + lurus[3]) / 4, kecil = Math.min(...lurus), besar = Math.max(...lurus);
  if (sudah) return rata > 0.58 && rata < 0.905 && kecil > 0.44 && besar < 0.97 && arah.filter(a => a > 0).length > 2 && jempol > 0.50;
  return rata > 0.655 && rata < 0.87 && kecil > 0.55 && besar < 0.92 && besar - kecil < 0.25 && arah.filter(a => a > 0.15).length > 2 && jempol > 0.58;
}

// Gambar kecil tangan (SVG) untuk panduan, dibuat dari pose yang sama dengan yang dikenali
export function gambarTangan(nama, { isi = 'currentColor', kiri = false } = {}) {
  if (nama === 'mekar') { const satu = (k, x, r) => `<g transform="translate(${x} 22) rotate(${r} 30 60) scale(.62)">${gambarTangan('telapak', { isi, kiri: k }).replace(/^<svg[^>]*>|<\/svg>$/g, '')}</g>`; return `<svg viewBox="-16 -2 132 106" aria-hidden="true">${satu(true, -10, -10)}${satu(false, 48, 10)}</svg>`; }
  const P = putar(titikPose(POSE[nama]), nama === 'jentik' || nama === 'bulan' ? 0.75 : 0.12, 0, 0);
  const m = kiri ? -1 : 1, X = p => (50 + p[0] * 400 * m).toFixed(1), Y = p => (92 - p[1] * 430).toFixed(1);
  const jalur = ids => 'M' + ids.map(i => `${X(P[i])} ${Y(P[i])}`).join('L');
  const jari = [[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12], [13, 14, 15, 16], [17, 18, 19, 20]]
    .map((ids, i) => ({ ids, z: P[ids[3]][2], w: i === 0 ? 10 : i === 4 ? 8 : 9.5, lurus: i === 0 || P[ids[3]][1] > P[ids[0]][1] + 0.03 }));
  jari.sort((a, b) => a.z - b.z);
  const garis = (d, w, warna) => `<path d="${d}" fill="none" stroke="${warna}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
  const telapak = `M${X(P[0])} ${Y(P[0])}L${X(P[1])} ${Y(P[1])}L${X(P[5])} ${Y(P[5])}L${X(P[9])} ${Y(P[9])}L${X(P[13])} ${Y(P[13])}L${X(P[17])} ${Y(P[17])}Z`;
  const sela = 'var(--sela,#0b1716)';
  let s = `<path d="${telapak}" fill="${isi}" stroke="${isi}" stroke-width="13" stroke-linejoin="round"/>`;
  for (const j of jari) if (!j.lurus) s += garis(jalur(j.ids), j.w + 3.5, sela) + garis(jalur(j.ids), j.w, isi);
  for (const j of jari) if (j.lurus) s += garis(jalur(j.ids.slice(1)), j.w + 3.5, sela) + garis(jalur(j.ids), j.w, isi);
  return `<svg viewBox="6 -2 88 106" aria-hidden="true">${s}</svg>`;
}
