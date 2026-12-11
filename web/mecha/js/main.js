// MECHA RAKSASA - jadi robot raksasa yang meniru gerak badanmu (Retrolens). three.js + Rapier + MediaPipe Pose.
import * as THREE from 'three';
import RAPIER from '@dimforge/rapier3d-compat';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Kota, buatLangit, SUASANA, CH, FH, ZONA } from './city.js';
import { Fx } from './fx.js';
import { Mecha, MODEL, URUTAN_MODEL, WARNA, Penggerak, OtakCPU } from './mecha.js';
import { Pasukan, JENIS } from './enemies.js';
import { Pelacak, orangSintetis, tanganSintetis } from './pose.js';
import { Suara } from './audio.js';
import { Perekam, Pemutar } from './replay.js';
import { LEVELS, ARENA, MENU, LATIHAN } from './levels.js';
import { Latihan } from './latihan.js';
import { pikto, tombol as tombolHTML, KARTU_KAMERA, KARTU_KEYBOARD, TUJUAN, BARIS_PANDUAN } from './panduan.js';

const WATERMARK = 'MECHA RAKSASA  |  github.com/SamDePaull  |  TikTok @hiddensamm_  |  IG @prima_sam';
const $ = id => document.getElementById(id);
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const acak = (a, b) => a + Math.random() * (b - a);
const DT = 1 / 60;
const KALAH_KOTA = 0.45;            // kota utuh di bawah ini = kalah
const loadingT = $('loading-t');

// ------------------------------------------------------------------ simpanan
const SIMPAN = 'retro.mecha';
let simpanan = {};
try { simpanan = JSON.parse(localStorage.getItem(SIMPAN) || '{}') || {}; } catch (e) { simpanan = {}; }
const prog = Object.assign({ buka: 0, bintang: {}, jenis: 'garuda', warna: 0, suara: true, musik: true, latihan: false, panduan: true }, simpanan);
if (!MODEL[prog.jenis]) prog.jenis = 'garuda';
if (!(prog.warna >= 0 && prog.warna < WARNA.length)) prog.warna = 0;
const simpanProg = () => { try { localStorage.setItem(SIMPAN, JSON.stringify(prog)); } catch (e) { /* penyimpanan penuh / diblokir */ } };

// ------------------------------------------------------------------ render
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: false });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, 1, 0.3, 1000);
camera.position.set(0, 14, -20);
const env = buatLangit(scene, renderer);
const fx = new Fx(scene);

const rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, samples: 4 });
const composer = new EffectComposer(renderer, rt);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.4, 0.4, 1.2);
composer.addPass(bloom);
composer.addPass(new OutputPass());
const akhir = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, uVig: { value: 0.3 }, uKena: { value: 0 } },
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform sampler2D tDiffuse; uniform float uVig; uniform float uKena; varying vec2 vUv;
    void main(){ vec4 c = texture2D(tDiffuse, vUv); float d = distance(vUv, vec2(0.5));
      c.rgb *= 1.0 - uVig * d * d * 1.6;
      c.rgb = mix(c.rgb, vec3(0.85, 0.05, 0.05), clamp(uKena * smoothstep(0.3, 0.8, d), 0.0, 0.45));
      gl_FragColor = c; }`,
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

// ------------------------------------------------------------------ status
const suara = new Suara();
suara.on = prog.suara; suara.musikOn = prog.musik;
const pelacak = new Pelacak($('pip'));
let R = null, world = null;
let kota = null, pasukan = null, mechas = [], perekam = null, pemutar = null;
let mode = 'muat';                 // menu | levels | vmenu | garasi | main | hasil | replay
let spec = null, idxLevel = -1, L = null, VS = null;
let tSim = 0, tGlobal = 0, tLalu = performance.now();
let skalaWaktu = 1, lambatSampai = 0, lambatSkala = 1, guncang = 0, kenaT = 0, runtuhLambatT = -99;
let kb = [new Penggerak(), new Penggerak()], otak = null, pamer = null;
let kotaPenting = [];
let ujiPose = false, ujiT = 0;
let latihan = null, kTerakhir = [null, null], tabCara = 'kamera', panduanKunci = '';
let toastT = 0, pesanT = 0, replayT = 0, replaySkala = 1;
const tombol = new Set();

function toast(msg, lama = 1.8) { const el = $('toast'); el.textContent = msg; el.classList.add('show'); toastT = lama; }
function kilat() { const f = $('flash'); f.style.transition = 'none'; f.style.opacity = 0.9; requestAnimationFrame(() => { f.style.transition = 'opacity .5s'; f.style.opacity = 0; }); }
function pesan(besar, kecil = '', lama = 2.2) {
  const el = $('hud-pesan');
  el.textContent = besar;
  if (kecil) { const s = document.createElement('span'); s.className = 'kecil'; s.textContent = kecil; el.appendChild(s); }
  pesanT = lama;
}
function teks(el, s) { if (typeof el === 'string') el = $(el); if (el._t !== s) { el._t = s; el.textContent = s; } }
function lebar(el, f) { if (typeof el === 'string') el = $(el); const w = (clamp(f, 0, 1) * 100).toFixed(1) + '%'; if (el._w !== w) { el._w = w; el.style.width = w; } }
function lambat(detik, skala) { if (lambatSampai <= 0 || skala <= lambatSkala) lambatSkala = skala; lambatSampai = Math.max(lambatSampai, detik); }

// ------------------------------------------------------------------ app: antarmuka yang dipakai modul lain
const app = {
  scene, fx, suara, env, R: null, world: null, info: new Map(),
  mode: 'menu', kota: null, pasukan: null,
  waktu: () => tSim,
  mechas: () => mechas,
  guncang(k) { guncang = Math.max(guncang, k); },
  mechaPegang(body) { return mechas.some(m => (m.pegang.L && m.pegang.L.body === body) || (m.pegang.R && m.pegang.R.body === body)); },
  lemparan(body, mecha, kuat) { pasukan?.catatLemparan(body, mecha, kuat); },
  sasaranLihat(m) {
    if (app.mode === 'versus') return m.lawan && !m.lawan.mati ? m.lawan.pusatDada() : null;
    if (!pasukan) return null;
    const mu = pasukan.terdekat(m.pusatDada(), 90);
    return mu ? pasukan.pusat(mu) : null;
  },
  sasaranHadap(m) {
    if (!pasukan) return null;
    const bos = pasukan.bos;
    if (bos && Math.hypot(bos.pos.x - m.pos.x, bos.pos.z - m.pos.z) < 45) return bos.pos;
    const mu = pasukan.terdekat(m.pusatDada(), 30);
    return mu ? mu.pos : null;
  },
  sasaranRoket(pos, vel, m) {
    if (app.mode === 'versus') {
      const L2 = m.lawan; if (!L2 || L2.mati) return null;
      const c = L2.pusatDada();
      return c.clone().sub(pos).normalize().dot(vel.clone().normalize()) > Math.cos(0.7) ? c : null;
    }
    return pasukan ? pasukan.dalamKerucut(pos, vel, 0.6, 80) : null;
  },
  efekPukul(p, kuat, jenis) {
    if (jenis === 'tangkis') { fx.kilau(p, 0xffffff, 10, 0.8); suara.main('tangkis'); return; }
    fx.percik(p, 0xffd27a, 6 + kuat * 10, 0.8 + kuat * 0.4);
    app.guncang(0.15 + kuat * 0.35);
    if (app.mode === 'versus') { suara.main(kuat > 0.6 ? 'pukulBesi' : 'pukul'); if (kuat > 0.75) lambat(0.12, 0.15); }
    else suara.main('puing');
  },
  // ledakan umum: tinju roket, lemparan, mobil meledak
  ledakan(p, rad, kuat, sumber, sebab = 'ledak') {
    fx.ledak(p, 0.8 + kuat * 0.5);
    fx.cincin(V(p.x, 0.3, p.z), rad * 1.6, 0xffb060, 0.5);
    suara.main(kuat > 1 ? 'ledakBesar' : 'ledak');
    app.guncang(0.4 + kuat * 0.4);
    pasukan?.ledakan(p, rad, kuat, sumber);
    kota?.ledak(p, rad * 0.7, kuat * 0.75, sebab);
    for (const m of mechas) {
      if (m === sumber || m.mati) continue;
      const h = m.jarakBadan(p);
      if (h.d < rad * 0.6) {
        const r = m.kena(10 * kuat, p, sebab, sumber);
        if (r === 'kena') m.dorongan(V(m.pos.x - p.x, 0, m.pos.z - p.z).normalize().multiplyScalar(6 * kuat));
      }
    }
  },
  meledakkanMobil(i, mecha) {
    const mb = kota?.mobil[i];
    if (!mb || mb.meledak) return;
    mb.meledak = true;
    const t = mb.body.translation();
    mb.g.children[0].material.color.multiplyScalar(0.22);
    app.ledakan(V(t.x, t.y + 1, t.z), 4, 0.7, mecha, 'mobil');
  },
  onMechaKena(m, dmg) { if (app.mode === 'kampanye') kenaT = Math.min(1, kenaT + 0.18 + dmg / 18); },
  onMechaTumbang(m) {
    if (!L || L.jenis === 'latihan') return;
    if (L.jenis === 'kampanye') { if (L.fase === 'main' || L.fase === 'jeda') kalah('MECHA TUMBANG'); }
    else if (L.fase === 'main') koVersus(mechas.indexOf(m));
  },
  onRuntuh() {
    if (!L || L.jenis !== 'kampanye') return;
    L.runtuh++;
    if (tGlobal - runtuhLambatT > 10 && L.fase === 'main') { runtuhLambatT = tGlobal; lambat(0.8, 0.35); }
  },
  onBosDatang(mu) {
    if (!L) return;
    L.bosMu = mu;
    suara.ganti('bos'); suara.main('bos');
    pesan(mu.def.nama, 'BOS DATANG!', 3);
    app.guncang(0.6);
  },
  onMusuhMati() { if (L) L.mati++; },
  onBosKalah(mu) {
    lambat(2.6, 0.22);
    pesan('BOS KALAH!', mu.def.nama + ' meledak!', 3);
    // pasukan panggilan bos ikut mati
    for (const e of pasukan.musuh) if (!e.mati && e !== mu) pasukan.matikan(e, mechas[0]);
    suara.ganti('tempur');
  },
  onPesan(t) { pesan(t, '', 2); },
  onTangkis(m, cara) { if (L) L.pantul = (L.pantul || 0) + 1; latihan?.tangkis(cara); toast(cara === 'perisai' ? 'PANTUL!' : 'TANGKIS!', 0.7); },
  onMusuhKena(mu, dmg, jenis) { latihan?.kena(mu, dmg, jenis); },
  onLemparKena() { toast('LEMPARAN JITU!', 0.9); },
};

// ------------------------------------------------------------------ dunia fisika & isi
function duniaBaru() {
  if (world) world.free();
  world = new R.World({ x: 0, y: -18, z: 0 });
  world.timestep = DT;
  try { world.numSolverIterations = 6; } catch (e) { /* versi lama */ }
  app.world = world;
  app.info.clear();
}

function buangKota() {
  if (!kota) return;
  kota.dispose();
  kota.grup.traverse(o => {
    if (o.isInstancedMesh) o.dispose();
    const ms = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
    for (const m of ms) { for (const k of ['map', 'emissiveMap']) if (m[k]) m[k].dispose(); m.dispose(); }
  });
  kota = null;
}

function bersihkan() {
  suara.diam();
  if (latihan) { latihan.buang(); latihan = null; }
  kTerakhir = [null, null];
  if (pemutar) { pemutar.selesai(); pemutar = null; }
  for (const m of mechas) m.dispose();
  mechas = [];
  if (pamer) { pamer.m.dispose(); pamer = null; }
  if (pasukan) { pasukan.dispose(); pasukan = null; }
  buangKota();
  app.kota = null; app.pasukan = null;
  perekam = null; otak = null; L = null;
  lambatSampai = 0; skalaWaktu = 1; guncang = 0; kenaT = 0;
  duniaBaru();
}

function siapkanDunia(sp, modeApp, rekam) {
  bersihkan();
  spec = sp;
  app.mode = modeApp;
  env.atur(sp.suasana);
  const s = SUASANA[sp.suasana];
  bloom.strength = s.bloom[0]; bloom.radius = s.bloom[1]; bloom.threshold = s.bloom[2];
  perekam = rekam ? new Perekam(25, 10) : null;
  kota = new Kota(app, sp);
  app.kota = kota;
  kotaPenting = kota.balok.filter(b => Math.hypot(b.pos.x, b.pos.z - 12) < 64).map(b => b.i);
  pasukan = new Pasukan(app);
  app.pasukan = pasukan;
  pasangRekamDunia();
  tSim = 0;
}

function integritasKota() {
  if (!kota || !kotaPenting.length) return 1;
  let n = 0;
  for (const i of kotaPenting) if (kota.balok[i].keadaan === 0) n++;
  return n / kotaPenting.length;
}

// ------------------------------------------------------------------ rekaman putar ulang: aktor & peristiwa
const FX_N = ['debu', 'debuBesar', 'puing', 'percik', 'ledak', 'serpihan', 'api1', 'jejak', 'kilau', 'energi', 'cincin', 'konfeti'];
const fxAsli = {}, suaraAsli = {};
const salin = a => (a && a.isVector3 ? a.clone() : a);
const rekamAktif = () => perekam && perekam.aktif && mode === 'main';
function pasangPeristiwa() {
  let dalam = 0;   // efek yang memanggil efek lain (ledak → percik) cukup direkam sekali
  for (const n of FX_N) {
    const f = fx[n].bind(fx); fxAsli[n] = f;
    fx[n] = (...a) => {
      if (dalam === 0 && rekamAktif()) perekam.peristiwa('fx.' + n, a.map(salin), n === 'debuBesar' || (n === 'ledak' && a[1] >= 1.2));
      dalam++;
      try { return f(...a); } finally { dalam--; }
    };
  }
  const BESAR = new Set(['runtuh', 'ledakBesar', 'ko', 'hentakBesar']);
  const m = suara.main.bind(suara); suaraAsli.main = m;
  suara.main = (nama) => { if (rekamAktif()) perekam.peristiwa('suara.main', [nama], BESAR.has(nama)); return m(nama); };
  for (const n of ['sinar', 'sinarBos']) {
    const f = suara[n].bind(suara); suaraAsli[n] = f;
    let lalu = false;
    suara[n] = (on) => { on = !!on; if (on !== lalu) { lalu = on; if (rekamAktif()) perekam.peristiwa('suara.' + n, [on]); } return f(on); };
  }
}
function jalankanPeristiwa(e) {
  const [ns, n] = e.nama.split('.');
  if (ns === 'fx') fxAsli[n]?.(...e.args.map(salin));
  else if (ns === 'suara') suaraAsli[n]?.(...e.args);
}
function rekamObj(o, opsi) { if (perekam) perekam.obj(o, opsi); }

function rekamMecha(m) {
  if (!perekam) return;
  const Rg = m.rangka;
  const sendi = [Rg.root, Rg.pinggul, Rg.perut, Rg.dada, Rg.kepala];
  for (const s of ['L', 'R']) sendi.push(Rg.bahu[s], Rg.siku[s], Rg.paha[s], Rg.lutut[s], Rg.telapak[s], Rg['lenganBawah' + s]);
  for (const o of sendi) perekam.obj(o, { awalTerlihat: true });
  perekam.obj(m.sinar);
  const a = perekam.obj(m.perisai);
  const tulis = a.tulis;
  a.tulis = (A, i, B, j, k) => { tulis(A, i, B, j, k); m.uPerisai.uA.value = clamp((m.perisai.scale.x - 0.4) / 0.6, 0, 1); m.uPerisai.uT.value = replayT; };
  const lepas = m.lepasRoket.bind(m);
  m.lepasRoket = (s) => { lepas(s); const r = m.roket[s]; if (r.mesh) rekamObj(r.mesh, { induk: scene }); };
}

function rekamMusuh(mu) {
  if (!perekam) return;
  perekam.obj(mu.root, { induk: scene });
  const set = new Set();
  mu.root.traverse(o => { if (o !== mu.root && !o.isMesh) set.add(o); });
  const kumpul = (v, d) => {
    if (!v || d > 3) return;
    if (v.isObject3D) { if (v !== mu.root) set.add(v); }
    else if (Array.isArray(v)) v.forEach(x => kumpul(x, d + 1));
    else if (typeof v === 'object' && !v.isMaterial && !v.isTexture) Object.values(v).forEach(x => kumpul(x, d + 1));
  };
  kumpul(mu.P, 0);
  for (const o of set) perekam.obj(o, { awalTerlihat: true });
}

function rekamBalok(i, hs) {
  const b = kota.balok[i], kt = kota;
  const m4 = new THREE.Matrix4(), mh = new THREE.Matrix4(), off = new THREE.Matrix4();
  const q = new THREE.Quaternion(), q2 = new THREE.Quaternion(), p = V(), s = V(CH * 0.997, FH * 0.997, CH * 0.997), satu = V(1, 1, 1);
  const tulisHias = (mat, vis) => {
    if (!hs) return;
    for (const h of hs) { h.mesh.matrix.multiplyMatrices(mat, off.makeTranslation(h.off.x, h.off.y, h.off.z)); h.mesh.matrixWorldNeedsUpdate = true; h.mesh.visible = vis; }
  };
  perekam.khusus(
    (buf, k) => {
      if (b.keadaan === 2) { buf[k] = 0; return; }
      const t = b.body.translation(), r = b.body.rotation();
      buf[k] = 1; buf[k + 1] = t.x; buf[k + 2] = t.y; buf[k + 3] = t.z; buf[k + 4] = r.x; buf[k + 5] = r.y; buf[k + 6] = r.z; buf[k + 7] = r.w;
    },
    (A, k, B, j, f) => {
      if (kota !== kt) return;
      if (A[k] < 0.5) { b.mesh.setMatrixAt(b.k, m4.makeScale(0, 0, 0)); b.mesh.instanceMatrix.needsUpdate = true; tulisHias(m4, false); return; }
      if (B[j] < 0.5) f = 0;
      p.set(A[k + 1] + (B[j + 1] - A[k + 1]) * f, A[k + 2] + (B[j + 2] - A[k + 2]) * f, A[k + 3] + (B[j + 3] - A[k + 3]) * f);
      q.set(A[k + 4], A[k + 5], A[k + 6], A[k + 7]).slerp(q2.set(B[j + 4], B[j + 5], B[j + 6], B[j + 7]), f);
      b.mesh.setMatrixAt(b.k, m4.compose(p, q, s)); b.mesh.instanceMatrix.needsUpdate = true;
      tulisHias(mh.compose(p, q, satu), true);
    },
    () => {
      if (kota !== kt) return;
      b.mesh.setMatrixAt(b.k, m4.compose(b.pos, q.identity(), s)); b.mesh.instanceMatrix.needsUpdate = true;
      tulisHias(mh.makeTranslation(b.pos.x, b.pos.y, b.pos.z), true);
    });
}

function rekamPohon(t) {
  const kt = kota;
  perekam.khusus(
    (buf, k) => { buf[k] = 1; buf[k + 1] = t.jatuh; },
    (A, k, B, j, f) => { if (kota !== kt) return; t.jatuh = A[k + 1] + (B[j + 1] - A[k + 1]) * f; kt.matriksHiasan(t); },
    () => { if (kota !== kt) return; t.jatuh = 0; kt.matriksHiasan(t); });
}

// pasang pembungkus pada kota & pasukan supaya benda yang baru bergerak/muncul ikut direkam
function pasangRekamDunia() {
  const hias = new Map();
  for (const h of kota.hiasan) { if (!hias.has(h.b)) hias.set(h.b, []); hias.get(h.b).push(h); }
  const kt = kota;
  const asliH = kt.hancurkan.bind(kt);
  kt.hancurkan = (i, imp, sebab) => { const ok = asliH(i, imp, sebab); if (ok && perekam) rekamBalok(i, hias.get(i)); return ok; };
  const asliR = kt.robohkan.bind(kt);
  kt.robohkan = (p, rad, arah) => {
    asliR(p, rad, arah);
    if (perekam) for (const t of kt.pohon) if (t.jatuh > 0 && !t.direkam) { t.direkam = true; rekamPohon(t); }
  };
  for (const mb of kt.mobil) rekamObj(mb.g, { awalTerlihat: true });
  const ps = pasukan;
  const sp = ps.spawn.bind(ps);
  ps.spawn = (...a) => { const mu = sp(...a); rekamMusuh(mu); return mu; };
  const tb = ps.tembak.bind(ps);
  ps.tembak = (...a) => { const p = tb(...a); rekamObj(p.mesh, { induk: scene }); return p; };
  const bb = ps.buatBangkai.bind(ps);
  ps.buatBangkai = (...a) => { const lama = new Set(ps.bangkai); bb(...a); for (const b of ps.bangkai) if (!lama.has(b)) rekamObj(b.mesh, { induk: scene }); };
}

// ------------------------------------------------------------------ kendali (kamera / keyboard / CPU / uji)
const KUNCI = [
  { kiri: 'KeyA', kanan: 'KeyD', maju: 'KeyW', mundur: 'KeyS', sinar: 'KeyL', perisai: 'KeyI', tinjuL: 'KeyJ', tinjuR: 'KeyK', roket: 'KeyU', ambil: 'KeyG' },
  { kiri: 'ArrowLeft', kanan: 'ArrowRight', maju: 'ArrowUp', mundur: 'ArrowDown', sinar: 'KeyV', perisai: 'KeyB', tinjuL: 'KeyN', tinjuR: 'KeyM', roket: 'KeyH', ambil: 'KeyY' },
];

function kendali(i, dt) {
  const m = mechas[i];
  const P = window.mecha.paksa;
  if (P && P[i]) return typeof P[i] === 'function' ? P[i](tSim, m) : P[i];
  if (app.mode === 'versus' && i === 1 && otak) { aturBidik(otak.p, m); return otak.update(dt); }
  const p = kb[i], K = KUNCI[i];
  aturBidik(p, m);
  p.mau.x = (tombol.has(K.kanan) ? 1 : 0) - (tombol.has(K.kiri) ? 1 : 0);
  p.mau.z = (tombol.has(K.maju) ? 1 : 0) - (tombol.has(K.mundur) ? 1 : 0);
  p.mau.sinar = tombol.has(K.sinar); p.mau.perisai = tombol.has(K.perisai);
  const kk = p.update(dt, m.pegang);
  const pk = (pelacak.aktif || ujiPose) ? pelacak.pemain[i].k : null;
  const kbBaru = tGlobal - (p.tTerakhir ?? -9) < 1.2 || p.mau.sinar || p.mau.perisai;
  if (pk && pk.ada && !kbBaru) {
    if (p.mau.x || p.mau.z) { pk.gerak.x = kk.gerak.x; pk.gerak.z = kk.gerak.z; }
    return pk;
  }
  return kk;
}

// selama hitung mundur: lengan boleh bergerak, tapi tidak berjalan / jurus
const GESTUR_MATI = { sinar: false, perisai: false, roketL: false, roketR: false, isiL: 0, isiR: 0 };
function kunci(k) {
  if (k.genggam) { k.genggam.L = false; k.genggam.R = false; }
  if (k.lepas) { k.lepas.L = false; k.lepas.R = false; }
  if (k.gestur) { k.gestur.roketL = false; k.gestur.roketR = false; }
  return Object.assign({}, k, { gerak: { x: 0, z: 0 }, gestur: GESTUR_MATI, genggam: { L: false, R: false }, lepas: { L: false, R: false } });
}

// bantu bidik untuk tinju keyboard/CPU: arah dari bahu ke sasaran terdekat (bingkai dada)
const _q = new THREE.Quaternion();
function aturBidik(p, m) {
  p.bidik.L = null; p.bidik.R = null;
  let tgt = null;
  // versus: bidik kepala (dada tertutup kuda-kuda lawan)
  if (app.mode === 'versus') { if (m.lawan && !m.lawan.mati) tgt = m.lawan.rangka.kepala.getWorldPosition(V()).add(V(0, 0.5, 0)); }
  else if (pasukan) {
    const mu = pasukan.terdekat(m.pusatDada(), 18);
    if (mu) { tgt = pasukan.pusat(mu); if (!mu.def.terbang) tgt.y += Math.min(mu.r * 0.8, 4); }
  }
  if (!tgt) return;
  m.rangka.dada.getWorldQuaternion(_q).invert();
  const d = m.def.d, jangkau = d.atas + d.bawah + d.kepalan + 8;
  for (const s of ['L', 'R']) {
    const v = tgt.clone().sub(m.rangka.bahu[s].getWorldPosition(V()));
    if (v.length() > jangkau) continue;
    const lok = v.normalize().applyQuaternion(_q);
    if (lok.z > 0.1) p.bidik[s] = lok;
  }
}

function roketSisi(m) { return m.roket.R.keadaan === 'siap' ? 'R' : 'L'; }

// ------------------------------------------------------------------ langkah simulasi
function langkah(dt) {
  world.timestep = dt;
  tSim += dt;
  const siap = L && L.fase === 'siap';
  for (let i = 0; i < mechas.length; i++) {
    let k = kendali(i, dt);
    kTerakhir[i] = k;
    if (siap) k = kunci(k);
    mechas[i].langkah(dt, k);
  }
  if (pasukan && app.mode === 'kampanye' && !siap) pasukan.update(dt);
  world.step();
  kota?.update(dt);
  if (pasukan?.sinarBos && !pasukan.sinarBos.direkam) { pasukan.sinarBos.direkam = true; rekamObj(pasukan.sinarBos); }
  perekam?.rekam(dt);
  if (L) (L.jenis === 'kampanye' ? updateKampanye : L.jenis === 'latihan' ? updateLatihan : updateVersus)(dt);
}

// ------------------------------------------------------------------ kampanye
const TITIK_DARAT = [V(0, 0, 72), V(-5, 0, 64), V(5, 0, 82), V(-56, 0, 36), V(56, 0, 36), V(-3, 0, 92), V(42, 0, 58), V(-42, 0, 58)];

function mulaiLevel(i) {
  idxLevel = i;
  const sp = LEVELS[i];
  siapkanDunia(sp, 'kampanye', true);
  const m = new Mecha(app, { jenis: prog.jenis, warna: prog.warna, pos: V(0, 0, 0), yaw: 0, tim: 0 });
  mechas = [m];
  rekamMecha(m);
  kb = [new Penggerak(), new Penggerak()];
  VS = null;
  L = { jenis: 'kampanye', fase: 'siap', t: 3.6, hitungLalu: 0, gel: 0, antre: [], bosMu: null, bosMuncul: false, bosBerikut: false,
    tMain: 0, mati: 0, runtuh: 0, pantul: 0, gelT: 0, kota: 1, kotaT: 0, tolongT: 0, tipsT: 16, alasan: '' };
  siapkanHud();
  suara.ganti('tempur');
  suara.hujan(SUASANA[sp.suasana].hujan > 0);
  mulaiKalibrasi();
  camPos.set(0, 16, -26); camLihat.set(0, 7, 14);
  mode = 'main';
  tampil('hud');
}

function mulaiKalibrasi() { if (pelacak.aktif) { pelacak.mulaiKalibrasi(); pelacak.pesan = 'Berdiri tegak, lengan di samping...'; } }
function selesaiKalibrasi() { if (pelacak.aktif) { pelacak.selesaiKalibrasi(); pelacak.pesan = ''; } }

function hitungMundur(dt) {
  L.t -= dt;
  const n = Math.ceil(L.t - 0.6);
  if (n !== L.hitungLalu) {
    L.hitungLalu = n;
    if (n > 0) suara.main('hitung');
    else { suara.main('hitungAkhir'); selesaiKalibrasi(); }
  }
  return L.t <= 0;
}

function antreGelombang(g) {
  let t = 0.4;
  for (const [jenis, n] of spec.gelombang[g]) for (let k = 0; k < n; k++) { L.antre.push({ t, jenis }); t += jenis === 'drone' ? 0.5 : 1.2; }
  L.gelT = 0;
  suara.main('gelombang');
}

function spawnMusuh(jenis) {
  let p;
  if (JENIS[jenis].terbang) p = V(acak(-35, 35), 24, acak(50, 85));
  else p = TITIK_DARAT[Math.floor(Math.random() * TITIK_DARAT.length)].clone().add(V(acak(-3, 3), 0, acak(-3, 3)));
  pasukan.spawn(jenis, p);
}

function spawnBos() {
  const p = V(0, 0, spec.bos === 'raja' ? 92 : 80);
  const hpKali = 1;
  pasukan.spawn(spec.bos, p, { hpKali });
  app.guncang(0.8);
  fx.debuBesar(p, 10);
}

function updateKampanye(dt) {
  const f = L.fase;
  if (f === 'siap') {
    if (hitungMundur(dt)) { L.fase = 'main'; antreGelombang(0); pesan('GELOMBANG 1', spec.nama); }
    return;
  }
  if (f === 'main' || f === 'jeda') {
    L.tMain += dt; L.gelT += dt;
    if (L.tipsT > 0) L.tipsT -= dt;
    if ((L.kotaT -= dt) <= 0) {
      L.kotaT = 0.25;
      L.kota = integritasKota();
      if (L.kota < KALAH_KOTA) { kalah('KOTA HANCUR'); return; }
    }
  }
  if (f === 'main') {
    if (L.antre.length) {
      for (const a of L.antre) a.t -= dt;
      const siap = L.antre.filter(a => a.t <= 0);
      L.antre = L.antre.filter(a => a.t > 0);
      for (const a of siap) spawnMusuh(a.jenis);
    }
    // musuh yang tersangkut jauh (di balik gedung / di luar jangkauan) melompat mendekati mecha
    if (L.gelT > 30 && (L.tolongT -= dt) <= 0) {
      L.tolongT = 3;
      const m = mechas[0];
      const lama = L.gelT > 50 && pasukan.hidup() <= 3;   // sisa sedikit tapi tak kunjung selesai: tarik semua yang jauh
      for (const mu of pasukan.musuh) {
        if (mu.mati || mu.def.bos || mu.dipegang || mu.dilempar) continue;
        const d = Math.hypot(mu.pos.x - m.pos.x, mu.pos.z - m.pos.z);
        const luar = mu.pos.x < ZONA.x0 - 6 || mu.pos.x > ZONA.x1 + 6 || mu.pos.z > ZONA.z1 + 20;
        // tak tersentuh lama (mis. terhalang gedung di antara mecha dan musuh)
        mu.utuhT = mu.hp === mu.hpLalu ? (mu.utuhT || 0) + 3 : 0; mu.hpLalu = mu.hp;
        mu.jauhT = d > (lama ? 10 : 32) || (luar && !mu.def.terbang) || (lama && mu.utuhT >= 15) ? (mu.jauhT || 0) + 3 : 0;
        if (mu.jauhT >= 12) {
          mu.jauhT = 0; mu.utuhT = 0;
          mu.pos.set(clamp(m.pos.x * 0.5 + acak(-5, 5), -7, 7), mu.def.terbang ? 14 : 0, clamp(m.pos.z + 20, 10, ZONA.z1 + 6));
          mu.root.position.copy(mu.pos);
          fx.debu(mu.pos.clone(), 10, 1.2);
        }
      }
    }
    const bosBelum = L.bosMu && !L.bosMu.selesai;
    if (!L.antre.length && pasukan.hidup() === 0 && !bosBelum) {
      if (L.gel < spec.gelombang.length - 1) { L.gel++; L.fase = 'jeda'; L.t = 2.6; perbaiki(0.15); pesan('GELOMBANG ' + (L.gel + 1), 'Bersiap! Mecha diperbaiki sedikit.'); }
      else if (spec.bos && !L.bosMuncul) { L.bosMuncul = true; L.bosBerikut = true; L.fase = 'jeda'; L.t = 3; perbaiki(0.3); pesan('AWAS!', 'Sesuatu yang besar mendekat...', 3); app.guncang(0.4); }
      else menang();
    }
  } else if (f === 'jeda') {
    if ((L.t -= dt) <= 0) {
      L.fase = 'main';
      if (L.bosBerikut) { L.bosBerikut = false; spawnBos(); } else antreGelombang(L.gel);
    }
  } else if (f === 'menang' || f === 'kalah') {
    if ((L.t -= dt) <= 0 && !L.selesai) { L.selesai = true; tampilHasil(); }
  }
}

// perbaikan di antara gelombang: nyawa bertambah sebagian
function perbaiki(f) {
  const m = mechas[0];
  if (!m || m.mati) return;
  m.hp = Math.min(m.hpMaks, m.hp + m.hpMaks * f);
  fx.kilau(m.pusatDada(), 0x7dff9a, 30, 1.4);
  suara.main('pasang');
}

function menang() {
  L.fase = 'menang'; L.t = 3.4;
  L.kota = integritasKota();
  L.bintang = 1 + (L.kota >= spec.bintang[0] ? 1 : 0) + (L.kota >= spec.bintang[1] ? 1 : 0);
  const k = String(idxLevel);
  prog.bintang[k] = Math.max(prog.bintang[k] || 0, L.bintang);
  prog.buka = Math.max(prog.buka, Math.min(LEVELS.length - 1, idxLevel + 1));
  simpanProg();
  lambat(1.4, 0.3);
  kb[0].menang();
  suara.main('menang'); suara.ganti('menu');
  fx.konfeti(mechas[0].pusatDada().add(V(0, 8, 4)), 260);
  pesan('KOTA SELAMAT!', `Kota utuh ${Math.round(L.kota * 100)}%`, 3);
}

function kalah(alasan) {
  if (L.fase === 'kalah' || L.fase === 'menang') return;
  L.fase = 'kalah'; L.t = 3.4; L.alasan = alasan;
  L.kota = integritasKota();
  suara.main('kalah'); suara.ganti('menu');
  lambat(1.2, 0.35);
  pesan(alasan, alasan === 'KOTA HANCUR' ? 'Terlalu banyak gedung yang runtuh.' : 'Mecha kehabisan tenaga.', 3);
}

// ------------------------------------------------------------------ latihan (boneka, langkah demi langkah)
function mulaiLatihan() {
  idxLevel = -1; VS = null;
  siapkanDunia(LATIHAN, 'kampanye', false);
  // boneka di depan-kanan layar supaya tidak tertutup badan mecha, masih dalam jangkauan tinju
  const BON = V(-5, 0, 5);
  const m = new Mecha(app, { jenis: prog.jenis, warna: prog.warna, pos: V(0, 0, 0), yaw: Math.atan2(BON.x, BON.z), tim: 0 });
  mechas = [m];
  kb = [new Penggerak(), new Penggerak()];
  const bon = pasukan.spawn('boneka', BON, { skala: 1.4 });
  bon.yaw = Math.atan2(-BON.x, -BON.z); bon.root.rotation.y = bon.yaw;
  const lepas = m.lepasRoket.bind(m);
  m.lepasRoket = (s) => { lepas(s); latihan?.roket(); };
  L = { jenis: 'latihan', fase: 'main', tMain: 0, mati: 0, runtuh: 0, pantul: 0, kota: 1, antre: [] };
  latihan = new Latihan({
    app, pelacak, scene, fx, suara, toast,
    kota: () => kota, mecha: () => mechas[0], boneka: () => bon, kendali: () => kTerakhir[0],
    kamera: () => pelacak.aktif || ujiPose,
    nyalakanKamera: () => aturKamera(true),
    aksi: (a) => {
      if (a === 'kampanye') { if (prog.buka === 0 && !prog.bintang[0]) mulaiLevel(0); else bukaLevels(); }
      else if (a === 'ulang') mulaiLatihan();
      else keMenu();
    },
    selesai: () => { prog.latihan = true; simpanProg(); labelMenu(); },
  });
  siapkanHud();
  suara.ganti('menu'); suara.hujan(false);
  camPos.set(0, 16, -26); camLihat.set(0, 7, 14);
  mode = 'main';
  tampil('hud');
  latihan.mulai();
}

function updateLatihan(dt) { L.tMain += dt; latihan?.update(dt); }

// ------------------------------------------------------------------ versus
function mulaiVersus(cpu) {
  VS = { cpu, skor: [0, 0], ronde: 0, pemenang: -1 };
  idxLevel = -1;
  siapkanDunia(ARENA, 'versus', true);
  rondeBaru();
  siapkanHud();
  suara.ganti('tempur');
  suara.hujan(false);
  mode = 'main';
  tampil('hud');
  if (!cpu && !pelacak.aktif) toast('Kamera mati: P1 pakai WASD + J/K, P2 pakai panah + N/M', 4);
}

function rondeBaru() {
  for (const m of mechas) m.dispose();
  mechas = [];
  perekam = new Perekam(25, 10);
  for (const mb of kota.mobil) rekamObj(mb.g, { awalTerlihat: true });
  for (const t of kota.pohon) t.direkam = t.jatuh > 0;
  const cpu = VS.cpu;
  let j1 = prog.jenis, w1 = prog.warna, j2 = prog.jenis, w2 = 0;
  if (cpu) {
    const lain = URUTAN_MODEL.filter(j => j !== j1);
    // MUDAH: lawan model paling ringan, SULIT: paling berat, SEDANG: acak
    const urut = [...lain].sort((a, b) => MODEL[a].hp - MODEL[b].hp);
    j2 = VS.jenisCPU || (VS.jenisCPU = cpu === 1 ? urut[0] : cpu === 3 ? urut[urut.length - 1] : lain[Math.floor(Math.random() * lain.length)]);
    w2 = w1 === 5 ? 0 : 5;
  } else { w1 = 1; w2 = 0; }
  const m1 = new Mecha(app, { jenis: j1, warna: w1, pos: V(10, 0, 0), yaw: -Math.PI / 2, tim: 0, nama: 'P1 ' + MODEL[j1].nama });
  const m2 = new Mecha(app, { jenis: j2, warna: w2, pos: V(-10, 0, 0), yaw: Math.PI / 2, tim: 1, nama: (cpu ? 'CPU ' : 'P2 ') + MODEL[j2].nama });
  m1.lawan = m2; m2.lawan = m1;
  mechas = [m1, m2];
  rekamMecha(m1); rekamMecha(m2);
  kb = [new Penggerak(), new Penggerak()];
  otak = cpu ? new OtakCPU(m2, cpu) : null;
  if (cpu) m2.pengali = [1, 0.55, 0.8, 1][cpu];
  VS.ronde++;
  L = { jenis: 'versus', fase: 'siap', t: 3.6, hitungLalu: 0, waktu: 60, tMain: 0 };
  mulaiKalibrasi();
  pesan('RONDE ' + VS.ronde, `${VS.skor[0]} - ${VS.skor[1]}`, 2);
  camPos.set(0, 11, -26); camLihat.set(0, 6.5, 2);
}

function updateVersus(dt) {
  const f = L.fase;
  if (f === 'siap') { if (hitungMundur(dt)) { L.fase = 'main'; pesan('MULAI!', '', 1); } return; }
  if (f === 'main') {
    L.tMain += dt;
    L.waktu -= dt;
    if (L.waktu <= 0) {
      L.waktu = 0;
      const [a, b] = mechas, ra = a.hp / a.hpMaks, rb = b.hp / b.hpMaks;
      const p = Math.abs(ra - rb) < 0.02 ? -1 : (ra > rb ? 0 : 1);
      akhirRonde(p, 'WAKTU HABIS');
    }
  } else if (f === 'ko') {
    if ((L.t -= dt) <= 0) {
      if (Math.max(...VS.skor) >= 2) { if (!L.selesai) { L.selesai = true; tampilHasil(); } }
      else rondeBaru();
    }
  }
}

function koVersus(kalahIdx) { akhirRonde(kalahIdx === 0 ? 1 : 0, 'KO!'); }

function akhirRonde(pemenang, judul) {
  if (L.fase !== 'main') return;
  L.fase = 'ko'; L.t = 3.6;
  if (pemenang >= 0) VS.skor[pemenang]++;
  VS.pemenang = pemenang;
  const nm = pemenang < 0 ? 'SERI' : mechas[pemenang].nama.split(' ')[0] + ' MENANG RONDE';
  pesan(judul, nm, 3);
  suara.main(judul === 'KO!' ? 'ko' : 'hitungAkhir');
  lambat(judul === 'KO!' ? 2.2 : 0.6, 0.25);
  if (pemenang >= 0) {
    if (pemenang === 0 || !otak) kb[pemenang].menang();
    fx.konfeti(mechas[pemenang].pusatDada().add(V(0, 6, 0)), 120);
  }
}

// ------------------------------------------------------------------ HUD
function siapkanHud() {
  const vs = app.mode === 'versus', lt = !!(L && L.jenis === 'latihan');
  $('hud-p2').classList.toggle('hidden', !vs);
  $('hud-kota').classList.toggle('hidden', vs || lt);
  $('hud-kiri').classList.toggle('hidden', lt);       // latihan: panel punya tombol sendiri (Enter/Esc/F tetap jalan)
  if (!lt) $('latihan').classList.add('hidden');
  $('hud-ronde').classList.toggle('hidden', !vs);
  $('hud-bos').classList.add('hidden');
  teks('hud-level', vs ? 'VERSUS' : lt ? 'LATIHAN' : `LEVEL ${idxLevel + 1}: ${spec.nama}`);
  teks('hud-gel', '');
  teks('hud-tips', vs || lt ? '' : tipsLevel());
  $('hud-pesan').textContent = '';
  teks('hud-hitung', '');
  bangunPanduan();
}

const tipsLevel = () => ((pelacak.aktif || ujiPose) ? spec.tips : (spec.tipsKb || spec.tips)) || '';

// ------------------------------------------------------------------ panduan kontrol saat main (pojok kiri, tombol P)
function kunciPanduan() {
  const kam = pelacak.aktif || ujiPose;
  const dua = app.mode === 'versus' && VS && !VS.cpu && !kam;
  return [kam, dua, !!(L && L.jenis === 'latihan'), prog.panduan].join();
}
function bangunPanduan() {
  const el = $('panduan');
  panduanKunci = kunciPanduan();
  const kam = pelacak.aktif || ujiPose, dua = app.mode === 'versus' && VS && !VS.cpu && !kam;
  el.classList.toggle('hidden', !prog.panduan || !!(L && L.jenis === 'latihan'));
  el.classList.toggle('kamera', !!kam);
  el.innerHTML = `<div class="pd-judul">${kam ? 'GERAK BADAN' : 'KEYBOARD'}<span>P = sembunyikan</span></div>`
    + (dua ? '<div class="pd-kolom"><span>P1</span><span>P2</span></div>' : '')
    + BARIS_PANDUAN.map(b => `<div class="pd-baris" data-id="${b.id}">`
      + `<div class="pd-ikon">${kam ? pikto(b.ikonMini || b.ikon, 'mini') : tombolHTML(b.p1, b.tahan)}</div>`
      + (dua ? `<div class="pd-ikon p2">${tombolHTML(b.p2, b.tahan)}</div>` : '')
      + `<div class="pd-ket"><b>${b.judul}</b><span class="pd-sub">${kam ? b.kamera : (b.ketKb || '')}</span></div>`
      + (b.id === 'roket' ? '<div class="pd-isi"><i></i></div>' : '') + '</div>').join('');
  el._baris = {};
  for (const r of el.querySelectorAll('.pd-baris')) el._baris[r.dataset.id] = { r, sub: r.querySelector('.pd-sub'), isi: r.querySelector('.pd-isi i'), aktif: false, siap: false };
}
function updatePanduan() {
  if (kunciPanduan() !== panduanKunci) bangunPanduan();
  const el = $('panduan');
  if (el.classList.contains('hidden') || !el._baris || !mechas.length) return;
  const m = mechas[0], k = kTerakhir[0], kam = pelacak.aktif || ujiPose;
  const g = k && k.gerak ? k.gerak : { x: 0, z: 0 };
  const pegang = !!(m.pegang.L || m.pegang.R);
  const roketSiap = m.roket.L.keadaan === 'siap' || m.roket.R.keadaan === 'siap';
  const aktif = {
    gerak: Math.abs(g.x) > 0.15 || Math.abs(g.z) > 0.15,
    tinju: (m.kecP.kL || 0) > 8 || (m.kecP.kR || 0) > 8,
    sinar: m.sinarAktif, perisai: m.perisaiAktif,
    roket: m.roket.L.keadaan === 'terbang' || m.roket.R.keadaan === 'terbang',
    angkat: pegang,
  };
  for (const id in el._baris) {
    const B = el._baris[id];
    if (B.aktif !== !!aktif[id]) { B.aktif = !!aktif[id]; B.r.classList.toggle('aktif', B.aktif); }
  }
  const R = el._baris.roket;
  if (R) {
    const isi = kam && k && k.gestur ? Math.max(k.gestur.isiL || 0, k.gestur.isiR || 0) : (roketSiap ? 1 : 0);
    lebar(R.isi, roketSiap ? isi : 0);
    if (R.siap !== roketSiap) { R.siap = roketSiap; R.r.classList.toggle('siap', roketSiap); }
  }
  const A = el._baris.angkat;
  if (A) teks(A.sub, pegang ? (kam ? 'buka tangan = LEMPAR' : 'tekan lagi = LEMPAR') : (kam ? 'kepalkan di dekat mobil' : ''));
  const G = el._baris.gerak;
  if (G && kam) teks(G.sub, aktif.gerak ? [g.x > 0.15 && 'KANAN', g.x < -0.15 && 'KIRI', g.z > 0.15 && 'MAJU', g.z < -0.15 && 'MUNDUR'].filter(Boolean).join(' + ') : 'geser badan, maju/mundur');
}
function gantiPanduan() {
  prog.panduan = !prog.panduan; simpanProg();
  bangunPanduan();
  toast(prog.panduan ? 'Panduan ditampilkan' : 'Panduan disembunyikan (tekan P untuk menampilkan)', 1.6);
}

function hudMecha(p, m) {
  teks(`hud-${p}-nama`, m.nama);
  lebar(`hud-${p}-hp`, m.hp / m.hpMaks);
  const bar = $(`hud-${p}-hp`).parentElement;
  const rendah = m.hp / m.hpMaks < 0.3;
  if (bar._r !== rendah) { bar._r = rendah; bar.classList.toggle('rendah', rendah); }
  lebar(`hud-${p}-en`, m.energi / 100);
  const siap = m.roket.L.keadaan === 'siap' || m.roket.R.keadaan === 'siap';
  const el = $(`hud-${p}-roket`);
  if (el._s !== siap) { el._s = siap; el.classList.toggle('isi', !siap); }
}

function hudUpdate() {
  if (!L || !mechas.length) return;
  hudMecha('p1', mechas[0]);
  if (L.jenis === 'versus') {
    hudMecha('p2', mechas[1]);
    teks('hud-ronde', `RONDE ${VS.ronde} · ${VS.skor[0]} - ${VS.skor[1]} · ${Math.ceil(L.waktu)}s`);
  } else if (L.jenis === 'latihan') {
    latihan?.tulis();
  } else {
    teks('hud-kota-n', Math.round(L.kota * 100) + '%');
    lebar('hud-kota-bar', L.kota);
    const n = pasukan.hidup() + L.antre.length;
    teks('hud-gel', L.fase === 'siap' ? '' : (L.bosMu && !L.bosMu.mati ? 'BOS!' : `GELOMBANG ${L.gel + 1}/${spec.gelombang.length}   MUSUH ${n}`));
    const bos = L.bosMu && !L.bosMu.mati ? L.bosMu : null;
    const hb = $('hud-bos');
    if (hb._v !== !!bos) { hb._v = !!bos; hb.classList.toggle('hidden', !bos); }
    if (bos) { teks('hud-bos-nama', bos.def.nama); lebar('hud-bos-hp', bos.hp / bos.hpMaks); }
    teks('hud-tips', L.tipsT > 0 ? tipsLevel() : '');
  }
  teks('hud-hitung', L.fase === 'siap' ? (L.t > 0.6 ? String(Math.ceil(L.t - 0.6)) : 'MULAI!') : '');
  updatePanduan();
}

// ------------------------------------------------------------------ hasil
function tampilHasil() {
  mode = 'hasil';
  if (perekam) perekam.aktif = false;
  suara.diam();
  const bt = $('hasil-bintang'), info = $('hasil-info');
  bt.innerHTML = '';
  if (L.jenis === 'kampanye') {
    const menangL = L.fase === 'menang';
    teks('hasil-judul', menangL ? (idxLevel === LEVELS.length - 1 ? 'KOTA SELAMAT! TAMAT!' : 'KOTA SELAMAT!') : L.alasan + '...');
    if (menangL) { for (let i = 0; i < 3; i++) { const b = document.createElement(i < L.bintang ? 'b' : 'span'); b.textContent = '★'; bt.appendChild(b); } suara.main('bintang'); }
    const mnt = Math.floor(L.tMain / 60), dtk = Math.floor(L.tMain % 60);
    info.textContent = `Musuh dihancurkan: ${L.mati}  ·  Kota utuh: ${Math.round(L.kota * 100)}%  ·  Waktu: ${mnt}:${String(dtk).padStart(2, '0')}`;
    if (menangL && L.bintang < 3) info.textContent += `  ·  Bintang berikutnya: kota ≥ ${Math.round(spec.bintang[L.bintang - 1] * 100)}%`;
    $('b-lanjut').classList.toggle('hidden', !(menangL && idxLevel < LEVELS.length - 1));
  } else {
    const p = VS.skor[0] > VS.skor[1] ? 0 : 1;
    const nm = p === 0 ? 'P1' : (VS.cpu ? 'CPU' : 'P2');
    teks('hasil-judul', nm + ' MENANG!');
    info.textContent = `Skor akhir ${VS.skor[0]} - ${VS.skor[1]}  ·  ${mechas[0].nama} vs ${mechas[1].nama}`;
    $('b-lanjut').classList.add('hidden');
    suara.main(p === 0 || !VS.cpu ? 'menang' : 'kalah');
  }
  tampil('hasil');
}

// ------------------------------------------------------------------ putar ulang
function mulaiReplay() {
  if (!perekam) { toast('Belum ada rekaman'); return; }
  const rek = perekam.potong();
  if (!rek || rek.durasi < 0.5) { toast('Belum ada rekaman'); return; }
  perekam.aktif = false;
  suara.diam();
  pemutar = new Pemutar(rek, scene, jalankanPeristiwa);
  pemutar.mulai();
  replayT = 0; replaySkala = 1;
  mode = 'replay';
  tampil('replay');
}
function selesaiReplay() {
  if (pemutar) { pemutar.selesai(); pemutar = null; }
  suara.diam();
  mode = 'hasil';
  tampil('hasil');
}

// ------------------------------------------------------------------ kamera
const camPos = V(0, 16, -26), camLihat = V(0, 7, 14);
let menuSudut = 0;
function terapkanKamera(dt) {
  camera.position.copy(camPos);
  if (guncang > 0) camera.position.add(V((Math.random() - 0.5) * guncang, (Math.random() - 0.5) * guncang, (Math.random() - 0.5) * guncang * 0.5));
  camera.lookAt(camLihat);
}
function kameraMain(dt) {
  const a = 1 - Math.exp(-dt * 3), b = 1 - Math.exp(-dt * 4);
  if (app.mode === 'kampanye') {
    const m = mechas[0];
    const ing = m.pos.clone().add(V(0, 13.5, -19));
    const lihat = m.pos.clone().add(V(0, 7.5, 16));
    const bos = L && L.bosMu && !L.bosMu.mati ? L.bosMu : null;
    if (bos) { lihat.lerp(pasukan.pusat(bos), 0.22); ing.y += 3; ing.z -= 5; }
    if (m.mati) { ing.set(m.pos.x + 14, 9, m.pos.z - 14); lihat.copy(m.pos).add(V(0, 3, 0)); }
    camPos.lerp(ing, a); camLihat.lerp(lihat, b);
  } else {
    const [m1, m2] = mechas;
    const mid = (m1.pos.x + m2.pos.x) / 2, jarak = Math.abs(m1.pos.x - m2.pos.x);
    const ing = V(mid * 0.6, 9 + jarak * 0.1, clamp(-20 - jarak * 0.35, -31, -21));
    const lihat = V(mid * 0.85, 6.2, 2);
    camPos.lerp(ing, a); camLihat.lerp(lihat, b);
  }
  terapkanKamera(dt);
}
function kameraMenu(dt, garasi) {
  menuSudut += dt * (garasi ? 0 : 0.07);
  if (garasi) { camPos.lerp(V(-9, 9.5, 27), 1 - Math.exp(-dt * 3)); camLihat.lerp(V(-2.6, 6.4, 0), 1 - Math.exp(-dt * 3)); }
  else {
    camPos.set(Math.sin(menuSudut) * 22, 13 + Math.sin(menuSudut * 0.7) * 2, Math.cos(menuSudut) * 22 + 4);
    camLihat.set(0, 8, 4);
  }
  terapkanKamera(dt);
}
function kameraHasil(dt) {
  menuSudut += dt * 0.18;
  const m = mechas[0];
  const c = m.pos.clone().add(V(0, 8, 0));
  camPos.lerp(V(c.x + Math.sin(menuSudut) * 28, 12, c.z + Math.cos(menuSudut) * 28), 1 - Math.exp(-dt * 2));
  camLihat.lerp(c, 1 - Math.exp(-dt * 3));
  terapkanKamera(dt);
}
function kameraReplay(dt) {
  const m = mechas[0];
  const p = m.rangka.root.position;
  const shot = Math.floor(replayT / 3.4) % 3, u = (replayT % 3.4) / 3.4;
  let ing, lihat;
  if (shot === 0) { ing = V(p.x - 9 + u * 4, 3.5, p.z - 10); lihat = V(p.x, 8, p.z + 6); }
  else if (shot === 1) { const s = -1 + u * 0.8; ing = V(p.x + Math.sin(s) * 24, 9, p.z + Math.cos(s) * 24); lihat = V(p.x, 7, p.z); }
  else { ing = V(p.x + 16 - u * 6, 16, p.z - 22); lihat = V(p.x, 6, p.z + 12); }
  if (app.mode === 'versus') { const q = mechas[1].rangka.root.position; lihat.lerp(V((p.x + q.x) / 2, 6, 0), 0.6); }
  camPos.copy(ing); camLihat.copy(lihat);
  terapkanKamera(dt);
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
  const nama = `mecha_${t.getFullYear()}${p(t.getMonth() + 1)}${p(t.getDate())}_${p(t.getHours())}${p(t.getMinutes())}${p(t.getSeconds())}.png`;
  cv.toBlob((b) => { if (!b) return; const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = nama; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); });
  kilat(); suara.main('foto'); toast('Foto disimpan: ' + nama);
  window.mecha.fotoTerakhir = nama;
}

// ------------------------------------------------------------------ menu, garasi, layar
const LAYAR = ['menu', 'levels', 'vmenu', 'garasi', 'cara', 'hud', 'hasil', 'replay'];
function tampil(nama) {
  for (const l of LAYAR) $(l).classList.toggle('hidden', l !== nama);
  $('pip').classList.toggle('hidden', !pelacak.aktif || nama === 'replay');
}

function bangunMenu() {
  siapkanDunia(MENU, 'menu', false);
  idxLevel = -1; VS = null;
  buatPamer();
}

function buatPamer() {
  if (pamer) pamer.m.dispose();
  const m = new Mecha(app, { jenis: prog.jenis, warna: prog.warna, pos: V(0, 0, 0), yaw: 0 });
  pamer = { m, p: new Penggerak(), t: 0, aksiT: 2 };
}

function updatePamer(dt) {
  if (!pamer) return;
  const { m, p } = pamer;
  pamer.t += dt;
  if ((pamer.aksiT -= dt) <= 0) {
    p.aksi.L = null; p.aksi.R = null; p.mau.perisai = false;
    const u = Math.random();
    if (u < 0.45) { p.tinju('L'); setTimeout(() => p.tinju('R'), 220); pamer.aksiT = 1.6; }
    else if (u < 0.7) { p.menang(); pamer.aksiT = 2.2; }
    else { p.mau.perisai = true; pamer.aksiT = 1.4; }
  }
  if (mode === 'garasi') m.yaw += dt * 0.45; else m.yaw += (0 - m.yaw) * Math.min(1, dt * 2);
  m.langkah(dt, p.update(dt, m.pegang));
}

function keMenu() {
  if (mode === 'replay') selesaiReplay();
  if (!kota || spec !== MENU || !pamer) bangunMenu();
  pamer.m.pos.set(0, 0, 0);
  mode = 'menu';
  suara.ganti('menu'); suara.hujan(false); suara.diam();
  ujiPose = false;
  tampil('menu');
}

function bukaLevels() {
  const el = $('daftar-level');
  el.innerHTML = '';
  LEVELS.forEach((lv, i) => {
    const d = document.createElement('div');
    const kunci = i > prog.buka;
    d.className = 'kartu-level' + (lv.bos ? ' bos' : '') + (kunci ? ' kunci' : '');
    const no = document.createElement('div'); no.className = 'no'; no.textContent = i + 1;
    const nm = document.createElement('div'); nm.className = 'nm'; nm.textContent = lv.nama;
    const sa = document.createElement('div'); sa.className = 'sa'; sa.textContent = SUASANA[lv.suasana].nama + (lv.bos ? '' : ` · ${lv.gelombang.length} gelombang`);
    const bt = document.createElement('div'); bt.className = 'bt';
    const n = prog.bintang[i] || 0;
    for (let k = 0; k < 3; k++) { const s = document.createElement(k < n ? 'b' : 'span'); s.textContent = '★'; bt.appendChild(s); }
    d.append(no, nm, sa, bt);
    if (!kunci) d.onclick = () => { suara.main('klik'); mulaiLevel(i); };
    el.appendChild(d);
  });
  mode = 'levels';
  tampil('levels');
}

function bukaGarasi() {
  mode = 'garasi';
  isiGarasi();
  tampil('garasi');
}

function isiGarasi() {
  const dm = $('daftar-model');
  dm.innerHTML = '';
  for (const j of URUTAN_MODEL) {
    const M = MODEL[j];
    const d = document.createElement('div');
    d.className = 'kartu-model' + (prog.jenis === j ? ' pilih' : '');
    const nm = document.createElement('div'); nm.className = 'nm'; nm.textContent = M.nama;
    const kt = document.createElement('div'); kt.className = 'kt'; kt.textContent = M.ket;
    const sb = document.createElement('div'); sb.className = 'statbar';
    for (const [lab, v] of [['NYAWA', M.hp / 140], ['KUAT', M.kuat / 1.35], ['LAJU', M.laju / 1.3], ['ENERGI', M.energi / 1.45]]) {
      const l = document.createElement('span'); l.textContent = lab;
      const s = document.createElement('div'); s.className = 's';
      const i = document.createElement('i'); i.style.width = Math.round(v * 100) + '%';
      s.appendChild(i); sb.append(l, s);
    }
    d.append(nm, kt, sb);
    d.onclick = () => { suara.main('klik'); prog.jenis = j; simpanProg(); buatPamer(); isiGarasi(); };
    dm.appendChild(d);
  }
  const dw = $('daftar-warna');
  dw.innerHTML = '';
  WARNA.forEach((w, i) => {
    const d = document.createElement('div');
    d.className = 'swatch' + (prog.warna === i ? ' pilih' : '');
    const hex = c => '#' + c.toString(16).padStart(6, '0');
    d.style.background = `linear-gradient(135deg, ${hex(w.utama)} 0 60%, ${hex(w.aksen)} 60% 70%, ${hex(w.utama)} 70%)`;
    const ii = document.createElement('i'); ii.style.background = hex(w.kedua);
    d.appendChild(ii);
    d.title = w.nama;
    d.onclick = () => { suara.main('klik'); prog.warna = i; simpanProg(); buatPamer(); isiGarasi(); };
    dw.appendChild(d);
  });
  teks('nama-warna', WARNA[prog.warna].nama);
}

function ulang() {
  if (mode === 'replay') selesaiReplay();
  if (L && L.jenis === 'latihan') mulaiLatihan();
  else if (VS) mulaiVersus(VS.cpu);
  else if (idxLevel >= 0) mulaiLevel(idxLevel);
}

// pilih kendali: kamera (gerak badan) atau keyboard. Mengembalikan true kalau kamera menyala.
async function aturKamera(nyala) {
  suara.start();
  const bK = $('b-kamera'), bB = $('b-keyboard');
  if (!nyala) {
    if (pelacak.aktif) pelacak.matikan();
  } else if (!pelacak.aktif) {
    bK.disabled = true; bB.disabled = true;
    try {
      await pelacak.nyalakan(msg => toast(msg, 4));
      toast('Kamera menyala! Berdiri 2-3 langkah dari kamera sampai kepala dan pinggang terlihat.', 3.5);
    } catch (e) {
      toast('Kamera gagal: ' + (e && e.message ? e.message : e) + '. Pakai keyboard dulu.', 4.5);
    }
    bK.disabled = false; bB.disabled = false;
  }
  labelMenu();
  tampil(mode === 'main' ? 'hud' : (LAYAR.includes(mode) ? mode : 'menu'));
  return pelacak.aktif;
}
function tombolKamera() { return aturKamera(!pelacak.aktif); }

function labelMenu() {
  const kam = pelacak.aktif;
  $('b-kamera').classList.toggle('on', kam);
  $('b-keyboard').classList.toggle('on', !kam);
  $('lencana-latihan').classList.toggle('hidden', !!prog.latihan);
  $('petunjuk-menu').innerHTML = kam
    ? '<b>Kamera menyala.</b> Berdiri 2-3 langkah dari kamera sampai kepala dan pinggang terlihat di kotak kanan bawah.'
    : (prog.latihan ? '<b>Keyboard:</b> WASD gerak, J/K tinju, L sinar, I perisai, U roket, G angkat. Semua gerakan ada di <b>CARA MAIN</b>.'
      : 'Baru pertama kali? Coba <b>LATIHAN</b> dulu, atau lihat semua gerakan di <b>CARA MAIN</b>.');
}

// ------------------------------------------------------------------ layar CARA MAIN (kartu bergambar)
function bukaCara() {
  if (pelacak.aktif) tabCara = 'kamera';
  isiCara();
  mode = 'cara';
  tampil('cara');
}
function isiCara() {
  $('tab-kamera').classList.toggle('on', tabCara === 'kamera');
  $('tab-keyboard').classList.toggle('on', tabCara === 'keyboard');
  $('kartu-cara').innerHTML = tabCara === 'kamera'
    ? KARTU_KAMERA.map(k => `<div class="kartu-cara">${pikto(k.ikon)}<div class="kc-judul">${k.judul}</div><div class="kc-teks">${k.teks}</div></div>`).join('')
    : KARTU_KEYBOARD.map(k => k.daftar
      ? `<div class="kartu-cara kb"><div class="kc-judul">${k.judul}</div><div class="kc-daftar">${k.daftar.map(([t, a]) => tombolHTML([t]) + `<span>${a}</span>`).join('')}</div></div>`
      : `<div class="kartu-cara kb"><div class="kc-tombol">${tombolHTML(k.p1, k.tahan)}</div>`
        + (k.p2 ? `<div class="kc-p2">P2 ${tombolHTML(k.p2)}</div>` : '')
        + `<div class="kc-judul">${k.judul}</div><div class="kc-teks">${k.teks}</div></div>`).join('');
  $('tujuan-cara').innerHTML = TUJUAN.map(([a, b]) => `<div><b>${a}</b> ${b}</div>`).join('');
}

function pasangTombol() {
  const klik = (id, f) => $(id).addEventListener('click', () => { suara.start(); suara.main('klik'); f(); });
  klik('b-kampanye', bukaLevels);
  klik('b-versus', () => { mode = 'vmenu'; tampil('vmenu'); });
  klik('b-garasi', bukaGarasi);
  klik('b-latihan', mulaiLatihan);
  klik('b-cara', bukaCara);
  klik('tab-kamera', () => { tabCara = 'kamera'; isiCara(); });
  klik('tab-keyboard', () => { tabCara = 'keyboard'; isiCara(); });
  klik('b-cara-latihan', mulaiLatihan);
  klik('b-cara-kembali', keMenu);
  klik('b-panduan', gantiPanduan);
  $('b-kamera').addEventListener('click', () => aturKamera(true));
  $('b-keyboard').addEventListener('click', () => { suara.main('klik'); aturKamera(false); });
  klik('b-suara', () => { prog.suara = !prog.suara; suara.setOn(prog.suara); suara.on = prog.suara; simpanProg(); labelSuara(); });
  klik('b-musik', () => { prog.musik = !prog.musik; suara.setMusik(prog.musik); suara.musikOn = prog.musik; simpanProg(); labelSuara(); });
  klik('b-levels-kembali', keMenu);
  klik('b-vmenu-kembali', keMenu);
  klik('b-v2', () => mulaiVersus(0));
  klik('b-cpu1', () => mulaiVersus(1));
  klik('b-cpu2', () => mulaiVersus(2));
  klik('b-cpu3', () => mulaiVersus(3));
  klik('b-garasi-selesai', keMenu);
  klik('b-ulang', ulang);
  klik('b-ulang2', ulang);
  klik('b-keluar', keMenu);
  klik('b-hasil-menu', keMenu);
  klik('b-lanjut', () => { if (idxLevel >= 0 && idxLevel < LEVELS.length - 1) mulaiLevel(idxLevel + 1); });
  klik('b-replay', mulaiReplay);
  klik('b-replay-selesai', selesaiReplay);
  $('b-foto').addEventListener('click', foto);
  $('b-foto2').addEventListener('click', foto);
  labelSuara();
  labelMenu();
}
function labelSuara() {
  $('b-suara').textContent = 'SUARA: ' + (prog.suara ? 'NYALA' : 'MATI');
  $('b-musik').textContent = 'MUSIK: ' + (prog.musik ? 'NYALA' : 'MATI');
}

addEventListener('keydown', (e) => {
  if (e.code.startsWith('Arrow') || e.code === 'Space') e.preventDefault();
  tombol.add(e.code);
  suara.start();
  if (e.repeat) return;
  if (mode === 'main' && L && mechas.length) {
    for (let i = 0; i < Math.min(2, mechas.length); i++) {
      if (i === 1 && (otak || app.mode !== 'versus')) continue;
      const K = KUNCI[i], p = kb[i], m = mechas[i];
      let aksi = true;
      if (e.code === K.tinjuL) p.tinju('L');
      else if (e.code === K.tinjuR) p.tinju('R');
      else if (e.code === K.roket) p.roket(roketSisi(m));
      else if (e.code === K.ambil) p.ambilLempar(m.pegang.R || !m.pegang.L ? 'R' : 'L');
      else if (e.code === K.sinar || e.code === K.perisai) { /* ditahan, dibaca di kendali() */ }
      else aksi = false;
      if (aksi) p.tTerakhir = tGlobal;
    }
  }
  if (e.code === 'KeyP' && mode === 'main') gantiPanduan();
  else if (e.code === 'KeyF' && mode !== 'muat') foto();
  else if (e.code === 'Escape' && mode !== 'menu' && mode !== 'muat') keMenu();
  else if (e.code === 'Enter' && (mode === 'main' || mode === 'hasil' || mode === 'replay')) ulang();
});
addEventListener('keyup', (e) => tombol.delete(e.code));
addEventListener('blur', () => tombol.clear());
addEventListener('pointerdown', () => suara.start(), { once: true });

// ------------------------------------------------------------------ loop utama
function frame() {
  requestAnimationFrame(frame);
  const now = performance.now();
  const dtN = Math.min(0.05, (now - tLalu) / 1000);
  tLalu = now;
  tGlobal += dtN;
  if (toastT > 0 && (toastT -= dtN) <= 0) $('toast').classList.remove('show');
  if (pesanT > 0 && (pesanT -= dtN) <= 0) $('hud-pesan').textContent = '';
  if (pelacak.aktif) pelacak.update(app.mode === 'versus' && VS && !VS.cpu ? 2 : 1);
  peringatanKamera();
  let fokus = V(0, 0, 10);
  let skalaFx = 1;

  if (mode === 'main' && mechas.length) {
    if (lambatSampai > 0) { lambatSampai -= dtN; skalaWaktu += (lambatSkala - skalaWaktu) * Math.min(1, dtN * 14); }
    else skalaWaktu += (1 - skalaWaktu) * Math.min(1, dtN * 3);
    // langkah berukuran sama (≤ DT) supaya gerak lambat tetap halus
    const dtS = dtN * skalaWaktu;
    const n = Math.max(1, Math.ceil(dtS / DT - 1e-6));
    for (let i = 0; i < n; i++) langkah(dtS / n);
    skalaFx = skalaWaktu;
    kameraMain(dtN);
    hudUpdate();
    const m = mechas[0];
    suara.servo(Math.min(10, ((m.kecP.kL || 0) + (m.kecP.kR || 0)) / 4));
    fokus = m.pos;
  } else if (mode === 'replay' && pemutar) {
    replaySkala += ((pemutar.besarDekat(replayT) ? 0.35 : 1) - replaySkala) * Math.min(1, dtN * 6);
    replayT += dtN * replaySkala;
    pemutar.frame(replayT);
    skalaFx = replaySkala;
    kameraReplay(dtN);
    teks('replay-t', `${replayT.toFixed(1)} / ${pemutar.durasi.toFixed(1)} s`);
    if (replayT > pemutar.durasi + 0.8) selesaiReplay();
    fokus = mechas[0].rangka.root.position;
  } else if (mode === 'hasil' && mechas.length) {
    kameraHasil(dtN);
    fokus = mechas[0].pos;
  } else if (mode === 'menu' || mode === 'levels' || mode === 'vmenu' || mode === 'garasi' || mode === 'cara') {
    updatePamer(dtN);
    kameraMenu(dtN, mode === 'garasi');
    fokus = V(0, 0, 4);
  }
  if (guncang > 0) guncang = Math.max(0, guncang - dtN * 2.2);
  if (kenaT > 0) kenaT = Math.max(0, kenaT - dtN * 1.6);
  akhir.uniforms.uKena.value = kenaT;
  fx.update(dtN * skalaFx);
  env.update(fokus, tGlobal, dtN * skalaFx, camera);
  composer.render();
}

// peringatan posisi badan terhadap kamera (di atas kotak kamera)
function peringatanKamera() {
  const per = (pelacak.aktif || ujiPose) && mode !== 'replay' && mode !== 'muat' ? pelacak.peringatan : [];
  const t = per.map(p => p.teks).join('\n');
  const el = $('peringatan');
  if (el._t === t) return;
  el._t = t; el.textContent = t;
  el.classList.toggle('hidden', !t);
  $('pip').classList.toggle('awas', !!t);
}

// petir di cuaca badai: guruh menyusul kilatan
env.onPetir = () => { setTimeout(() => suara.main('guruh'), 300 + Math.random() * 900); };

// ------------------------------------------------------------------ mulai
async function init() {
  loadingT.textContent = 'Memuat mesin fisika...';
  await RAPIER.init();
  R = RAPIER;
  app.R = R;
  duniaBaru();
  loadingT.textContent = 'Membangun kota...';
  pasangPeristiwa();
  resize();
  bangunMenu();
  pasangTombol();
  mode = 'menu';
  tampil('menu');
  frame();
  $('loading').classList.add('done');
}

// ------------------------------------------------------------------ API uji (dipakai pengujian otomatis lewat devtools)
window.mecha = {
  get mode() { return mode; }, get fase() { return L ? L.fase : null; }, get L() { return L; }, get VS() { return VS; },
  get mecha() { return mechas[0]; }, get mechas() { return mechas; }, get kota() { return kota; }, get pasukan() { return pasukan; },
  get perekam() { return perekam; }, get pemutar() { return pemutar; }, get skalaWaktu() { return skalaWaktu; },
  pelacak, app, prog, LEVELS, paksa: null, get kb() { return kb; }, get otak() { return otak; },
  level(i) { mulaiLevel(i); }, versus(cpu = 2) { mulaiVersus(cpu); }, menu() { keMenu(); }, garasi() { keMenu(); bukaGarasi(); },
  latihan() { mulaiLatihan(); }, get lt() { return latihan; }, cara() { keMenu(); bukaCara(); }, get kTerakhir() { return kTerakhir; },
  levels() { bukaLevels(); },
  hasil() { tampilHasil(); }, replay() { mulaiReplay(); }, selesaiReplay, foto, ulang, integritasKota,
  // jalankan simulasi secepatnya (tanpa menunggu frame); fn(t) dipanggil tiap langkah (mis. untuk pose sintetis)
  simulasi(detik, fn) {
    const n = Math.round(detik / DT);
    for (let i = 0; i < n; i++) { if (fn) fn(tSim, i); langkah(DT); fx.update(DT); if (mode !== 'main') break; }
    return this.status();
  },
  status() {
    const m = mechas[0];
    const r = { mode, fase: L?.fase, t: +tSim.toFixed(2), hp: m ? +m.hp.toFixed(1) : null, energi: m ? +m.energi.toFixed(1) : null };
    if (m) Object.assign(r, { x: +m.pos.x.toFixed(2), z: +m.pos.z.toFixed(2), sinar: m.sinarAktif, perisai: m.perisaiAktif, roket: m.roket.L.keadaan + '/' + m.roket.R.keadaan,
      pegang: (m.pegang.L ? m.pegang.L.jenis : '-') + '/' + (m.pegang.R ? m.pegang.R.jenis : '-'), pukulan: m.statistik.pukulan });
    if (L?.jenis === 'kampanye') Object.assign(r, { gel: L.gel, antre: L.antre.length, musuh: pasukan.hidup(), mati: L.mati, kota: +integritasKota().toFixed(3),
      bos: L.bosMu ? +L.bosMu.hp.toFixed(1) : null, rusak: kota.rusak, dinamis: kota.dinamis.size });
    if (L?.jenis === 'versus') Object.assign(r, { hp2: +mechas[1].hp.toFixed(1), skor: VS.skor.join('-'), ronde: VS.ronde, waktu: +L.waktu.toFixed(1) });
    return r;
  },
  // pose sintetis lewat jalur pelacak yang sama dengan kamera (orangSintetis + tanganSintetis)
  pose(o = {}, tg = {}, n = 1) {
    ujiPose = true;
    const daftar = Array.isArray(o) ? o : [o];
    const orang = daftar.map(x => orangSintetis(x));
    const tangan = [];
    orang.forEach((org, idx) => { const t = (Array.isArray(tg) ? tg[idx] : tg) || {}; for (const s of ['L', 'R']) if (t[s]) tangan.push(tanganSintetis(org, s, t[s])); });
    ujiT += 1 / 30;
    return pelacak.prosesMentah(orang, tangan, ujiT, n, 16 / 9);
  },
  kalibrasi(o = {}, n = 1) { pelacak.mulaiKalibrasi(); for (let i = 0; i < 6; i++) this.pose(Array.isArray(o) ? o : [o], {}, n); return pelacak.selesaiKalibrasi(); },
  tanpaPose() { ujiPose = false; for (const p of pelacak.pemain) { p.hilang = 99; p.kosong(); } },
  // untuk tangkapan layar saat rAF berhenti: posisikan kamera lalu render sekali
  render(pos, lihat) {
    if (pos) camPos.set(...pos);
    if (lihat) camLihat.set(...lihat);
    terapkanKamera(0);
    env.update(lihat ? V(...lihat) : V(0, 0, 10), tGlobal, 0, camera);
    composer.render();
    return true;
  },
};

init().catch((e) => { loadingT.textContent = 'Gagal memuat: ' + e.message + ' (butuh internet untuk three.js & Rapier)'; console.error(e); });
