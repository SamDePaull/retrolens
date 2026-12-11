// Dunia RACING TEAM: langit, laut, pulau (medan + tabrakan), dekorasi, objek level, bintang, garis finis.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { bahan } from './parts.js';

export const GRUP_DUNIA = 0x0001;

function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
const smooth = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const lerp = (a, b, t) => a + (b - a) * t;

function kanvasTex(w, h, f, srgb = true) {
  const cv = document.createElement('canvas'); cv.width = w; cv.height = h;
  f(cv.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(cv);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// ------------------------------------------------------------------ lingkungan bersama (langit, matahari, laut, awan)
export function buatLingkungan(scene, renderer) {
  const SUN = new THREE.Vector3(-0.45, 0.62, 0.38).normalize();
  const HORIZON = new THREE.Color(0xcdeeff), ZENITH = new THREE.Color(0x3c95ea);
  scene.fog = new THREE.Fog(HORIZON, 70, 330);
  scene.background = HORIZON;

  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.45;

  const langit = new THREE.Mesh(new THREE.SphereGeometry(450, 32, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false,
    uniforms: { uSun: { value: SUN }, uH: { value: HORIZON }, uZ: { value: ZENITH } },
    vertexShader: `varying vec3 vD; void main(){ vD = normalize(position); vec4 p = modelViewMatrix*vec4(position,1.);
      gl_Position = projectionMatrix*p; gl_Position.z = gl_Position.w; }`,
    fragmentShader: `uniform vec3 uSun; uniform vec3 uH; uniform vec3 uZ; varying vec3 vD;
      void main(){ float y = max(vD.y, 0.0); vec3 c = mix(uH, uZ, pow(y, 0.55));
        float s = max(dot(normalize(vD), uSun), 0.0);
        c += vec3(1.0, 0.85, 0.55) * (pow(s, 600.0) * 3.0 + pow(s, 12.0) * 0.25);
        c = mix(c, uH * 0.92, smoothstep(0.0, -0.15, vD.y));
        gl_FragColor = vec4(c, 1.0); }`,
  }));
  langit.renderOrder = -10;
  scene.add(langit);

  const hemi = new THREE.HemisphereLight(0xcfe9ff, 0xe9d3a4, 1.05);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xfff0d8, 2.7);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  const sc = sun.shadow.camera; sc.left = -26; sc.right = 26; sc.top = 26; sc.bottom = -26; sc.near = 1; sc.far = 160;
  sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.03;
  scene.add(sun, sun.target);

  // laut: peta normal buatan (gelombang bertumpuk) yang digeser dua arah
  const N = 256;
  const nrm = kanvasTex(N, N, (g) => {
    const img = g.createImageData(N, N);
    const H = (x, y) => {
      let h = 0;
      for (const [fx, fy, a, ph] of [[3, 1, 1, 0.3], [1, 4, 0.8, 1.7], [5, 3, 0.5, 2.1], [7, -2, 0.35, 4.0], [2, 6, 0.4, 0.9],
        [11, 5, 0.18, 1.1], [-6, 9, 0.2, 2.6]]) h += a * Math.sin(2 * Math.PI * (fx * x + fy * y) / N + ph);
      return h;
    };
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const dx = H(x + 1, y) - H(x - 1, y), dy = H(x, y + 1) - H(x, y - 1);
      const v = new THREE.Vector3(-dx * 0.9, -dy * 0.9, 1).normalize();
      const i = (y * N + x) * 4;
      img.data[i] = (v.x * 0.5 + 0.5) * 255; img.data[i + 1] = (v.y * 0.5 + 0.5) * 255; img.data[i + 2] = (v.z * 0.5 + 0.5) * 255;
      img.data[i + 3] = 255;
    }
    g.putImageData(img, 0, 0);
  }, false);
  nrm.wrapS = nrm.wrapT = THREE.RepeatWrapping; nrm.repeat.set(60, 60);
  const lautMat = new THREE.MeshStandardMaterial({ color: 0x1aa0c8, roughness: 0.08, metalness: 0.05, normalMap: nrm,
    normalScale: new THREE.Vector2(0.55, 0.55), transparent: true, opacity: 0.82 });
  const laut = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), lautMat);
  laut.rotation.x = -Math.PI / 2;
  laut.receiveShadow = true;
  scene.add(laut);
  const lautBawah = new THREE.Mesh(new THREE.PlaneGeometry(900, 900), new THREE.MeshBasicMaterial({ color: 0x0f6f93 }));
  lautBawah.rotation.x = -Math.PI / 2; lautBawah.position.y = -6;
  scene.add(lautBawah);

  // awan: kumpulan sprite lembut
  const awanTex = kanvasTex(128, 128, (g, w, h) => {
    const gr = g.createRadialGradient(w / 2, h / 2, 4, w / 2, h / 2, w / 2);
    gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.55, 'rgba(255,255,255,0.75)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
  });
  const awan = new THREE.Group();
  const r = rng(3);
  for (let i = 0; i < 26; i++) {
    const c = new THREE.Group();
    const n = 5 + Math.floor(r() * 6);
    for (let k = 0; k < n; k++) {
      const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: awanTex, color: 0xffffff, transparent: true, depthWrite: false,
        opacity: 0.9, fog: false }));
      const s = 14 + r() * 16;
      sp.scale.set(s, s * 0.62, 1);
      sp.position.set((k - n / 2) * 7 + r() * 5, r() * 4 - (k === 0 ? 0 : 1.5), r() * 6);
      c.add(sp);
    }
    c.position.set(-250 + r() * 600, 55 + r() * 40, -260 + r() * 520);
    if (Math.abs(c.position.z) < 40) c.position.z += 90 * Math.sign(c.position.z || 1);
    awan.add(c);
  }
  scene.add(awan);

  return {
    sun, SUN, laut, awan,
    update(focus, t) {
      sun.position.copy(focus).addScaledVector(SUN, 80);
      sun.target.position.copy(focus);
      laut.position.x = focus.x; laut.position.z = focus.z;
      // laut ikut fokus kamera, tapi teksturnya tetap terkunci ke dunia
      nrm.offset.set(t * 0.012 + focus.x * 60 / 900, t * 0.008 - focus.z * 60 / 900);
      lautBawah.position.x = focus.x; lautBawah.position.z = focus.z;
      for (const c of awan.children) { c.position.x += 0.02; if (c.position.x > focus.x + 350) c.position.x -= 700; }
      langit.position.copy(focus);
    },
  };
}

// ------------------------------------------------------------------ medan
export function fungsiTinggi(spec) {
  // susun potongan menjadi daftar [x0, x1, f(x) -> h]
  const T = spec.tanah;
  const seg = [];
  let x = -30, h = spec.h0;
  for (let i = 0; i < T.length; i++) {
    const s = T[i], x0 = x, x1 = x + s.L, h0 = h;
    const prevJurang = i > 0 && T[i - 1].p === 'jurang';
    if (s.p === 'datar') {
      const hh = s.h ?? h0;
      const tr = Math.min(6, s.L * 0.3);
      seg.push([x0, x1, (hh === h0 || prevJurang) ? () => hh : (u) => lerp(h0, hh, smooth(x0, x0 + tr, u))]);
      h = hh;
    } else if (s.p === 'naik') {
      const h1 = s.h;
      seg.push([x0, x1, (u) => lerp(h0, h1, smooth(x0, x1, u))]);
      h = h1;
    } else if (s.p === 'bukit') {
      seg.push([x0, x1, (u) => h0 + s.a * Math.pow(Math.sin(Math.PI * (u - x0) / s.L), 2)]);
    } else if (s.p === 'gelombang') {
      seg.push([x0, x1, (u) => h0 + s.a * (0.5 - 0.5 * Math.cos(2 * Math.PI * s.n * (u - x0) / s.L))]);
    } else if (s.p === 'jurang') {
      const nx = T[i + 1];
      const hB = nx && nx.p === 'datar' && nx.h !== undefined ? nx.h : h0;
      const tepi = 1.2;
      seg.push([x0, x1, (u) => {
        if (u < x0 + tepi) return lerp(h0, -4.5, smooth(x0, x0 + tepi, u));
        if (u > x1 - tepi) return lerp(-4.5, hB, smooth(x1 - tepi, x1, u));
        return -4.5;
      }]);
    }
    x = x1;
  }
  const xEnd = x;
  const r = rng(11);
  const ph = [r() * 6, r() * 6, r() * 6, r() * 6];
  const noise = (x, z) => 0.12 * Math.sin(x * 0.37 + ph[0]) * Math.sin(z * 0.41 + ph[1]) + 0.06 * Math.sin(x * 1.1 + z * 0.7 + ph[2]);
  const base = (u) => {
    if (u <= seg[0][0]) return seg[0][2](seg[0][0]);
    for (const [x0, x1, f] of seg) if (u >= x0 && u <= x1) return f(u);
    return seg[seg.length - 1][2](xEnd);
  };
  const W = spec.lebar, xMin = -30, xMax = xEnd;
  const H = (x, z) => {
    let h = base(x);
    const tengah = 1 - smooth(3, 5, Math.abs(z));                // jalur tengah sedikit lebih rata
    h += noise(x, z) * (h > 0 ? (1 - 0.7 * tengah) : 0.5);
    const dz = Math.abs(z) - W;
    const kz = smooth(0, 7, dz);
    const kx = Math.max(smooth(xMin + 8, xMin, x), smooth(xMax - 8, xMax, x));
    const k = Math.max(kz, kx);
    return lerp(h, -3.5 - 1.5 * k, k);
  };
  return { H, xMin, xMax, base };
}

function buatMedan(spec, H, xMin, xMax) {
  const dx = 0.8, zW = spec.lebar + 12;
  const nx = Math.ceil((xMax - xMin + 30) / dx), nz = Math.ceil(2 * zW / dx);
  const x0 = xMin - 15;
  const pos = new Float32Array((nx + 1) * (nz + 1) * 3);
  let k = 0;
  for (let j = 0; j <= nz; j++) for (let i = 0; i <= nx; i++) {
    const x = x0 + i * dx, z = -zW + j * dx;
    pos[k++] = x; pos[k++] = H(x, z); pos[k++] = z;
  }
  const idx = [];
  for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
    const a = j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1;
    if ((i + j) % 2) idx.push(a, c, b, b, c, d); else idx.push(a, c, d, a, d, b);
  }
  // geometri visual: non-indeks + flat shading + warna per segitiga
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  geo.setIndex(idx);
  const flat = geo.toNonIndexed();
  const P = flat.attributes.position.array;
  const col = new Float32Array(P.length);
  const cPasirBasah = new THREE.Color(0xd1b07a), cPasir = new THREE.Color(0xf3dca4), cRumput = new THREE.Color(0x79c35a),
    cRumput2 = new THREE.Color(0x5fae4a), cBatu = new THREE.Color(0xb59f88), cDasar = new THREE.Color(0x6fb7b0), tmp = new THREE.Color();
  const r = rng(5);
  const va = new THREE.Vector3(), vb = new THREE.Vector3(), vc = new THREE.Vector3(), n = new THREE.Vector3();
  for (let t = 0; t < P.length; t += 9) {
    va.fromArray(P, t); vb.fromArray(P, t + 3); vc.fromArray(P, t + 6);
    n.subVectors(vb, va).cross(vc.clone().sub(va)).normalize();
    const y = (va.y + vb.y + vc.y) / 3;
    const miring = 1 - Math.abs(n.y);
    if (y < -0.6) tmp.copy(cDasar).lerp(cPasirBasah, smooth(-3, -0.6, y));
    else if (y < 0.25) tmp.copy(cPasirBasah);
    else if (y < 1.1) tmp.copy(cPasir).lerp(cPasirBasah, 0.15 * r());
    else tmp.copy(r() < 0.5 ? cRumput : cRumput2).lerp(cPasir, smooth(1.4, 1.1, y) * 0.8);
    if (miring > 0.45 && y > 0.3) tmp.lerp(cBatu, smooth(0.45, 0.7, miring));
    tmp.offsetHSL(0, 0, (r() - 0.5) * 0.035);
    for (let q = 0; q < 3; q++) { col[t + q * 3] = tmp.r; col[t + q * 3 + 1] = tmp.g; col[t + q * 3 + 2] = tmp.b; }
  }
  flat.setAttribute('color', new THREE.BufferAttribute(col, 3));
  flat.computeVertexNormals();
  const mesh = new THREE.Mesh(flat, new THREE.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 0.95 }));
  mesh.receiveShadow = true;
  return { mesh, pos, idx: new Uint32Array(idx) };
}

// ------------------------------------------------------------------ dekorasi
function geoPalem(r) {
  const parts = [];
  const tinggi = 4 + r() * 2.5, lengkung = 0.8 + r() * 1.2;
  const pts = [];
  for (let i = 0; i <= 8; i++) { const u = i / 8; pts.push(new THREE.Vector3(Math.sin(u * 1.4) * lengkung, u * tinggi, 0)); }
  const kurva = new THREE.CatmullRomCurve3(pts);
  const batang = new THREE.TubeGeometry(kurva, 10, 0.16, 6);
  // ruas batang: warna lewat atribut
  const nb = batang.attributes.position.count;
  const cb = new Float32Array(nb * 3);
  for (let i = 0; i < nb; i++) {
    const y = batang.attributes.position.getY(i);
    const s = (Math.floor(y * 3) % 2) ? 0.62 : 0.52;
    cb[i * 3] = s; cb[i * 3 + 1] = s * 0.72; cb[i * 3 + 2] = s * 0.45;
  }
  batang.setAttribute('color', new THREE.BufferAttribute(cb, 3));
  parts.push(batang);
  const puncak = kurva.getPoint(1);
  const nDaun = 7 + Math.floor(r() * 3);
  for (let i = 0; i < nDaun; i++) {
    const ang = i / nDaun * Math.PI * 2 + r() * 0.3;
    const L = 2.2 + r() * 0.8;
    const sh = new THREE.Shape();
    sh.moveTo(0, 0); sh.quadraticCurveTo(L * 0.5, 0.45, L, 0); sh.quadraticCurveTo(L * 0.5, -0.45, 0, 0);
    const d = new THREE.ShapeGeometry(sh, 4);
    // tekuk daun ke bawah
    const p = d.attributes.position;
    for (let k = 0; k < p.count; k++) { const x = p.getX(k); p.setZ(k, -0.17 * x * x); }
    d.rotateX(-Math.PI / 2);
    d.rotateZ(0.32);
    d.rotateY(ang);
    d.translate(puncak.x, puncak.y, puncak.z);
    const cd = new Float32Array(p.count * 3);
    const g = 0.45 + r() * 0.15;
    for (let k = 0; k < p.count; k++) { cd[k * 3] = 0.2; cd[k * 3 + 1] = g + 0.25; cd[k * 3 + 2] = 0.18; }
    d.setAttribute('color', new THREE.BufferAttribute(cd, 3));
    d.deleteAttribute('uv');
    parts.push(d);
  }
  // kelapa
  for (let i = 0; i < 3; i++) {
    const k = new THREE.SphereGeometry(0.17, 6, 5);
    k.translate(puncak.x + Math.cos(i * 2.1) * 0.22, puncak.y - 0.2, puncak.z + Math.sin(i * 2.1) * 0.22);
    const c = new Float32Array(k.attributes.position.count * 3).fill(0.32);
    for (let q = 0; q < c.length; q += 3) { c[q] = 0.42; c[q + 1] = 0.3; c[q + 2] = 0.12; }
    k.setAttribute('color', new THREE.BufferAttribute(c, 3));
    k.deleteAttribute('uv');
    parts.push(k);
  }
  batang.deleteAttribute('uv');
  for (const p of parts) { if (p.index) continue; }
  return mergeGeometries(parts.map(p => p.index ? p.toNonIndexed() : p));
}

function geoBatu(r, s) {
  const g = new THREE.IcosahedronGeometry(s, 0);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) p.setXYZ(i, p.getX(i) * (0.8 + r() * 0.4), p.getY(i) * (0.55 + r() * 0.3), p.getZ(i) * (0.8 + r() * 0.4));
  // samakan titik yang sama posisi supaya tidak bolong
  g.computeVertexNormals();
  return g;
}

function buatDekor(scene, spec, H, xMin, xMax, hindari) {
  const grup = new THREE.Group();
  const r = rng(spec.nama.length * 31 + 7);
  const jauh = (x, z) => hindari.every(([hx, hz, hr]) => (x - hx) ** 2 + (z - hz) ** 2 > hr * hr);
  // palem
  const varian = [0, 1, 2].map(() => geoPalem(r));
  const matPalem = new THREE.MeshStandardMaterial({ vertexColors: true, flatShading: true, roughness: 0.85, side: THREE.DoubleSide });
  const posisi = [[], [], []];
  for (let i = 0; i < 420 && posisi.flat().length < 70; i++) {
    const x = lerp(xMin + 6, xMax - 4, r());
    const sisi = r() < 0.5 ? -1 : 1;
    const z = sisi * lerp(5.5, spec.lebar + 3.5, Math.sqrt(r()));
    const y = H(x, z);
    if (y < 0.6 || !jauh(x, z)) continue;
    if (Math.abs(H(x + 0.8, z) - H(x - 0.8, z)) > 0.9) continue;
    posisi[Math.floor(r() * 3)].push([x, y - 0.1, z, r() * Math.PI * 2, 0.8 + r() * 0.45]);
  }
  const dummy = new THREE.Object3D();
  varian.forEach((g, vi) => {
    const L = posisi[vi];
    if (!L.length) return;
    const im = new THREE.InstancedMesh(g, matPalem, L.length);
    L.forEach(([x, y, z, ry, s], i) => {
      dummy.position.set(x, y, z); dummy.rotation.set(0, ry, 0); dummy.scale.setScalar(s); dummy.updateMatrix();
      im.setMatrixAt(i, dummy.matrix);
    });
    im.castShadow = true; im.receiveShadow = true;
    grup.add(im);
  });
  // batu & semak
  const batuGeo = geoBatu(r, 1);
  const batuMat = new THREE.MeshStandardMaterial({ color: 0xa79a8c, flatShading: true, roughness: 0.9 });
  const semakGeo = new THREE.IcosahedronGeometry(1, 1);
  const semakMat = new THREE.MeshStandardMaterial({ color: 0x4fa84a, flatShading: true, roughness: 0.9 });
  const bunga = new THREE.IcosahedronGeometry(0.12, 0);
  const bungaMat = new THREE.MeshStandardMaterial({ color: 0xffffff, flatShading: true, roughness: 0.6 });
  const B = [], S = [], F = [];
  for (let i = 0; i < 700; i++) {
    const x = lerp(xMin + 4, xMax - 2, r());
    const z = (r() < 0.5 ? -1 : 1) * lerp(4.8, spec.lebar + 5, r());
    const y = H(x, z);
    if (!jauh(x, z)) continue;
    if (y < -0.2) continue;
    const q = r();
    if (q < 0.25 && B.length < 60) B.push([x, y, z, 0.3 + r() * 0.9]);
    else if (q < 0.55 && y > 0.9 && S.length < 80) S.push([x, y, z, 0.35 + r() * 0.5]);
    else if (y > 1 && F.length < 160) F.push([x, y + 0.08, z, 1]);
  }
  const inst = (geo, mat, L, warnaAcak) => {
    if (!L.length) return;
    const im = new THREE.InstancedMesh(geo, mat, L.length);
    const c = new THREE.Color();
    L.forEach(([x, y, z, s], i) => {
      dummy.position.set(x, y, z); dummy.rotation.set(r() * 0.4, r() * 6.3, r() * 0.4); dummy.scale.setScalar(s); dummy.updateMatrix();
      im.setMatrixAt(i, dummy.matrix);
      if (warnaAcak) im.setColorAt(i, c.setHSL(warnaAcak(), 0.85, 0.62));
    });
    im.castShadow = true; im.receiveShadow = true;
    grup.add(im);
  };
  inst(batuGeo, batuMat, B);
  inst(semakGeo, semakMat, S);
  const warnaBunga = [0.97, 0.12, 0.83, 0.58, 0.02];
  inst(bunga, bungaMat, F, () => warnaBunga[Math.floor(r() * warnaBunga.length)]);
  scene.add(grup);
  return grup;
}

function buatGerbang(teks, warna) {
  const g = new THREE.Group();
  const M = bahan();
  const tiangMat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.4 });
  for (const z of [-4.2, 4.2]) {
    const t = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.2, 5, 12), tiangMat);
    t.position.set(0, 2.5, z); t.castShadow = true; g.add(t);
    const bola = new THREE.Mesh(new THREE.SphereGeometry(0.3, 14, 10), M.kuning); bola.position.set(0, 5.1, z); g.add(bola);
  }
  const tex = kanvasTex(512, 96, (c, w, h) => {
    const s = 24;
    for (let y = 0; y < h; y += s) for (let x = 0; x < w; x += s) {
      c.fillStyle = ((x + y) / s) % 2 ? '#111' : '#fff'; c.fillRect(x, y, s, s);
    }
    c.fillStyle = warna; c.fillRect(0, 22, w, 52);
    c.fillStyle = '#fff'; c.font = 'bold 44px Arial Black, Arial'; c.textAlign = 'center'; c.textBaseline = 'middle';
    c.fillText(teks, w / 2, 50);
  });
  const spanduk = new THREE.Group();
  for (const ry of [Math.PI / 2, -Math.PI / 2]) {      // dua sisi, tulisan tidak terbalik dari arah mana pun
    const s = new THREE.Mesh(new THREE.PlaneGeometry(8.4, 1.5), new THREE.MeshStandardMaterial({ map: tex, roughness: 0.7 }));
    s.rotation.y = ry; s.position.x = ry > 0 ? 0.01 : -0.01; s.castShadow = true;
    spanduk.add(s);
  }
  spanduk.position.set(0, 4.3, 0);
  g.add(spanduk);
  g.userData.spanduk = spanduk;
  return g;
}

function buatBintangMesh() {
  const sh = new THREE.Shape();
  for (let i = 0; i < 10; i++) {
    const a = i / 10 * Math.PI * 2 + Math.PI / 2, rr = i % 2 ? 0.22 : 0.5;
    const x = Math.cos(a) * rr, y = Math.sin(a) * rr;
    if (i === 0) sh.moveTo(x, y); else sh.lineTo(x, y);
  }
  const geo = new THREE.ExtrudeGeometry(sh, { depth: 0.14, bevelEnabled: true, bevelThickness: 0.06, bevelSize: 0.05, bevelSegments: 2 });
  geo.center();
  const mesh = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ color: 0xffd23a, emissive: 0xffa800, emissiveIntensity: 0.55,
    metalness: 0.4, roughness: 0.25 }));
  mesh.castShadow = true;
  const g = new THREE.Group(); g.add(mesh);
  const cahaya = new THREE.Sprite(new THREE.SpriteMaterial({ map: kanvasTex(64, 64, (c, w, h) => {
    const gr = c.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    gr.addColorStop(0, 'rgba(255,230,120,0.9)'); gr.addColorStop(1, 'rgba(255,200,60,0)'); c.fillStyle = gr; c.fillRect(0, 0, w, h);
  }), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  cahaya.scale.set(2.4, 2.4, 1);
  g.add(cahaya);
  return g;
}

// ------------------------------------------------------------------ dunia satu level
export class Dunia {
  constructor(scene, R, world, spec) {
    this.scene = scene; this.R = R; this.world = world; this.spec = spec;
    this.objs = [];            // mesh yang harus dibuang saat ganti level
    this.dinamis = [];         // {body, mesh, besi}
    this.besi = [];            // permukaan besi untuk magnet: {body?, c: Vector3, h: Vector3, q: Quaternion}
    this.bodies = [];
    this.kayuDinamis = new Set();
    const { H, xMin, xMax } = fungsiTinggi(spec);
    this.H = H; this.xMin = xMin; this.xMax = xMax;

    const medan = buatMedan(spec, H, xMin, xMax);
    this.add(medan.mesh);
    const bd = world.createRigidBody(R.RigidBodyDesc.fixed());
    // FIX_INTERNAL_EDGES: roda tidak tersandung tepi antar-segitiga (normal segitiga menghadap ke atas)
    world.createCollider(R.ColliderDesc.trimesh(medan.pos, medan.idx, R.TriMeshFlags.FIX_INTERNAL_EDGES)
      .setFriction(0.95).setRestitution(0.05), bd);
    this.bodies.push(bd);
    this.tanahBody = bd;

    const hindari = [[spec.start, 0, 7]];
    for (const o of spec.objek) this.objek(o, hindari);

    // bintang
    if (spec.bintang) {
      const b = spec.bintang;
      const y = b.y ?? (H(b.x, b.z) + (b.dy ?? 0.7));
      this.bintang = buatBintangMesh();
      this.bintang.position.set(b.x, y, b.z);
      this.add(this.bintang);
      this.bintangPos = this.bintang.position.clone();
    }
    // finis
    if (spec.finis) {
      const f = spec.finis;
      const gf = buatGerbang(spec.bebas ? 'PULAU BEBAS' : 'FINIS', '#e8423a');
      gf.position.set(f.x, H(f.x, f.z), f.z);
      this.add(gf);
      this.finisPos = new THREE.Vector3(f.x, H(f.x, f.z), f.z);
      hindari.push([f.x, f.z, 6]);
      // alas kotak-kotak di tanah
      const alas = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 8.4), new THREE.MeshStandardMaterial({
        map: kanvasTex(64, 256, (c, w, h) => { const s = 32; for (let y = 0; y < h; y += s) for (let x = 0; x < w; x += s) {
          c.fillStyle = ((x + y) / s) % 2 ? '#1a1a1a' : '#f4f4f4'; c.fillRect(x, y, s, s); } }), roughness: 0.8,
        polygonOffset: true, polygonOffsetFactor: -2 }));
      alas.rotation.x = -Math.PI / 2;
      alas.position.set(f.x, H(f.x, 0) + 0.03, f.z);
      alas.receiveShadow = true;
      this.add(alas);
    }
    // gerbang start
    const gs = buatGerbang('RACING TEAM', '#2f8de4');
    gs.position.set(spec.start - 4.5, H(spec.start - 4.5, 0), 0);
    this.add(gs);
    this.gerbangStart = gs;      // disembunyikan saat merakit supaya tidak menghalangi kamera bengkel
    this.dekor = buatDekor(scene, spec, H, xMin, xMax, hindari);
    this.objs.push(this.dekor);
  }

  add(o) { this.scene.add(o); this.objs.push(o); return o; }

  matDunia(mat) {
    const M = bahan();
    if (mat === 'kayu') return M.kayu;
    if (mat === 'besi') return M.besi;
    if (!this._batu) this._batu = new THREE.MeshStandardMaterial({ color: 0xb8a48c, roughness: 0.92, flatShading: true });
    return this._batu;
  }

  kotakStatis(cx, cy, cz, sx, sy, sz, mat, q = null) {
    const R = this.R;
    const geo = mat === 'batu' ? geoKotakBatu(sx, sy, sz) : new THREE.BoxGeometry(sx, sy, sz);
    const mesh = new THREE.Mesh(geo, this.matDunia(mat));
    if (mat !== 'batu') scaleUV(geo, sx, sy, sz);
    mesh.position.set(cx, cy, cz);
    if (q) mesh.quaternion.copy(q);
    mesh.castShadow = true; mesh.receiveShadow = true;
    this.add(mesh);
    const bd = this.world.createRigidBody(R.RigidBodyDesc.fixed().setTranslation(cx, cy, cz)
      .setRotation(q ? { x: q.x, y: q.y, z: q.z, w: q.w } : { x: 0, y: 0, z: 0, w: 1 }));
    const cd = R.ColliderDesc.cuboid(sx / 2, sy / 2, sz / 2).setFriction(mat === 'besi' ? 0.02 : 0.85);
    // besi dunia licin (aturan Min): kendaraan yang menempel lewat magnet bisa meluncur didorong kipas
    if (mat === 'besi') cd.setFrictionCombineRule(R.CoefficientCombineRule.Min);
    this.world.createCollider(cd, bd);
    this.bodies.push(bd);
    if (mat === 'besi') this.besi.push({ c: new THREE.Vector3(cx, cy, cz), h: new THREE.Vector3(sx / 2, sy / 2, sz / 2),
      q: q ? q.clone() : new THREE.Quaternion() });
    return mesh;
  }

  objek(o, hindari) {
    const R = this.R, H = this.H;
    if (o.o === 'kotak') {
      const yb = (o.y ?? 0) + Math.min(H(o.x - o.sx / 2, o.z), H(o.x + o.sx / 2, o.z), H(o.x, o.z)) - 0.3;
      this.kotakStatis(o.x, yb + o.sy / 2 + 0.3 * (o.y === undefined ? 1 : 0), o.z, o.sx, o.sy + (o.y === undefined ? 0.6 : 0), o.sz, o.mat);
      hindari.push([o.x, o.z, Math.max(o.sx, o.sz) / 2 + 2]);
    } else if (o.o === 'atap') {
      const L = o.x1 - o.x0, cx = (o.x0 + o.x1) / 2;
      this.kotakStatis(cx, o.y + 0.25, o.z, L, 0.5, o.w, o.mat);
      if (o.mat === 'batu') {      // tiang & dinding gua supaya terlihat seperti gua
        for (const s of [-1, 1]) this.kotakStatis(cx, (o.y + H(cx, o.z + s * o.w / 2)) / 2, o.z + s * (o.w / 2 - 0.5), L, o.y - H(cx, 0) + 1, 1.2, 'batu');
      }
      hindari.push([cx, o.z, Math.max(L, o.w) / 2 + 2]);
    } else if (o.o === 'ramp') {
      const y0 = H(o.x, o.z);
      const ang = Math.atan2(o.h, o.L);
      const len = Math.hypot(o.L, o.h);
      const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), ang);
      const tebal = 0.5;
      // pusat papan: tengah garis miring, digeser ke bawah setengah tebal (tegak lurus papan)
      const c = new THREE.Vector3(o.x + o.L / 2, y0 + o.h / 2, o.z).add(new THREE.Vector3(Math.sin(ang) * tebal / 2, -Math.cos(ang) * tebal / 2, 0));
      this.kotakStatis(c.x, c.y, c.z, len, tebal, o.w, 'kayu', q);
      // penyangga di bawah ujung atas
      const ujung = H(o.x + o.L, o.z);
      this.kotakStatis(o.x + o.L - 0.4, (y0 + o.h + ujung) / 2 - 0.3, o.z, 0.6, o.h + 0.2 - (ujung - y0), o.w * 0.9, 'kayu');
      hindari.push([o.x + o.L / 2, o.z, Math.max(o.L, o.w) / 2 + 2]);
    } else if (o.o === 'pantul') {
      const y = H(o.x, o.z);
      const mat = new THREE.MeshStandardMaterial({ color: 0x2f8de4, roughness: 0.5 });
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(o.L, 0.3, o.w), mat);
      mesh.position.set(o.x, y + 0.15, o.z); mesh.castShadow = true; mesh.receiveShadow = true;
      this.add(mesh);
      const tepi = new THREE.Mesh(new THREE.TorusGeometry(1, 0.08, 6, 24), bahan().kuning);
      tepi.rotation.x = Math.PI / 2; tepi.scale.set(o.L / 2, o.w / 2, 1); tepi.position.set(o.x, y + 0.32, o.z);
      this.add(tepi);
      const bd = this.world.createRigidBody(R.RigidBodyDesc.fixed().setTranslation(o.x, y + 0.15, o.z));
      this.world.createCollider(R.ColliderDesc.cuboid(o.L / 2, 0.15, o.w / 2).setRestitution(1.25)
        .setRestitutionCombineRule(R.CoefficientCombineRule.Max).setFriction(0.6), bd);
      this.bodies.push(bd);
      hindari.push([o.x, o.z, Math.max(o.L, o.w) / 2 + 2]);
    } else if (o.o === 'tumpuk') {
      const s = o.s;
      const geo = new THREE.BoxGeometry(s * 0.98, s * 0.98, s * 0.98);
      const M = bahan();
      const y0 = H(o.x, o.z);
      for (let ix = 0; ix < o.nx; ix++) for (let iy = 0; iy < o.ny; iy++) for (let iz = 0; iz < o.nz; iz++) {
        const x = o.x + (ix - (o.nx - 1) / 2) * s, y = y0 + 0.02 + s / 2 + iy * s, z = o.z + (iz - (o.nz - 1) / 2) * s;
        const mesh = new THREE.Mesh(geo, M.kayu);
        mesh.castShadow = true; mesh.receiveShadow = true;
        mesh.position.set(x, y, z);
        this.add(mesh);
        const bd = this.world.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(x, y, z).setCanSleep(true).setSleeping(true));
        const col = this.world.createCollider(R.ColliderDesc.cuboid(s * 0.49, s * 0.49, s * 0.49).setDensity(40).setFriction(0.8), bd);
        this.bodies.push(bd);
        this.dinamis.push({ body: bd, mesh });
        this.kayuDinamis.add(col.handle);
      }
      hindari.push([o.x, o.z, Math.max(o.nx, o.nz) * s / 2 + 2]);
    }
  }

  // peti kayu pecah kena ledakan: keluar dari fisika & disembunyikan (dunia dibangun ulang saat mulai lagi)
  hancurkanPeti(d) {
    if (d.hancur || d.besi) return false;
    d.hancur = true;
    d.body.setEnabled(false);
    d.mesh.visible = false;
    return true;
  }

  update(t, dt) {
    for (const d of this.dinamis) {
      if (d.hancur || d.body.isSleeping()) continue;
      const p = d.body.translation(), q = d.body.rotation();
      d.mesh.position.set(p.x, p.y, p.z); d.mesh.quaternion.set(q.x, q.y, q.z, q.w);
    }
    if (this.bintang && this.bintang.visible) {
      this.bintang.children[0].rotation.y = t * 2.2;
      this.bintang.position.y = this.bintangPos.y + Math.sin(t * 2.5) * 0.12;
    }
  }

  ambilBintang() { if (this.bintang) this.bintang.visible = false; }
  resetBintang() { if (this.bintang) this.bintang.visible = true; }

  dispose() {
    for (const o of this.objs) {
      this.scene.remove(o);
      o.traverse?.(c => { if (c.geometry && !c.geometry.userData.bersama) c.geometry.dispose(); });
    }
    for (const b of this.bodies) this.world.removeRigidBody(b);
    this.objs = []; this.bodies = []; this.dinamis = [];
  }
}

function scaleUV(geo, sx, sy, sz) {
  const uv = geo.attributes.uv, n = geo.attributes.normal;
  for (let i = 0; i < uv.count; i++) {
    const ax = Math.abs(n.getX(i)), ay = Math.abs(n.getY(i));
    const [a, b] = ax > 0.5 ? [sz, sy] : ay > 0.5 ? [sx, sz] : [sx, sy];
    uv.setXY(i, uv.getX(i) * a / 1.2, uv.getY(i) * b / 1.2);
  }
}

function geoKotakBatu(sx, sy, sz) {
  const seg = (v) => Math.max(1, Math.round(v / 1.2));
  const g = new THREE.BoxGeometry(sx, sy, sz, seg(sx), seg(sy), seg(sz));
  const p = g.attributes.position;
  const r = rng(Math.round(sx * 13 + sy * 7 + sz * 3));
  const key = (x, y, z) => `${x.toFixed(3)},${y.toFixed(3)},${z.toFixed(3)}`;
  const off = new Map();
  for (let i = 0; i < p.count; i++) {
    const k = key(p.getX(i), p.getY(i), p.getZ(i));
    if (!off.has(k)) off.set(k, [(r() - 0.5) * 0.25, (r() - 0.5) * 0.25, (r() - 0.5) * 0.25]);
    const o = off.get(k);
    p.setXYZ(i, p.getX(i) + o[0], p.getY(i) + o[1], p.getZ(i) + o[2]);
  }
  const ng = g.toNonIndexed(); ng.computeVertexNormals();
  return ng;
}
