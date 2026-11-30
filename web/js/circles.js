// Lingkaran sihir: tekstur rune prosedural (desain sendiri), beberapa lapis berputar, menghadap arah telapak.
import * as THREE from 'three';

function rng(seed) {
  let s = seed >>> 0;
  return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
}

// Satu "rune" buatan: 2-4 goresan garis/busur di dalam kotak kecil
function glyph(ctx, x, y, sz, r) {
  ctx.save();
  ctx.translate(x, y);
  const n = 2 + Math.floor(r() * 3);
  ctx.beginPath();
  ctx.moveTo(0, -sz * 0.5); ctx.lineTo(0, sz * 0.5);  // tulang tegak
  for (let i = 0; i < n; i++) {
    const k = r();
    const yy = (r() - 0.5) * sz;
    if (k < 0.4) { ctx.moveTo(0, yy); ctx.lineTo((r() < 0.5 ? -1 : 1) * sz * 0.4, yy + (r() - 0.5) * sz * 0.5); }
    else if (k < 0.7) { ctx.moveTo(sz * 0.3, yy); ctx.arc(0, yy, sz * 0.3, 0, Math.PI * (0.5 + r())); }
    else { ctx.moveTo(-sz * 0.35, yy); ctx.lineTo(sz * 0.35, yy); }
  }
  ctx.stroke();
  if (r() < 0.4) { ctx.beginPath(); ctx.arc(0, (r() - 0.5) * sz, sz * 0.08, 0, Math.PI * 2); ctx.fill(); }
  ctx.restore();
}

function canvasTex(draw, size = 1024) {
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const ctx = c.getContext('2d');
  ctx.translate(size / 2, size / 2);
  ctx.strokeStyle = ctx.fillStyle = '#fff';
  ctx.lineCap = 'round';
  draw(ctx, size / 2);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}

function ring(ctx, r, w) { ctx.lineWidth = w; ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.stroke(); }

function star(ctx, R, n, step, w) {
  ctx.lineWidth = w;
  ctx.beginPath();
  for (let i = 0; i <= n; i++) {
    const a = -Math.PI / 2 + (i * step % n) * 2 * Math.PI / n;
    i ? ctx.lineTo(Math.cos(a) * R, Math.sin(a) * R) : ctx.moveTo(Math.cos(a) * R, Math.sin(a) * R);
  }
  ctx.stroke();
}

export const TEX = {};
export function makeTextures() {
  TEX.outer = canvasTex((ctx, R) => {
    const r = rng(7);
    ring(ctx, R * 0.97, 7); ring(ctx, R * 0.94, 2.5); ring(ctx, R * 0.8, 5); ring(ctx, R * 0.77, 2);
    ctx.lineWidth = 3;
    const n = 36;
    for (let i = 0; i < n; i++) {
      const a = i / n * Math.PI * 2;
      ctx.save(); ctx.rotate(a);
      glyph(ctx, 0, -R * 0.87, R * 0.085, r);
      ctx.restore();
    }
    for (let i = 0; i < 120; i++) {         // tanda kecil di tepi
      const a = i / 120 * Math.PI * 2, l = i % 10 === 0 ? 0.05 : 0.02;
      ctx.lineWidth = i % 10 === 0 ? 4 : 2;
      ctx.beginPath(); ctx.moveTo(Math.cos(a) * R * 0.77, Math.sin(a) * R * 0.77);
      ctx.lineTo(Math.cos(a) * R * (0.77 - l), Math.sin(a) * R * (0.77 - l)); ctx.stroke();
    }
  });
  TEX.middle = canvasTex((ctx, R) => {
    ring(ctx, R * 0.66, 4);
    star(ctx, R * 0.66, 12, 5, 3.5);
    star(ctx, R * 0.66, 4, 1, 3);
    ctx.save(); ctx.rotate(Math.PI / 4); star(ctx, R * 0.66, 4, 1, 3); ctx.restore();
    for (let i = 0; i < 12; i++) {
      const a = -Math.PI / 2 + i * Math.PI / 6;
      ctx.lineWidth = 3;
      ctx.beginPath(); ctx.arc(Math.cos(a) * R * 0.66, Math.sin(a) * R * 0.66, R * 0.04, 0, Math.PI * 2); ctx.stroke();
    }
    ring(ctx, R * 0.5, 2.5);
  });
  TEX.inner = canvasTex((ctx, R) => {
    const r = rng(42);
    ring(ctx, R * 0.4, 5); ring(ctx, R * 0.36, 2);
    star(ctx, R * 0.36, 3, 1, 3);
    ctx.save(); ctx.rotate(Math.PI); star(ctx, R * 0.36, 3, 1, 3); ctx.restore();
    ring(ctx, R * 0.18, 3);
    ctx.lineWidth = 5;
    glyph(ctx, 0, 0, R * 0.2, r);
    for (let i = 0; i < 8; i++) {
      const a = i * Math.PI / 4;
      ctx.lineWidth = 2;
      ctx.beginPath(); ctx.moveTo(Math.cos(a) * R * 0.18, Math.sin(a) * R * 0.18);
      ctx.lineTo(Math.cos(a) * R * 0.36, Math.sin(a) * R * 0.36); ctx.stroke();
    }
  });
  TEX.clock = canvasTex((ctx, R) => {       // cincin jam untuk sihir waktu
    const r = rng(99);
    ring(ctx, R * 0.99, 3); ring(ctx, R * 0.9, 6);
    for (let i = 0; i < 60; i++) {
      const a = i / 60 * Math.PI * 2, big = i % 5 === 0;
      ctx.lineWidth = big ? 6 : 2;
      ctx.beginPath(); ctx.moveTo(Math.cos(a) * R * 0.9, Math.sin(a) * R * 0.9);
      ctx.lineTo(Math.cos(a) * R * (big ? 0.8 : 0.85), Math.sin(a) * R * (big ? 0.8 : 0.85)); ctx.stroke();
      if (big) { ctx.save(); ctx.rotate(a + Math.PI / 2); ctx.lineWidth = 3; glyph(ctx, 0, -R * 0.72, R * 0.07, r); ctx.restore(); }
    }
  });
  TEX.hand = canvasTex((ctx, R) => {        // jarum jam
    ctx.lineWidth = 10;
    ctx.beginPath(); ctx.moveTo(0, R * 0.1); ctx.lineTo(0, -R * 0.62); ctx.stroke();
    ctx.lineWidth = 6;
    ctx.beginPath(); ctx.moveTo(-R * 0.06, -R * 0.52); ctx.lineTo(0, -R * 0.66); ctx.lineTo(R * 0.06, -R * 0.52); ctx.stroke();
  }, 512);
  TEX.glow = canvasTex((ctx, R) => {        // cahaya lembut bulat
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, R);
    g.addColorStop(0, 'rgba(255,255,255,1)'); g.addColorStop(0.25, 'rgba(255,255,255,0.45)');
    g.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = g; ctx.fillRect(-R, -R, 2 * R, 2 * R);
  }, 256);
}

function layer(tex, color, scale = 1) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(2 * scale, 2 * scale),
    new THREE.MeshBasicMaterial({ map: tex, color, transparent: true, blending: THREE.AdditiveBlending,
                                  depthWrite: false, depthTest: false, side: THREE.DoubleSide }));
  m.renderOrder = 5;
  return m;
}

export class SpellCircle {
  constructor(scene, opts = {}) {
    this.group = new THREE.Group();
    this.color = new THREE.Color(opts.color || 0xff8a1e);
    this.intensity = opts.intensity || 2.4;
    this.glowK = opts.glow ?? 0.8;
    const bright = this.color.clone().multiplyScalar(this.intensity);
    this.layers = [
      layer(TEX.outer, bright, 1), layer(TEX.middle, bright.clone().multiplyScalar(0.9), 1),
      layer(TEX.inner, bright.clone().multiplyScalar(1.1), 1),
    ];
    this.speeds = opts.speeds || [0.35, -0.6, 1.1];
    this.layers.forEach((m, i) => { m.position.z = i * 0.02; this.group.add(m); });
    this.clock = layer(TEX.clock, new THREE.Color(0x8fd0ff).multiplyScalar(2.2), 1.28);
    this.hand = layer(TEX.hand, new THREE.Color(0xbfe6ff).multiplyScalar(2.5), 0.9);
    this.clock.material.opacity = this.hand.material.opacity = 0;
    this.group.add(this.clock, this.hand);
    this.glow = layer(TEX.glow, this.color.clone().multiplyScalar(0.6), 1.3);
    this.glow.position.z = -0.03;
    this.group.add(this.glow);
    this.group.visible = false;
    scene.add(this.group);
    this.k = 0;            // 0 = tertutup, 1 = terbuka penuh
    this.spin = 0;
    this.radius = 1;
    this.target = new THREE.Vector3();
    this.quat = new THREE.Quaternion();
    this.active = false;
    this.timeK = 0;
  }

  setColor(hex) {
    this.color.set(hex);
    const b = this.color.clone().multiplyScalar(this.intensity);
    this.layers[0].material.color.copy(b);
    this.layers[1].material.color.copy(b).multiplyScalar(0.9);
    this.layers[2].material.color.copy(b).multiplyScalar(1.1);
    this.glow.material.color.copy(this.color).multiplyScalar(0.6);
  }

  // pos: Vector3, normal: Vector3 (arah telapak), radius: dunia, spinExtra: putaran tambahan (sihir waktu)
  update(dt, active, pos, normal, radius, spinExtra = 0, timeK = 0) {
    this.active = active;
    if (active) {
      this.target.copy(pos);
      this.radius += (radius - this.radius) * Math.min(1, dt * 10);
      const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), normal);
      if (!this.group.visible) { this.group.position.copy(pos); this.quat.copy(q); }
      this.quat.slerp(q, Math.min(1, dt * 8));
    }
    this.k += ((active ? 1 : 0) - this.k) * Math.min(1, dt * (active ? 6 : 4));
    this.group.visible = this.k > 0.01;
    if (!this.group.visible) return;
    this.group.position.lerp(this.target, Math.min(1, dt * 18));
    this.spin += dt + spinExtra;
    const open = this.k < 1 ? 1 - Math.pow(1 - this.k, 3) : 1;
    const s = this.radius * (open + 0.08 * Math.sin(open * Math.PI));
    this.group.quaternion.copy(this.quat);
    this.group.scale.setScalar(s);
    this.layers.forEach((m, i) => { m.rotation.z = this.spin * this.speeds[i] + i; m.material.opacity = open; });
    this.glow.material.opacity = open * this.glowK;
    this.timeK += (timeK - this.timeK) * Math.min(1, dt * 6);
    this.clock.material.opacity = this.timeK * open;
    this.hand.material.opacity = this.timeK * open;
    this.clock.rotation.z = -this.spin * 0.2;
    this.hand.rotation.z = -this.spin * 3;
  }

  // Titik di tepi lingkaran (dunia) + arah singgung, untuk percikan
  rim(a, out, tangent, rr = 0.97) {
    const R = this.group.scale.x * rr;
    const u = new THREE.Vector3(1, 0, 0).applyQuaternion(this.group.quaternion);
    const v = new THREE.Vector3(0, 1, 0).applyQuaternion(this.group.quaternion);
    out.copy(this.group.position).addScaledVector(u, Math.cos(a) * R).addScaledVector(v, Math.sin(a) * R);
    tangent.copy(u).multiplyScalar(-Math.sin(a)).addScaledVector(v, Math.cos(a));
    return out;
  }
}
