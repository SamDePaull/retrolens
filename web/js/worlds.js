// Tiga dunia di balik portal, semuanya dibuat dari shader & geometri (tanpa gambar luar).
import * as THREE from 'three';

const NOISE = /* glsl */`
  float hash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float noise(vec3 x) {
    vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(hash(i), hash(i + vec3(1,0,0)), f.x), mix(hash(i + vec3(0,1,0)), hash(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(hash(i + vec3(0,0,1)), hash(i + vec3(1,0,1)), f.x), mix(hash(i + vec3(0,1,1)), hash(i + vec3(1,1,1)), f.x), f.y), f.z);
  }
  float fbm(vec3 p) { float s = 0.0, a = 0.5; for (int i = 0; i < 5; i++) { s += a * noise(p); p *= 2.03; a *= 0.5; } return s; }
`;

function rand(seed) { let s = seed; return () => ((s = (s * 16807) % 2147483647) / 2147483647); }

// ------------------------------------------------------------------ LUAR ANGKASA
function space() {
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 500);
  const uni = { uTime: { value: 0 } };
  const neb = new THREE.Mesh(new THREE.SphereGeometry(200, 48, 32), new THREE.ShaderMaterial({
    side: THREE.BackSide, uniforms: uni, depthWrite: false,
    vertexShader: `varying vec3 vP; void main(){ vP = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: NOISE + `uniform float uTime; varying vec3 vP;
      void main(){
        float n = fbm(vP * 3.0 + vec3(0., 0., uTime * 0.01));
        float m = fbm(vP * 6.0 + n * 2.0);
        vec3 c = mix(vec3(0.02, 0.01, 0.05), vec3(0.35, 0.08, 0.45), smoothstep(0.35, 0.75, n));
        c = mix(c, vec3(0.05, 0.45, 0.6), smoothstep(0.55, 0.85, m) * 0.7);
        c += vec3(1.0, 0.5, 0.3) * pow(smoothstep(0.6, 0.95, n * m * 1.6), 3.0) * 0.6;
        gl_FragColor = vec4(c, 1.0);
      }`,
  }));
  scene.add(neb);
  const r = rand(5);
  const N = 4000, pos = new Float32Array(N * 3), col = new Float32Array(N * 3);
  for (let i = 0; i < N; i++) {
    const v = new THREE.Vector3(r() - 0.5, r() - 0.5, r() - 0.5).normalize().multiplyScalar(150 + r() * 40);
    pos.set([v.x, v.y, v.z], i * 3);
    const t = r();
    col.set(t < 0.2 ? [0.7, 0.8, 1.6] : t < 0.3 ? [1.6, 1.2, 0.8] : [1.2, 1.2, 1.2], i * 3);
  }
  const sg = new THREE.BufferGeometry();
  sg.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  sg.setAttribute('color', new THREE.BufferAttribute(col, 3));
  scene.add(new THREE.Points(sg, new THREE.PointsMaterial({ size: 1.6, sizeAttenuation: false, vertexColors: true })));
  const planet = new THREE.Mesh(new THREE.SphereGeometry(6, 96, 64), new THREE.ShaderMaterial({
    uniforms: uni,
    vertexShader: `varying vec3 vN; varying vec3 vP; varying vec3 vV;
      void main(){ vN = normalize(normalMatrix*normal); vP = position; vec4 mv = modelViewMatrix*vec4(position,1.); vV = normalize(-mv.xyz); gl_Position = projectionMatrix*mv; }`,
    fragmentShader: NOISE + `uniform float uTime; varying vec3 vN; varying vec3 vP; varying vec3 vV;
      void main(){
        float lat = vP.y / 6.0;
        float b = fbm(vec3(lat * 9.0, lat * 3.0 + vP.x * 0.05, uTime * 0.02)) + 0.3 * sin(lat * 24.0);
        vec3 c = mix(vec3(0.85, 0.55, 0.3), vec3(0.45, 0.25, 0.2), b);
        c = mix(c, vec3(0.95, 0.85, 0.7), smoothstep(0.65, 0.9, b));
        float l = clamp(dot(vN, normalize(vec3(-0.6, 0.4, 0.7))), 0.0, 1.0);
        float rim = pow(1.0 - max(dot(vN, vV), 0.0), 3.0);
        gl_FragColor = vec4(c * (0.08 + 1.1 * l) + vec3(0.4, 0.6, 1.2) * rim * 0.9, 1.0);
      }`,
  }));
  planet.position.set(4, -1, -26);
  scene.add(planet);
  const rings = new THREE.Mesh(new THREE.RingGeometry(8, 14, 160, 1), new THREE.ShaderMaterial({
    side: THREE.DoubleSide, transparent: true, depthWrite: false,
    vertexShader: `varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: NOISE + `varying vec3 vP;
      void main(){ float r = length(vP.xy); float s = noise(vec3(r * 3.0, 0., 0.)) * 0.7 + 0.3 * sin(r * 9.0);
        float a = smoothstep(8.0, 8.6, r) * (1.0 - smoothstep(13.2, 14.0, r)) * (0.35 + 0.65 * s);
        gl_FragColor = vec4(vec3(0.95, 0.8, 0.6) * (0.8 + s), a * 0.85); }`,
  }));
  rings.position.copy(planet.position);
  rings.rotation.set(1.25, 0.25, 0);
  scene.add(rings);
  const moon = new THREE.Mesh(new THREE.SphereGeometry(1.2, 48, 32), new THREE.MeshBasicMaterial({ color: 0x9a9fb0 }));
  scene.add(moon);
  return {
    name: 'LUAR ANGKASA', scene, camera,
    update(t, px, py) {
      uni.uTime.value = t;
      planet.rotation.y = t * 0.08;
      moon.position.set(planet.position.x + Math.cos(t * 0.3) * 18, planet.position.y + 2, planet.position.z + Math.sin(t * 0.3) * 18);
      camera.position.set(px * 3, py * 2, 0);
      camera.lookAt(planet.position.x * 0.6, planet.position.y * 0.5, -30);
    },
  };
}

// ------------------------------------------------------------------ PEGUNUNGAN SENJA
function mountains() {
  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0x6b3a5e, 60, 330);
  const camera = new THREE.PerspectiveCamera(55, 1, 0.5, 900);
  const sun = new THREE.Vector3(0.2, 0.08, -1).normalize();
  const sky = new THREE.Mesh(new THREE.SphereGeometry(600, 32, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false, uniforms: { uSun: { value: sun } },
    vertexShader: `varying vec3 vD; void main(){ vD = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `uniform vec3 uSun; varying vec3 vD;
      void main(){ float h = vD.y;
        vec3 c = mix(vec3(1.0, 0.55, 0.3), vec3(0.28, 0.12, 0.38), smoothstep(-0.02, 0.35, h));
        c = mix(c, vec3(0.05, 0.03, 0.12), smoothstep(0.35, 0.9, h));
        float s = max(dot(vD, uSun), 0.0);
        c += vec3(1.6, 0.9, 0.45) * pow(s, 400.0) * 3.0 + vec3(1.0, 0.5, 0.2) * pow(s, 12.0) * 0.6;
        gl_FragColor = vec4(c, 1.0); }`,
  }));
  scene.add(sky);
  const g = new THREE.PlaneGeometry(900, 900, 220, 220);
  g.rotateX(-Math.PI / 2);
  const p = g.attributes.position;
  const col = new Float32Array(p.count * 3);
  const r = rand(11);
  const offs = Array.from({ length: 6 }, () => [r() * 100, r() * 100]);
  const ridge = (x, z) => {
    let h = 0, a = 1, f = 0.006;
    for (let o = 0; o < 6; o++) {
      const n = 1 - Math.abs(Math.sin(x * f + offs[o][0]) * Math.cos(z * f * 1.3 + offs[o][1]));
      h += a * n * n; a *= 0.5; f *= 2.1;
    }
    return h;
  };
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), z = p.getZ(i);
    const far = THREE.MathUtils.smoothstep(-z, 20, 260);
    const valley = THREE.MathUtils.smoothstep(Math.abs(x), 10, 120);
    const h = ridge(x, z) * 70 * (0.25 + 0.75 * far) * (0.35 + 0.65 * valley) - 8;
    p.setY(i, h);
    const snow = THREE.MathUtils.smoothstep(h, 38, 60);
    col.set([0.18 + 0.75 * snow, 0.14 + 0.78 * snow, 0.24 + 0.74 * snow], i * 3);
  }
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  g.computeVertexNormals();
  scene.add(new THREE.Mesh(g, new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, flatShading: true })));
  const dl = new THREE.DirectionalLight(0xffa060, 3.2);
  dl.position.copy(sun).multiplyScalar(100);
  scene.add(dl, new THREE.HemisphereLight(0x8a6cc8, 0x2a1830, 0.9));
  const SN = 2500, sp = new Float32Array(SN * 3);
  for (let i = 0; i < SN; i++) sp.set([(r() - 0.5) * 120, r() * 60, -r() * 120], i * 3);
  const snowG = new THREE.BufferGeometry();
  snowG.setAttribute('position', new THREE.BufferAttribute(sp, 3));
  const snowU = { uTime: { value: 0 } };
  scene.add(new THREE.Points(snowG, new THREE.ShaderMaterial({
    uniforms: snowU, transparent: true, depthWrite: false,
    vertexShader: `uniform float uTime; void main(){ vec3 p = position; p.y = mod(p.y - uTime * 4.0, 60.0) - 5.0;
      p.x += sin(uTime + position.z) * 1.5; vec4 mv = modelViewMatrix*vec4(p + vec3(0., 0., 0.), 1.);
      gl_PointSize = 90.0 / -mv.z; gl_Position = projectionMatrix*mv; }`,
    fragmentShader: `void main(){ float d = length(gl_PointCoord - 0.5); gl_FragColor = vec4(1.0, 0.95, 1.0, smoothstep(0.5, 0.0, d) * 0.8); }`,
  })));
  return {
    name: 'PEGUNUNGAN SENJA', scene, camera,
    update(t, px, py) {
      snowU.uTime.value = t;
      camera.position.set(px * 10 + Math.sin(t * 0.1) * 6, 22 + py * 6, 70 - t * 2 % 40);
      camera.lookAt(px * 30, 18, -200);
    },
  };
}

// ------------------------------------------------------------------ KOTA NEON
function city() {
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x1a0628, 0.012);
  scene.background = new THREE.Color(0x12041f);
  const camera = new THREE.PerspectiveCamera(60, 1, 0.5, 600);
  const N = 700;
  const geo = new THREE.BoxGeometry(1, 1, 1);
  geo.translate(0, 0.5, 0);
  const mat = new THREE.ShaderMaterial({
    fog: true,
    uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, { uTime: { value: 0 } }]),
    vertexShader: `#include <fog_pars_vertex>
      attribute vec3 aCol; attribute float aSeed; varying vec3 vW; varying vec3 vN; varying vec3 vCol; varying float vSeed; varying vec3 vS;
      void main(){ vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.0); vW = w.xyz; vN = normal; vCol = aCol; vSeed = aSeed;
        vS = vec3(instanceMatrix[0][0], instanceMatrix[1][1], instanceMatrix[2][2]) * position;
        vec4 mvPosition = viewMatrix * w; gl_Position = projectionMatrix * mvPosition;
        #include <fog_vertex>
      }`,
    fragmentShader: `#include <fog_pars_fragment>
      uniform float uTime; varying vec3 vW; varying vec3 vN; varying vec3 vCol; varying float vSeed; varying vec3 vS;
      float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233)) + vSeed * 17.0) * 43758.5453); }
      void main(){
        vec2 uv = abs(vN.x) > 0.5 ? vec2(vW.z, vW.y) : vec2(vW.x, vW.y);
        vec2 cell = floor(uv * vec2(1.4, 1.1)); vec2 f = fract(uv * vec2(1.4, 1.1));
        float win = step(0.2, f.x) * step(f.x, 0.8) * step(0.25, f.y) * step(f.y, 0.75);
        float on = step(0.55, h(cell)) * (0.7 + 0.3 * sin(uTime * 2.0 + h(cell) * 40.0));
        vec3 c = vec3(0.025, 0.02, 0.05);
        if (abs(vN.y) < 0.5) c += vCol * win * on * 1.8;
        float edge = smoothstep(0.92, 1.0, fract(vW.y * 0.08));
        c += vCol * edge * 0.6;
        gl_FragColor = vec4(c, 1.0);
        #include <fog_fragment>
      }`,
  });
  const mesh = new THREE.InstancedMesh(geo, mat, N);
  const aCol = new Float32Array(N * 3), aSeed = new Float32Array(N);
  const r = rand(23);
  const palette = [[0.2, 0.9, 1.0], [1.0, 0.2, 0.8], [1.0, 0.75, 0.25], [0.5, 0.4, 1.0]];
  const m4 = new THREE.Matrix4();
  for (let i = 0; i < N; i++) {
    const side = i % 2 ? 1 : -1;
    const row = Math.floor(i / 2) % 4;
    const x = side * (14 + row * 16 + r() * 6), z = -((Math.floor(i / 8)) * 14 + r() * 6);
    const w = 6 + r() * 8, hgt = 10 + Math.pow(r(), 2) * (row * 25 + 30), d = 6 + r() * 8;
    m4.compose(new THREE.Vector3(x, 0, z), new THREE.Quaternion(), new THREE.Vector3(w, hgt, d));
    mesh.setMatrixAt(i, m4);
    aCol.set(palette[Math.floor(r() * palette.length)], i * 3);
    aSeed[i] = r();
  }
  geo.setAttribute('aCol', new THREE.InstancedBufferAttribute(aCol, 3));
  geo.setAttribute('aSeed', new THREE.InstancedBufferAttribute(aSeed, 1));
  scene.add(mesh);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 1400), new THREE.ShaderMaterial({
    fog: true, uniforms: THREE.UniformsUtils.merge([THREE.UniformsLib.fog, { uTime: { value: 0 } }]),
    vertexShader: `#include <fog_pars_vertex>
      varying vec3 vW; void main(){ vec4 w = modelMatrix*vec4(position,1.); vW = w.xyz; vec4 mvPosition = viewMatrix*w; gl_Position = projectionMatrix*mvPosition;
      #include <fog_vertex>
      }`,
    fragmentShader: `#include <fog_pars_fragment>
      uniform float uTime; varying vec3 vW;
      void main(){ vec2 g = abs(fract(vW.xz * 0.1) - 0.5); float l = smoothstep(0.47, 0.5, max(g.x, g.y));
        float lane = smoothstep(0.6, 0.0, abs(vW.x)) * step(0.5, fract(vW.z * 0.08 + uTime));
        vec3 c = vec3(0.02, 0.01, 0.04) + vec3(0.8, 0.1, 0.9) * l * 0.5 + vec3(1.0, 0.8, 0.3) * lane;
        gl_FragColor = vec4(c, 1.0);
        #include <fog_fragment>
      }`,
  }));
  ground.rotation.x = -Math.PI / 2;
  ground.position.z = -600;
  scene.add(ground);
  const LN = 300, lp = new Float32Array(LN * 3), lc = new Float32Array(LN * 3);
  for (let i = 0; i < LN; i++) {
    lp.set([(r() - 0.5) * 60, 10 + r() * 40, -r() * 600], i * 3);
    lc.set(palette[Math.floor(r() * palette.length)].map(v => v * 2), i * 3);
  }
  const lg = new THREE.BufferGeometry();
  lg.setAttribute('position', new THREE.BufferAttribute(lp, 3));
  lg.setAttribute('color', new THREE.BufferAttribute(lc, 3));
  const lu = { uTime: { value: 0 } };
  scene.add(new THREE.Points(lg, new THREE.ShaderMaterial({
    uniforms: lu, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, vertexColors: true,
    vertexShader: `uniform float uTime; varying vec3 vC; void main(){ vC = color; vec3 p = position;
      p.z = -mod(-p.z + uTime * (20.0 + mod(p.x * 7.0, 30.0)), 600.0); vec4 mv = modelViewMatrix*vec4(p,1.);
      gl_PointSize = 260.0 / -mv.z; gl_Position = projectionMatrix*mv; }`,
    fragmentShader: `varying vec3 vC; void main(){ float d = length(gl_PointCoord - 0.5); gl_FragColor = vec4(vC * smoothstep(0.5, 0.0, d), 1.0); }`,
  })));
  const moon = new THREE.Mesh(new THREE.CircleGeometry(30, 64), new THREE.MeshBasicMaterial({ color: new THREE.Color(1.3, 0.6, 1.1), fog: false }));
  moon.position.set(60, 120, -500);
  scene.add(moon);
  return {
    name: 'KOTA NEON', scene, camera,
    update(t, px, py) {
      mat.uniforms.uTime.value = t;
      ground.material.uniforms.uTime.value = t;
      lu.uTime.value = t;
      const z = -((t * 8) % 120);
      camera.position.set(px * 6, 14 + py * 4, z + 20);
      camera.lookAt(px * 10, 20, z - 100);
    },
  };
}

export function makeWorlds() {
  return [space(), mountains(), city()];
}
