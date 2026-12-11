// RACING TEAM - rakit kendaraan 3D, kendarai dengan tangan (Retrolens). three.js + Rapier + MediaPipe.
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { C, PARTS, URUTAN, buatModel, arahAwal, DIR_NAMA } from './parts.js';
import { LEVELS, BEBAS } from './levels.js';
import { Dunia, buatLingkungan, fungsiTinggi } from './world.js';
import { Kendaraan, ATUR } from './vehicle.js';
import { Pembangun } from './builder.js';
import { Fx } from './fx.js';
import { Suara } from './audio.js';
import { KontrolTangan } from './hands.js';
import { Perekam, Pemutar, simpanRekaman, muatRekaman, FPS_REKAM } from './replay.js';

const WATERMARK = 'RACING TEAM  |  github.com/SamDePaull  |  TikTok @hiddensamm_  |  IG @prima_sam';
const $ = id => document.getElementById(id);
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const loadingT = $('loading-t');

// ------------------------------------------------------------------ simpanan
const SIMPAN = 'retro.racing';
const prog = Object.assign({ buka: 0, bintang: {}, waktu: {}, desain: [], terakhir: {} }, JSON.parse(localStorage.getItem(SIMPAN) || '{}'));
const simpanProg = () => localStorage.setItem(SIMPAN, JSON.stringify(prog));

// ------------------------------------------------------------------ render
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, 1, 0.1, 900);
camera.position.set(-6, 5, 7);
const env = buatLingkungan(scene, renderer);
const fx = new Fx(scene);

const rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });
const composer = new EffectComposer(renderer, rt);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.35, 0.35, 1.6);   // hanya yang sangat terang (api, bintang)
composer.addPass(bloom);
composer.addPass(new OutputPass());
const akhir = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, uVig: { value: 0.32 } },
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform sampler2D tDiffuse; uniform float uVig; varying vec2 vUv;
    void main(){ vec4 c = texture2D(tDiffuse, vUv); float d = distance(vUv, vec2(0.5)); c.rgb *= 1.0 - uVig * d * d * 1.6;
      c.rgb = mix(vec3(dot(c.rgb, vec3(0.299,0.587,0.114))), c.rgb, 1.08); gl_FragColor = c; }`,
});
composer.addPass(akhir);

function resize() {
  const w = innerWidth, h = innerHeight;
  renderer.setSize(w, h, false);
  composer.setSize(w, h);
  camera.aspect = w / h; camera.updateProjectionMatrix();
  fx.setScale(h * renderer.getPixelRatio());
}
addEventListener('resize', resize);

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.08;
controls.mouseButtons = { LEFT: THREE.MOUSE.ROTATE, MIDDLE: THREE.MOUSE.DOLLY, RIGHT: null };
controls.minDistance = 2.5; controls.maxDistance = 22;
controls.maxPolarAngle = Math.PI * 0.49;
controls.enabled = false;

// ------------------------------------------------------------------ status
const suara = new Suara();
const tangan = new KontrolTangan($('pip'));
let R = null, world = null, eventQueue = null;
let dunia = null, kendaraan = null, perekam = null, pemutar = null;
let levelIdx = 0, spec = null, origin = V();
let mode = 'menu';              // menu | levels | rakit | kemudi | hasil | replay
let tKemudi = 0, dapatBintang = false, menangT = -1, gagalT = -1, alasanGagal = '';
let skalaWaktu = 1, lambatSampai = 0, guncang = 0, macetT = 0;
let rekamanTerakhir = null;
const app = { R: null, world: null, scene, camera, renderer, suara, fx, dunia: null, toast, animasi: popIn, ledakan };
const pembangun = new Pembangun(app);

// ------------------------------------------------------------------ UI kecil
let toastT = 0;
function toast(msg, lama = 1.8) { const el = $('toast'); el.textContent = msg; el.classList.add('show'); toastT = lama; }
const animasiList = [];
function popIn(obj) { animasiList.push({ obj, t: 0 }); }
function tampil(nama) {
  for (const id of ['menu', 'levels', 'rakit', 'kemudi', 'hasil', 'replay']) $(id).classList.toggle('hidden', id !== nama);
  mode = nama;
  $('pip').classList.toggle('hidden', !(tangan.aktif && (nama === 'kemudi' || nama === 'rakit')));
}
function kilat() { const f = $('flash'); f.style.transition = 'none'; f.style.opacity = 0.9; requestAnimationFrame(() => { f.style.transition = 'opacity .5s'; f.style.opacity = 0; }); }

// ikon bagian: dirender sekali di kanvas kecil
const IKON = {};
function buatIkon() {
  const r = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
  r.setSize(128, 128); r.toneMapping = THREE.ACESFilmicToneMapping; r.outputColorSpace = THREE.SRGBColorSpace;
  const sc = new THREE.Scene();
  sc.environment = scene.environment;
  sc.add(new THREE.HemisphereLight(0xffffff, 0xbbccdd, 1.6));
  const dl = new THREE.DirectionalLight(0xffffff, 2.2); dl.position.set(-2, 3, 4); sc.add(dl);
  const cam = new THREE.PerspectiveCamera(32, 1, 0.1, 20);
  for (const t of URUTAN) {
    const m = buatModel(t, arahAwal(t), 0);
    const jauh = t === 'balon' || t === 'payung' ? 4.2 : 2.2;
    if (t === 'balon') m.position.y = -0.55;
    if (t === 'payung') { m.userData.anim.tutup.visible = true; m.userData.anim.tutup.scale.setScalar(0.55); m.userData.anim.kuncup.visible = false; m.position.y = -0.4; }
    sc.add(m);
    cam.position.set(-jauh * 0.62, jauh * 0.5, jauh * 0.72); cam.lookAt(0, 0, 0);
    r.render(sc, cam);
    IKON[t] = r.domElement.toDataURL();
    sc.remove(m);
  }
  r.dispose(); r.forceContextLoss();
}

// ------------------------------------------------------------------ level
function specLevel(i) { return i === 'bebas' ? BEBAS : LEVELS[i]; }

function muatLevel(i) {
  levelIdx = i;
  spec = specLevel(i);
  if (kendaraan) { kendaraan.dispose(); kendaraan = null; }
  if (pemutar) { pemutar.dispose(); pemutar = null; }
  if (dunia) dunia.dispose();
  dunia = new Dunia(scene, R, world, spec);
  app.dunia = dunia;
  const { H } = fungsiTinggi(spec);
  const [GX, , GZ] = spec.grid;
  let hmax = -10;
  for (let x = -GX / 2 * C - 0.5; x <= GX / 2 * C + 0.5; x += 0.25) for (let z = -GZ / 2 * C - 0.5; z <= GZ / 2 * C + 0.5; z += 0.25) hmax = Math.max(hmax, H(spec.start + x, z));
  origin = V(spec.start, hmax + 0.26, 0);
}

function masukRakit(design) {
  tampil('rakit');
  if (kendaraan) { kendaraan.dispose(); kendaraan = null; }
  if (pemutar) { pemutar.dispose(); pemutar = null; }
  suara.diam();
  dunia.resetBintang();
  resetPeti();
  const kunci = String(levelIdx);
  pembangun.mulai(spec, origin, design || prog.terakhir[kunci] || null);
  if (dunia.gerbangStart) dunia.gerbangStart.visible = false;
  controls.enabled = true;
  controls.target.copy(pembangun.pusat());
  camera.position.copy(pembangun.pusat()).add(V(5.4, 2.9, 4.8));   // depan-kanan: gerbang start jadi latar, tidak menghalangi
  $('rakit-nama').textContent = (levelIdx === 'bebas' ? '' : `LEVEL ${levelIdx + 1}: `) + spec.nama;
  $('rakit-ket').textContent = spec.ket;
  $('b-contoh').classList.toggle('hidden', !spec.contoh);
  bangunPalet();
}

function resetPeti() {
  // muat ulang dunia supaya peti kembali ke tempatnya
  if (dunia && dunia.dinamis.length && dunia.dinamis.some(d => d.hancur || !d.mesh.visible || !d.body.isSleeping() ||
    d.mesh.position.distanceToSquared(d.awal || d.mesh.position) > 1e-4)) {
    dunia.dispose(); dunia = new Dunia(scene, R, world, spec); app.dunia = dunia;
  }
  for (const d of dunia.dinamis) d.awal = d.mesh.position.clone();
}

function bangunPalet() {
  const el = $('palet');
  el.innerHTML = '';
  const daftar = URUTAN.filter(t => !spec.bagian || spec.bagian[t]);
  for (const t of daftar) {
    const d = document.createElement('div');
    d.className = 'part';
    d.dataset.t = t;
    d.innerHTML = `<img src="${IKON[t] || ''}"><div class="nm">${PARTS[t].nama}</div><div class="jml"></div>`;
    d.title = PARTS[t].ket;
    d.onclick = () => { pembangun.pilih(t); suara.main('klik'); };
    el.appendChild(d);
  }
  perbaruiPalet();
}

function perbaruiPalet() {
  for (const d of $('palet').children) {
    const t = d.dataset.t;
    const s = pembangun.sisa(t);
    d.querySelector('.jml').textContent = s === Infinity ? '∞' : s;
    d.classList.toggle('pilih', pembangun.pilihan === t);
    d.classList.toggle('habis', s <= 0);
  }
  const p = PARTS[pembangun.pilihan];
  const arah = p.arah ? ` | arah: ${DIR_NAMA[pembangun.arah]} (R untuk memutar)` : '';
  $('rakit-info').innerHTML = `<b>${p.nama}</b>: ${p.ket}${arah}<br>Klik = tempel &middot; klik kanan = lepas &middot; seret = putar kamera &middot; gulir = zoom`;
}
pembangun.onChange = () => { if (mode === 'rakit') perbaruiPalet(); };

// ------------------------------------------------------------------ mengemudi
function mulaiKemudi() {
  const design = pembangun.design();
  if (!design.cells.some(c => c.t === 'kursi')) { toast('Pasang KURSI untuk ROBO dulu!'); suara.main('mentok'); return; }
  prog.terakhir[String(levelIdx)] = design; simpanProg();
  pembangun.keluar();
  controls.enabled = false;
  resetPeti();
  dunia.resetBintang();
  if (dunia.gerbangStart) dunia.gerbangStart.visible = true;
  kendaraan = new Kendaraan(app, design, origin);
  perekam = new Perekam(kendaraan, dunia, design);
  tKemudi = 0; dapatBintang = false; menangT = -1; gagalT = -1; macetT = 0; skalaWaktu = 1; lambatSampai = 0;
  suara.adaMesin = design.cells.some(c => c.t === 'mesin');
  tampil('kemudi');
  bangunAksi(design);
  perbaruiBintangHud();
  $('hud-pesan').textContent = '';
  camKejar.copy(camera.position);
  suara.main('mulai');
}

function bangunAksi(design) {
  const el = $('hud-aksi'); el.innerHTML = '';
  const ada = t => design.cells.some(c => c.t === t);
  const tombol = (label, k, f, id) => {
    const b = document.createElement('button'); b.className = 'btn kecil'; b.innerHTML = `${label}<span class="k">${k}</span>`;
    b.onpointerdown = (e) => { e.preventDefault(); f(true); }; b.onpointerup = () => f(false); b.onpointerleave = () => f(false);
    if (id) b.id = id;
    el.appendChild(b);
  };
  if (ada('roket') || ada('soda')) tombol('ROKET', 'Spasi / telunjuk', v => { tombolRoket = v; });
  if (ada('balon')) tombol('LEPAS BALON', 'B / cubit', v => v && aksi('balon'));
  if (ada('payung')) tombol('PAYUNG', 'P / cubit', v => v && aksi('payung'), 'a-payung');
  if (ada('magnet')) tombol('MAGNET', 'M / cubit', v => v && aksi('magnet'), 'a-magnet');
  if (ada('tnt')) tombol('TNT', 'T / cubit 2 tangan', v => v && aksi('tnt'));
}
let tombolRoket = false;

function aksi(jenis) {
  if (!kendaraan || mode !== 'kemudi') return;
  const ok = jenis === 'umum' ? kendaraan.aksiUmum() : kendaraan.aksi(jenis);
  if (!ok) return;
  $('a-payung')?.classList.toggle('on', kendaraan.payungBuka);
  $('a-magnet')?.classList.toggle('on', kendaraan.magnetNyala);
}

function perbaruiBintangHud() {
  const n = spec.bebas ? 0 : 3;
  const el = $('hud-bintang');
  el.innerHTML = n ? `<span title="bintang">${dapatBintang ? '<b>★</b>' : '★'}</span> <span style="font-size:15px;opacity:.8">target ${spec.waktu}s</span>` : '';
}

// ledakan: dorong semua benda dinamis di sekitar
function ledakan(pos, radius, kuat) {
  const peti = new Map(dunia.dinamis.map(o => [o.body.handle, o]));
  world.bodies.forEach((b) => {
    if (!b.isDynamic() || !b.isEnabled()) return;
    const t = b.translation();
    const d = V(t.x - pos.x, t.y - pos.y + 0.3, t.z - pos.z);
    const L = d.length();
    if (L > radius) return;
    const k = (1 - L / radius);
    const m = b.mass();
    const pt = peti.get(b.handle);
    if (pt) {
      // peti kayu dekat ledakan pecah jadi serpihan (tidak ada puing yang terlempar ke papan miring di depan);
      // yang lebih jauh terdorong ke atas & samping, sedikit ke depan
      if (L < radius * 0.8 && dunia.hancurkanPeti(pt)) { fx.serpihan(V(t.x, t.y, t.z), 0xb07840, 7, 5); return; }
      d.x *= 0.5;
      const J = d.normalize().multiplyScalar(m * 7 * k);
      b.applyImpulse({ x: J.x, y: J.y + m * 4 * k, z: J.z }, true);
      b.applyTorqueImpulse({ x: (Math.random() - 0.5) * m * 3 * k, y: (Math.random() - 0.5) * m * 3 * k, z: (Math.random() - 0.5) * m * 3 * k }, true);
      return;
    }
    const J = d.normalize().multiplyScalar(Math.min(m * kuat * 1.6, 420) * k + m * 1.5 * k);
    b.applyImpulse({ x: J.x, y: J.y + m * 2 * k, z: J.z }, true);
    b.applyTorqueImpulse({ x: (Math.random() - 0.5) * m * k, y: (Math.random() - 0.5) * m * k, z: (Math.random() - 0.5) * m * k }, true);
  });
  fx.ledak(pos, 1.3);
  suara.main('ledak');
  guncang = 1;
  kilat();
  lambat(1.2);
  perekam?.peristiwa('ledak', pos);
}
function lambat(detik) { lambatSampai = Math.max(lambatSampai, detik); }

// ------------------------------------------------------------------ masukan keyboard
const tekan = new Set();
addEventListener('keydown', (e) => {
  if (e.target.tagName === 'INPUT') return;
  tekan.add(e.code);
  if (e.code === 'KeyF') foto();
  if (mode === 'kemudi') {
    if (e.code === 'KeyX') aksi('umum');
    if (e.code === 'KeyB') aksi('balon');
    if (e.code === 'KeyP') aksi('payung');
    if (e.code === 'KeyM') aksi('magnet');
    if (e.code === 'KeyT') aksi('tnt');
    if (e.code === 'Enter') ulang();
    if (e.code === 'Escape') ubah();
    if (e.code === 'Space') e.preventDefault();
  } else if (mode === 'rakit' && e.code === 'Enter') mulaiKemudi();
  else if (mode === 'replay' && e.code === 'Escape') selesaiReplay();
});
addEventListener('keyup', (e) => tekan.delete(e.code));
const k = (...c) => c.some(x => tekan.has(x));

function bacaMasukan() {
  const h = tangan.aktif ? tangan.update() : { gas: 0, rem: 0, belok: 0, condong: 0, roket: false };
  const inp = {
    gas: Math.max(h.gas, k('KeyW', 'ArrowUp') ? 1 : 0),
    rem: Math.max(h.rem, k('KeyS', 'ArrowDown') ? 1 : 0),
    belok: h.belok + (k('KeyD', 'ArrowRight') ? 1 : 0) - (k('KeyA', 'ArrowLeft') ? 1 : 0),
    condong: h.condong + (k('KeyQ') ? 1 : 0) - (k('KeyE') ? 1 : 0),
    roket: h.roket || k('Space') || tombolRoket,
  };
  inp.belok = Math.max(-1, Math.min(1, inp.belok)); inp.condong = Math.max(-1, Math.min(1, inp.condong));
  while (tangan.aksi.length) aksi(tangan.aksi.shift());
  if (window.racing.paksa) Object.assign(inp, window.racing.paksa);
  return inp;
}

// ------------------------------------------------------------------ loop fisika
const DT = 1 / 60;
let akum = 0;
let inpTerakhir = { gas: 0 };
function langkahFisika(dt, inp) {
  kendaraan.langkah(dt, inp);
  world.timestep = dt;
  world.step(eventQueue);
  eventQueue.drainContactForceEvents((e) => {
    const g = e.totalForceMagnitude();
    kendaraan.tabrak(e.collider1(), g);
    kendaraan.tabrak(e.collider2(), g);
  });
}

function periksaKejadian(dt) {
  const k = kendaraan;
  for (const e of k.event.splice(0)) {
    if (e.jenis === 'patah') {
      const besi = ['besi', 'mesin', 'magnet', 'roda', 'rodaB'].includes(e.t);
      fx.serpihan(e.p, besi ? 0x8b97a8 : 0xb07840, 8, 3.5);
      fx.debu(e.p, 6, 1.2);
      suara.main(besi ? 'besi' : 'kayu');
      guncang = Math.max(guncang, 0.35);
      perekam.peristiwa('patah', e.p);
    } else if (e.jenis === 'pop') { suara.main('pop'); fx.kilau(e.p, 0xffffff, 12); }
    else if (e.jenis === 'payung') suara.main('payung');
    else if (e.jenis === 'magnet') suara.main('magnet');
  }
  if (k.lepasBaru >= 3) lambat(1.1);
  k.lepasBaru = Math.max(0, k.lepasBaru - dt * 3);
  // efek per bagian: debu roda, asap mesin, api roket, cebur
  const tmp = V();
  for (const p of k.parts) {
    if (!p.body || p.hancur) continue;
    const pos = p.mesh.position;
    if (pos.y < 0.15 && !p.diAir) { p.diAir = true; fx.cipratan(pos, p.def.massa > 8 ? 1 : 0.5); if (!k.cebur) { suara.main('cebur'); perekam.peristiwa('cebur', pos.clone()); } k.cebur = true; }
    if (p.def.jenis === 'roda' && Math.abs(p.putar || 0) > 8 && Math.random() < 0.35) {
      const g = dunia.H(pos.x, pos.z);
      if (pos.y - g < p.def.r + 0.12) fx.debu(tmp.set(pos.x - 0.2, g, pos.z), 1, 0.7);
    }
    if (p.t === 'mesin' && inpTerakhir.gas > 0 && Math.random() < 0.4) {
      const a = p.mesh.userData.anim.knalpot.clone().applyQuaternion(p.mesh.quaternion).add(pos);
      fx.asapKnalpot(a, k.kecKursi());
    }
    if ((p.t === 'roket' || p.t === 'soda') && p.nyala) {
      const d = V(...[[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]][p.r]).applyQuaternion(p.mesh.quaternion);
      fx.semburan(pos.clone().addScaledVector(d, -0.35), d.clone().negate(), 1, p.t === 'soda');
    }
  }
}

function periksaMenang() {
  const k = kendaraan;
  const kp = k.posKursi(V());
  // bintang
  if (dunia.bintang && dunia.bintang.visible) {
    for (const p of k.parts) if (p.body && !p.hancur && p.mesh.position.distanceTo(dunia.bintang.position) < 1.3) {
      dunia.ambilBintang(); dapatBintang = true; fx.kilau(dunia.bintang.position, 0xffe066, 40); suara.main('bintang');
      perekam.peristiwa('bintang', dunia.bintang.position.clone()); toast('★ BINTANG!'); perbaruiBintangHud(); break;
    }
  }
  if (menangT >= 0 || gagalT >= 0) return;
  const f = dunia.finisPos;
  if (f && Math.abs(kp.x - f.x) < 1.6 && Math.abs(kp.z - f.z) < 4.6 && kp.y < f.y + 4.5) {
    if (spec.bebas) { if (!k.sampaiBebas) { k.sampaiBebas = true; toast('SAMPAI DI UJUNG PULAU!'); fx.konfeti(f.clone().add(V(0, 4, 0))); suara.main('menang'); } return; }
    menangT = tKemudi; k.selesai = true;
    fx.konfeti(f.clone().add(V(0, 4.5, -3))); fx.konfeti(f.clone().add(V(0, 4.5, 3)));
    suara.main('menang');
    $('hud-pesan').textContent = 'FINIS!';
    return;
  }
  if (kp.y < 0.25) { gagalT = tKemudi; alasanGagal = 'ROBO TERCEBUR!'; suara.main('gagal'); $('hud-pesan').textContent = alasanGagal; return; }
  if (kp.x < dunia.xMin - 5 || kp.x > dunia.xMax + 10 || Math.abs(kp.z) > spec.lebar + 20) { gagalT = tKemudi; alasanGagal = 'KELUAR JALUR!'; suara.main('gagal'); return; }
  const v = k.kecKursi().length();
  macetT = v < 0.25 && tKemudi > 2 ? macetT + DT : 0;
  if (macetT > 5 && !spec.bebas) $('hud-pesan').innerHTML = 'Macet? <span style="font-size:18px">tekan ULANG atau UBAH KENDARAAN</span>';
  else if ($('hud-pesan').textContent.startsWith('Macet')) $('hud-pesan').textContent = '';
}

async function tampilHasil(menang) {
  tampil('hasil');
  suara.diam();
  const kunci = String(levelIdx);
  const waktu = menangT;
  let n = 0;
  if (menang) {
    n = 1 + (dapatBintang ? 1 : 0) + (waktu <= spec.waktu ? 1 : 0);
    prog.bintang[kunci] = Math.max(prog.bintang[kunci] || 0, n);
    const lama = prog.waktu[kunci];
    const rekor = !lama || waktu < lama;
    if (rekor) prog.waktu[kunci] = +waktu.toFixed(2);
    if (typeof levelIdx === 'number') prog.buka = Math.max(prog.buka, levelIdx + 1);
    simpanProg();
    rekamanTerakhir = perekam.hasil(levelIdx, waktu);
    if (rekor) simpanRekaman('level-' + kunci, rekamanTerakhir);
    $('hasil-judul').textContent = 'MENANG!';
    $('hasil-info').innerHTML = `Waktu <b>${waktu.toFixed(1)} s</b> (target ${spec.waktu} s)${rekor ? ' &middot; <b style="color:#ffd23a">REKOR!</b>' : ` &middot; rekor ${lama.toFixed(1)} s`}<br>` +
      `${dapatBintang ? '★ bintang didapat' : '☆ bintang terlewat'} &middot; ${kendaraan.parts.length} bagian`;
  } else {
    rekamanTerakhir = perekam.hasil(levelIdx, tKemudi);
    $('hasil-judul').textContent = alasanGagal || 'GAGAL';
    $('hasil-info').innerHTML = 'Coba ubah kendaraanmu: tambah roda, pindahkan beban, atau pakai bagian lain.';
  }
  $('hasil-bintang').innerHTML = [0, 1, 2].map(i => i < n ? '<b>★</b>' : '★').join('');
  const adaLanjut = menang && typeof levelIdx === 'number' && levelIdx + 1 < LEVELS.length;
  $('b-lanjut').classList.toggle('hidden', !adaLanjut);
  const best = await muatRekaman('level-' + kunci);
  $('b-replay-best').classList.toggle('hidden', !best);
}

function ulang() {
  if (!kendaraan) return;
  const d = pembangun.design();
  kendaraan.dispose(); kendaraan = null;
  pembangun.mulai(spec, origin, d); pembangun.keluar();
  mulaiKemudi();
}
function ubah() { masukRakit(pembangun.design()); }

// ------------------------------------------------------------------ putar ulang
let replayT = 0;
function mulaiReplay(rek) {
  if (!rek) return;
  if (kendaraan) { kendaraan.dispose(); kendaraan = null; }
  resetPeti();
  dunia.resetBintang();
  pemutar = new Pemutar(scene, rek, dunia);
  replayT = 0; camAcak = 0;
  tampil('replay');
}
function selesaiReplay() {
  if (pemutar) { pemutar.dispose(); pemutar = null; }
  tampilHasilUlang();
}
function tampilHasilUlang() { tampil('hasil'); }

// ------------------------------------------------------------------ kamera
const camKejar = V(), camLihat = V();
let arahKam = V(1, 0, 0), camAcak = 0;
let tinggiKam = 3.2;
function kameraKejar(target, vel, dt, rot) {
  const datar = V(vel.x, 0, vel.z);
  if (datar.length() > 1.5) arahKam.lerp(datar.normalize(), Math.min(1, dt * 1.5));
  else { const f = V(1, 0, 0).applyQuaternion(rot); f.y = 0; if (f.length() > 0.3) arahKam.lerp(f.normalize(), Math.min(1, dt * 0.6)); }
  arahKam.y = 0; arahKam.normalize();
  const lambatK = lambatSampai > 0 ? 1 : 0;
  const jarak = 7.5 - lambatK * 2.5 + Math.min(4, vel.length() * 0.15);
  const samping = V(-arahKam.z, 0, arahKam.x);
  // di bawah atap (gua/gudang): kamera lebih rendah supaya tetap di bawah atap tanpa harus mendekat
  const atap = world.castRay(new R.Ray({ x: target.x, y: target.y, z: target.z }, { x: 0, y: 1, z: 0 }), 6, true, R.QueryFilterFlags.EXCLUDE_DYNAMIC);
  const tinggiAtap = atap ? (atap.timeOfImpact ?? atap.toi) : 99;
  tinggiKam += (Math.min(3.2 - lambatK * 1.2, Math.max(0.5, tinggiAtap - 0.8)) - tinggiKam) * Math.min(1, dt * 4);
  const ingin = target.clone().addScaledVector(arahKam, -jarak).add(V(0, tinggiKam, 0)).addScaledVector(samping, 2.2 + lambatK * 3);
  const tanah = dunia.H(ingin.x, ingin.z);
  ingin.y = Math.max(ingin.y, tanah + 1.2, 1.2);
  halangiKamera(target, ingin);
  camKejar.lerp(ingin, Math.min(1, dt * 3.2));
  camLihat.lerp(target.clone().addScaledVector(arahKam, 2.5), Math.min(1, dt * 6));
  camera.position.copy(camKejar);
  halangiKamera(target, camera.position);
  if (guncang > 0) camera.position.add(V((Math.random() - 0.5) * guncang * 0.5, (Math.random() - 0.5) * guncang * 0.5, (Math.random() - 0.5) * guncang * 0.5));
  camera.lookAt(camLihat);
}
// kamera tidak boleh menembus atap gua/gudang, dinding, atau bukit: sinar dari kendaraan ke kamera
// (hanya benda diam), kalau terhalang kamera ditaruh tepat di depan penghalang
function halangiKamera(dari, ke) {
  const d = ke.clone().sub(dari);
  const L = d.length();
  if (L < 0.01) return;
  d.multiplyScalar(1 / L);
  const hit = world.castRay(new R.Ray({ x: dari.x, y: dari.y, z: dari.z }, { x: d.x, y: d.y, z: d.z }), L, true,
    R.QueryFilterFlags.EXCLUDE_DYNAMIC);
  if (hit) ke.copy(dari).addScaledVector(d, Math.max(0.8, (hit.timeOfImpact ?? hit.toi) - 0.35));
}
function kameraReplay(target, t, dt) {
  const tahap = Math.floor(t / 3) % 4;
  const ing = target.clone();
  if (tahap === 0) ing.add(V(-6, 3, 4));
  else if (tahap === 1) ing.add(V(Math.cos(t * 0.6) * 7, 2.2, Math.sin(t * 0.6) * 7));
  else if (tahap === 2) ing.add(V(5, 0.8, -3.5));
  else ing.add(V(-2.5, 7, 0.1));
  ing.y = Math.max(ing.y, dunia.H(ing.x, ing.z) + 0.8, 0.8);
  halangiKamera(target, ing);
  if (tahap !== camAcak) { camKejar.copy(ing); camAcak = tahap; }
  camKejar.lerp(ing, Math.min(1, dt * 2.5));
  camera.position.copy(camKejar);
  halangiKamera(target, camera.position);
  camLihat.lerp(target, Math.min(1, dt * 8));
  camera.lookAt(camLihat);
}

// ------------------------------------------------------------------ foto (dengan watermark)
function foto() {
  composer.render();
  const src = renderer.domElement;
  const cv = document.createElement('canvas'); cv.width = src.width; cv.height = src.height;
  const g = cv.getContext('2d');
  g.drawImage(src, 0, 0);
  const s = cv.height / 1080;
  g.font = `600 ${Math.round(22 * s)}px Fredoka, system-ui, sans-serif`;
  g.textAlign = 'right'; g.textBaseline = 'bottom';
  g.lineWidth = 4 * s; g.strokeStyle = 'rgba(0,0,0,0.45)'; g.strokeText(WATERMARK, cv.width - 18 * s, cv.height - 14 * s);
  g.fillStyle = 'rgba(255,255,255,0.92)'; g.fillText(WATERMARK, cv.width - 18 * s, cv.height - 14 * s);
  const t = new Date(), p = n => String(n).padStart(2, '0');
  const nama = `racing_${t.getFullYear()}${p(t.getMonth() + 1)}${p(t.getDate())}_${p(t.getHours())}${p(t.getMinutes())}${p(t.getSeconds())}.png`;
  cv.toBlob((b) => { const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = nama; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); });
  kilat(); suara.main('foto'); toast('Foto disimpan: ' + nama);
  window.racing.fotoTerakhir = nama;
}

// ------------------------------------------------------------------ desain tersimpan
function bukaDesain() {
  $('desain').classList.remove('hidden');
  $('desain-nama').value = '';
  const el = $('desain-daftar');
  el.innerHTML = prog.desain.length ? '' : '<div style="opacity:.6">Belum ada desain tersimpan.</div>';
  prog.desain.forEach((d, i) => {
    const it = document.createElement('div'); it.className = 'desain-item';
    it.innerHTML = `<div><div class="nm"></div><div class="info">${d.design.cells.length} bagian &middot; grid ${d.design.grid.join('x')}</div></div>`;
    it.querySelector('.nm').textContent = d.nama;
    const muat = document.createElement('button'); muat.className = 'btn kecil biru'; muat.textContent = 'PAKAI';
    muat.onclick = () => { pakaiDesain(d.design); $('desain').classList.add('hidden'); };
    const hapus = document.createElement('button'); hapus.className = 'btn kecil'; hapus.textContent = 'HAPUS';
    hapus.onclick = () => { prog.desain.splice(i, 1); simpanProg(); bukaDesain(); };
    const b = document.createElement('div'); b.className = 'baris'; b.append(muat, hapus); it.appendChild(b);
    el.appendChild(it);
  });
}
function pakaiDesain(design) {
  // hanya bagian yang muat di grid & tersedia di level ini
  const sisa = {};
  const cells = [];
  let buang = 0;
  for (const c of design.cells) {
    const b = spec.bagian ? (spec.bagian[c.t] ?? 0) : Infinity;
    sisa[c.t] = (sisa[c.t] ?? Math.min(b, PARTS[c.t].maks ?? Infinity));
    if (sisa[c.t] > 0 && c.x < spec.grid[0] && c.y < spec.grid[1] && c.z < spec.grid[2]) { cells.push(c); sisa[c.t]--; } else buang++;
  }
  pembangun.mulai(spec, origin, { grid: spec.grid, cells });
  bangunPalet();
  toast(buang ? `${buang} bagian tidak tersedia di level ini` : 'Desain dipakai');
}

// ------------------------------------------------------------------ menu & tombol
function bukaLevels() {
  tampil('levels');
  const el = $('daftar-level'); el.innerHTML = '';
  LEVELS.forEach((L, i) => {
    const kunci = i > prog.buka;
    const d = document.createElement('div'); d.className = 'kartu-level' + (kunci ? ' kunci' : '');
    const n = prog.bintang[i] || 0;
    d.innerHTML = `<div class="no">${i + 1}</div><div class="nm">${L.nama}</div><div class="bt">${[0, 1, 2].map(j => j < n ? '<b>★</b>' : '★').join('')}</div>` +
      `<div style="font-size:12px;opacity:.7">${prog.waktu[i] ? 'rekor ' + prog.waktu[i].toFixed(1) + ' s' : '&nbsp;'}</div>`;
    if (!kunci) d.onclick = () => { suara.main('klik'); muatLevel(i); masukRakit(); };
    el.appendChild(d);
  });
  const b = document.createElement('div'); b.className = 'kartu-level bebas';
  b.innerHTML = '<div class="no">∞</div><div class="nm">PULAU BEBAS</div><div style="font-size:12px">semua bagian, tanpa batas</div>';
  b.onclick = () => { suara.main('klik'); muatLevel('bebas'); masukRakit(); };
  el.appendChild(b);
}

function pasangTombol() {
  const mulaiSuara = () => suara.start();
  addEventListener('pointerdown', mulaiSuara, { once: true });
  addEventListener('keydown', mulaiSuara, { once: true });
  $('b-main').onclick = () => { suara.main('klik'); bukaLevels(); };
  $('b-bebas').onclick = () => { suara.main('klik'); muatLevel('bebas'); masukRakit(); };
  $('b-levels-kembali').onclick = () => { tampil('menu'); menuKamera(); };
  $('b-kamera').onclick = async () => {
    const b = $('b-kamera');
    if (tangan.aktif) { tangan.matikan(); b.textContent = 'KAMERA: MATI'; b.classList.remove('on'); return; }
    b.textContent = 'KAMERA: memuat...';
    try {
      await tangan.nyalakan(m => { b.textContent = m; });
      b.textContent = 'KAMERA: NYALA'; b.classList.add('on');
      toast('Kamera nyala: kendarikan dengan tanganmu!');
    } catch (e) { b.textContent = 'KAMERA: MATI'; toast('Kamera tidak bisa dibuka'); console.warn(e); }
  };
  $('b-suara').onclick = () => { suara.start(); suara.setOn(!suara.on); $('b-suara').textContent = 'SUARA: ' + (suara.on ? 'NYALA' : 'MATI'); };
  $('b-musik').onclick = () => { suara.start(); suara.setMusik(!suara.musikOn); $('b-musik').textContent = 'MUSIK: ' + (suara.musikOn ? 'NYALA' : 'MATI'); };
  $('b-mulai').onclick = () => mulaiKemudi();
  $('b-contoh').onclick = () => {
    if (!spec.contoh) return;
    pembangun.mulai(spec, origin, { grid: spec.grid, cells: spec.contoh.map(([x, y, z, t, r]) => ({ x, y, z, t, r: r ?? arahAwal(t) })) });
    bangunPalet(); suara.main('pasang');
  };
  $('b-hapus').onclick = () => { pembangun.bersihkan(); suara.main('buang'); };
  $('b-simpan').onclick = () => bukaDesain();
  $('b-desain-tutup').onclick = () => $('desain').classList.add('hidden');
  $('b-desain-simpan').onclick = () => {
    const d = pembangun.design();
    if (!d.cells.length) { toast('Kendaraan masih kosong'); return; }
    const nama = $('desain-nama').value.trim() || `Kendaraan ${prog.desain.length + 1}`;
    prog.desain.unshift({ nama, design: d, t: Date.now() }); prog.desain = prog.desain.slice(0, 30); simpanProg();
    toast('Desain disimpan: ' + nama); bukaDesain();
  };
  $('b-foto1').onclick = foto; $('b-foto2').onclick = foto; $('b-foto3').onclick = foto;
  $('b-rakit-kembali').onclick = () => { pembangun.keluar(); controls.enabled = false; bukaLevels(); };
  $('b-ulang').onclick = ulang; $('b-ubah').onclick = ubah;
  $('b-ulang2').onclick = () => { masukRakit(pembangun.design()); mulaiKemudi(); };
  $('b-ubah2').onclick = () => masukRakit(pembangun.design());
  $('b-lanjut').onclick = () => { muatLevel(levelIdx + 1); masukRakit(); };
  $('b-hasil-level').onclick = () => bukaLevels();
  $('b-replay').onclick = () => mulaiReplay(rekamanTerakhir);
  $('b-replay-best').onclick = async () => mulaiReplay(await muatRekaman('level-' + String(levelIdx)));
  $('b-replay-selesai').onclick = selesaiReplay;
}

// kamera menu: berputar pelan di pulau level 1
let menuSudut = 0;
function menuKamera() { if (!dunia || spec !== LEVELS[0]) { muatLevel(0); } }

// ------------------------------------------------------------------ loop utama
let tLalu = performance.now(), tGlobal = 0;
function frame() {
  requestAnimationFrame(frame);
  const now = performance.now();
  const dtNyata = Math.min(0.05, (now - tLalu) / 1000);
  tLalu = now;
  tGlobal += dtNyata;
  if (toastT > 0 && (toastT -= dtNyata) <= 0) $('toast').classList.remove('show');
  for (const a of animasiList) { a.t += dtNyata * 5; const s = a.t >= 1 ? 1 : 0.6 + 0.4 * Math.sin(a.t * Math.PI / 2) + Math.sin(a.t * Math.PI) * 0.15; a.obj.scale.setScalar(s); }
  for (let i = animasiList.length - 1; i >= 0; i--) if (animasiList[i].t >= 1) animasiList.splice(i, 1);
  let fokus = V(origin.x, origin.y, origin.z);
  let dtSim = 0;

  if (mode === 'kemudi' && kendaraan) {
    if (lambatSampai > 0) { lambatSampai -= dtNyata; skalaWaktu += (0.25 - skalaWaktu) * Math.min(1, dtNyata * 10); }
    else skalaWaktu += (1 - skalaWaktu) * Math.min(1, dtNyata * 4);
    const inp = bacaMasukan();
    inpTerakhir = inp;
    akum += dtNyata * skalaWaktu;
    let n = 0;
    while (akum >= DT && n < 4) {
      langkahFisika(DT, inp);
      akum -= DT; n++;
      dtSim += DT;
      if (menangT < 0 && gagalT < 0) tKemudi += DT;
      perekam.rekam(DT);
      periksaMenang();
    }
    if (akum > DT * 2) akum = 0;
    kendaraan.terbang = kendaraan.kecKursi().y < -4 || (kendaraan.posKursi(V()).y - dunia.H(kendaraan.posKursi(V()).x, 0) > 2.5);
    kendaraan.sinkron(tGlobal, dtNyata, inp);
    periksaKejadian(dtNyata);
    const kp = kendaraan.posKursi(V());
    fokus = kp;
    kameraKejar(kp, kendaraan.kecKursi(), dtNyata, kendaraan.rotKursi());
    const putar = Math.max(0, ...kendaraan.parts.filter(p => p.def.jenis === 'roda').map(p => Math.abs(p.putar || 0)));
    suara.mesin(putar, inp.gas, kendaraan.apiNyala, kendaraan.kecKursi().length());
    $('hud-waktu').textContent = (menangT >= 0 ? menangT : tKemudi).toFixed(1);
    if (menangT >= 0 && kendaraan.selesaiT === undefined) kendaraan.selesaiT = tGlobal;
    if (kendaraan.selesaiT !== undefined && tGlobal - kendaraan.selesaiT > 2.2) { kendaraan.selesaiT = 1e9; tampilHasil(true); }
    if (gagalT >= 0 && kendaraan.gagalT === undefined) kendaraan.gagalT = tGlobal;
    if (kendaraan.gagalT !== undefined && kendaraan.gagalT < 1e8 && tGlobal - kendaraan.gagalT > 1.8) { kendaraan.gagalT = 1e9; tampilHasil(false); }
  } else if (mode === 'replay' && pemutar) {
    const lambatR = pemutar.waktuPeristiwaDekat(replayT) ? 0.3 : 1;
    replayT += dtNyata * lambatR;
    pemutar.frame(replayT, fx, suara);
    const p = pemutar.posKursi();
    fokus = p.clone();
    kameraReplay(p, replayT, dtNyata);
    $('replay-t').textContent = `${replayT.toFixed(1)} / ${pemutar.durasi.toFixed(1)} s`;
    if (replayT > pemutar.durasi + 1.5) selesaiReplay();
    world.step(eventQueue);   // peti diam (sudah tidur) - tidak ada yang bergerak
  } else if (mode === 'rakit') {
    controls.update();
    fokus = pembangun.pusat();
    if (tangan.aktif) tangan.update();
  } else if (mode === 'hasil' && kendaraan) {
    // biarkan fisika berjalan pelan di belakang layar hasil
    langkahFisika(DT, { gas: 0 });
    kendaraan.sinkron(tGlobal, dtNyata, { gas: 0 });
    const kp = kendaraan.posKursi(V());
    fokus = kp;
    menuSudut += dtNyata * 0.25;
    const ing = kp.clone().add(V(Math.cos(menuSudut) * 7, 3, Math.sin(menuSudut) * 7));
    camera.position.lerp(ing, Math.min(1, dtNyata * 2));
    camera.lookAt(kp);
  } else if (mode === 'menu' || mode === 'levels') {
    menuSudut += dtNyata * 0.06;
    const c = V(origin.x + 14, 3, 0);
    camera.position.set(c.x + Math.cos(menuSudut) * 26, 9 + Math.sin(menuSudut * 0.7) * 2, Math.sin(menuSudut) * 26);
    camera.lookAt(c);
    fokus = c;
  }
  if (guncang > 0) guncang = Math.max(0, guncang - dtNyata * 2.5);
  if (dunia) dunia.update(tGlobal, dtNyata);
  fx.update(dtNyata * (mode === 'kemudi' ? skalaWaktu : 1), dunia ? dunia.H : null);
  env.update(fokus, tGlobal);
  composer.render();
}

// ------------------------------------------------------------------ mulai
async function init() {
  loadingT.textContent = 'Memuat mesin fisika...';
  await RAPIER.init();
  R = RAPIER;
  world = new R.World({ x: 0, y: -9.81, z: 0 });
  try { world.numSolverIterations = 8; } catch (e) { /* versi lama */ }
  eventQueue = new R.EventQueue(true);
  app.R = R; app.world = world;
  loadingT.textContent = 'Menyiapkan bengkel...';
  buatIkon();
  resize();
  muatLevel(0);
  pasangTombol();
  tampil('menu');
  frame();
  $('loading').classList.add('done');
}

// ------------------------------------------------------------------ API uji (dipakai pengujian otomatis lewat devtools)
window.racing = {
  get mode() { return mode; },
  get kendaraan() { return kendaraan; }, get dunia() { return dunia; }, get waktu() { return tKemudi; },
  get menang() { return menangT; }, get gagal() { return gagalT; }, get bintang() { return dapatBintang; },
  ATUR, LEVELS, prog, paksa: null,
  level(i) { muatLevel(i); masukRakit(); },
  contoh() { $('b-contoh').click(); },
  pasang(cells) { pembangun.mulai(spec, origin, { grid: spec.grid, cells: cells.map(([x, y, z, t, r]) => ({ x, y, z, t, r: r ?? arahAwal(t) })) }); },
  mulai() { mulaiKemudi(); },
  aksi, ulang, ubah, foto,
  // untuk tangkapan layar di tab latar belakang (rAF berhenti): taruh kamera lalu render sekali
  render(pos, lihat) {
    if (pos === 'kejar' && kendaraan) {     // jalankan kamera kejar sampai tenang (seperti saat bermain)
      for (let i = 0; i < 180; i++) kameraKejar(kendaraan.posKursi(V()), kendaraan.kecKursi(), 1 / 60, kendaraan.rotKursi());
      pos = null; lihat = null;
    }
    if (pos) camera.position.set(...pos);
    if (lihat) camera.lookAt(...lihat);
    if (kendaraan) kendaraan.sinkron(tGlobal, 1 / 60, { gas: 0 });
    if (dunia) dunia.update(tGlobal, 0);
    env.update(lihat ? V(...lihat) : V(origin.x, origin.y, origin.z), tGlobal);
    composer.render();
    return true;
  },
  tangan,
  // jalankan simulasi secepatnya selama 'detik' dengan masukan tertentu (tanpa menunggu frame)
  simulasi(detik, inp = {}) {
    const n = Math.round(detik / DT);
    for (let i = 0; i < n && menangT < 0 && gagalT < 0; i++) {
      const d = Object.assign({ gas: 0, rem: 0, belok: 0, condong: 0, roket: false }, typeof inp === 'function' ? inp(tKemudi) : inp);
      langkahFisika(DT, d); tKemudi += DT; perekam.rekam(DT); periksaMenang(); kendaraan.sinkron(tGlobal, DT, d); periksaKejadian(DT);
    }
    const p = kendaraan.posKursi(V());
    return { t: +tKemudi.toFixed(2), x: +p.x.toFixed(2), y: +p.y.toFixed(2), z: +p.z.toFixed(2), menang: menangT, gagal: gagalT, alasan: alasanGagal,
      bintang: dapatBintang, lepas: kendaraan.parts.filter(q => q.lepas).length, benda: kendaraan.bodies.size };
  },
};

init().catch((e) => { loadingT.textContent = 'Gagal memuat: ' + e.message + ' (butuh internet untuk three.js & Rapier)'; console.error(e); });
