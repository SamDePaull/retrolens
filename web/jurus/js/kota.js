// Kota: bangunan dari potongan yang bisa pecah (fisika Rapier) + gambar InstancedMesh.
// Potongan berdiri = collider tetap. Saat kena jurus ia lepas; bagian yang kehilangan penopang roboh sebagai satu gugus,
// lalu gugus itu pecah lagi ketika menghantam sesuatu.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { susun, NAMA_BANGUNAN } from './rancangan.js';
import { tinggi } from './dunia.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const G_TANAH = 1, G_BANGUNAN = 2, G_PUING = 4, grup = (a, b) => (a << 16) | b;
const _v = V(), _w = V(), _m = new THREE.Matrix4(), _q = new THREE.Quaternion(), _s = V(), _e = new THREE.Euler(), NOL = new THREE.Matrix4().makeScale(0, 0, 0);

const POLA_GLSL = /* glsl */`
  float hs3(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
  float ns3(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hs3(i), hs3(i + vec2(1, 0)), f.x), mix(hs3(i + vec2(0, 1)), hs3(i + vec2(1, 1)), f.x), f.y); }
  float kotak2(vec2 p, vec2 b) { vec2 d = abs(p) - b; return length(max(d, 0.)) + min(max(d.x, d.y), 0.); }`;

export class Kota {
  constructor(R, dunia, scene, tema, mutu, acak = Math.random) {
    this.R = R; this.scene = scene; this.dunia = dunia; this.tema = tema; this.acak = acak;
    this.w = new R.World({ x: 0, y: -15, z: 0 });
    this.bangunan = []; this.puing = []; this.maks = mutu.puing; this.waktu = 0;
    this.saat = { lepas: () => {}, runtuh: () => {}, hantam: () => {}, pecah: () => {} };
    // tanah: heightfield sesuai fungsi tinggi()
    const n = 90, L = 300, h = new Float32Array((n + 1) * (n + 1));
    for (let i = 0; i <= n; i++) for (let j = 0; j <= n; j++) h[i * (n + 1) + j] = tinggi((i / n - 0.5) * L, (j / n - 0.5) * L - 60);
    const bt = this.w.createRigidBody(R.RigidBodyDesc.fixed().setTranslation(0, 0, -60));
    this.w.createCollider(R.ColliderDesc.heightfield(n, n, h, { x: L, y: 1, z: L }).setFriction(1).setCollisionGroups(grup(G_TANAH, 0xffff)), bt);
    this._gambar();
  }

  _gambar() {
    const kris = new THREE.OctahedronGeometry(0.62, 0); const sil = new THREE.CylinderGeometry(0.5, 0.5, 1, 14, 1);
    const jenis = { kotak: [new RoundedBoxGeometry(1, 1, 1, 1, 0.035), 3200], silinder: [sil, 260], kristal: [kris, 24] };
    this.inst = {}; this.uW = { value: 0 }; this.uWil = { value: 0 }; const kosong = new THREE.DataTexture(new Uint8Array([120, 120, 120, 255]), 1, 1); kosong.needsUpdate = true; this.uPapan = { value: kosong };   // papan nama: lembar 8 x 12 petak, diisi oleh game
    for (const [k, [g, kap]] of Object.entries(jenis)) {
      const d = new THREE.InstancedBufferAttribute(new Float32Array(kap * 4), 4); d.setUsage(THREE.DynamicDrawUsage); g.setAttribute('aData', d);
      const mat = new THREE.MeshStandardMaterial({ roughness: 0.88 });
      mat.onBeforeCompile = s => {
        s.uniforms.uWaktuK = this.uW; s.uniforms.uWilK = this.uWil; s.uniforms.uPapan = this.uPapan;
        s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 aData; varying vec4 vData; varying vec3 vL, vNL, vS;')
          .replace('#include <begin_vertex>', '#include <begin_vertex>\nvS = vec3(length(instanceMatrix[0].xyz), length(instanceMatrix[1].xyz), length(instanceMatrix[2].xyz)); vL = position * vS; vNL = normal; vData = aData;');
        s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec4 vData; varying vec3 vL, vNL, vS; uniform float uWaktuK, uWilK; uniform sampler2D uPapan; ${POLA_GLSL}`)
          .replace('#include <color_fragment>', `#include <color_fragment>
            vec3 an = abs(vNL); vec2 uv, uk; if (an.y > an.x && an.y > an.z) { uv = vL.xz; uk = vS.xz; } else if (an.x > an.z) { uv = vL.zy; uk = vS.zy; } else { uv = vL.xy; uk = vS.xy; }
            vec2 gx = dFdx(uv), gy = dFdy(uv); bool sampingK = an.y < .6; int pola = int(vData.x + .5); vec3 dasar = diffuseColor.rgb; float kasarK = .9, logamK = 0.; vec3 pancar = vec3(0.); float sd = vData.w * 17.;
            float noda = ns3(uv * 1.3 + sd) * .5 + ns3(uv * 5. + sd) * .25;
            dasar *= .86 + .26 * noda;
            if (pola == 1) { vec2 p = uv * vec2(1.9, 3.8) + sd; p.x += mod(floor(p.y), 2.) * .5; vec2 f = fract(p); float nat = min(min(f.x, 1. - f.x) * 2., min(f.y, 1. - f.y)); dasar *= mix(.66, .93 + .16 * hs3(floor(p)), smoothstep(.03, .10, nat)); }
            else if (pola == 2) { float pp = (uk.y > uk.x ? uv.x : uv.y) * 3.4 + sd; float f = fract(pp); dasar *= mix(.58, 1., smoothstep(.0, .09, min(f, 1. - f))) * (.82 + .30 * hs3(vec2(floor(pp), 3.))) * (.9 + .2 * ns3(vec2(pp * 6., (uk.y > uk.x ? uv.y : uv.x) * 1.2))); }
            else if (pola == 3) { vec2 p = uv * vec2(2.5, 2.2); p.x += mod(floor(p.y), 2.) * .5; vec2 f = fract(p); float lk = f.y - .34 * (1. - 4. * (f.x - .5) * (f.x - .5)); dasar *= mix(.55, 1.06, smoothstep(-.02, .30, abs(lk) + f.y * .3)) * (.86 + .28 * hs3(floor(p) + sd)); kasarK = .62; }
            else if (pola == 5) { vec2 p = uv * vec2(1.05, 1.5) + sd; p.x += .37 * mod(floor(p.y), 3.); p += (vec2(ns3(uv * 2.), ns3(uv * 2. + 9.)) - .5) * .16; vec2 f = fract(p); float nat = min(min(f.x, 1. - f.x), min(f.y, 1. - f.y)); dasar *= mix(.56, .84 + .32 * hs3(floor(p) + sd), smoothstep(.02, .085, nat)); }
            else if (pola == 6) { kasarK = .30; logamK = .85; dasar *= 1.05; }
            else if (pola == 7) { kasarK = .15; pancar = dasar * (1.1 + .5 * sin(uWaktuK * 2.2)) * (.55 + .8 * ns3(uv * 2.4 + uWaktuK * .3)); }
            else if (pola == 10) { if (an.z > .6 && vNL.z > 0.) { float sel = floor(vData.w + .5); vec2 s = 1.075 / uk / vec2(8., 12.); dasar = textureGrad(uPapan, (vec2(mod(sel, 8.), floor(sel / 8.)) + .5) / vec2(8., 12.) + uv * s, gx * s, gy * s).rgb; kasarK = .55; pancar = dasar * .20; } }
            else if (pola == 11) { float halusK = 1. - smoothstep(.18, .55, max(abs(gx.x), abs(gy.x)) * 4.2); dasar *= 1. - .30 * halusK * (.5 - .5 * cos(uv.x * 26.4)); kasarK = .50; logamK = .10; }
            else if (pola == 12 && sampingK) { vec2 nk = max(vec2(1.), floor(uk / vec2(1.05, 1.35) + .5)), f = fract((uv / uk + .5) * nk), s = uk / nk; float d = min(min(f.x, 1. - f.x) * s.x, min(f.y, 1. - f.y) * s.y), kc = smoothstep(.05, .08, d); vec3 kaca = mix(vec3(.045, .07, .085), vec3(.20, .30, .34), smoothstep(-.6, .6, uv.y / uk.y + .5 * sin(uv.x * .9 + sd))); dasar = mix(dasar, kaca, kc); kasarK = mix(kasarK, .16, kc); pancar = vec3(1., .52, .17) * vData.y * kc * (.26 + .40 * smoothstep(.5, -.5, uv.y / uk.y)); }
            else if (pola == 13 && sampingK) { if (uk.x > .45 && abs(uv.y) < uk.y * .5 - .13 && abs(uv.x) < uk.x * .5 - .08 && abs(fract(uv.x * 3.4) - .5) > .20) discard; kasarK = .5; }
            else if (pola == 14) { float hel = ns3(uv * 4.5 + sd) * .55 + ns3(uv * 12. + sd) * .45; vec2 tp = abs(uv / uk); if (hel < .38 + .42 * smoothstep(.22, .52, max(tp.x, tp.y))) discard; dasar *= .45 + 1.05 * hel; }
            else if (sampingK && (pola == 4 || pola == 8 || pola == 9)) {
              vec2 c = uv / uk; 
              if (pola == 4) { vec2 b = vec2(.27, .33) * uk; float d = kotak2(uv, b); vec3 kc = mix(vec3(.07, .10, .11), vec3(.16, .25, .27), smoothstep(-.5, .5, c.y + c.x * .5)); float palang = min(abs(uv.x), abs(uv.y + uk.y * .06)); float dl = step(d, 0.);
                float ny = vData.y * dl * smoothstep(.02, .05, palang); dasar = mix(dasar, vec3(.24, .16, .10), smoothstep(.11, .08, d)); dasar = mix(dasar, kc, dl * smoothstep(.02, .05, palang)); kasarK = mix(kasarK, .18, dl); pancar = vec3(1., .60, .22) * ny * (1.25 + .3 * sin(uWaktuK * 1.7 + sd * 5.)); }
              else if (pola == 8) { vec2 q = uv; q.y += uk.y * .05; float d = kotak2(q, vec2(.36, .46) * uk); float p = fract(uv.x * 4.); dasar = mix(dasar, vec3(.30, .17, .09) * (.75 + .4 * smoothstep(.0, .14, min(p, 1. - p))), smoothstep(.02, -.02, d)); dasar = mix(dasar, vec3(.16, .11, .08), smoothstep(.10, .06, abs(d))); }
              else { float r = length(uv); float R = min(uk.x, uk.y) * .44; dasar = mix(dasar, vec3(.95, .91, .80), smoothstep(R, R - .04, r)); dasar = mix(dasar, vec3(.72, .50, .16), smoothstep(.07, .03, abs(r - R))); float a = atan(uv.x, uv.y); float tk = step(.90, cos(a * 12.)) * step(R * .74, r) * step(r, R * .9);
                float j1 = step(abs(uv.x * cos(.9) - uv.y * sin(.9)), .045) * step(0., uv.x * sin(.9) + uv.y * cos(.9)) * step(r, R * .5), a2 = uWaktuK * .1, j2 = step(abs(uv.x * cos(a2) - uv.y * sin(a2)), .03) * step(0., uv.x * sin(a2) + uv.y * cos(a2)) * step(r, R * .74); dasar = mix(dasar, vec3(.10, .09, .08), clamp(tk + j1 + j2, 0., 1.)); pancar = vec3(1., .85, .55) * smoothstep(R, R - .04, r) * .22 * vData.y * (1. - clamp(tk + j1 + j2, 0., 1.)); } }
            float tepiK = min(min(uk.x * .5 - abs(uv.x), uk.y * .5 - abs(uv.y)), .3); if (pola != 10 && pola != 14) dasar *= mix(.80, 1., smoothstep(0., .07, tepiK));
            dasar = mix(dasar, vec3(.045, .038, .034), vData.z * (.55 + .45 * noda)); pancar *= 1. - vData.z; pancar += vec3(1., .30, .05) * smoothstep(.55, 1., vData.z) * smoothstep(.62, .80, ns3(uv * 3.2 + sd)) * .9;
            diffuseColor.rgb = dasar * (1. - uWilK * .45);`)
          .replace('#include <roughnessmap_fragment>', 'float roughnessFactor = kasarK;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = logamK;')
          .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance += pancar + vec3(.36, .28, .95) * uWilK * pow(1. - max(dot(normalize(vNormal), normalize(vViewPosition)), 0.), 3.) * .8;');
      };
      mat.customProgramCacheKey = () => 'potongan';
      const m = new THREE.InstancedMesh(g, mat, kap); m.instanceMatrix.setUsage(THREE.DynamicDrawUsage); m.castShadow = m.receiveShadow = true; m.frustumCulled = false;
      for (let i = 0; i < kap; i++) m.setMatrixAt(i, NOL); m.setColorAt(0, new THREE.Color('#fff'));
      m.count = 0; this.scene.add(m); this.inst[k] = { m, d, bebas: Array.from({ length: kap }, (_, i) => kap - 1 - i), kotor: true, atas: 0, warnaKotor: true };
    }
  }

  // ------------------------------------------------------------------ membangun
  tambah({ jenis, x, z, rot = 0, lindungi = false, y = null, tumbuh = true, skala = 1 }) {
    const S = susun(jenis, this.tema, this.acak), R = this.R;
    const b = { jenis, nama: NAMA_BANGUNAN[jenis], x, z, rot, lindungi, skala, isi: [], berdiri: 0, awal: 0, runtuh: false, cek: false, lahir: this.waktu, tumbuh, pusatPutar: S.pusatPutar || null, rapuh: !!S.rapuh, sudut: 0, id: (this.idB = (this.idB || 0) + 1) };
    b.pos = V(x, (y ?? tinggi(x, z)) + (S.melayang ? S.melayang : 0), z); b.q = new THREE.Quaternion().setFromAxisAngle(V(0, 1, 0), rot);
    b.body = this.w.createRigidBody(R.RigidBodyDesc.fixed().setTranslation(b.pos.x, b.pos.y, b.pos.z).setRotation(b.q));
    const warna = new THREE.Color(); let atas = 0, luar = 0;
    for (const p of S.isi) {
      const I = this.inst[p.geo], slot = I.bebas.pop(); if (slot === undefined) continue;
      const c = { b, geo: p.geo, slot, l: V(p.x, p.y, p.z).multiplyScalar(skala), lq: new THREE.Quaternion().setFromEuler(_e.set(p.rx, p.ry, p.rz, 'YXZ')), u: V(p.w, p.h, p.d).multiplyScalar(skala), pola: p.pola, akar: !!p.akar, putar: !!p.putar, diam: true, tetangga: [], hangus: 0, seed: p.tanda ?? this.acak(), nyala: p.pola === 4 || p.pola === 9 || p.pola === 12 ? (this.acak() > 0.3 ? 1 : 0) : 0 };
      // AABB lokal (untuk mencari tetangga & penopang)
      const M = _m.makeRotationFromQuaternion(c.lq).elements, h = c.u; c.a = V((Math.abs(M[0]) * h.x + Math.abs(M[4]) * h.y + Math.abs(M[8]) * h.z) / 2, (Math.abs(M[1]) * h.x + Math.abs(M[5]) * h.y + Math.abs(M[9]) * h.z) / 2, (Math.abs(M[2]) * h.x + Math.abs(M[6]) * h.y + Math.abs(M[10]) * h.z) / 2);
      c.vol = h.x * h.y * h.z; if (!S.melayang && c.l.y - c.a.y < 0.45) c.akar = true;
      warna.set(p.warna).multiplyScalar(0.94 + this.acak() * 0.12); I.m.setColorAt(slot, warna); I.warnaKotor = true; I.d.setXYZW(slot, c.pola, c.nyala, 0, c.seed); I.d.needsUpdate = true; I.atas = Math.max(I.atas, slot + 1); I.m.count = I.atas;
      c.warna = warna.getHex();
      this._collider(c); b.isi.push(c); atas = Math.max(atas, c.l.y + c.a.y); luar = Math.max(luar, Math.hypot(c.l.x, c.l.z) + Math.max(c.a.x, c.a.z) * 0.7);
    }
    const n = b.isi.length;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) { const A = b.isi[i], B = b.isi[j], t = 0.16; if (Math.abs(A.l.x - B.l.x) < A.a.x + B.a.x + t && Math.abs(A.l.y - B.l.y) < A.a.y + B.a.y + t && Math.abs(A.l.z - B.l.z) < A.a.z + B.a.z + t) { A.tetangga.push(B); B.tetangga.push(A); } }
    b.berdiri = b.awal = n; b.tinggi = atas; b.jari = luar; b.pusat = V(b.pos.x, b.pos.y + (S.melayang ? 1 : atas * 0.5), b.pos.z); b.radius = Math.hypot(luar, atas * 0.5); b.melayang = !!S.melayang;
    b.lapis = {}; for (const c of b.isi) if (!c.akar || !b.melayang) { const k = Math.floor(c.l.y / 1.8); (b.lapis[k] = b.lapis[k] || { n: 0 }).n++; }
    // tetangga yang hanya bersentuhan lewat bilah kincir tidak menopang
    this._gambarB(b, tumbuh ? 0 : 1); this.bangunan.push(b); return b;
  }
  _collider(c) {
    const R = this.R, u = c.u, d = c.geo === 'silinder' ? R.ColliderDesc.cylinder(u.y * 0.48, u.x * 0.48) : R.ColliderDesc.cuboid(u.x * 0.48, u.y * 0.48, u.z * 0.48);
    d.setTranslation(c.l.x, c.l.y, c.l.z).setRotation(c.lq).setFriction(0.8).setCollisionGroups(grup(G_BANGUNAN, G_PUING)); c.col = this.w.createCollider(d, c.b.body);
  }
  _set(c, m) { const I = this.inst[c.geo]; I.m.setMatrixAt(c.slot, m); I.kotor = true; }
  _data(c) { const I = this.inst[c.geo]; I.d.setXYZW(c.slot, c.pola, c.nyala, c.hangus, c.seed); I.d.needsUpdate = true; }
  _gambarB(b, k) {                                     // k = kemajuan tumbuh 0..1+ ; potongan bawah muncul dulu
    b.siap = k >= 1;
    for (const c of b.isi) if (c.diam) {
      const t = Math.max(0, Math.min(1, k * 1.9 - (c.l.y / (b.tinggi + 0.1)) * 0.9)), e = t < 1 ? 1 - Math.pow(1 - t, 3) : 1, p = t < 1 ? Math.sin(t * Math.PI) * 0.12 : 0;
      _v.copy(c.l); _q.copy(c.lq); if (c.putar && b.pusatPutar) this._putarBilah(b, c);
      _v.y -= (1 - e) * (3 + c.l.y * 0.4); _v.applyQuaternion(b.q).add(b.pos); _q.premultiply(b.q); this._set(c, _m.compose(_v, _q, _s.copy(c.u).multiplyScalar(Math.max(0.001, e + p))));
    }
  }
  _putarBilah(b, c) { const P = _w.set(...b.pusatPutar).multiplyScalar(b.skala); _v.sub(P).applyAxisAngle(ZP, b.sudut).add(P); _q.premultiply(_q2.setFromAxisAngle(ZP, b.sudut)); }

  kosongkan() { for (const b of [...this.bangunan]) this.buang(b); for (const p of [...this.puing]) this._buangPuing(p); }
  buang(b) { for (const c of b.isi) if (c.diam) { this._bebas(c); } this.w.removeRigidBody(b.body); this.bangunan.splice(this.bangunan.indexOf(b), 1); b.mati = true; }
  _bebas(c) { this._set(c, NOL); this.inst[c.geo].bebas.push(c.slot); c.slot = -1; }

  posisi(c, out = V()) { return out.copy(c.l).applyQuaternion(c.b.q).add(c.b.pos); }

  // ------------------------------------------------------------------ melepas potongan
  _lepas(list, atur) {                                 // list potongan -> satu badan dinamis; atur(badan, pusat)
    if (!list.length) return null;
    const R = this.R, pus = V(); let vol = 0; const P = list.map(c => { const p = this.posisi(c); if (c.putar && c.b.pusatPutar) { _v.copy(c.l); _q.identity(); this._putarBilah(c.b, c); p.copy(_v).applyQuaternion(c.b.q).add(c.b.pos); } pus.addScaledVector(p, c.vol); vol += c.vol; return p; });
    pus.multiplyScalar(1 / vol);
    const rb = this.w.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(pus.x, pus.y, pus.z).setLinearDamping(0.06).setAngularDamping(0.35).setCcdEnabled(false));
    const isi = list.map((c, i) => {
      const o = P[i].sub(pus), q = c.lq.clone(); if (c.putar && c.b.pusatPutar) q.premultiply(_q2.setFromAxisAngle(ZP, c.b.sudut)); q.premultiply(c.b.q); const u = c.u;
      if (c.diam) { c.diam = false; c.b.berdiri--; this.w.removeCollider(c.col, false); c.col = null; c.b.cek = true; if (c.nyala) { c.nyala = 0; this._data(c); } }
      const d = c.geo === 'silinder' ? R.ColliderDesc.cylinder(u.y * 0.45, u.x * 0.45) : R.ColliderDesc.cuboid(u.x * 0.45, u.y * 0.45, u.z * 0.45);
      this.w.createCollider(d.setTranslation(o.x, o.y, o.z).setRotation(q).setFriction(0.75).setRestitution(0.12).setDensity(1).setCollisionGroups(grup(G_PUING, 0xffff)), rb); return { c, o, q };
    });
    const p = { rb, isi, umur: 0, diam: 0, hilang: -1, vol, vl: V(), kecil: vol < 1.2, tahan: 0, pos: pus.clone(), jari: Math.cbrt(vol) * 0.62 }; this.puing.push(p); if (atur) atur(rb, pus, p); const v = rb.linvel(); p.vl.set(v.x, v.y, v.z); return p;
  }
  _pecah(p, daya = 1) {                                 // pecahkan gugus jadi kelompok kecil
    const v = p.rb.linvel(), w = p.rb.angvel(), t = p.rb.translation(), r = p.rb.rotation(), qb = new THREE.Quaternion(r.x, r.y, r.z, r.w); const sisa = new Set(p.isi); const padat = this.puing.length > this.maks * 0.75;
    const baru = []; p.mati = true; this.w.removeRigidBody(p.rb); this.puing.splice(this.puing.indexOf(p), 1);
    for (const it of p.isi) {
      if (!sisa.has(it)) continue; const kel = [it]; sisa.delete(it); let n = (this.acak() < 0.55 ? 1 : this.acak() < 0.7 ? 2 : 4) * (padat ? 3 : 1);
      for (let i = 0; i < kel.length && kel.length < n; i++) for (const tt of p.isi) if (sisa.has(tt) && kel[i].c.tetangga.includes(tt.c)) { kel.push(tt); sisa.delete(tt); if (kel.length >= n) break; }
      baru.push(kel);
    }
    const hasil = [];
    for (const kel of baru) {
      const R = this.R, pus = V(); let vol = 0; for (const k of kel) { pus.addScaledVector(k.o, k.c.vol); vol += k.c.vol; } pus.multiplyScalar(1 / vol); const pw = pus.clone().applyQuaternion(qb).add(_v.set(t.x, t.y, t.z));
      const rb = this.w.createRigidBody(R.RigidBodyDesc.dynamic().setTranslation(pw.x, pw.y, pw.z).setRotation(qb).setLinearDamping(0.06).setAngularDamping(0.35));
      const isi = kel.map(k => { const o = k.o.clone().sub(pus), u = k.c.u, d = k.c.geo === 'silinder' ? R.ColliderDesc.cylinder(u.y * 0.45, u.x * 0.45) : R.ColliderDesc.cuboid(u.x * 0.45, u.y * 0.45, u.z * 0.45); this.w.createCollider(d.setTranslation(o.x, o.y, o.z).setRotation(k.q).setFriction(0.75).setRestitution(0.12).setDensity(1).setCollisionGroups(grup(G_PUING, 0xffff)), rb); return { c: k.c, o, q: k.q }; });
      const rr = pus.clone().applyQuaternion(qb), a = () => (this.acak() - 0.5) * 5 * daya;
      const vb = { x: v.x + w.y * rr.z - w.z * rr.y + a(), y: v.y + w.z * rr.x - w.x * rr.z + Math.abs(a()) * 0.8, z: v.z + w.x * rr.y - w.y * rr.x + a() }; rb.setLinvel(vb, true); rb.setAngvel({ x: w.x + a(), y: w.y + a(), z: w.z + a() }, true);
      const np = { rb, isi, umur: 0, diam: 0, hilang: -1, vol, vl: V(vb.x, vb.y, vb.z), kecil: vol < 1.2, tahan: 0.12, pos: pw, jari: Math.cbrt(vol) * 0.62 }; this.puing.push(np); hasil.push(np);
    }
    this.saat.pecah(V(t.x, t.y, t.z), p.vol); return hasil;
  }
  _buangPuing(p) { const i = this.puing.indexOf(p); if (i < 0) return; this.puing.splice(i, 1); this.w.removeRigidBody(p.rb); for (const k of p.isi) this._bebas(k.c); p.mati = true; }

  // ------------------------------------------------------------------ jurus terhadap kota
  // ledakan bola: potongan di dalam r lepas & terlempar, puing sampai 2r terdorong
  ledak(pos, r, kuat, { angkat = 0.35, hangus = 0, sebab = null, arah = null } = {}) {
    let n = 0;
    for (const b of [...this.bangunan]) {
      if (b.pusat.distanceTo(pos) > b.radius + r) continue;
      const kena = []; for (const c of b.isi) if (c.diam) { const p = this.posisi(c, _w), d = Math.max(0, p.distanceTo(pos) - Math.cbrt(c.vol) * 0.35); if (d < r) kena.push([c, d]); else if (hangus && d < r * 1.5) { c.hangus = Math.max(c.hangus, hangus * (1 - (d - r) / (r * 0.5)) * 0.8); this._data(c); } }
      if (!kena.length) continue; b.sebab = sebab; n += kena.length;
      const pakai = new Set(kena.map(k => k[0])), ukur = kena.length > 70 || this.puing.length > this.maks * 0.7 ? 3 : 1.6;
      for (const [c, d] of kena) { if (!pakai.has(c)) continue; const kel = [c]; pakai.delete(c); while (kel.length < ukur && this.acak() < 0.62) { const t = c.tetangga.find(t => pakai.has(t)); if (!t) break; kel.push(t); pakai.delete(t); }
        for (const k of kel) if (hangus) { k.hangus = Math.max(k.hangus, hangus * (1 - d / r * 0.6)); this._data(k); }
        this._lepas(kel, (rb, p) => { const a = _v.subVectors(p, pos); const L = a.length() || 1; a.multiplyScalar(1 / L); if (arah) a.lerp(arah, 0.45).normalize(); a.y += angkat; const f = kuat * (1.15 - 0.75 * Math.min(1, L / r)) * (0.7 + this.acak() * 0.6); rb.setLinvel({ x: a.x * f, y: a.y * f, z: a.z * f }, true); rb.setAngvel({ x: (this.acak() - 0.5) * 9, y: (this.acak() - 0.5) * 9, z: (this.acak() - 0.5) * 9 }, true); }); }
      this.saat.lepas(b, kena.length, pos);
    }
    for (const p of [...this.puing]) { if (p.mati || p.umur < 0.02) continue; const L = p.pos.distanceTo(pos); if (L > r * 2 + 1) continue; if (p.isi.length > 3 && L < r + p.jari) { for (const q of this._pecah(p, 1.5)) this._dorong(q, pos, r * 2, kuat, angkat); } else this._dorong(p, pos, r * 2, kuat, angkat); }
    return n;
  }
  _dorong(p, pos, r, kuat, angkat) { const a = _v.subVectors(p.pos, pos), L = a.length() || 1; if (L > r) return; a.multiplyScalar(1 / L); a.y += angkat; const f = kuat * (1 - L / r) * 0.9, v = p.rb.linvel(); p.rb.setLinvel({ x: v.x + a.x * f, y: v.y + a.y * f, z: v.z + a.z * f }, true); p.diam = 0; p.tahan = 0.1; }

  // sumur gravitasi: mencabuti potongan dan memutar puing ke pusat
  sedot(pos, r, kuat, dt, sebab = null) {
    let n = 0; const jatah = dt * (26 + r * 9);
    this._hut = (this._hut || 0) + jatah;
    for (const b of this.bangunan) {
      if (!b.siap && b.tumbuh) continue; const db = b.pusat.distanceTo(pos); if (db > b.radius + r) continue;
      const cal = []; for (const c of b.isi) if (c.diam) { const d = this.posisi(c, _w).distanceTo(pos); if (d < r) cal.push([d + this.acak() * 2.2, c]); } if (!cal.length) continue; cal.sort((a, b) => a[0] - b[0]);
      let k = 0; while (this._hut > 1 && k < cal.length) { const kel = [cal[k++][1]]; this._hut--; if (this.acak() < 0.4 && k < cal.length && kel[0].tetangga.includes(cal[k][1])) kel.push(cal[k++][1]); n += kel.length; b.sebab = sebab; this._lepas(kel, (rb, p) => { const a = _v.subVectors(pos, p).normalize(); rb.setLinvel({ x: a.x * 5, y: a.y * 5 + 2, z: a.z * 5 }, true); rb.setAngvel({ x: (this.acak() - 0.5) * 6, y: (this.acak() - 0.5) * 6, z: (this.acak() - 0.5) * 6 }, true); }); }
      if (k) this.saat.lepas(b, k, pos);
    }
    if (this._hut > 6) this._hut = 6;
    for (const p of [...this.puing]) {
      const a = _v.subVectors(pos, p.pos), L = a.length(); if (L > r * 1.7) continue; if (p.isi.length > 6 && L < r) { this._pecah(p, 0.6); continue; }
      a.multiplyScalar(1 / Math.max(L, 0.3)); const t = _w.set(-a.z, 0, a.x), k = kuat * (1 - Math.min(1, L / (r * 1.7)) * 0.6), v = p.rb.linvel(), mau = L < 2.2 ? 0 : k, tw = L < 2.2 ? 9 : k * 0.72, c = Math.min(1, dt * 5.5);
      p.rb.setLinvel({ x: v.x + (a.x * mau + t.x * tw - v.x) * c, y: v.y + (a.y * mau - v.y) * c + 15 * dt, z: v.z + (a.z * mau + t.z * tw - v.z) * c }, true); p.diam = 0; p.tahan = 0.3; p.umur = Math.min(p.umur, 4);
    }
    return n;
  }
  puingDalam(pos, r) { return this.puing.filter(p => p.pos.distanceTo(pos) < r); }

  // hapus lenyap semua dalam tabung a-b berjari-jari r
  lenyapkan(a, b, r, saatHilang, sebab = null) {
    const ab = V().subVectors(b, a), L2 = ab.lengthSq() || 1, dalam = p => { const t = Math.max(0, Math.min(1, _v.subVectors(p, a).dot(ab) / L2)); return _v.copy(a).addScaledVector(ab, t).distanceTo(p); }; let n = 0;
    for (const bb of this.bangunan) {
      let k = 0; for (const c of bb.isi) if (c.diam) { const p = this.posisi(c, _w), d = dalam(p); if (d < r) { saatHilang?.(p, c); c.diam = false; bb.berdiri--; this.w.removeCollider(c.col, false); c.col = null; this._bebas(c); k++; } else if (d < r * 1.35) { c.hangus = Math.max(c.hangus, 0.9); this._data(c); } }
      if (k) { bb.isi = bb.isi.filter(c => c.slot >= 0); bb.cek = true; bb.sebab = sebab; n += k; this.saat.lepas(bb, k, a); }
    }
    for (const p of [...this.puing]) if (dalam(p.pos) < r) { saatHilang?.(p.pos, p.isi[0].c); this._buangPuing(p); n++; }
    return n;
  }
  // potong bangunan dengan bidang (titik, normal): ikatan yang menyeberang bidang putus, bagian atas meluncur
  tebas(b, titik, normal, arah, sebab = null) {
    const sisi = c => _v.subVectors(this.posisi(c, _w), titik).dot(normal); let putus = 0; const S = new Map(); for (const c of b.isi) S.set(c, sisi(c));
    for (const c of b.isi) if (c.diam) c.tetangga = c.tetangga.filter(t => { const ok = S.get(c) * S.get(t) > 0; if (!ok) putus++; return ok; });
    if (putus) for (const c of b.isi) if (S.get(c) > 0) c.akar = false;   // tiang yang terpotong tidak lagi menopang bagian atas
    if (putus) { b.cek = true; b.sebab = sebab; b.geser = { arah: arah.clone(), n: normal.clone() }; } return putus;
  }

  // ------------------------------------------------------------------ penopang & keruntuhan
  _periksa(b) {
    b.cek = false; const berdiri = b.isi.filter(c => c.diam); if (!berdiri.length) { this._tandaiRuntuh(b); return; }
    const kena = new Set(), antre = berdiri.filter(c => c.akar); antre.forEach(c => kena.add(c));
    for (let i = 0; i < antre.length; i++) for (const t of antre[i].tetangga) if (t.diam && !kena.has(t)) { kena.add(t); antre.push(t); }
    // lapisan yang tinggal sedikit tidak kuat menahan bagian di atasnya
    if (!b.melayang && kena.size) { const hit = {}; for (const c of kena) { const k = Math.floor(c.l.y / 1.8); hit[k] = (hit[k] || 0) + 1; } const ks = Object.keys(b.lapis).map(Number).sort((x, y) => x - y);
      for (const k of ks) { const ada = hit[k] || 0, L = b.lapis[k].n; const cs = [...kena].filter(c => Math.floor(c.l.y / 1.8) === k); let roboh = ada < L * 0.52;
        if (!roboh && ada < L * 0.86) { const cx = cs.reduce((s, c) => s + c.l.x, 0) / ada, cz = cs.reduce((s, c) => s + c.l.z, 0) / ada; if (Math.hypot(cx, cz) > b.jari * 0.17) roboh = true; }
        if (roboh) { const batas = (k + (ada < 2 ? 0 : 0.5)) * 1.8; let atas = 0; for (const c of [...kena]) if (c.l.y > batas) { kena.delete(c); atas++; } if (atas) { const m = V(); for (const c of cs) m.add(c.l); if (ada) m.multiplyScalar(1 / ada); b.miring = m.multiplyScalar(-1).setY(0); } break; } } }
    const lepas = berdiri.filter(c => !kena.has(c)); const total = kena.size < b.awal * 0.40; if (total && !b.runtuh) { for (const c of kena) if (this.acak() < 0.8 || !c.akar) lepas.push(c); }
    if (lepas.length) {
      const S = new Set(lepas), g = b.geser, miring = b.miring; b.geser = null; b.miring = null;
      while (S.size) { const [c0] = S, kecil = total && b.rapuh ? 1 + Math.floor(this.acak() * 6) : 0; const kel = [c0]; S.delete(c0); for (let i = 0; i < kel.length && kel.length < (kecil || 90); i++) for (const t of kel[i].tetangga) if (S.has(t) && (!kecil || kel.length < kecil)) { S.delete(t); kel.push(t); }
        this._lepas(kel, (rb, p, o) => { o.tahan = 0.05; if (g) { const a = V().copy(g.arah).addScaledVector(g.n, -g.arah.dot(g.n)).normalize().multiplyScalar(4.5); rb.setLinvel({ x: a.x, y: a.y, z: a.z }, true); rb.setAngvel({ x: a.z * 0.07, y: 0, z: -a.x * 0.07 }, true); } else if (miring && miring.lengthSq() > 0.1) { const m = miring.clone().applyQuaternion(b.q).normalize(); rb.setAngvel({ x: m.z * 0.55, y: 0, z: -m.x * 0.55 }, true); } else rb.setAngvel({ x: (this.acak() - 0.5) * 0.5, y: 0, z: (this.acak() - 0.5) * 0.5 }, true); }); }
      b.cek = false; if (b.berdiri < b.awal * 0.40) this._tandaiRuntuh(b);
    } else if (total) this._tandaiRuntuh(b);
  }
  _tandaiRuntuh(b) { if (b.runtuh) return; b.runtuh = true; b.tRuntuh = this.waktu; this.saat.runtuh(b); }

  // ------------------------------------------------------------------ tiap frame
  langkah(dt, waktu) {
    if (dt <= 0) return; this.waktu += dt; this.uW.value = waktu;
    this.w.timestep = Math.min(1 / 40, Math.max(1e-4, dt)); this.w.step();
    for (const b of this.bangunan) {
      if (!b.siap) this._gambarB(b, (this.waktu - b.lahir) / 1.5); else if (b.pusatPutar && !b.runtuh) { b.sudut += dt * 0.7; for (const c of b.isi) if (c.putar && c.diam) { _v.copy(c.l); _q.copy(c.lq); this._putarBilah(b, c); _v.applyQuaternion(b.q).add(b.pos); _q.premultiply(b.q); this._set(c, _m.compose(_v, _q, _s.copy(c.u))); } }
      if (b.cek) this._periksa(b);
    }
    let lebih = this.puing.length - this.maks; const G = 15;
    for (const p of [...this.puing]) {
      if (p.mati) continue; p.umur += dt; p.tahan -= dt; const v = p.rb.linvel(), t = p.rb.translation(); const tidur = p.rb.isSleeping(); p.pos.set(t.x, t.y, t.z);
      if (!tidur) {
        const dv = Math.hypot(v.x - p.vl.x, v.y - p.vl.y + G * dt, v.z - p.vl.z), laju = Math.hypot(v.x, v.y, v.z), dulu = p.vl.length();
        if (p.tahan <= 0 && dv > 4.2) { this.saat.hantam(p.pos, dv, p.vol); if (p.isi.length > 1 && dv > 5) { p.vl.set(v.x, v.y, v.z); this._pecah(p, Math.min(1.4, dv / 14)); continue; } }
        if (p.peluru > 0 || dulu > 17) this._tabrak(p, dulu);
        if (p.mati) continue; p.vl.set(v.x, v.y, v.z); p.diam = laju < 0.6 ? p.diam + dt : 0; if (t.y < -25 || Math.abs(t.x) > 200 || t.z < -260 || t.z > 90) { this._buangPuing(p); continue; }
      } else p.diam += dt;
      if (p.hilang < 0 && (p.diam > 11 || (lebih > 0 && p.umur > 1.2 && (p.diam > 0.4 || p.umur > 5)))) { p.hilang = 0; lebih--; }
      if (p.hilang >= 0) { p.hilang += dt * 1.4; if (p.hilang >= 1) { this._buangPuing(p); continue; } }
      if (!tidur || p.hilang >= 0 || !p.pernah) { p.pernah = true; const r = p.rb.rotation(), q = _q3.set(r.x, r.y, r.z, r.w), k = p.hilang >= 0 ? 1 - p.hilang : 1; for (const it of p.isi) { _v.copy(it.o).applyQuaternion(q).add(p.pos); _q.copy(q).multiply(it.q); this._set(it.c, _m.compose(_v, _q, _s.copy(it.c.u).multiplyScalar(Math.max(k, 0.001)))); } }
    }
    this.sinkron();
  }
  // puing cepat yang menabrak bangunan lain ikut merusaknya
  _tabrak(p, laju) {
    for (const b of this.bangunan) {
      if (b.runtuh || b.pusat.distanceTo(p.pos) > b.radius + p.jari + 1) continue;
      for (const c of b.isi) if (c.diam) { const d = this.posisi(c, _w).distanceTo(p.pos); if (d < p.jari + Math.cbrt(c.vol) * 0.62 + 0.35) {
        const besar = Math.min(3.4, 0.7 + p.jari * 1.1 + laju * 0.022) * (p.peluru > 0 ? 1.45 : 0.8), pos = p.pos.clone(), v = p.rb.linvel(); const arah = V(v.x, v.y, v.z).normalize(); if (p.peluru > 0) p.peluru--; p.rb.setLinvel({ x: v.x * 0.35, y: v.y * 0.35 + 2, z: v.z * 0.35 }, true); p.vl.set(v.x * 0.35, v.y * 0.35 + 2, v.z * 0.35); p.tahan = 0.15;
        this.saat.hantam(pos, laju, p.vol * 2, true); this.ledak(pos, besar, Math.min(17, laju * 0.4), { arah, sebab: p.sebab || null }); return; } }
    }
  }
  sinkron() { for (const I of Object.values(this.inst)) { if (I.kotor) { I.m.instanceMatrix.needsUpdate = true; I.kotor = false; } if (I.warnaKotor) { I.m.instanceColor.needsUpdate = true; I.warnaKotor = false; } } }

  // sinar bidik: bangunan yang paling dekat dengan arah bidik
  bidik(asal, arah, maks = 170) {
    let baik = null, skor = 1e9;
    for (const b of this.bangunan) { if (b.runtuh) continue; const o = _v.subVectors(b.pusat, asal), t = o.dot(arah); if (t < 4 || t > maks) continue; const d = o.addScaledVector(arah, -t).length(), s = Math.max(0, d - b.radius * 0.55) / t; if (s < 0.085 && s * 10 + t * 0.002 < skor) { skor = s * 10 + t * 0.002; baik = b; } } return baik;
  }
}
const ZP = V(0, 0, 1), _q2 = new THREE.Quaternion(), _q3 = new THREE.Quaternion();
