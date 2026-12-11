// Kota mainan MECHA RAKSASA: langit + suasana (siang/senja/malam/badai), jalan, gedung yang bisa runtuh, mobil, pohon, lampu.
// Gedung tersusun dari balok. Balok utuh = fixed (murah). Kena pukulan/ledakan = dinamis, balok di atasnya ikut runtuh.
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
export function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

function kanvasTex(w, h, f, srgb = true) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  f(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

export const CH = 2.8, FH = 2.4;                 // ukuran balok gedung (lebar/dalam, tinggi lantai)
export const ZONA = { x0: -32, x1: 32, z0: -12, z1: 58 };  // area gerak mecha di kampanye (gedung tetap menghalangi)

// ------------------------------------------------------------------ suasana
export const SUASANA = {
  siang: { nama: 'SIANG', horizon: 0xcdeeff, zenith: 0x3c95ea, arah: [-0.45, 0.62, 0.38], warna: 0xfff0d8, kuat: 2.6,
    hemiA: 0xcfe9ff, hemiB: 0xd9cfb8, hemi: 1.0, kabut: [80, 330], jendela: 0, lampu: 0, neon: 0.15, bintang: 0, hujan: 0,
    eksposur: 1.05, bloom: [0.3, 0.4, 1.5], env: 0.45, awan: 0xffffff, awanA: 0.9, bulan: 0 },
  senja: { nama: 'SENJA', horizon: 0xffa66e, zenith: 0x40508f, arah: [-0.78, 0.17, 0.6], warna: 0xffa565, kuat: 2.5,
    hemiA: 0xffc8a6, hemiB: 0x5e4a66, hemi: 0.85, kabut: [70, 300], jendela: 0.8, lampu: 0.7, neon: 0.6, bintang: 0.15, hujan: 0,
    eksposur: 1.05, bloom: [0.45, 0.45, 1.15], env: 0.35, awan: 0xffc2a0, awanA: 0.85, bulan: 0 },
  malam: { nama: 'MALAM', horizon: 0x1d2a5c, zenith: 0x03060f, arah: [0.35, 0.72, -0.35], warna: 0x9db2ff, kuat: 0.9,
    hemiA: 0x41528f, hemiB: 0x1b1428, hemi: 0.6, kabut: [50, 260], jendela: 1.6, lampu: 1.2, neon: 1.3, bintang: 1, hujan: 0,
    eksposur: 1.08, bloom: [0.7, 0.45, 0.95], env: 0.22, awan: 0x2c3760, awanA: 0.6, bulan: 1 },
  badai: { nama: 'BADAI', horizon: 0x5d6773, zenith: 0x252b34, arah: [0.25, 0.9, 0.15], warna: 0xc4cfdb, kuat: 1.15,
    hemiA: 0x8d99a9, hemiB: 0x383d44, hemi: 0.8, kabut: [35, 200], jendela: 1.0, lampu: 0.9, neon: 0.7, bintang: 0, hujan: 1,
    eksposur: 1.0, bloom: [0.5, 0.4, 1.05], env: 0.3, awan: 0x4b535f, awanA: 0.95, bulan: 0 },
};

// ------------------------------------------------------------------ langit, cahaya, hujan, petir
export function buatLangit(scene, renderer) {
  const SUN = V(-0.45, 0.62, 0.38).normalize();
  scene.fog = new THREE.Fog(0xcdeeff, 80, 330);
  scene.background = new THREE.Color(0xcdeeff);
  const pm = new THREE.PMREMGenerator(renderer);
  scene.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.45;

  const uni = { uSun: { value: SUN }, uH: { value: new THREE.Color() }, uZ: { value: new THREE.Color() }, uSunC: { value: new THREE.Color() },
    uBintang: { value: 0 }, uBulan: { value: 0 }, uKilat: { value: 0 } };
  const langit = new THREE.Mesh(new THREE.SphereGeometry(450, 32, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false, uniforms: uni,
    vertexShader: `varying vec3 vD; void main(){ vD = normalize(position); vec4 p = modelViewMatrix*vec4(position,1.);
      gl_Position = projectionMatrix*p; gl_Position.z = gl_Position.w; }`,
    fragmentShader: `uniform vec3 uSun; uniform vec3 uH; uniform vec3 uZ; uniform vec3 uSunC; uniform float uBintang; uniform float uBulan; uniform float uKilat;
      varying vec3 vD;
      float hash(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }
      void main(){ vec3 d = normalize(vD); float y = max(d.y, 0.0); vec3 c = mix(uH, uZ, pow(y, 0.55));
        float s = max(dot(d, uSun), 0.0);
        if (uBulan > 0.5) { c += vec3(0.85, 0.9, 1.0) * (smoothstep(0.9993, 0.9996, s) * 2.2 + pow(s, 60.0) * 0.18); }
        else c += uSunC * (pow(s, 700.0) * 3.0 + pow(s, 10.0) * 0.28);
        if (uBintang > 0.0) { vec3 q = floor(d * 260.0); float h = hash(q); float tw = step(0.9975, h) * smoothstep(0.02, 0.25, d.y);
          c += vec3(tw) * uBintang * (0.6 + 0.4 * fract(h * 91.0)); }
        c = mix(c, uH * 0.92, smoothstep(0.0, -0.15, d.y));
        c += vec3(0.75, 0.8, 1.0) * uKilat;
        gl_FragColor = vec4(c, 1.0); }`,
  }));
  langit.renderOrder = -10;
  scene.add(langit);

  const hemi = new THREE.HemisphereLight(0xcfe9ff, 0xd9cfb8, 1.0);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xfff0d8, 2.6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  const sc = sun.shadow.camera; sc.left = -38; sc.right = 38; sc.top = 38; sc.bottom = -38; sc.near = 1; sc.far = 220;
  sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.04;
  scene.add(sun, sun.target);

  // awan
  const awanTex = kanvasTex(128, 128, (g, w, h) => {
    const gr = g.createRadialGradient(w / 2, h / 2, 4, w / 2, h / 2, w / 2);
    gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(0.55, 'rgba(255,255,255,0.75)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = gr; g.fillRect(0, 0, w, h);
  });
  const awan = new THREE.Group();
  const awanMat = new THREE.SpriteMaterial({ map: awanTex, color: 0xffffff, transparent: true, depthWrite: false, opacity: 0.9, fog: false });
  const r = rng(7);
  for (let i = 0; i < 24; i++) {
    const c = new THREE.Group();
    const n = 5 + Math.floor(r() * 6);
    for (let k = 0; k < n; k++) {
      const sp = new THREE.Sprite(awanMat);
      const s = 16 + r() * 18;
      sp.scale.set(s, s * 0.6, 1);
      sp.position.set((k - n / 2) * 8 + r() * 5, r() * 4 - (k === 0 ? 0 : 1.5), r() * 6);
      c.add(sp);
    }
    c.position.set(-280 + r() * 560, 70 + r() * 45, -150 + r() * 480);
    awan.add(c);
  }
  scene.add(awan);

  // hujan: garis-garis pendek di kotak sekeliling kamera
  const NH = 2200;
  const hp = new Float32Array(NH * 6);
  const hujanGeo = new THREE.BufferGeometry();
  hujanGeo.setAttribute('position', new THREE.BufferAttribute(hp, 3).setUsage(THREE.DynamicDrawUsage));
  const hujan = new THREE.LineSegments(hujanGeo, new THREE.LineBasicMaterial({ color: 0xbfd4ea, transparent: true, opacity: 0.45, fog: true }));
  hujan.frustumCulled = false; hujan.visible = false;
  const hb = new Float32Array(NH * 3);
  for (let i = 0; i < NH; i++) { hb[i * 3] = (Math.random() - 0.5) * 90; hb[i * 3 + 1] = Math.random() * 50; hb[i * 3 + 2] = (Math.random() - 0.5) * 90; }
  scene.add(hujan);

  let s = SUASANA.siang, kilat = 0, petirT = 6;
  const env = {
    sun, hemi, SUN, langit, s, onPetir: null,
    atur(nama) {
      s = this.s = SUASANA[nama] || SUASANA.siang;
      SUN.set(...s.arah).normalize();
      uni.uH.value.set(s.horizon); uni.uZ.value.set(s.zenith); uni.uSunC.value.set(s.warna).multiplyScalar(1);
      uni.uBintang.value = s.bintang; uni.uBulan.value = s.bulan;
      scene.fog.color.set(s.horizon); scene.fog.near = s.kabut[0]; scene.fog.far = s.kabut[1];
      scene.background.set(s.horizon);
      hemi.color.set(s.hemiA); hemi.groundColor.set(s.hemiB); hemi.intensity = s.hemi;
      sun.color.set(s.warna); sun.intensity = s.kuat;
      scene.environmentIntensity = s.env;
      awanMat.color.set(s.awan); awanMat.opacity = s.awanA;
      hujan.visible = s.hujan > 0;
      renderer.toneMappingExposure = s.eksposur;
      kilat = 0; petirT = 4 + Math.random() * 4;
    },
    get kilat() { return kilat; },
    update(fokus, t, dt, kamera) {
      sun.position.copy(fokus).addScaledVector(SUN, 120);
      sun.target.position.copy(fokus);
      for (const c of awan.children) { c.position.x += dt * 1.2; if (c.position.x > fokus.x + 300) c.position.x -= 600; }
      langit.position.copy(kamera ? kamera.position : fokus);
      if (s.hujan > 0) {
        const cp = kamera ? kamera.position : fokus;
        for (let i = 0; i < NH; i++) {
          let y = hb[i * 3 + 1] - dt * 42;
          if (y < 0) y += 50;
          hb[i * 3 + 1] = y;
          const x = cp.x + hb[i * 3], z = cp.z + hb[i * 3 + 2] + 10, yy = y + cp.y - 22;
          hp[i * 6] = x; hp[i * 6 + 1] = yy; hp[i * 6 + 2] = z;
          hp[i * 6 + 3] = x + 0.35; hp[i * 6 + 4] = yy + 1.5; hp[i * 6 + 5] = z;
        }
        hujanGeo.attributes.position.needsUpdate = true;
        // petir: kilatan langit + cahaya, lalu guruh (dipanggil lewat onPetir)
        if ((petirT -= dt) <= 0) { kilat = 1; petirT = 5 + Math.random() * 7; if (env.onPetir) env.onPetir(); }
      }
      if (kilat > 0) kilat = Math.max(0, kilat - dt * 3.2);
      const k = kilat > 0.6 || (kilat > 0.25 && kilat < 0.4) ? kilat : kilat * 0.3;
      uni.uKilat.value = k * 0.9;
      hemi.intensity = s.hemi + k * 2.5;
    },
  };
  env.atur('siang');
  return env;
}

// ------------------------------------------------------------------ tekstur gedung
// atlas 256x128: kiri = dinding dengan 2 jendela, kanan = atap polos. emisif: jendela menyala (malam).
function teksturGedung(gaya) {
  const gambarDinding = (g, nyala) => {
    g.fillStyle = nyala === null ? '#ffffff' : '#000000';
    g.fillRect(0, 0, 256, 128);
    if (nyala === null) { g.fillStyle = '#d9d9d9'; g.fillRect(128, 0, 128, 128); g.fillStyle = '#c9c9c9'; for (let i = 0; i < 10; i++) g.fillRect(132 + i * 12, 4, 2, 120); }
    const jendela = gaya === 'kantor' ? [[10, 18, 50, 84], [68, 18, 50, 84]] : gaya === 'toko' ? [[8, 34, 112, 78]] : [[18, 30, 34, 54], [76, 30, 34, 54]];
    jendela.forEach(([x, y, w, h], i) => {
      if (nyala === null) {
        g.fillStyle = '#ffffff'; g.fillRect(x - 4, y - 4, w + 8, h + 8);
        const gr = g.createLinearGradient(x, y, x + w, y + h);
        gr.addColorStop(0, gaya === 'toko' ? '#7fb8d8' : '#5d8fc0'); gr.addColorStop(1, gaya === 'toko' ? '#bfe3f2' : '#9cc9ea');
        g.fillStyle = gr; g.fillRect(x, y, w, h);
        g.fillStyle = 'rgba(255,255,255,0.35)'; g.fillRect(x + 3, y + 3, w * 0.25, h - 6);
        if (gaya === 'kantor') { g.fillStyle = '#e8e8e8'; g.fillRect(x + w / 2 - 1, y, 2, h); g.fillRect(x, y + h / 2 - 1, w, 2); }
        if (gaya === 'rumah') { g.fillStyle = '#efefef'; g.fillRect(x - 6, y + h + 2, w + 12, 6); }
        if (gaya === 'toko') { g.fillStyle = '#ffffff'; for (let k = 1; k < 4; k++) g.fillRect(x + (w / 4) * k - 1, y, 2, h); }
      } else if (nyala === 2 || nyala === i) {
        g.fillStyle = gaya === 'toko' ? '#ffe9b0' : '#ffd890'; g.fillRect(x, y, w, h);
      }
    });
    if (gaya === 'toko' && nyala === null) {     // tenda toko bergaris
      for (let k = 0; k < 8; k++) { g.fillStyle = k % 2 ? '#ffffff' : '#ff6b5a'; g.fillRect(k * 16, 8, 16, 18); }
    }
  };
  const map = kanvasTex(256, 128, (g) => gambarDinding(g, null));
  const em = [2, 0, -1].map(n => kanvasTex(256, 128, (g) => gambarDinding(g, n)));
  return { map, em };
}

function geoBalok() {
  const g = new THREE.BoxGeometry(1, 1, 1);
  const uv = g.attributes.uv;
  // urutan muka BoxGeometry: +X, -X, +Y, -Y, +Z, -Z (4 titik per muka)
  for (let f = 0; f < 6; f++) for (let k = 0; k < 4; k++) {
    const i = f * 4 + k;
    const u = uv.getX(i), v = uv.getY(i);
    if (f === 2 || f === 3) uv.setXY(i, 0.55 + u * 0.4, 0.1 + v * 0.8);
    else uv.setXY(i, u * 0.5, v);
  }
  return g;
}

const WARNA_DINDING = [0xfff3e0, 0xffe0cc, 0xd8f0ff, 0xe6ffe8, 0xfff8b8, 0xf3e3ff, 0xffd8e2, 0xe9edf2, 0xcfe7e0, 0xffe7c4];
const WARNA_MOBIL = [0xe8423a, 0x2f8de4, 0xffd23a, 0x35c46a, 0xffffff, 0xff8a1f, 0x7b4fd6, 0x34495e, 0xff6fa8];
const WARNA_NEON = [0xff3fa4, 0x3ff2ff, 0xffe23f, 0x8a5bff, 0x3fff8a];

// ------------------------------------------------------------------ kota
export class Kota {
  constructor(app, spec) {
    this.app = app; this.spec = spec;
    const { R, world, scene } = app;
    this.R = R; this.world = world; this.scene = scene;
    this.grup = new THREE.Group(); scene.add(this.grup);
    this.badan = [];               // semua rigid body milik kota (untuk dibuang)
    this.r = rng(spec.seed || 1);
    this.tanah();
    this.siapkanGedung();
    this.tata();
    this.buatInstans();
    this.buatMobil();
    this.buatHiasan();
    this.antrean = [];             // balok yang runtuh dengan jeda
    this.dinamis = new Set();      // indeks balok yang sedang dinamis
    this.rusak = 0;
    this.aturSuasana(spec.suasana || 'siang');
  }

  // ---------------- tanah, jalan, plaza
  tanah() {
    const { R, world } = this;
    const aspal = kanvasTex(128, 128, (g, w, h) => {
      g.fillStyle = '#3d424b'; g.fillRect(0, 0, w, h);
      for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(${Math.random() < 0.5 ? '255,255,255' : '0,0,0'},${Math.random() * 0.06})`; g.fillRect(Math.random() * w, Math.random() * h, 2, 2); }
    });
    aspal.wrapS = aspal.wrapT = THREE.RepeatWrapping;
    const trotoar = kanvasTex(128, 128, (g, w, h) => {
      g.fillStyle = '#c5c9cf'; g.fillRect(0, 0, w, h);
      g.strokeStyle = '#aeb3ba'; g.lineWidth = 2;
      for (let i = 0; i <= 4; i++) { g.beginPath(); g.moveTo(i * 32, 0); g.lineTo(i * 32, h); g.moveTo(0, i * 32); g.lineTo(w, i * 32); g.stroke(); }
    });
    trotoar.wrapS = trotoar.wrapT = THREE.RepeatWrapping; trotoar.repeat.set(150, 150);
    const plazaT = kanvasTex(256, 256, (g, w, h) => {
      g.fillStyle = '#d9cdb8'; g.fillRect(0, 0, w, h);
      for (let y = 0; y < 8; y++) for (let x = 0; x < 8; x++) { g.fillStyle = (x + y) % 2 ? '#e6dcc8' : '#cfc2aa'; g.fillRect(x * 32 + 1, y * 32 + 1, 30, 30); }
    });
    plazaT.wrapS = plazaT.wrapT = THREE.RepeatWrapping; plazaT.repeat.set(6, 5);

    const dasar = new THREE.Mesh(new THREE.PlaneGeometry(1200, 1200), new THREE.MeshStandardMaterial({ map: trotoar, roughness: 0.95 }));
    dasar.rotation.x = -Math.PI / 2; dasar.receiveShadow = true; this.grup.add(dasar);

    const matAspal = new THREE.MeshStandardMaterial({ map: aspal, roughness: 0.9 });
    const jalan = [];
    this.garisX = [-126, -84, -42, 0, 42, 84, 126];       // jalan memanjang (sumbu Z)
    this.garisZ = [-68, -26, 36, 78, 120, 162, 204];        // jalan melintang (sumbu X)
    this.lebarX = x => (x === 0 ? 18 : 10);
    this.lebarZ = () => 10;
    for (const x of this.garisX) jalan.push([x, 60, this.lebarX(x), 560]);
    for (const z of this.garisZ) jalan.push([0, z, 560, this.lebarZ(z)]);
    const geos = jalan.map(([x, z, w, d]) => {
      const g = new THREE.PlaneGeometry(w, d); g.rotateX(-Math.PI / 2); g.translate(x, 0.02, z);
      const uv = g.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * w / 8, uv.getY(i) * d / 8);
      return g;
    });
    const mj = new THREE.Mesh(mergeGeometries(geos), matAspal); mj.receiveShadow = true; this.grup.add(mj);

    // marka putus-putus + zebra cross
    const marka = [];
    const kotakMarka = (x, z, w, d) => { const g = new THREE.PlaneGeometry(w, d); g.rotateX(-Math.PI / 2); g.translate(x, 0.035, z); marka.push(g); };
    for (const x of this.garisX) for (let z = -200; z < 320; z += 6) {
      if (this.garisZ.some(zz => Math.abs(z - zz) < 7)) continue;
      if (x === 0 && z > -14 && z < 32) continue;
      kotakMarka(x, z, 0.3, 3);
    }
    for (const z of this.garisZ) for (let x = -280; x < 280; x += 6) { if (this.garisX.some(xx => Math.abs(x - xx) < 10)) continue; kotakMarka(x, z, 3, 0.3); }
    for (const z of [-26, 36]) for (let k = -7; k <= 7; k += 1.6) { kotakMarka(k, z - 7.5, 0.9, 3.5); kotakMarka(k, z + 7.5, 0.9, 3.5); }
    const mm = new THREE.Mesh(mergeGeometries(marka), new THREE.MeshStandardMaterial({ color: 0xf4f4ee, roughness: 0.6 }));
    mm.receiveShadow = true; this.grup.add(mm);

    // plaza tempat mecha berdiri + lingkaran pendaratan
    const pl = new THREE.Mesh(new THREE.PlaneGeometry(50, 44), new THREE.MeshStandardMaterial({ map: plazaT, roughness: 0.85 }));
    pl.rotation.x = -Math.PI / 2; pl.position.set(0, 0.03, 9); pl.receiveShadow = true; this.grup.add(pl);
    const cincin = new THREE.Mesh(new THREE.RingGeometry(6.2, 7, 64), new THREE.MeshStandardMaterial({ color: 0xffc23a, roughness: 0.6 }));
    cincin.rotation.x = -Math.PI / 2; cincin.position.set(0, 0.045, 0); cincin.receiveShadow = true; this.grup.add(cincin);
    const cincin2 = new THREE.Mesh(new THREE.RingGeometry(3.6, 4, 64), cincin.material);
    cincin2.rotation.x = -Math.PI / 2; cincin2.position.set(0, 0.045, 0); this.grup.add(cincin2);

    // collider tanah
    const b = world.createRigidBody(R.RigidBodyDesc.fixed().setTranslation(0, -1, 60));
    const c = world.createCollider(R.ColliderDesc.cuboid(400, 1, 400).setFriction(0.9), b);
    this.app.info.set(c.handle, { jenis: 'tanah' });
    this.badan.push(b);
  }

  // ---------------- material balok
  siapkanGedung() {
    this.geo = geoBalok();
    this.gaya = {};
    for (const gaya of ['kantor', 'rumah', 'toko']) {
      const t = teksturGedung(gaya);
      this.gaya[gaya] = t.em.map(em => new THREE.MeshStandardMaterial({ map: t.map, emissiveMap: em, emissive: 0xffffff, emissiveIntensity: 0,
        roughness: 0.7, metalness: 0.05 }));
    }
  }

  // ---------------- tata letak: blok di antara jalan, tiap blok diisi gedung / taman
  tata() {
    const r = this.r, sp = this.spec;
    this.gedung = [];
    this.balok = [];          // { g: indeks gedung, ix, iy, iz, pos, gaya, varian, warna, body, col, keadaan: 0 utuh / 1 dinamis / 2 hilang }
    this.taman = [];
    this.latar = [];           // gedung latar (tanpa fisika)
    const X = this.garisX, Z = this.garisZ;
    const padat = sp.kepadatan ?? 0.8;
    for (let a = 0; a < X.length - 1; a++) for (let b = 0; b < Z.length - 1; b++) {
      let x0 = X[a] + this.lebarX(X[a]) / 2 + 2.5, x1 = X[a + 1] - this.lebarX(X[a + 1]) / 2 - 2.5;
      let z0 = Z[b] + 5 + 2.5, z1 = Z[b + 1] - 5 - 2.5;
      // potong blok yang menyentuh plaza
      if (z0 < 34 && z1 > -16) { if (x0 >= 0 && x0 < 25) x0 = 25; if (x1 <= 0 && x1 > -25) x1 = -25; }
      if (x1 - x0 < CH || z1 - z0 < CH) continue;
      const cx = (x0 + x1) / 2, cz = (z0 + z1) / 2;
      const fisik = cz > -40 && cz < 125 && Math.abs(cx) < 90;
      if (!fisik) { this.isiLatar(x0, x1, z0, z1); continue; }
      // bagi blok menjadi kavling 2x2 (atau 2x3), sisakan gang
      const nxK = x1 - x0 > 26 ? 2 : 1, nzK = z1 - z0 > 26 ? (z1 - z0 > 40 ? 3 : 2) : 1;
      const lw = (x1 - x0) / nxK, ld = (z1 - z0) / nzK;
      for (let i = 0; i < nxK; i++) for (let k = 0; k < nzK; k++) {
        const lx0 = x0 + i * lw + 0.8, lz0 = z0 + k * ld + 0.8, lx1 = lx0 + lw - 1.6, lz1 = lz0 + ld - 1.6;
        if (r() > padat || r() < 0.1) { this.taman.push([lx0, lx1, lz0, lz1]); continue; }
        const nx = Math.max(1, Math.min(3, Math.floor((lx1 - lx0) / CH) - (r() < 0.4 ? 1 : 0)));
        const nz = Math.max(1, Math.min(3, Math.floor((lz1 - lz0) / CH) - (r() < 0.4 ? 1 : 0)));
        const dekat = Math.hypot(cx, cz - 10) < 55;
        const [tMin, tMax] = sp.tinggi || [2, 7];
        let ny = tMin + Math.floor(r() * (tMax - tMin + 1));
        if (dekat) ny = Math.max(tMin, ny - 1);
        if (nx === 1 && nz === 1) ny = Math.min(ny + 2, tMax + 2);
        // rapatkan ke sisi jalan terdekat
        const gx0 = cx > 0 ? lx0 : lx1 - nx * CH, gz0 = lz0 + (ld - 1.6 - nz * CH) * r();
        this.tambahGedung(gx0, gz0, nx, ny, nz);
      }
    }
  }

  tambahGedung(x0, z0, nx, ny, nz) {
    const r = this.r;
    const gaya = ny >= 5 ? (r() < 0.7 ? 'kantor' : 'rumah') : (r() < 0.35 ? 'kantor' : 'rumah');
    const warna = WARNA_DINDING[Math.floor(r() * WARNA_DINDING.length)];
    const g = { i: this.gedung.length, x0, z0, x1: x0 + nx * CH, z1: z0 + nz * CH, nx, ny, nz, balok: [], dasar: [], hiasan: [], berdiri: true, runtuh: false };
    for (let iy = 0; iy < ny; iy++) for (let ix = 0; ix < nx; ix++) for (let iz = 0; iz < nz; iz++) {
      const toko = iy === 0 && gaya === 'rumah' && r() < 0.5;
      const b = { g: g.i, ix, iy, iz, gaya: toko ? 'toko' : gaya, varian: Math.floor(r() * 3), warna,
        pos: V(x0 + (ix + 0.5) * CH, (iy + 0.5) * FH, z0 + (iz + 0.5) * CH), keadaan: 0, panas: 0 };
      b.i = this.balok.length;
      this.balok.push(b); g.balok.push(b.i);
      if (iy === 0) g.dasar.push(b.i);
    }
    this.gedung.push(g);
  }

  isiLatar(x0, x1, z0, z1) {
    const r = this.r;
    for (let x = x0; x < x1 - 6; x += 10 + r() * 6) for (let z = z0; z < z1 - 6; z += 10 + r() * 6) {
      const w = 6 + r() * 6, d = 6 + r() * 6, h = 8 + r() * 26;
      this.latar.push([x + w / 2, z + d / 2, Math.min(w, x1 - x), Math.min(d, z1 - z), h, WARNA_DINDING[Math.floor(r() * WARNA_DINDING.length)]]);
    }
  }

  // ---------------- buat mesh instans + collider
  buatInstans() {
    const { R, world } = this;
    // kelompokkan balok per material
    const kel = new Map();
    for (const b of this.balok) {
      const kunci = b.gaya + b.varian;
      if (!kel.has(kunci)) kel.set(kunci, []);
      kel.get(kunci).push(b);
    }
    this.mesh = [];
    const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), s = V(CH * 0.997, FH * 0.997, CH * 0.997), c = new THREE.Color();
    for (const [kunci, daftar] of kel) {
      const mat = this.gaya[kunci.replace(/\d/, '')][+kunci.slice(-1)];
      const im = new THREE.InstancedMesh(this.geo, mat, daftar.length);
      im.castShadow = true; im.receiveShadow = true; im.frustumCulled = false;
      daftar.forEach((b, k) => {
        b.mesh = im; b.k = k;
        m4.compose(b.pos, q, s); im.setMatrixAt(k, m4);
        im.setColorAt(k, c.set(b.warna));
      });
      im.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      this.grup.add(im);
      this.mesh.push(im);
    }
    for (const b of this.balok) {
      const body = world.createRigidBody(R.RigidBodyDesc.fixed().setTranslation(b.pos.x, b.pos.y, b.pos.z));
      const col = world.createCollider(R.ColliderDesc.cuboid(CH * 0.49, FH * 0.49, CH * 0.49).setDensity(0.55).setFriction(0.85).setRestitution(0.05), body);
      b.body = body; b.col = col;
      this.app.info.set(col.handle, { jenis: 'balok', i: b.i });
      this.badan.push(body);
    }
    this.total = this.balok.length;

    // gedung latar: satu mesh gabungan dengan UV mengikuti ukuran (jendela tidak melar)
    if (this.latar.length) {
      const texL = kanvasTex(64, 64, (g) => {
        g.fillStyle = '#ffffff'; g.fillRect(0, 0, 64, 64);
        g.fillStyle = '#7ea6cc'; g.fillRect(10, 12, 18, 30); g.fillRect(36, 12, 18, 30);
      });
      texL.wrapS = texL.wrapT = THREE.RepeatWrapping;
      const emL = kanvasTex(256, 256, (g) => {
        g.fillStyle = '#000'; g.fillRect(0, 0, 256, 256);
        for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) for (const dx of [10, 36]) if (Math.random() < 0.4) { g.fillStyle = '#ffd890'; g.fillRect(x * 64 + dx, y * 64 + 12, 18, 30); }
      });
      emL.wrapS = emL.wrapT = THREE.RepeatWrapping;
      const geos = this.latar.map(([x, z, w, d, h, warna]) => {
        const g = new THREE.BoxGeometry(w, h, d);
        const uv = g.attributes.uv, col = new Float32Array(uv.count * 3), cc = new THREE.Color(warna);
        for (let f = 0; f < 6; f++) for (let k = 0; k < 4; k++) {
          const i = f * 4 + k, u = uv.getX(i), v = uv.getY(i);
          const lebar = f < 2 ? d : w;
          if (f === 2 || f === 3) uv.setXY(i, 0.02, 0.02); else uv.setXY(i, u * lebar / CH, v * h / FH);
          col[i * 3] = cc.r; col[i * 3 + 1] = cc.g; col[i * 3 + 2] = cc.b;
        }
        g.setAttribute('color', new THREE.BufferAttribute(col, 3));
        g.translate(x, h / 2, z);
        return g;
      });
      this.matLatar = new THREE.MeshStandardMaterial({ map: texL, emissiveMap: emL, emissive: 0xffffff, emissiveIntensity: 0, vertexColors: true, roughness: 0.8 });
      // emissiveMap memakai UV yang sama tapi diulang 1/4 supaya pola nyala tidak seragam
      emL.repeat.set(0.25, 0.25);
      const ml = new THREE.Mesh(mergeGeometries(geos), this.matLatar);
      ml.receiveShadow = true;
      this.grup.add(ml);
    }
  }

  // ---------------- mobil (dinamis, tidur sampai disentuh)
  buatMobil() {
    const { R, world } = this, r = this.r;
    this.mobil = [];
    const geoBadan = new THREE.BoxGeometry(2, 0.9, 4.2); geoBadan.translate(0, 0.75, 0);
    const geoKabin = new THREE.BoxGeometry(1.8, 0.75, 2.2); geoKabin.translate(0, 1.55, -0.2);
    const geoRoda = new THREE.CylinderGeometry(0.42, 0.42, 0.35, 14); geoRoda.rotateZ(Math.PI / 2);
    const matKabin = new THREE.MeshStandardMaterial({ color: 0x24344a, roughness: 0.2, metalness: 0.3 });
    const matRoda = new THREE.MeshStandardMaterial({ color: 0x1d1f24, roughness: 0.8 });
    const matLampu = new THREE.MeshStandardMaterial({ color: 0xfff6d0, emissive: 0xfff2b0, emissiveIntensity: 0 });
    this.matLampuMobil = matLampu;
    const geoLampu = new THREE.BoxGeometry(0.4, 0.2, 0.1);
    const tempat = [];
    for (let z = -50; z < 120; z += 7 + r() * 9) {
      if (this.garisZ.some(zz => Math.abs(z - zz) < 8)) continue;
      if (z > -14 && z < 32) continue;
      for (const sisi of [-1, 1]) if (r() < 0.55) tempat.push([sisi * (7 + r() * 0.6), z, 0]);
    }
    for (const [x, z] of [[-15, -5], [14, -2], [-16, 18], [16, 22], [-11, 27], [12, 12]]) tempat.push([x + r() * 2, z + r() * 2, r() * Math.PI]);
    for (const z of [36, 78]) for (let x = -80; x < 80; x += 9 + r() * 10) { if (Math.abs(x) < 12 || this.garisX.some(xx => Math.abs(x - xx) < 8)) continue; if (r() < 0.5) tempat.push([x, z + (r() < 0.5 ? -3 : 3), Math.PI / 2]); }
    for (const [x, z, yaw] of tempat) {
      const warna = WARNA_MOBIL[Math.floor(r() * WARNA_MOBIL.length)];
      const g = new THREE.Group();
      const badan = new THREE.Mesh(geoBadan, new THREE.MeshStandardMaterial({ color: warna, roughness: 0.35, metalness: 0.25 }));
      const kabin = new THREE.Mesh(geoKabin, matKabin);
      g.add(badan, kabin);
      for (const [rx, rz] of [[-0.95, 1.3], [0.95, 1.3], [-0.95, -1.3], [0.95, -1.3]]) { const w = new THREE.Mesh(geoRoda, matRoda); w.position.set(rx, 0.42, rz); g.add(w); }
      for (const lx of [-0.6, 0.6]) { const l = new THREE.Mesh(geoLampu, matLampu); l.position.set(lx, 0.85, 2.11); g.add(l); }
      g.traverse(o => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
      this.grup.add(g);
      const q = new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), yaw);
      const body = world.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(x, 0.02, z).setRotation(q).setSleeping(true)
        .setLinearDamping(0.05).setAngularDamping(0.3));
      const col = world.createCollider(R.ColliderDesc.cuboid(1, 0.6, 2.1).setTranslation(0, 0.75, 0).setDensity(0.35).setFriction(0.7).setRestitution(0.1), body);
      const m = { i: this.mobil.length, g, body, col, warna, meledak: false };
      this.app.info.set(col.handle, { jenis: 'mobil', i: m.i });
      this.mobil.push(m);
      this.badan.push(body);
      g.position.set(x, 0.02, z); g.quaternion.copy(q);
    }
  }

  // ---------------- pohon, lampu jalan, papan neon & hiasan atap
  buatHiasan() {
    const r = this.r;
    this.pohon = [];
    const titik = [];
    for (let z = -60; z < 130; z += 8) {
      if (this.garisZ.some(zz => Math.abs(z - zz) < 8)) continue;
      if (z > -14 && z < 32) { for (const x of [-23.5, 23.5]) titik.push([x, z, 'pohon']); continue; }
      for (const x of [-10.8, 10.8]) titik.push([x, z, (Math.round(z / 8) % 2) ? 'pohon' : 'lampu']);
    }
    for (const [x0, x1, z0, z1] of this.taman) for (let k = 0; k < 4; k++) titik.push([x0 + r() * (x1 - x0), z0 + r() * (z1 - z0), 'pohon']);
    // taman: rumput
    const geosR = this.taman.map(([x0, x1, z0, z1]) => { const g = new THREE.PlaneGeometry(x1 - x0, z1 - z0); g.rotateX(-Math.PI / 2); g.translate((x0 + x1) / 2, 0.04, (z0 + z1) / 2); return g; });
    if (geosR.length) { const m = new THREE.Mesh(mergeGeometries(geosR), new THREE.MeshStandardMaterial({ color: 0x79c95a, roughness: 0.95 })); m.receiveShadow = true; this.grup.add(m); }

    const pohon = titik.filter(t => t[2] === 'pohon'), lampu = titik.filter(t => t[2] === 'lampu');
    const geoBatang = new THREE.CylinderGeometry(0.22, 0.3, 2.2, 7); geoBatang.translate(0, 1.1, 0);
    const geoDaun = new THREE.IcosahedronGeometry(1.5, 0); geoDaun.translate(0, 3.1, 0);
    const geoTiang = new THREE.CylinderGeometry(0.12, 0.15, 5.5, 6); geoTiang.translate(0, 2.75, 0);
    const geoKepala = new THREE.BoxGeometry(0.5, 0.3, 1.4); geoKepala.translate(0, 5.5, 0.5);
    this.matLampuJalan = new THREE.MeshStandardMaterial({ color: 0xfff6d8, emissive: 0xffdf9a, emissiveIntensity: 0 });
    const buat = (geo, mat, n) => { const im = new THREE.InstancedMesh(geo, mat, Math.max(1, n)); im.count = n; im.castShadow = true; im.receiveShadow = true; im.frustumCulled = false; this.grup.add(im); return im; };
    const imB = buat(geoBatang, new THREE.MeshStandardMaterial({ color: 0x8a5a36, roughness: 0.9 }), pohon.length);
    const imD = buat(geoDaun, new THREE.MeshStandardMaterial({ color: 0x4fae4a, roughness: 0.8, flatShading: true }), pohon.length);
    const imT = buat(geoTiang, new THREE.MeshStandardMaterial({ color: 0x59606b, roughness: 0.5, metalness: 0.5 }), lampu.length);
    const imK = buat(geoKepala, this.matLampuJalan, lampu.length);
    const c = new THREE.Color();
    pohon.forEach(([x, z], k) => {
      const t = { x, z, im: [imB, imD], k, rot: r() * 6, skala: 0.8 + r() * 0.5, jatuh: 0, sumbu: V(1, 0, 0), kec: 0 };
      imD.setColorAt(k, c.setHSL(0.25 + r() * 0.1, 0.5, 0.38 + r() * 0.12));
      this.pohon.push(t); this.matriksHiasan(t);
    });
    lampu.forEach(([x, z], k) => {
      const t = { x, z, im: [imT, imK], k, rot: x > 0 ? -Math.PI / 2 : Math.PI / 2, skala: 1, jatuh: 0, sumbu: V(1, 0, 0), kec: 0 };
      this.pohon.push(t); this.matriksHiasan(t);
    });
    for (const im of [imB, imD, imT, imK]) { im.instanceMatrix.needsUpdate = true; if (im.instanceColor) im.instanceColor.needsUpdate = true; }

    // hiasan atap + papan neon menempel pada balok tertentu (ikut jatuh)
    this.hiasan = [];
    const geoTangki = new THREE.CylinderGeometry(0.8, 0.8, 1.4, 12);
    const geoKaki = new THREE.BoxGeometry(1.4, 0.6, 1.4);
    const geoAntena = new THREE.CylinderGeometry(0.05, 0.08, 3.5, 5);
    const geoAC = new THREE.BoxGeometry(1.0, 0.6, 0.8);
    const geoPapan = new THREE.BoxGeometry(0.25, 1.9, 1.1);
    const matLogam = new THREE.MeshStandardMaterial({ color: 0x9aa3ad, roughness: 0.5, metalness: 0.6 });
    const matTangki = new THREE.MeshStandardMaterial({ color: 0x5b8fb9, roughness: 0.6, metalness: 0.2 });
    this.matNeon = WARNA_NEON.map(w => new THREE.MeshStandardMaterial({ color: 0x222222, emissive: w, emissiveIntensity: 0.15, roughness: 0.4 }));
    const pasang = (b, mesh, off) => { mesh.castShadow = true; mesh.matrixAutoUpdate = false; this.grup.add(mesh); const h = { b: b.i, mesh, off }; this.hiasan.push(h); this.posHiasan(h); };
    for (const g of this.gedung) {
      const atas = g.balok.filter(i => this.balok[i].iy === g.ny - 1);
      for (const i of atas) {
        const b = this.balok[i], u = r();
        if (u < 0.22) { pasang(b, new THREE.Mesh(geoTangki, matTangki), V(0, FH / 2 + 1.3, 0)); pasang(b, new THREE.Mesh(geoKaki, matLogam), V(0, FH / 2 + 0.3, 0)); }
        else if (u < 0.36) pasang(b, new THREE.Mesh(geoAntena, matLogam), V(0.6, FH / 2 + 1.75, -0.4));
        else if (u < 0.6) pasang(b, new THREE.Mesh(geoAC, matLogam), V(r() - 0.5, FH / 2 + 0.3, r() - 0.5));
      }
      // papan neon di sisi gedung yang menghadap jalan utama
      if (g.ny >= 3 && r() < 0.6) {
        const sisiX = (g.x0 + g.x1) / 2 > 0 ? 0 : g.nx - 1;
        const cands = g.balok.filter(i => { const b = this.balok[i]; return b.ix === sisiX && b.iy >= 1 && b.iy < g.ny - 1; });
        if (cands.length) {
          const b = this.balok[cands[Math.floor(r() * cands.length)]];
          const arah = (g.x0 + g.x1) / 2 > 0 ? -1 : 1;
          pasang(b, new THREE.Mesh(geoPapan, this.matNeon[Math.floor(r() * this.matNeon.length)]), V(arah * (CH / 2 + 0.14), 0, 0));
        }
      }
    }
  }

  matriksHiasan(t) {
    const m4 = new THREE.Matrix4(), q = new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), t.rot);
    if (t.jatuh > 0) q.premultiply(new THREE.Quaternion().setFromAxisAngle(t.sumbu, t.jatuh));
    m4.compose(V(t.x, 0, t.z), q, V(t.skala, t.skala, t.skala));
    for (const im of t.im) { im.setMatrixAt(t.k, m4); im.instanceMatrix.needsUpdate = true; }
  }

  posHiasan(h) {
    const b = this.balok[h.b];
    const m = new THREE.Matrix4();
    if (b.keadaan === 0) m.makeTranslation(b.pos.x, b.pos.y, b.pos.z);
    else { const t = b.body.translation(), r = b.body.rotation(); m.compose(V(t.x, t.y, t.z), new THREE.Quaternion(r.x, r.y, r.z, r.w), V(1, 1, 1)); }
    h.mesh.matrix.multiplyMatrices(m, new THREE.Matrix4().makeTranslation(h.off.x, h.off.y, h.off.z));
    h.mesh.matrixWorldNeedsUpdate = true;
    h.mesh.visible = b.keadaan !== 2;
  }

  aturSuasana(nama) {
    const sp = SUASANA[nama] || SUASANA.siang;
    for (const k in this.gaya) this.gaya[k].forEach((m, i) => { m.emissiveIntensity = i === 2 ? 0 : sp.jendela; });
    if (this.matLatar) this.matLatar.emissiveIntensity = sp.jendela * 0.8;
    this.matLampuJalan.emissiveIntensity = sp.lampu * 2.2;
    this.matLampuMobil.emissiveIntensity = sp.lampu * 1.5;
    for (const m of this.matNeon) m.emissiveIntensity = 0.15 + sp.neon * 2.4;
  }

  // ------------------------------------------------------------------ kerusakan
  // ubah balok jadi dinamis (lepas dari gedung) dengan impuls; balok di atasnya menyusul runtuh
  hancurkan(i, imp = null, sebab = 'pukul') {
    const b = this.balok[i];
    if (!b || b.keadaan !== 0) return false;
    b.keadaan = 1;
    b.body.setBodyType(this.R.RigidBodyType.Dynamic, true);
    if (imp) {
      b.body.applyImpulse({ x: imp.x, y: imp.y, z: imp.z }, true);
      const s = Math.min(6, imp.length() * 0.15);
      b.body.applyTorqueImpulse({ x: (Math.random() - 0.5) * s, y: (Math.random() - 0.5) * s, z: (Math.random() - 0.5) * s }, true);
    }
    b.waktu = this.app.waktu ? this.app.waktu() : 0;
    this.dinamis.add(i);
    this.rusak++;
    const g = this.gedung[b.g];
    // balok di atasnya dalam kolom yang sama: runtuh bertahap
    for (const j of g.balok) {
      const c = this.balok[j];
      if (c.keadaan === 0 && c.ix === b.ix && c.iz === b.iz && c.iy > b.iy) this.antrean.push({ i: j, t: (c.iy - b.iy) * 0.07 + Math.random() * 0.05 });
    }
    // lantai kehilangan > separuh balok → semua di atasnya runtuh
    const lantai = g.balok.filter(j => this.balok[j].iy === b.iy);
    const sisa = lantai.filter(j => this.balok[j].keadaan === 0).length;
    if (sisa <= lantai.length * 0.5) {
      for (const j of g.balok) { const c = this.balok[j]; if (c.keadaan === 0 && c.iy > b.iy) this.antrean.push({ i: j, t: 0.1 + (c.iy - b.iy) * 0.09 + Math.random() * 0.15 }); }
    }
    const utuhDasar = g.dasar.filter(j => this.balok[j].keadaan === 0).length;
    if (g.berdiri && utuhDasar <= g.dasar.length * 0.5) {
      g.berdiri = false;
      for (const j of g.balok) { const c = this.balok[j]; if (c.keadaan === 0) this.antrean.push({ i: j, t: 0.15 + c.iy * 0.1 + Math.random() * 0.2 }); }
      if (!g.runtuh) {
        g.runtuh = true;
        const p = V((g.x0 + g.x1) / 2, 0.5, (g.z0 + g.z1) / 2);
        this.app.fx?.debuBesar?.(p, Math.max(g.nx, g.nz) * CH * 0.7);
        this.app.suara?.main('runtuh');
        this.app.onRuntuh?.(g);
      }
    }
    return true;
  }

  // pukulan pada balok: balok kena + tetangga terdekat (kalau kuat) terlempar searah pukulan
  pukulBalok(i, v, kuat) {
    const b = this.balok[i];
    if (!b) return false;
    const arah = v.clone().normalize();
    const kec = Math.min(40, v.length());
    if (b.keadaan === 0) {
      const m = 8;   // ~massa balok
      this.hancurkan(i, arah.clone().multiplyScalar(kec * m * 0.55 * kuat).add(V(0, m * 3, 0)));
      if (kuat > 0.55) {
        const g = this.gedung[b.g];
        for (const j of g.balok) {
          const c = this.balok[j];
          if (c.keadaan !== 0 || j === i) continue;
          if (Math.abs(c.ix - b.ix) + Math.abs(c.iy - b.iy) + Math.abs(c.iz - b.iz) === 1 && Math.random() < kuat * 0.7)
            this.hancurkan(j, arah.clone().multiplyScalar(kec * m * 0.35 * kuat).add(V(0, m * 2, 0)));
        }
      }
      this.app.fx?.puing?.(b.pos, b.warna, 8 + kuat * 10, 4 + kuat * 6);
      return true;
    }
    if (b.keadaan === 1) {
      const m = b.body.mass();
      b.body.applyImpulse({ x: arah.x * kec * m * 0.5 * kuat, y: (arah.y * kec * 0.5 + 3) * m * kuat, z: arah.z * kec * m * 0.5 * kuat }, true);
      return true;
    }
    return false;
  }

  // ledakan: balok dalam radius lepas dengan dorongan keluar, benda dinamis terdorong, pohon roboh
  ledak(p, rad, kuat = 1, sebab = 'ledak') {
    let kena = 0;
    const tmp = V();
    for (const g of this.gedung) {
      if (p.x < g.x0 - rad || p.x > g.x1 + rad || p.z < g.z0 - rad || p.z > g.z1 + rad || p.y > g.ny * FH + rad) continue;
      for (const j of g.balok) {
        const b = this.balok[j];
        if (b.keadaan !== 0) continue;
        const d = tmp.copy(b.pos).sub(p), L = d.length();
        if (L > rad) continue;
        const f = (1 - L / rad) * kuat;
        d.normalize().multiplyScalar(f * 90).add(V(0, f * 40, 0));
        this.hancurkan(j, d, sebab);
        kena++;
      }
    }
    for (const i of this.dinamis) this.dorong(this.balok[i].body, p, rad, kuat);
    for (const m of this.mobil) this.dorong(m.body, p, rad, kuat);
    this.robohkan(p, rad, null);
    return kena;
  }

  dorong(body, p, rad, kuat) {
    if (!body || !body.isEnabled() || body.isFixed() || body.isKinematic()) return;
    const t = body.translation();
    const d = V(t.x - p.x, t.y - p.y, t.z - p.z), L = d.length();
    if (L > rad || L < 1e-3) return;
    const m = body.mass(), f = (1 - L / rad) * kuat;
    d.normalize().multiplyScalar(m * f * 18).add(V(0, m * f * 10, 0));
    body.applyImpulse({ x: d.x, y: d.y, z: d.z }, true);
  }

  // pohon/lampu roboh kalau tersentuh (kaki mecha, ledakan)
  robohkan(p, rad, arah) {
    for (const t of this.pohon) {
      if (t.jatuh > 0) continue;
      const dx = t.x - p.x, dz = t.z - p.z, L = Math.hypot(dx, dz);
      if (L > rad) continue;
      const ax = arah ? arah.x : dx / (L || 1), az = arah ? arah.z : dz / (L || 1);
      t.sumbu.set(az, 0, -ax).normalize();
      t.jatuh = 0.001; t.kec = 0.8;
    }
  }

  // berapa bagian kota yang masih utuh (0..1)
  integritas() { return this.total ? 1 - this.rusak / this.total : 1; }

  // dorong lingkaran (x,z,radius) keluar dari gedung yang masih berdiri; true kalau bertabrakan
  blokir(p, rad) {
    let kena = false;
    for (const g of this.gedung) {
      if (!g.berdiri) continue;
      const cx = Math.max(g.x0, Math.min(g.x1, p.x)), cz = Math.max(g.z0, Math.min(g.z1, p.z));
      const dx = p.x - cx, dz = p.z - cz, L = Math.hypot(dx, dz);
      if (L >= rad) continue;
      kena = true;
      if (L > 1e-4) { p.x = cx + dx / L * rad; p.z = cz + dz / L * rad; }
      else { // di dalam: keluarkan lewat sisi terdekat
        const opsi = [[g.x0 - rad - p.x, 0], [g.x1 + rad - p.x, 0], [0, g.z0 - rad - p.z], [0, g.z1 + rad - p.z]].sort((a, b) => Math.hypot(...a) - Math.hypot(...b))[0];
        p.x += opsi[0]; p.z += opsi[1];
      }
    }
    return kena;
  }

  // balok utuh untuk diserang musuh: dari gedung berdiri terdekat ke titik 'dari'
  sasaran(dari, maks = 80, jangkau = false) {
    let best = null, bd = maks;
    for (const g of this.gedung) {
      if (!g.berdiri) continue;
      if (jangkau && (g.x1 < ZONA.x0 - 4 || g.x0 > ZONA.x1 + 4 || g.z1 < ZONA.z0 - 4 || g.z0 > ZONA.z1 + 4)) continue;
      const cx = (g.x0 + g.x1) / 2, cz = (g.z0 + g.z1) / 2;
      const d = Math.hypot(cx - dari.x, cz - dari.z);
      if (d < bd) { bd = d; best = g; }
    }
    if (!best) return null;
    const utuh = best.balok.filter(i => this.balok[i].keadaan === 0);
    if (!utuh.length) return null;
    const b = this.balok[utuh[Math.floor(Math.random() * utuh.length)]];
    return { g: best, b, pos: b.pos.clone() };
  }

  // balok dasar utuh yang paling enak dipukul dari luar gedung g: { b, titik (berdiri di luar sisi terdekat) }
  incaranDasar(g, dari, rad) {
    let best = null, bs = 1e9;
    for (const j of g.dasar) {
      const b = this.balok[j];
      if (b.keadaan !== 0) continue;
      const sisi = [[b.pos.x - g.x0, -1, 0], [g.x1 - b.pos.x, 1, 0], [b.pos.z - g.z0, 0, -1], [g.z1 - b.pos.z, 0, 1]]
        .filter(s => !this.gedungLain(g, b.pos.x + s[1] * (s[0] + rad), b.pos.z + s[2] * (s[0] + rad)));
      for (const [dalam, sx, sz] of sisi) {
        const tx = b.pos.x + sx * (dalam + rad), tz = b.pos.z + sz * (dalam + rad);
        const skor = Math.hypot(tx - dari.x, tz - dari.z) + dalam * 3;
        if (skor < bs) { bs = skor; best = { b, titik: V(tx, 0, tz), dalam }; }
      }
    }
    return best;
  }

  gedungLain(g, x, z) {
    for (const h of this.gedung) if (h !== g && h.berdiri && x > h.x0 - 1 && x < h.x1 + 1 && z > h.z0 - 1 && z < h.z1 + 1) return true;
    return false;
  }

  // jangkau: hanya gedung yang bisa dicapai mecha (di dalam ZONA + sedikit), supaya musuh tidak mengamuk di luar jangkauan
  gedungTerdekat(dari, jangkau = false) {
    let best = null, bd = 1e9;
    for (const g of this.gedung) {
      if (!g.berdiri) continue;
      if (jangkau && (g.x1 < ZONA.x0 - 4 || g.x0 > ZONA.x1 + 4 || g.z1 < ZONA.z0 - 4 || g.z0 > ZONA.z1 + 4)) continue;
      const cx = Math.max(g.x0, Math.min(g.x1, dari.x)), cz = Math.max(g.z0, Math.min(g.z1, dari.z));
      const d = Math.hypot(cx - dari.x, cz - dari.z);
      if (d < bd) { bd = d; best = g; }
    }
    return best;
  }

  // ------------------------------------------------------------------ per frame
  update(dt) {
    // antrean runtuh
    if (this.antrean.length) {
      for (const a of this.antrean) a.t -= dt;
      const siap = this.antrean.filter(a => a.t <= 0);
      this.antrean = this.antrean.filter(a => a.t > 0);
      for (const a of siap) this.hancurkan(a.i, V((Math.random() - 0.5) * 6, 0, (Math.random() - 0.5) * 6));
    }
    // sinkron balok dinamis
    const m4 = new THREE.Matrix4(), s = V(CH * 0.997, FH * 0.997, CH * 0.997), q = new THREE.Quaternion(), p = V();
    const kotor = new Set();
    for (const i of this.dinamis) {
      const b = this.balok[i];
      if (b.keadaan !== 1) continue;
      const t = b.body.translation(), r = b.body.rotation();
      if (t.y < -15) { this.buang(i); kotor.add(b.mesh); continue; }
      if (b.body.isSleeping() && b.tidur) continue;
      b.tidur = b.body.isSleeping();
      p.set(t.x, t.y, t.z); q.set(r.x, r.y, r.z, r.w);
      m4.compose(p, q, s);
      b.mesh.setMatrixAt(b.k, m4);
      kotor.add(b.mesh);
    }
    for (const im of kotor) im.instanceMatrix.needsUpdate = true;
    // batasi jumlah puing dinamis: buang yang paling lama tertidur
    if (this.dinamis.size > 420) {
      const tua = [...this.dinamis].filter(i => this.balok[i].body.isSleeping() && !this.app.mechaPegang?.(this.balok[i].body)).sort((a, b) => this.balok[a].waktu - this.balok[b].waktu);
      for (const i of tua.slice(0, this.dinamis.size - 420)) { const im = this.balok[i].mesh; this.buang(i); im.instanceMatrix.needsUpdate = true; }
    }
    // hiasan yang menempel pada balok yang bergerak
    for (const h of this.hiasan) { const b = this.balok[h.b]; if (b.keadaan !== 0 && !(b.body.isSleeping() && h.diam)) { this.posHiasan(h); h.diam = b.keadaan === 2 || b.body.isSleeping(); } }
    // mobil
    for (const m of this.mobil) {
      if (!m.body.isEnabled()) continue;
      if (m.body.isSleeping() && m.diam) continue;
      m.diam = m.body.isSleeping();
      const t = m.body.translation(), r = m.body.rotation();
      m.g.position.set(t.x, t.y, t.z); m.g.quaternion.set(r.x, r.y, r.z, r.w);
      if (t.y < -15) { m.body.setEnabled(false); m.g.visible = false; }
    }
    // pohon/lampu roboh
    for (const t of this.pohon) {
      if (t.jatuh <= 0 || t.jatuh >= 1.45) continue;
      t.kec += dt * 4;
      t.jatuh = Math.min(1.45, t.jatuh + t.kec * dt);
      this.matriksHiasan(t);
    }
  }

  buang(i) {
    const b = this.balok[i];
    b.keadaan = 2;
    this.dinamis.delete(i);
    b.body.setEnabled(false);
    b.mesh.setMatrixAt(b.k, new THREE.Matrix4().makeScale(0, 0, 0));
  }

  // posisi/rotasi semua balok yang sudah bergerak + mobil (untuk putar ulang)
  dispose() {
    for (const b of this.badan) this.world.removeRigidBody(b);
    this.badan = [];
    this.scene.remove(this.grup);
    this.grup.traverse(o => { if (o.geometry) o.geometry.dispose(); });
  }
}
