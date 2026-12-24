// Layar yang retak lalu pecah seperti kaca: dipakai saat domain berakhir. Gambar terakhir layar difoto, ditempel ke kepingan, lalu kepingannya berjatuhan ke arah pemain.
import { THREE } from 'jurus/permainan.js';

const acak = (a, b) => a + Math.random() * (b - a);
export class Kaca {
  constructor(m) {
    this.m = m; this.keadaan = null; this.t = 0; this.lama = 1; this.minta = false; this.scene = new THREE.Scene(); this.kamera = new THREE.Camera();
    this.u = { tFoto: { value: null }, uPecah: { value: 0 }, uT: { value: 0 }, uTumbuh: { value: 0 }, uAsp: { value: 1.6 }, uC: { value: new THREE.Vector2() }, uW: { value: new THREE.Color('#fff') }, uPelan: { value: 0 } };
    this.bahan = new THREE.ShaderMaterial({ uniforms: this.u, transparent: true, depthTest: false, depthWrite: false, side: THREE.DoubleSide,
      vertexShader: /* glsl */`attribute vec3 aP, aR; attribute float aE; uniform float uPecah, uT, uAsp, uPelan; uniform vec2 uC; varying vec2 vUv; varying float vE, vJ, vK, vA; varying vec3 vR; varying vec2 vP;
        void main() { vec2 p = position.xy; vP = p; vUv = p / vec2(uAsp, 1.) * .5 + .5; vE = aE; vR = aR; vJ = length(p - uC); vK = 1.; vA = 1.; vec3 q = vec3(p, 0.);
          if (uPecah > .5) { float jp = length(aP.xy - uC), tt = max(0., uT - jp * .13 - aP.z * .07); vec3 o = vec3(p - aP.xy, 0.), s = normalize(aR - .5 + vec3(0., 0., .001)); float a = tt * (1.2 + aR.y * 5.) * (1. - uPelan * .8), c = cos(a), n = sin(a); o = o * c + cross(s, o) * n + s * dot(s, o) * (1. - c); vec3 nr = vec3(0., 0., 1.) * c + cross(s, vec3(0., 0., 1.)) * n + s * s.z * (1. - c); vK = nr.z;
            vec2 ar = (aP.xy - uC) / (jp + .12); q = vec3(aP.xy, 0.) + o + vec3(ar * (.25 + aR.z * .75), .55 + aR.x * 1.5) * tt * (1. - uPelan) + vec3(0., -1.35 * tt * tt * (1. - uPelan), 0.); vA = 1. - smoothstep(.85, 1.35, tt) ; if (uPelan > .5) vA = 1. - smoothstep(.15, .5, uT); }
          float w = 1. - q.z / 2.4; if (w < .06 || vA <= 0.) { gl_Position = vec4(2., 2., 2., 1.); return; } gl_Position = vec4(q.x / uAsp, q.y, 0., w); }`,
      fragmentShader: /* glsl */`uniform sampler2D tFoto; uniform float uPecah, uTumbuh, uT; uniform vec3 uW; varying vec2 vUv; varying float vE, vJ, vK, vA; varying vec3 vR; varying vec2 vP;
        float h2(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 43758.5); } float nz(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(h2(i), h2(i + vec2(1., 0.)), f.x), mix(h2(i + vec2(0., 1.)), h2(i + 1.), f.x), f.y); }
        void main() { float px = max(fwidth(vP.y), 1e-4), n = nz(vP * 5.) * .6 + nz(vP * 17.) * .4, tebal = px * mix(1.7, .55, smoothstep(0., 1.1, vJ)) * (.35 + 1.1 * n);
          if (uPecah < .5) { float ada = smoothstep(uTumbuh, uTumbuh - .05, vJ); if (ada <= 0.) discard; vec2 geser = (vR.xy - .5) * (.012 + .030 * exp(-vJ * 2.2)); vec3 f = vec3(texture2D(tFoto, vUv + geser * 1.12).r, texture2D(tFoto, vUv + geser).g, texture2D(tFoto, vUv + geser * .88).b) * (.90 + .20 * vR.z);   // tiap pecahan membiaskan gambar di baliknya sedikit berbeda
            float g = 1. - smoothstep(tebal * .6, tebal * 1.6, vE), bayang = (1. - smoothstep(tebal * 1.4, tebal * 5., vE)) * .45, sinar = exp(-vE / (px * 7.)) * .16, muka = exp(-abs(vJ - uTumbuh) * 14.), pusat = exp(-vJ * 11.); f = f * (1. - bayang * step(.5, fract(vR.x * 7.))) + mix(uW, vec3(1.), .55) * (g * (.35 + .75 * n + muka * 1.4) + sinar + pusat * .35) + uW * step(.86, vR.z) * .10; gl_FragColor = vec4(f, ada); return; }
          vec3 f = texture2D(tFoto, vUv + (vR.xy - .5) * .024).rgb; float tepi = 1. - smoothstep(px * .8, px * 2.6, vE), kilap = pow(max(0., 1. - abs(abs(vK) - .82) * 7.), 2.); f = f * (.66 + .34 * abs(vK)) + mix(uW, vec3(1.), .6) * (tepi * (.35 + .6 * n) + kilap * .38 + exp(-vE * 14.) * .08); gl_FragColor = vec4(f, vA); }` });
    this.jala = new THREE.Mesh(new THREE.BufferGeometry(), this.bahan); this.jala.frustumCulled = false; this.scene.add(this.jala); m.sesudah.push(() => this._gambar());
  }
  // pola retakan: jari-jari yang memancar dari satu titik, dipotong cincin-cincin yang makin renggang
  _pola() {
    const asp = this.m.lebar / this.m.tinggi, cx = acak(-0.25, 0.25) * asp, cy = acak(-0.1, 0.35), ns = 17, R = [0, 0.07, 0.17, 0.31, 0.50, 0.74, 1.05, 1.45, 2.0, 2.9]; this.u.uAsp.value = asp; this.u.uC.value.set(cx, cy); const S = Array.from({ length: ns }, (_, j) => (j + acak(-0.32, 0.32)) / ns * 6.2832), T = R.map((r, i) => S.map(a => { const b = a + acak(-0.10, 0.10) * (i ? 1 : 0), q = r * acak(0.86, 1.14); return [cx + Math.cos(b) * q, cy + Math.sin(b) * q]; }));
    const pos = [], P = [], A = [], E = []; const keping = L => { const n = L.length, x = L.reduce((s, p) => s + p[0], 0) / n, y = L.reduce((s, p) => s + p[1], 0) / n; if (Math.abs(x) > asp * 1.5 || Math.abs(y) > 1.5) return; const c = [x, y, Math.random()], r = [Math.random(), Math.random(), Math.random()], jr = Math.min(...L.map((p, i) => { const q = L[(i + 1) % n], dx = q[0] - p[0], dy = q[1] - p[1]; return Math.abs((x - p[0]) * dy - (y - p[1]) * dx) / (Math.hypot(dx, dy) || 1); }));
      for (let i = 0; i < n; i++) { const a = L[i], b = L[(i + 1) % n]; pos.push(a[0], a[1], 0, b[0], b[1], 0, x, y, 0); for (let k = 0; k < 3; k++) { P.push(...c); A.push(...r); } E.push(0, 0, jr); } };
    for (let i = 0; i < R.length - 1; i++) for (let j = 0; j < ns; j++) { const k = (j + 1) % ns, a = T[i][j], b = T[i][k], c = T[i + 1][k], d = T[i + 1][j]; if (!i) keping([a, c, d]); else if (Math.random() < 0.45) { keping([a, b, c]); keping([a, c, d]); } else if (Math.random() < 0.6) { keping([a, b, d]); keping([b, c, d]); } else keping([a, b, c, d]); }
    const g = new THREE.BufferGeometry(); for (const [n, d, s] of [['position', pos, 3], ['aP', P, 3], ['aR', A, 3], ['aE', E, 1]]) g.setAttribute(n, new THREE.Float32BufferAttribute(d, s)); this.jala.geometry.dispose(); this.jala.geometry = g;
  }
  retak(lama = 1, warna = '#fff') { this._pola(); this.keadaan = 'retak'; this.t = 0; this.lama = lama; this.u.uW.value.set(warna); this.u.uPecah.value = 0; this.u.uTumbuh.value = 0; this.minta = false; }
  // saat() dipanggil begitu layar sudah difoto: dunia di baliknya boleh langsung diganti
  pecah(saat) { if (this.keadaan !== 'retak') this.retak(1); this.minta = true; this.saat = saat; this.tunggu = 0; }
  batal() { this.keadaan = null; this.minta = false; this.saat = null; }
  _mulaiPecah() { this.minta = false; this.keadaan = 'pecah'; this.t = 0; this.u.uPecah.value = 1; this.u.uT.value = 0; this.u.uPelan.value = this.m.kurangiGerak ? 1 : 0; const f = this.saat; this.saat = null; f?.(); }
  langkah(dt) {
    if (!this.keadaan) return; if (this.minta && ++this.tunggu > 3) this._mulaiPecah();   // tidak ada gambar yang bisa difoto (halaman tersembunyi): langsung lanjut
    this.t += dt; if (this.keadaan === 'retak') { const k = Math.min(1, this.t / this.lama), n = 4, a = Math.floor(k * n) / n, s = Math.min(1, (k * n % 1) * 3.2); this.u.uTumbuh.value = 2.6 * (k >= 1 ? 1 : Math.pow(a + s / n, 1.35)); } else { this.u.uT.value = this.t; if (this.t > 1.75) this.keadaan = null; }   // retakan menjalar tersendat, bukan mulus
  }
  _gambar() {
    if (!this.keadaan) return; const r = this.m.renderer; if (this.minta || this.keadaan === 'retak') { const L = r.getDrawingBufferSize(this.ukur ??= new THREE.Vector2()); if (!this.foto || this.foto.image.width !== L.x || this.foto.image.height !== L.y) { this.foto?.dispose(); this.foto = new THREE.FramebufferTexture(L.x, L.y); this.foto.minFilter = this.foto.magFilter = THREE.LinearFilter; this.u.tFoto.value = this.foto; } r.copyFramebufferToTexture(this.foto); if (this.minta) this._mulaiPecah(); }
    const a = r.autoClear; r.autoClear = false; r.render(this.scene, this.kamera); r.autoClear = a;
  }
}
