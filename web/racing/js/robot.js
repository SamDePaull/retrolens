// ROBO: pengemudi robot kecil (karakter orisinal RACING TEAM).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

export function buatRobot() {
  const g = new THREE.Group();
  const putih = new THREE.MeshStandardMaterial({ color: 0xf5f7fa, roughness: 0.35, metalness: 0.1 });
  const biru = new THREE.MeshStandardMaterial({ color: 0x2f8de4, roughness: 0.4, metalness: 0.2 });
  const layar = new THREE.MeshStandardMaterial({ color: 0x0d1b2a, roughness: 0.2, metalness: 0.3 });
  const mataMat = new THREE.MeshBasicMaterial({ color: 0x6ff3ff });
  const kuning = new THREE.MeshStandardMaterial({ color: 0xffd23a, emissive: 0xff9900, emissiveIntensity: 0.6 });
  const M = (geo, mat, x, y, z) => { const o = new THREE.Mesh(geo, mat); o.position.set(x, y, z); o.castShadow = true; return o; };

  const badan = M(new RoundedBoxGeometry(0.24, 0.26, 0.26, 3, 0.07), biru, 0, 0.05, 0);
  g.add(badan);
  g.add(M(new RoundedBoxGeometry(0.2, 0.08, 0.2, 2, 0.03), putih, 0.02, 0.09, 0));
  const kepala = new THREE.Group();
  kepala.position.set(0.0, 0.33, 0);
  kepala.add(M(new RoundedBoxGeometry(0.3, 0.26, 0.32, 4, 0.09), putih, 0, 0, 0));
  kepala.add(M(new RoundedBoxGeometry(0.06, 0.18, 0.26, 3, 0.04), layar, 0.135, -0.005, 0));
  const mata = [];
  for (const z of [-0.06, 0.06]) {
    const e = M(new THREE.SphereGeometry(0.032, 12, 10), mataMat, 0.168, 0.01, z);
    e.scale.set(0.5, 1.2, 1);
    kepala.add(e); mata.push(e);
  }
  const antena = M(new THREE.CylinderGeometry(0.008, 0.008, 0.12, 6), putih, -0.02, 0.18, 0);
  kepala.add(antena);
  const lampu = M(new THREE.SphereGeometry(0.03, 10, 8), kuning, -0.02, 0.25, 0);
  kepala.add(lampu);
  for (const z of [-0.17, 0.17]) kepala.add(M(new THREE.CylinderGeometry(0.05, 0.05, 0.03, 14), biru, 0, 0, z).rotateX(Math.PI / 2));
  g.add(kepala);
  const lengan = [];
  for (const z of [-0.16, 0.16]) {
    const l = new THREE.Group(); l.position.set(0, 0.13, z);
    l.add(M(new THREE.CapsuleGeometry(0.035, 0.12, 4, 8), putih, 0.04, -0.06, 0));
    l.add(M(new THREE.SphereGeometry(0.045, 10, 8), biru, 0.08, -0.13, 0));
    l.rotation.z = -0.9;
    g.add(l); lengan.push(l);
  }
  for (const z of [-0.07, 0.07]) g.add(M(new THREE.CapsuleGeometry(0.04, 0.1, 4, 8), putih, 0.13, -0.06, z).rotateZ(Math.PI / 2));
  g.scale.setScalar(1.25);

  let kedip = 2, takut = 0;
  g.userData.update = (t, dt, terbang, gas) => {
    kedip -= dt;
    const tutup = kedip < 0.12 ? 0.15 : 1;
    if (kedip < 0) kedip = 2 + Math.random() * 3;
    takut += ((terbang ? 1 : 0) - takut) * Math.min(1, dt * 4);
    for (const e of mata) { e.scale.y = 1.2 * tutup * (1 + takut * 0.5); e.scale.z = 1 + takut * 0.4; }
    kepala.rotation.z = Math.sin(t * 3) * 0.04 + gas * 0.06 - takut * 0.1;
    kepala.position.y = 0.33 + Math.abs(Math.sin(t * 9)) * 0.006 * (gas > 0.1 ? 1 : 0);
    for (const [i, l] of lengan.entries()) l.rotation.z = -0.9 + takut * (2.2 + Math.sin(t * 14 + i) * 0.3);
    lampu.material.emissiveIntensity = 0.4 + 0.6 * (Math.sin(t * 6) > 0 ? 1 : 0.2);
  };
  return g;
}
