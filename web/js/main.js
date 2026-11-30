// Retrolens SIHIR - tangan penyihir dengan three.js + MediaPipe.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import GUI from 'lil-gui';
import { Sparks } from './sparks.js';
import { makeTextures, SpellCircle } from './circles.js';
import { makeWorlds } from './worlds.js';
import { Portal } from './portal.js';
import { EnergyBall, explode, Shockwave, Rope } from './magic.js';
import { Tracker, demoScene } from './tracker.js';
import { Sfx } from './audio.js';

// ------------------------------------------------------------------ pengaturan (disimpan di browser)
const DEF = { partikel: 200000, bloom: 0.95, bloomRadius: 0.5, bloomBatas: 0.78, latar: 0.55, warna: '#ff8a1e',
              warnaTali: '#5fd0ff', aberasi: 1.0, lempar: 9, suara: true, bantuan: true };
const S = Object.assign({}, DEF, JSON.parse(localStorage.getItem('retro.sihir') || '{}'));
const save = () => localStorage.setItem('retro.sihir', JSON.stringify(S));

const $ = id => document.getElementById(id);
const canvas = $('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.75));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.0;

// ------------------------------------------------------------------ latar: video kamera (atau latar demo)
const video = document.createElement('video');
video.playsInline = true; video.muted = true;
const vtex = new THREE.VideoTexture(video);
vtex.colorSpace = THREE.SRGBColorSpace;
const bgUni = { tVideo: { value: vtex }, uCrop: { value: new THREE.Vector4(1, 1, 0, 0) }, uBright: { value: S.latar },
                uTint: { value: new THREE.Vector3(1, 1, 1) }, uHasVideo: { value: 0 }, uTime: { value: 0 } };
const bgScene = new THREE.Scene();
const bgCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
bgScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.ShaderMaterial({
  uniforms: bgUni, depthWrite: false,
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`,
  fragmentShader: `uniform sampler2D tVideo; uniform vec4 uCrop; uniform float uBright; uniform vec3 uTint; uniform float uHasVideo;
    uniform float uTime; varying vec2 vUv;
    void main(){
      vec2 uv = vec2(1.0 - vUv.x, vUv.y);                       // cermin (selfie)
      uv = (uv - 0.5) / uCrop.xy + 0.5;                          // "cover": potong supaya penuh
      vec3 c = uHasVideo > 0.5 ? texture2D(tVideo, uv).rgb
             : mix(vec3(0.05, 0.045, 0.06), vec3(0.16, 0.13, 0.12), vUv.y) + 0.02 * sin(vUv.x * 40.0 + uTime);
      float g = dot(c, vec3(0.299, 0.587, 0.114));
      c = mix(vec3(g), c, 0.7) * uBright * uTint;
      float v = distance(vUv, vec2(0.5)); c *= 1.0 - 0.55 * v * v;  // vinyet
      gl_FragColor = vec4(c, 1.0);
    }`,
})));

// ------------------------------------------------------------------ dunia efek
const scene = new THREE.Scene();
const windowScene = new THREE.Scene();   // jendela portal (digambar setelah bloom)
const camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100);
camera.position.set(0, 0, 10);
const VIEW_H = 2 * 10 * Math.tan(THREE.MathUtils.degToRad(22.5));
let VIEW_W = VIEW_H * 16 / 9;
const s2w = (u, v, z = 0) => new THREE.Vector3((u - 0.5) * VIEW_W, (0.5 - v) * VIEW_H, z);

makeTextures();
const sparks = new Sparks(scene, S.partikel);
const worlds = makeWorlds();

// ------------------------------------------------------------------ pasca-proses
const composer = new EffectComposer(renderer);
const bgPass = new RenderPass(bgScene, bgCam);
const fxPass = new RenderPass(scene, camera);
fxPass.clear = false;
const bloom = new UnrealBloomPass(new THREE.Vector2(1280, 720), S.bloom, S.bloomRadius, S.bloomBatas);
const finalPass = new ShaderPass({
  uniforms: { tDiffuse: { value: null }, uAberr: { value: 0 }, uFlash: { value: 0 }, uTime: { value: 0 } },
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
  fragmentShader: `uniform sampler2D tDiffuse; uniform float uAberr; uniform float uFlash; uniform float uTime; varying vec2 vUv;
    void main(){
      vec2 d = (vUv - 0.5) * uAberr;
      vec3 c = vec3(texture2D(tDiffuse, vUv + d).r, texture2D(tDiffuse, vUv).g, texture2D(tDiffuse, vUv - d).b);
      c += vec3(1.0, 0.8, 0.55) * uFlash;
      float n = fract(sin(dot(vUv * (uTime + 1.0), vec2(12.9898, 78.233))) * 43758.5453);
      c += (n - 0.5) * 0.025;                                   // butiran film tipis
      gl_FragColor = vec4(c, 1.0);
    }`,
});
composer.addPass(bgPass);
composer.addPass(fxPass);
const windowPass = new RenderPass(windowScene, camera);
windowPass.clear = false;
composer.addPass(bloom);
composer.addPass(windowPass);
composer.addPass(finalPass);
composer.addPass(new OutputPass());

// ------------------------------------------------------------------ status sihir
const sfx = new Sfx();
sfx.on = S.suara;
const tracker = new Tracker();
const color = new THREE.Color(S.warna);
const ropeColor = new THREE.Color(S.warnaTali);
const per = {};               // per tangan: { circle, ball, fistT, path, roll, rollVel, hist, whip, ... }
const shield = new SpellCircle(scene, { color: S.warna, speeds: [0.25, -0.45, 0.8], intensity: 1.5, glow: 0.3 });
const ropeTwo = new Rope(scene, 40, S.warnaTali);
let portals = [], balls = [], waves = [];
let worldIdx = 0;
let simTime = 0, timeScale = 1, timeTarget = 1, timeOwner = null, timeShown = 0;
let shake = 0, flash = 0, aberrKick = 0;
let demo = new URLSearchParams(location.search).has('demo');
let demoT = 0, demoSpeed = 1;
let shieldOn = false;
let lastFrame = performance.now(), fps = 60, frames = 0, fpsT = 0;
let toastT = 0;
const tmp = new THREE.Vector3(), tan = new THREE.Vector3(), sc = new THREE.Color();

function toast(msg, dur = 1.6) {
  const el = $('toast');
  el.textContent = msg;
  el.classList.add('show');
  toastT = performance.now() + dur * 1000;
}

function hand(id) {
  if (!per[id]) per[id] = { circle: new SpellCircle(scene, { color: S.warna }), ball: null, fistT: 0, path: [], pointT: -9,
                            roll: null, rollVel: 0, hist: [], whip: new Rope(scene, 30, S.warnaTali), noBall: false,
                            lastPose: null, crackT: 0, seen: 0 };
  return per[id];
}

function emitCircleSparks(circ, dt, rate, big = 1) {
  if (timeScale < 0.1 || circ.k < 0.05) return;
  const n = Math.floor(rate * dt * circ.k);
  for (let i = 0; i < n; i++) {
    const a = Math.random() * Math.PI * 2;
    circ.rim(a, tmp, tan, 0.95 + Math.random() * 0.05);
    const sp = (1.2 + Math.random() * 2.8) * big;
    const v = tan.clone().multiplyScalar(sp);
    const hot = Math.random();
    sc.copy(color).lerp(new THREE.Color(1, 0.95, 0.7), hot * hot * 0.7);
    sparks.emit(tmp, v, sc, 0.3 + Math.random() * 0.5, 0.6 + Math.random() * 0.8, 2.2, 3.5, 0.3, 0);
  }
}

// Lingkaran digambar telunjuk? (cakupan sudut hampir penuh, jari-jari cukup rata)
function detectCircle(path) {
  if (path.length < 14) return null;
  const cx = path.reduce((s, p) => s + p.x, 0) / path.length, cy = path.reduce((s, p) => s + p.y, 0) / path.length;
  const rs = path.map(p => Math.hypot(p.x - cx, p.y - cy));
  const R = rs.reduce((a, b) => a + b, 0) / rs.length;
  if (R < 0.07 * VIEW_H) return null;
  const sd = Math.sqrt(rs.reduce((s, r) => s + (r - R) ** 2, 0) / rs.length);
  if (sd / R > 0.24) return null;
  let sweep = 0;
  for (let i = 1; i < path.length; i++) {
    let d = Math.atan2(path[i].y - cy, path[i].x - cx) - Math.atan2(path[i - 1].y - cy, path[i - 1].x - cx);
    d = Math.atan2(Math.sin(d), Math.cos(d));
    sweep += d;
  }
  return Math.abs(sweep) > Math.PI * 1.75 ? { x: cx, y: cy, r: R } : null;
}

function openPortal(c) {
  if (portals.filter(p => p.state !== 'tutup').length >= 2) portals.find(p => p.state !== 'tutup').close();
  const rt = new THREE.WebGLRenderTarget(Math.max(2, Math.floor(innerWidth * 0.6)), Math.max(2, Math.floor(innerHeight * 0.6)),
                                         { type: THREE.HalfFloatType });
  rt.texture.colorSpace = THREE.LinearSRGBColorSpace;
  const p = new Portal(scene, worlds[worldIdx % worlds.length], rt, windowScene);
  worldIdx++;
  p.open(new THREE.Vector3(c.x, c.y, -0.2), c.r * 1.08);
  portals.push(p);
  sfx.play('portal');
  toast(`PORTAL: ${p.world.name}`);
  for (let i = 0; i < 2500; i++) {             // semburan pembuka
    const a = Math.random() * Math.PI * 2;
    tmp.set(c.x + Math.cos(a) * c.r, c.y + Math.sin(a) * c.r, 0);
    const v = new THREE.Vector3(Math.cos(a), Math.sin(a), (Math.random() - 0.5)).multiplyScalar(2 + Math.random() * 6);
    sc.setRGB(1, 0.5 + Math.random() * 0.4, 0.15);
    sparks.emit(tmp, v, sc, 0.5 + Math.random() * 0.8, 1, 2.2, 3, 0.4, 0);
  }
}

let booms = 0, frozen = false;
function boom(pos, power = 1) {
  booms++;
  explode(sparks, pos, color, power);
  waves.push(new Shockwave(scene, pos, color, power));
  shake = Math.max(shake, 0.35 * power);
  flash = Math.max(flash, 0.22 * power);
  aberrKick = Math.max(aberrKick, 0.02 * power);
  sfx.play('ledak');
}

// ------------------------------------------------------------------ logika mantra per frame
function spells(hands, dt, t) {
  const asp = VIEW_W / VIEW_H;
  const live = new Set(hands.map(h => h.id));
  // perisai: dua telapak terbuka berdekatan
  const opens = hands.filter(h => h.pose === 'open');
  let shieldNow = false;
  if (opens.length === 2) {
    const [a, b] = opens;
    const d = Math.hypot((a.palm.x - b.palm.x) * asp, a.palm.y - b.palm.y);
    shieldNow = d < 0.42;
  }
  if (shieldNow && !shieldOn) { sfx.play('perisai'); toast('PERISAI MANDALA'); }
  shieldOn = shieldNow;
  let humLevel = 0;

  for (const h of hands) {
    const st = hand(h.id);
    st.seen = t;
    const P = s2w(h.palm.x, h.palm.y);
    const sizeW = h.size * VIEW_H;
    st.hist.push({ t, p: P.clone() });
    while (st.hist.length && t - st.hist[0].t > 0.12) st.hist.shift();
    const v = st.hist.length > 1 ? P.clone().sub(st.hist[0].p).divideScalar(Math.max(1e-3, t - st.hist[0].t)) : new THREE.Vector3();

    // --- lingkaran sihir & sihir waktu (telapak terbuka)
    let spinExtra = 0, timeK = 0;
    if (h.pose === 'open') {
      if (st.roll !== null) {
        let d = h.roll - st.roll;
        d = Math.atan2(Math.sin(d), Math.cos(d));
        st.rollVel += (d / Math.max(dt, 1e-3) - st.rollVel) * Math.min(1, dt * 8);
        spinExtra = -d;
      }
      st.roll = h.roll;
      if (Math.abs(st.rollVel) > 1.0 && (timeOwner === null || timeOwner === h.id)) {
        timeOwner = h.id;
        timeTarget = THREE.MathUtils.clamp(1 + st.rollVel * 0.9, -3, 4);
        timeK = 1;
      } else if (timeOwner === h.id && Math.abs(st.rollVel) < 0.5) {
        timeOwner = null;
      }
      if (timeOwner === h.id) timeK = 1;
    } else {
      st.roll = null; st.rollVel = 0;
      if (timeOwner === h.id) timeOwner = null;
    }
    const circOn = h.pose === 'open' && !shieldOn;
    if (circOn && st.circle.k < 0.05 && !st.circle.active) sfx.play('buka');
    const nrm = new THREE.Vector3(h.normal.x, h.normal.y, h.normal.z).lerp(new THREE.Vector3(0, 0, 1), 0.35).normalize();
    st.circle.update(dt, circOn, P.clone().setZ(0.3), nrm, sizeW * 1.05, spinExtra, timeK);
    emitCircleSparks(st.circle, dt, 1300);
    humLevel += st.circle.k * 0.05;

    // --- bola energi (kepal), lempar (hentak), ledak (buka)
    const fist = h.pose === 'fist';
    if (fist) {
      st.fistT += dt;
      // kepal di dalam portal = tutup portal
      for (const p of portals) {
        if (p.state !== 'tutup' && P.distanceTo(p.group.position) < p.radius * 1.15) {
          p.close(); st.noBall = true; sfx.play('tutup'); toast('PORTAL DITUTUP');
        }
      }
      if (!st.ball && st.fistT > 0.25 && !st.noBall) {
        st.ball = new EnergyBall(scene, color);
        st.ball.radius = sizeW * 0.55;
        st.ball.pos.copy(P).setZ(0.6);
        balls.push(st.ball);
        sfx.play('isi');
      }
      if (st.ball && st.ball.state === 'isi') {
        st.ball.charge = Math.min(1, st.ball.charge + dt / 0.6);
        st.ball.pos.lerp(P.clone().setZ(0.6), Math.min(1, dt * 20));
        if (st.ball.charge > 0.5 && v.length() > S.lempar) {
          st.ball.state = 'terbang';
          st.ball.vel.copy(v).clampLength(0, 16).add(new THREE.Vector3(0, 0, -3));
          st.ball.age = 0;
          st.ball = null;
          st.noBall = true;               // bola berikutnya setelah kepalan dibuka dulu
          sfx.play('lempar');
          toast('LEMPAR!', 0.8);
        }
      }
    } else {
      st.fistT = 0;
      st.noBall = false;
      if (st.ball && st.ball.state === 'isi') {      // dibuka tanpa dilempar = meledak di tempat
        if (st.ball.charge > 0.5) boom(st.ball.pos.clone(), 0.8 + 0.4 * st.ball.charge);
        st.ball.state = 'habis';
        st.ball = null;
      }
    }

    // --- portal: telunjuk menggambar lingkaran
    if (h.pose === 'point') {
      const tip = s2w(h.tip.x, h.tip.y, 0.2);
      st.path.push({ x: tip.x, y: tip.y, t });
      st.pointT = t;
      while (st.path.length && t - st.path[0].t > 2.2) st.path.shift();
      if (timeScale > 0.1) {
        for (let i = 0; i < 40; i++) {
          sc.copy(color).lerp(new THREE.Color(1, 1, 0.8), 0.4);
          sparks.emit(tip, new THREE.Vector3((Math.random() - 0.5) * 1.5, (Math.random() - 0.5) * 1.5, 0), sc,
            0.5 + Math.random() * 0.4, 0.7, 1.0, 1.5, 0.2, 0);
        }
      }
      const c = detectCircle(st.path);
      if (c) { openPortal(c); st.path = []; }
    } else if (t - st.pointT > 0.3) st.path = [];

    // --- cambuk: cubit satu tangan
    const pinchers = hands.filter(x => x.pose === 'pinch');
    const whipOn = h.pose === 'pinch' && pinchers.length === 1;
    const pp = s2w(h.pinchPt.x, h.pinchPt.y, 0.4);
    st.whip.update(dt, simTime, pp, null, VIEW_H * 0.42, 0.06, sparks, ropeColor, whipOn);
    if (whipOn && st.whip.tipSpeed > 26 && t - st.crackT > 0.35) {
      st.crackT = t;
      sfx.play('cambuk');
      const tip = st.whip.tip().clone();
      for (let i = 0; i < 700; i++) {
        tmp.set(Math.random() - 0.5, Math.random() - 0.5, Math.random() - 0.5).normalize().multiplyScalar(2 + Math.random() * 6);
        sparks.emit(tip, tmp, ropeColor, 0.3 + Math.random() * 0.4, 1, 2, 1, 0.5, 0);
      }
      waves.push(new Shockwave(scene, tip, ropeColor, 0.25));
      aberrKick = Math.max(aberrKick, 0.008);
    }
    st.lastPose = h.pose;
  }

  // tali cahaya di antara dua cubitan
  const pinchers = hands.filter(x => x.pose === 'pinch');
  if (pinchers.length >= 2) {
    const a = s2w(pinchers[0].pinchPt.x, pinchers[0].pinchPt.y, 0.4);
    const b = s2w(pinchers[1].pinchPt.x, pinchers[1].pinchPt.y, 0.4);
    if (!ropeTwo.alive) toast('TALI CAHAYA', 1);
    ropeTwo.update(dt, simTime, a, b, a.distanceTo(b) * 1.12 + 0.3, 0.09, sparks, ropeColor, true);
  } else ropeTwo.update(dt, simTime, new THREE.Vector3(), null, 1, 0.09, sparks, ropeColor, false);

  // perisai
  if (shieldOn) {
    const [a, b] = opens;
    const mid = s2w((a.palm.x + b.palm.x) / 2, (a.palm.y + b.palm.y) / 2, 0.5);
    shield.update(dt, true, mid, new THREE.Vector3(0, 0, 1), Math.max(a.size, b.size) * VIEW_H * 1.55, 0, 0);
  } else shield.update(dt, false, tmp, new THREE.Vector3(0, 0, 1), 1);
  emitCircleSparks(shield, dt, 3000, 1.4);
  humLevel += shield.k * 0.08;

  // tangan yang hilang: tutup lingkarannya, bola yang dipegang meledak kecil
  for (const id of Object.keys(per)) {
    if (live.has(+id)) continue;
    const st = per[id];
    st.circle.update(dt, false, tmp, new THREE.Vector3(0, 0, 1), 1);
    st.whip.update(dt, simTime, tmp, null, 1, 0.06, sparks, ropeColor, false);
    if (st.ball && st.ball.state === 'isi') { st.ball.state = 'habis'; st.ball = null; }
    if (timeOwner === +id) timeOwner = null;
    if (t - st.seen > 3 && st.circle.k < 0.01) {
      scene.remove(st.circle.group); st.whip.dispose(scene); delete per[id];
    }
  }
  if (timeOwner === null) timeTarget = 1;
  return humLevel;
}

// ------------------------------------------------------------------ ukuran layar
function resize() {
  const w = innerWidth, h = innerHeight;
  renderer.setSize(w, h, false);
  composer.setSize(w, h);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
  VIEW_W = VIEW_H * camera.aspect;
  if (video.videoWidth) {
    tracker.setCrop(video.videoWidth, video.videoHeight, w, h);
    const s = Math.max(w / video.videoWidth, h / video.videoHeight);
    bgUni.uCrop.value.set(video.videoWidth * s / w, video.videoHeight * s / h, 0, 0);
  }
}
addEventListener('resize', resize);

// ------------------------------------------------------------------ kamera
async function listCameras() {
  const sel = $('cam');
  const devs = (await navigator.mediaDevices.enumerateDevices()).filter(d => d.kind === 'videoinput');
  sel.innerHTML = '';
  devs.forEach((d, i) => {
    const o = document.createElement('option');
    o.value = d.deviceId;
    o.textContent = d.label || `Kamera ${i + 1}`;
    sel.appendChild(o);
  });
  const saved = localStorage.getItem('retro.cam');
  if (saved && devs.some(d => d.deviceId === saved)) sel.value = saved;
}

async function startCamera(deviceId) {
  if (video.srcObject) video.srcObject.getTracks().forEach(t => t.stop());
  const constraints = { video: { width: { ideal: 1280 }, height: { ideal: 720 }, ...(deviceId ? { deviceId: { exact: deviceId } } : {}) } };
  const stream = await navigator.mediaDevices.getUserMedia(constraints);
  video.srcObject = stream;
  await video.play();
  bgUni.uHasVideo.value = 1;
  const id = stream.getVideoTracks()[0].getSettings().deviceId;
  if (id) localStorage.setItem('retro.cam', id);
  await listCameras();
  if (id) $('cam').value = id;
  resize();
}

$('cam').addEventListener('change', e => startCamera(e.target.value).catch(err => toast('Kamera gagal: ' + err.message, 3)));

// ------------------------------------------------------------------ foto, rekam, presentasi, panel, demo
let wantPhoto = false, recorder = null, recStart = 0, chunks = [];
const stamp = () => new Date().toISOString().replace(/[-:]/g, '').replace('T', '_').slice(0, 15);
function download(blob, name) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 4000);
}
function takePhoto() { wantPhoto = true; }
function toggleRecord() {
  if (recorder) { recorder.stop(); return; }
  sfx.start();
  const tracks = [...canvas.captureStream(30).getVideoTracks(), ...(sfx.stream ? sfx.stream.stream.getAudioTracks() : [])];
  const types = ['video/webm;codecs=vp9,opus', 'video/webm;codecs=vp8,opus', 'video/webm', 'video/mp4'];
  const mimeType = types.find(t => window.MediaRecorder && MediaRecorder.isTypeSupported(t)) || '';
  recorder = new MediaRecorder(new MediaStream(tracks), { mimeType, videoBitsPerSecond: 12e6 });
  chunks = [];
  recorder.ondataavailable = e => e.data.size && chunks.push(e.data);
  recorder.onstop = () => {
    download(new Blob(chunks, { type: recorder.mimeType }), `sihir_${stamp()}.${recorder.mimeType.includes('mp4') ? 'mp4' : 'webm'}`);
    recorder = null;
    $('rec').classList.add('hidden');
    $('btn-rekam').classList.remove('on');
    toast('Video tersimpan ke folder Unduhan');
  };
  recorder.start(500);
  recStart = performance.now();
  $('rec').classList.remove('hidden');
  $('btn-rekam').classList.add('on');
}
function togglePres() {
  document.body.classList.toggle('pres');
  if (document.body.classList.contains('pres')) document.documentElement.requestFullscreen?.().catch(() => {});
  else if (document.fullscreenElement) document.exitFullscreen();
}
function setDemo(on) {
  demo = on;
  $('btn-demo').classList.toggle('on', on);
  if (on) { demoT = 0; toast('DEMO: tangan sintetis memainkan semua mantra'); }
}

const gui = new GUI({ title: 'Pengaturan SIHIR' });
gui.add(S, 'partikel', { '100 ribu': 100000, '200 ribu': 200000, '300 ribu': 300000, '400 ribu': 400000 }).name('Jumlah percikan')
  .onChange(v => { sparks.build(+v); save(); });
gui.add(S, 'bloom', 0, 3, 0.05).name('Pendar (bloom)').onChange(v => { bloom.strength = v; save(); });
gui.add(S, 'bloomRadius', 0, 1, 0.01).name('Lebar pendar').onChange(v => { bloom.radius = v; save(); });
gui.add(S, 'bloomBatas', 0, 1.5, 0.01).name('Batas pendar').onChange(v => { bloom.threshold = v; save(); });
gui.add(S, 'latar', 0.1, 1.2, 0.01).name('Terang kamera').onChange(v => { bgUni.uBright.value = v; save(); });
gui.addColor(S, 'warna').name('Warna sihir').onChange(v => { color.set(v); shield.setColor(v);
  Object.values(per).forEach(p => p.circle.setColor(v)); save(); });
gui.addColor(S, 'warnaTali').name('Warna tali').onChange(v => { ropeColor.set(v); ropeTwo.uni.uColor.value.set(v);
  Object.values(per).forEach(p => p.whip.uni.uColor.value.set(v)); save(); });
gui.add(S, 'aberasi', 0, 3, 0.05).name('Aberasi warna').onChange(save);
gui.add(S, 'lempar', 4, 20, 0.5).name('Kecepatan lempar').onChange(save);
gui.add(S, 'suara').name('Suara').onChange(v => { sfx.on = v; save(); });
gui.add(S, 'bantuan').name('Tampilkan bantuan').onChange(v => { $('help').classList.toggle('hidden', !v); save(); });
gui.add({ reset: () => { localStorage.removeItem('retro.sihir'); location.reload(); } }, 'reset').name('Kembalikan bawaan');
gui.hide();
$('help').classList.toggle('hidden', !S.bantuan);

$('btn-foto').onclick = takePhoto;
$('btn-rekam').onclick = toggleRecord;
$('btn-pres').onclick = togglePres;
$('btn-panel').onclick = () => (gui._hidden ? gui.show() : gui.hide());
$('btn-demo').onclick = () => setDemo(!demo);
addEventListener('pointerdown', () => sfx.start(), { once: true });
addEventListener('keydown', e => {
  sfx.start();
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT') return;
  const k = e.key.toLowerCase();
  if (k === 'f') takePhoto();
  else if (k === 'r') toggleRecord();
  else if (k === 'p') togglePres();
  else if (k === 'g') (gui._hidden ? gui.show() : gui.hide());
  else if (k === 'd') setDemo(!demo);
  else if (k === 'h') { S.bantuan = !S.bantuan; $('help').classList.toggle('hidden', !S.bantuan); save(); }
  else if (k === 'escape' && document.body.classList.contains('pres')) togglePres();
});

// ------------------------------------------------------------------ loop utama
function frame(now) {
  requestAnimationFrame(frame);
  const dt = frozen ? 0 : Math.min(0.05, (now - lastFrame) / 1000);
  lastFrame = now;
  const t = now / 1000;
  frames++; fpsT += dt;
  if (fpsT > 0.5) { fps = frames / fpsT; frames = 0; fpsT = 0; }

  // tangan
  const asp = VIEW_W / VIEW_H;
  let hands;
  if (demo) {
    demoT += dt * demoSpeed;
    hands = tracker.ingest(demoScene(demoT, asp), t, asp);
  } else {
    hands = tracker.detect(video, now, asp);
  }

  // waktu sihir: semua percikan & dunia portal mengikuti simTime (bisa mundur)
  timeScale += (timeTarget - timeScale) * Math.min(1, dt * 4);
  simTime += dt * timeScale;
  sparks.time = simTime;
  const hum = spells(hands, dt, t);
  if (Math.abs(timeScale - 1) > 0.35) {
    if (t - timeShown > 0.6) {
      toast(timeScale < 0 ? `◀◀ WAKTU MUNDUR x${(-timeScale).toFixed(1)}` : timeScale < 0.65 ? `WAKTU MELAMBAT x${timeScale.toFixed(1)}`
            : `▶▶ WAKTU MAJU x${timeScale.toFixed(1)}`, 0.7);
      if (t - timeShown > 2) sfx.play('waktu');
      timeShown = t;
    }
  }
  const tint = timeScale < 0 ? [0.75, 0.9, 1.35] : timeScale > 1.5 ? [1.2, 1.0, 0.8] : [1, 1, 1];
  bgUni.uTint.value.lerp(new THREE.Vector3(...tint), Math.min(1, dt * 3));
  bgUni.uTime.value = t;

  // bola terbang, gelombang kejut, portal
  for (const b of balls) {
    b.update(dt, simTime, sparks, color, camera);
    if (b.state === 'terbang' && (b.age > 0.9 || Math.abs(b.pos.x) > VIEW_W * 0.42 || Math.abs(b.pos.y) > VIEW_H * 0.4)) {
      boom(b.pos.clone(), 1.3);
      b.state = 'habis';
    }
  }
  balls = balls.filter(b => { if (b.state === 'habis') { b.dispose(scene); return false; } return true; });
  waves = waves.filter(w => { const a = w.update(dt); if (!a) w.dispose(scene); return a; });
  for (const p of portals) {
    p.update(dt, simTime, timeScale > 0.1 ? sparks : { emit() {} }, sc);
    const sx = p.group.position.x / VIEW_W, sy = p.group.position.y / VIEW_H;
    p.renderWorld(renderer, simTime, { x: sx * 2, y: sy * 2 });
  }
  portals = portals.filter(p => { if (p.done) { p.rt.dispose(); p.dispose(scene); return false; } return true; });

  sparks.update(simTime, renderer.domElement.width, renderer.domElement.height);
  sfx.setLevels(0.03 + hum * 1.5 + portals.length * 0.08 + ropeTwo.k * 0.05, hum);

  // guncangan kamera, kilat, aberasi
  shake *= Math.pow(0.02, dt);
  flash *= Math.pow(0.005, dt);
  aberrKick *= Math.pow(0.02, dt);
  camera.position.set((Math.random() - 0.5) * shake, (Math.random() - 0.5) * shake, 10);
  finalPass.uniforms.uAberr.value = (0.0025 + aberrKick) * S.aberasi;
  finalPass.uniforms.uFlash.value = flash;
  finalPass.uniforms.uTime.value = t % 100;

  composer.render();
  if (wantPhoto) {
    wantPhoto = false;
    canvas.toBlob(b => { download(b, `sihir_${stamp()}.png`); toast('Foto tersimpan ke folder Unduhan'); }, 'image/png');
  }
  if (recorder) {
    const s = Math.floor((now - recStart) / 1000);
    $('rec-t').textContent = `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
  }
  if (toastT && now > toastT) { $('toast').classList.remove('show'); toastT = 0; }
  $('status').textContent = `${demo ? 'DEMO' : 'KAMERA'} | ${fps.toFixed(0)} fps | tangan ${hands.length}` +
    (hands.length ? ' | ' + hands.map(h => h.pose).join(', ') : '') +
    (Math.abs(timeScale - 1) > 0.05 ? ` | waktu x${timeScale.toFixed(1)}` : '');
}

// ------------------------------------------------------------------ mulai
window.retro = {
  seek(t) { demoT = t; }, speed(v) { demoSpeed = v; }, setDemo,
  boom(x = 0, y = 0) { boom(new THREE.Vector3(x, y, 0), 1.2); },
  freeze(v = true) { frozen = v; },
  bloom(v) { bloom.strength = v; },
  state: () => ({ demo, demoT, timeScale, booms, sparkHead: sparks.head, portals: portals.length, balls: balls.length, shield: shieldOn,
                  hands: tracker.hands.map(h => h.pose), fps }),
};

(async () => {
  resize();
  requestAnimationFrame(frame);
  const msg = m => { $('loading-t').textContent = m; };
  if (demo) { setDemo(true); $('loading').classList.add('done'); }
  try {
    await tracker.init(msg);
  } catch (e) {
    console.error(e);
    msg('Gagal memuat pelacak tangan (butuh internet untuk pertama kali). Masuk mode DEMO...');
    setTimeout(() => { $('loading').classList.add('done'); setDemo(true); }, 1500);
    return;
  }
  if (demo) return;
  msg('Mengizinkan kamera...');
  try {
    await startCamera(localStorage.getItem('retro.cam') || undefined);
  } catch (e) {
    try { await startCamera(); } catch (e2) {
      msg('Kamera tidak bisa dibuka (' + e2.message + '). Masuk mode DEMO...');
      setTimeout(() => { $('loading').classList.add('done'); setDemo(true); }, 1800);
      return;
    }
  }
  $('loading').classList.add('done');
  toast('Angkat telapak tanganmu...', 2.5);
})();
