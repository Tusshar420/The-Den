// The whole hotel as one 3D scene, built from code. Units are metres.
// Layout: entrance canopy z -16..-10 -> lobby z -10..0 -> corridor z 0..31 (x -1.5..1.5)
// Room 101 left of the corridor (x -8.5..-1.5, courtyard to the west), 204 and 301 on the right (sea to the east).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { makeMaterials, numberPlate } from './materials.js';

const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
export const H = 3.2;

export function buildWorld(renderer, quality = 'high') {
  const M = makeMaterials();
  const scene = new THREE.Scene();
  const root = new THREE.Group(); scene.add(root);
  const anim = { doors: {}, reveal: {}, lamps: [], lampLights: [], pointLights: {}, entrance: [], key: null };

  // ---------- tiny helpers ----------
  const shadowed = (m, cast = true, recv = true) => { m.castShadow = cast; m.receiveShadow = recv; return m; };
  const slab = (p, x0, x1, y0, y1, z0, z1, mat, cast = true) => {
    const m = shadowed(new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), mat), cast);
    m.position.set((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); p.add(m); return m;
  };
  const box = (p, w, h, d, mat, x, y, z, r = 0) => {
    const g = r ? new RoundedBoxGeometry(w, h, d, 4, r) : new THREE.BoxGeometry(w, h, d);
    const m = shadowed(new THREE.Mesh(g, mat)); m.position.set(x, y, z); p.add(m); return m;
  };
  const cyl = (p, rt, rb, h, mat, x, y, z, seg = 20) => { const m = shadowed(new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat)); m.position.set(x, y, z); p.add(m); return m; };
  const wall = (p, axis, fixed, a0, a1, h, ops, mat, t = 0.25) => {
    ops = [...ops].sort((a, b) => a.a - b.a); let cur = a0;
    const piece = (s, e, y0, y1) => {
      if (e - s < 1e-3 || y1 - y0 < 1e-3) return;
      axis === 'x' ? slab(p, s, e, y0, y1, fixed - t / 2, fixed + t / 2, mat) : slab(p, fixed - t / 2, fixed + t / 2, y0, y1, s, e, mat);
    };
    for (const o of ops) { piece(cur, o.a, 0, h); piece(o.a, o.b, 0, o.y0 || 0); piece(o.a, o.b, o.y1, h); cur = o.b; }
    piece(cur, a1, 0, h);
  };
  const glassPane = (p, w, h, mat = M.glass) => { const g = new THREE.Mesh(new THREE.BoxGeometry(0.02, h, w), mat); g.castShadow = false; return g; };

  // ---------- sky, sea, ground ----------
  const skyU = { top: { value: new THREE.Color() }, mid: { value: new THREE.Color() }, hor: { value: new THREE.Color() }, sunDir: { value: new THREE.Vector3(1, 0.2, 0) }, sunCol: { value: new THREE.Color() } };
  const skyMat = new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false, fog: false, uniforms: skyU,
    vertexShader: 'varying vec3 vD; void main(){ vD = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0); }',
    fragmentShader: `varying vec3 vD; uniform vec3 top; uniform vec3 mid; uniform vec3 hor; uniform vec3 sunDir; uniform vec3 sunCol;
      void main(){ float h = vD.y; vec3 c = mix(hor, mid, smoothstep(0.0, 0.18, h)); c = mix(c, top, smoothstep(0.12, 0.75, h)); c = mix(c, hor*0.85, smoothstep(0.0,-0.4,h));
      float s = max(dot(normalize(vD), normalize(sunDir)), 0.0); c += sunCol * (pow(s, 600.0)*1.2 + pow(s, 12.0)*0.22 + pow(s,3.0)*0.08); gl_FragColor = vec4(c,1.0); }`,
  });
  const sky = new THREE.Mesh(new THREE.SphereGeometry(400, 32, 16), skyMat); sky.renderOrder = -10; scene.add(sky);
  const skyScene = new THREE.Scene(); const skyEnv = new THREE.Mesh(new THREE.SphereGeometry(100, 24, 12), skyMat); skyScene.add(skyEnv);

  const seaMat = new THREE.MeshStandardMaterial({ color: 0x2f6f84, roughness: 0.12, metalness: 0.0, envMapIntensity: 1.1, map: M.seaTex });
  M.seaTex.repeat.set(160, 160);
  const sea = new THREE.Mesh(new THREE.PlaneGeometry(2400, 2400), seaMat); sea.rotation.x = -Math.PI / 2; sea.position.y = -6; sea.receiveShadow = false; scene.add(sea);
  // cliff / terrace ground
  const ground = new THREE.Mesh(new THREE.BoxGeometry(34, 6, 58), M.stone); ground.position.set(1, -3.02, 7); ground.receiveShadow = true; scene.add(ground);

  // ---------- lobby, canopy, corridor ----------
  const lobby = new THREE.Group(); root.add(lobby);
  slab(lobby, -6, 6, -0.05, 0.0, -10, 0, M.tile, false).receiveShadow = true;
  slab(lobby, -6, 6, 4.2, 4.4, -10, 0, M.ceiling);
  wall(lobby, 'z', -6, -10, 0, 4.2, [], M.plaster);
  wall(lobby, 'z', 6, -10, 0, 4.2, [{ a: -6.15, b: -5.45, y0: 0.2, y1: 3.8 }], M.plaster); // the sliver of water
  wall(lobby, 'x', -10, -6, 6, 4.2, [{ a: -1.5, b: 1.5, y0: 0, y1: 3.2 }], M.plaster);
  wall(lobby, 'x', 0, -6, 6, 4.2, [{ a: -1.2, b: 1.2, y0: 0, y1: 3.0 }], M.plaster);
  for (const x of [-1.5, 1.5]) slab(lobby, x - 0.08, x + 0.08, 0, 3.2, -10.2, -9.9, M.brass);
  // entrance doors that part
  const entL = box(lobby, 1.45, 3.1, 0.05, M.glass, -0.75, 1.55, -10); entL.castShadow = false;
  const entR = box(lobby, 1.45, 3.1, 0.05, M.glass, 0.75, 1.55, -10); entR.castShadow = false;
  anim.entrance = [entL, entR];
  // canopy
  slab(root, -4.2, 4.2, 3.5, 3.72, -16.5, -10, M.lime);
  for (const x of [-3.7, 3.7]) { cyl(root, 0.18, 0.18, 3.5, M.lime, x, 1.75, -16, 24); }
  slab(root, -4.2, 4.2, -0.04, 0, -17, -10, M.tile, false).receiveShadow = true;
  // front planting + low plinth walls
  for (const s of [-1, 1]) { slab(root, s * 4.5 - 0.6, s * 4.5 + 0.6, 0, 0.5, -15, -10.4, M.lime); }
  // reception desk
  const desk = box(lobby, 0.95, 1.08, 3.4, M.lime, 3.4, 0.54, -4.6, 0.03);
  box(lobby, 1.05, 0.06, 3.5, M.oak, 3.4, 1.1, -4.6);
  box(lobby, 0.04, 0.4, 3.0, M.brass, 2.9, 0.7, -4.6);
  // pendant lights (lobby)
  for (const z of [-7, -4, -1.5]) { const s = new THREE.Mesh(new THREE.SphereGeometry(0.28, 20, 14), M.lamp); s.position.set(0, 3.5, z); lobby.add(s); anim.lamps.push(s); }
  // the key
  const keyG = new THREE.Group(); keyG.position.set(3.38, 1.16, -5.2); lobby.add(keyG);
  const keyBow = new THREE.Mesh(new THREE.TorusGeometry(0.05, 0.012, 10, 24), M.brass); keyBow.rotation.x = Math.PI / 2; keyBow.position.set(0, 0.01, 0); keyG.add(keyBow);
  const keyShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.2, 10), M.brass); keyShaft.rotation.z = Math.PI / 2; keyShaft.position.set(0.15, 0.01, 0); keyG.add(keyShaft);
  const tagMat = new THREE.MeshStandardMaterial({ map: numberPlate('204'), metalness: 0.8, roughness: 0.4 });
  const tag = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.012, 0.1), tagMat); tag.position.set(-0.17, 0.01, 0); keyG.add(tag);
  keyG.rotation.y = 0.5; keyG.scale.setScalar(1.7);
  anim.key = { group: keyG, mat: tagMat };
  // lounge seating in the lobby
  for (const z of [-7.5, -6]) box(lobby, 1.6, 0.42, 0.8, M.linenWarm, -4.0, 0.21, z, 0.05);
  box(lobby, 1.0, 0.04, 1.0, M.oak, -2.7, 0.3, -6.7);
  // orchid / vase
  cyl(lobby, 0.12, 0.09, 0.45, M.white, 3.4, 1.35, -3.3, 16);

  // corridor
  const cor = new THREE.Group(); root.add(cor);
  slab(cor, -1.5, 1.5, -0.05, 0, 0, 31, M.oak, false).receiveShadow = true;
  slab(cor, -1.5, 1.5, H, H + 0.2, 0, 31, M.ceiling);
  const doorOps = { L: [{ a: 4.5, b: 5.5, y0: 0, y1: 2.5 }], R: [{ a: 11, b: 12, y0: 0, y1: 2.5 }, { a: 22.5, b: 23.5, y0: 0, y1: 2.5 }] };
  wall(cor, 'z', -1.5, 0, 31, H, doorOps.L, M.plaster); wall(cor, 'z', 1.5, 0, 31, H, doorOps.R, M.plaster);
  wall(cor, 'x', 31, -1.5, 1.5, H, [{ a: -0.6, b: 0.6, y0: 0.4, y1: 2.8 }], M.plaster);
  const glowEnd = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 2.4), new THREE.MeshBasicMaterial({ color: 0xcfe6ee, fog: false })); glowEnd.position.set(0, 1.6, 31.4); cor.add(glowEnd);
  for (let z = 3; z < 31; z += 4.5) { const s = new THREE.Mesh(new THREE.BoxGeometry(0.1, 0.05, 1.6), M.lamp); s.position.set(0, H - 0.03, z); cor.add(s); anim.lamps.push(s); }
  // wall sconces + a long runner
  slab(cor, -0.5, 0.5, 0, 0.012, 0, 31, M.linenSand, false);

  // ---------- doors ----------
  const mkDoor = (id, wallX, zHinge, inward) => {
    const pivot = new THREE.Group(); pivot.position.set(wallX, 0, zHinge); root.add(pivot);
    const panel = box(pivot, 0.07, 2.42, 1.0, M.oak, 0, 1.21, 0.5);
    const plate = new THREE.Mesh(new THREE.PlaneGeometry(0.22, 0.11), new THREE.MeshStandardMaterial({ map: numberPlate(id), metalness: 0.7, roughness: 0.4 }));
    const faceSign = wallX > 0 ? -1 : 1; // plate faces the corridor
    plate.position.set(faceSign * 0.04, 1.65, 0.5); plate.rotation.y = faceSign * Math.PI / 2; pivot.add(plate);
    const handle = box(pivot, 0.04, 0.03, 0.2, M.brass, faceSign * 0.07, 1.05, 0.88);
    const latch = box(pivot, 0.03, 0.05, 0.05, M.brass, faceSign * 0.045, 1.05, 0.97);
    anim.doors[id] = { pivot, inward, handle };
    slab(root, wallX - 0.13, wallX + 0.13, 2.5, H, zHinge, zHinge + 1.0, M.plaster); // header already by wall op, keeps edges
  };
  mkDoor('101', -1.5, 4.5, -1); mkDoor('204', 1.5, 11, 1); mkDoor('301', 1.5, 22.5, 1);
  // brass thresholds
  slab(root, -1.62, -1.38, 0, 0.012, 4.5, 5.5, M.brass, false); slab(root, 1.38, 1.62, 0, 0.012, 11, 12, M.brass, false); slab(root, 1.38, 1.62, 0, 0.012, 22.5, 23.5, M.brass, false);

  // ---------- furniture factories ----------
  const lampAt = (p, x, y, z) => {
    cyl(p, 0.05, 0.07, 0.28, M.brass, x, y + 0.14, z, 14);
    const sh = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.17, 0.2, 20, 1, true), new THREE.MeshStandardMaterial({ color: 0xf6e2b9, emissive: 0xffc878, emissiveIntensity: 0, side: THREE.DoubleSide, roughness: 0.8 }));
    sh.position.set(x, y + 0.38, z); p.add(sh); anim.lamps.push(sh);
    const l = new THREE.PointLight(0xffc27a, 0, 4.5, 1.6); l.position.set(x, y + 0.4, z); p.add(l); anim.lampLights.push(l);
  };
  const bed = (p, x, z, dir) => { // head at local x=0, foot toward +x local; dir -1 rotates it
    const g = new THREE.Group(); g.position.set(x, 0, z); if (dir < 0) g.rotation.y = Math.PI; p.add(g);
    box(g, 2.25, 0.3, 1.95, M.oak, 1.12, 0.17, 0, 0.02);
    box(g, 2.15, 0.26, 1.85, M.linen, 1.12, 0.45, 0, 0.08);
    box(g, 1.45, 0.09, 1.9, M.linenWarm, 1.5, 0.62, 0, 0.04);
    box(g, 0.34, 0.07, 1.95, M.linenSand, 1.55, 0.68, 0, 0.03);
    for (const zz of [-0.47, 0.47]) { box(g, 0.45, 0.14, 0.75, M.linen, 0.42, 0.66, zz, 0.06).rotation.z = -0.07; box(g, 0.34, 0.12, 0.6, M.linenWarm, 0.74, 0.65, zz, 0.05); }
    box(g, 0.1, 1.2, 2.3, M.linenSand, -0.05, 0.7, 0, 0.04);
    box(g, 0.08, 0.06, 2.35, M.oak, -0.05, 1.3, 0);
    for (const zz of [-1.3, 1.3]) { box(g, 0.45, 0.5, 0.5, M.oak, 0.12, 0.25, zz, 0.02); lampAt(g, 0.12, 0.5, zz); }
    return g;
  };
  const sofa = (p, x, z, rotY, w = 2.2) => {
    const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rotY; p.add(g);
    box(g, w, 0.4, 0.9, M.linenWarm, 0, 0.3, 0, 0.06); box(g, w, 0.5, 0.2, M.linenWarm, 0, 0.6, -0.4, 0.06);
    for (const s of [-1, 1]) box(g, 0.2, 0.55, 0.9, M.linenWarm, s * (w / 2 - 0.1), 0.45, 0, 0.05);
    box(g, 0.5, 0.35, 0.12, M.linenSand, w / 4, 0.62, -0.28, 0.05).rotation.x = -0.15;
    for (const xx of [-0.7, 0.7]) box(g, 0.1, 0.18, 0.1, M.brass, xx, 0.09, 0.3);
    return g;
  };
  const rug = (p, x, z, w, d, mat = M.linenSand) => slab(p, x - w / 2, x + w / 2, 0.0, 0.014, z - d / 2, z + d / 2, mat, false);
  const tub = (p, x, z, rotY) => {
    const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rotY; p.add(g);
    const outer = box(g, 1.8, 0.62, 0.85, M.white, 0, 0.31, 0, 0.3);
    const inner = box(g, 1.55, 0.1, 0.6, M.glass, 0, 0.58, 0, 0.15); inner.material = new THREE.MeshStandardMaterial({ color: 0xcfe3e6, roughness: 0.1 }); inner.castShadow = false;
    cyl(g, 0.02, 0.02, 0.5, M.brass, 0.85, 0.85, 0, 8);
    return g;
  };
  const plant = (p, x, z, s = 1) => { cyl(p, 0.2 * s, 0.15 * s, 0.35 * s, M.white, x, 0.18 * s, z, 12); for (let i = 0; i < 5; i++) { const l = shadowed(new THREE.Mesh(new THREE.SphereGeometry(0.17 * s, 8, 6), i % 2 ? M.leaf : M.leafDark)); l.position.set(x + (Math.random() - 0.5) * 0.18, 0.55 * s + i * 0.09 * s, z + (Math.random() - 0.5) * 0.18); l.scale.y = 1.4; p.add(l); } };
  const chair = (p, x, z, rotY) => { const g = new THREE.Group(); g.position.set(x, 0, z); g.rotation.y = rotY; p.add(g); box(g, 0.7, 0.14, 0.7, M.linenWarm, 0, 0.42, 0, 0.05); box(g, 0.7, 0.55, 0.12, M.linenWarm, 0, 0.74, -0.3, 0.05).rotation.x = -0.18; for (const [a, b] of [[-0.3, -0.3], [0.3, -0.3], [-0.3, 0.3], [0.3, 0.3]]) box(g, 0.05, 0.36, 0.05, M.oak, a, 0.18, b); return g; };
  const roomLight = (id, x, y, z) => { const l = new THREE.PointLight(0xffe6c4, 0.0, 12, 1.3); l.position.set(x, y, z); root.add(l); anim.pointLights[id] = l; return l; };
  const ceilLamp = (p, x, z) => { const s = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.04, 20), M.lamp); s.position.set(x, H - 0.04, z); p.add(s); anim.lamps.push(s); };

  // ======================================================================
  // ROOM 204 — Ocean Terrace Suite  (x 1.5..11, z 8..15, terrace x 11..14.5)
  // ======================================================================
  const r204 = new THREE.Group(); root.add(r204);
  slab(r204, 1.5, 11, -0.05, 0, 8, 15, M.oak, false).receiveShadow = true;
  slab(r204, 1.5, 11, H, H + 0.2, 8, 15, M.ceiling);
  wall(r204, 'x', 8, 1.5, 11, H, [], M.plaster); wall(r204, 'x', 15, 1.5, 11, H, [], M.plaster);
  wall(r204, 'z', 11, 8, 15, H, [{ a: 10, b: 13.5, y0: 0, y1: 2.7 }], M.plaster);
  // bathroom block
  wall(r204, 'x', 13, 1.5, 5.5, H, [{ a: 3.3, b: 4.5, y0: 0, y1: 2.5 }], M.lime, 0.15); wall(r204, 'z', 5.5, 13, 15, H, [], M.lime, 0.15);
  slab(r204, 1.5, 5.5, 0, 0.012, 13, 15, M.tile, false);
  tub(r204, 2.9, 14.35, 0);
  // rain shower
  slab(r204, 4.7, 5.4, 0, 0.02, 13.1, 13.9, M.tile, false); const shower = glassPane(r204, 0.9, 2.2); shower.position.set(4.7, 1.1, 13.55); shower.rotation.y = 0; r204.add(shower);
  cyl(r204, 0.12, 0.12, 0.02, M.brass, 5.05, 2.55, 14.2, 18);
  // vanity
  box(r204, 0.5, 0.15, 1.3, M.oak, 1.8, 0.95, 13.9, 0.02); box(r204, 0.04, 0.8, 0.04, M.brass, 1.65, 0.45, 13.4);
  // bed and room
  bed(r204, 4.25, 11.5, 1);
  rug(r204, 6.4, 11.5, 3.8, 3.2);
  sofa(r204, 8.6, 9.4, 0, 2.4); sofa(r204, 8.8, 14.1, Math.PI, 1.6);
  box(r204, 1.1, 0.05, 0.7, M.oak, 8.6, 0.38, 10.5, 0.02); cyl(r204, 0.03, 0.03, 0.38, M.brass, 8.6, 0.19, 10.5, 8);
  chair(r204, 6.6, 9.1, -Math.PI / 2);
  box(r204, 0.45, 1.8, 2.0, M.oakDark, 2.0, 0.9, 8.4, 0.02); // wardrobe
  plant(r204, 10.3, 14.4, 1.4); plant(r204, 10.4, 8.6, 1.1);
  box(r204, 1.0, 0.05, 0.6, M.oak, 3.2, 0.75, 9.0, 0.02); // writing desk
  ceilLamp(r204, 4.2, 11.5); ceilLamp(r204, 8, 11.5);
  roomLight('204', 6, 2.8, 11.5);
  // sliding glass doors
  const gA = new THREE.Group(), gB = new THREE.Group(); r204.add(gA, gB);
  const frameBar = (g, z0, z1, x) => { const a = box(g, 0.04, 2.6, 0.05, M.frame, x, 1.3, z0); const b = box(g, 0.04, 2.6, 0.05, M.frame, x, 1.3, z1); box(g, 0.04, 0.05, z1 - z0, M.frame, x, 0.03, (z0 + z1) / 2); box(g, 0.04, 0.05, z1 - z0, M.frame, x, 2.62, (z0 + z1) / 2); };
  frameBar(gA, 10, 11.8, 10.95); frameBar(gB, 11.7, 13.5, 10.86);
  const pA = glassPane(gA, 1.8, 2.6); pA.position.set(10.95, 1.3, 10.9); gA.add(pA); const pB = glassPane(gB, 1.8, 2.6); pB.position.set(10.86, 1.3, 12.6); gB.add(pB);
  // curtains
  const curt = {}; const mkCurtain = (anchor, side, mat, x) => {
    const g = new THREE.PlaneGeometry(2.0, 3.0, 1, 1).rotateY(Math.PI / 2); const m = new THREE.Mesh(g, mat); m.castShadow = mat === M.drape; m.position.set(x, 1.55, anchor + side * 1.0); m.userData = { anchor, side, w: 2.0 }; r204.add(m); return m;
  };
  curt.dL = mkCurtain(9.75, 1, M.drape, 10.62); curt.dR = mkCurtain(13.75, -1, M.drape, 10.62);
  curt.sL = mkCurtain(9.75, 1, M.sheer, 10.72); curt.sR = mkCurtain(13.75, -1, M.sheer, 10.72);
  cyl(r204, 0.02, 0.02, 4.4, M.brass, 10.6, 3.12, 11.75, 8).rotation.x = Math.PI / 2;
  // terrace
  const ter = new THREE.Group(); root.add(ter);
  slab(ter, 11, 14.5, -0.12, 0, 9.6, 14.4, M.oak, false).receiveShadow = true;
  slab(ter, 11, 14.5, 0, 1.0, 9.5, 9.7, M.lime); slab(ter, 11, 14.5, 0, 1.0, 14.3, 14.5, M.lime);
  box(ter, 0.05, 0.95, 4.8, M.glass, 14.45, 0.5, 12, 0).castShadow = false; box(ter, 0.06, 0.05, 4.8, M.brass, 14.45, 1.0, 12);
  for (const z of [10.9, 13.1]) { const l = new THREE.Group(); l.position.set(12.6, 0, z); ter.add(l); box(l, 1.9, 0.14, 0.7, M.linenWarm, 0, 0.32, 0, 0.05); box(l, 0.7, 0.14, 0.7, M.linenWarm, -0.7, 0.5, 0, 0.05).rotation.z = 0.5; for (const sx of [-0.85, 0.85]) box(l, 0.05, 0.28, 0.6, M.oak, sx, 0.14, 0); }
  box(ter, 0.5, 0.45, 0.5, M.brass, 12.6, 0.23, 12); plant(ter, 14.0, 9.9, 1.3);
  // dusk lights on terrace
  { const l = new THREE.PointLight(0xffc27a, 0, 6, 1.5); l.position.set(12.6, 1.6, 12); ter.add(l); anim.lampLights.push(l); }

  // ======================================================================
  // ROOM 101 — Garden Courtyard King (x -8.5..-1.5, z 3..8.4, courtyard x -15.5..-8.5)
  // ======================================================================
  const r101 = new THREE.Group(); root.add(r101);
  slab(r101, -8.5, -1.5, -0.05, 0, 3, 8.4, M.oak, false).receiveShadow = true;
  slab(r101, -8.5, -1.5, H, H + 0.2, 3, 8.4, M.ceiling);
  wall(r101, 'x', 3, -8.5, -1.5, H, [], M.plaster); wall(r101, 'x', 8.4, -8.5, -1.5, H, [], M.plaster);
  wall(r101, 'z', -8.5, 3, 8.4, H, [{ a: 3.4, b: 8.0, y0: 0, y1: 2.7 }], M.plaster);
  // shower corner
  wall(r101, 'x', 6.8, -8.5, -6.2, H, [], M.lime, 0.15); wall(r101, 'z', -6.2, 6.8, 8.4, H, [{ a: 7.0, b: 7.9, y0: 0, y1: 2.4 }], M.lime, 0.15);
  slab(r101, -8.5, -6.2, 0, 0.012, 6.8, 8.4, M.tile, false); cyl(r101, 0.13, 0.13, 0.02, M.brass, -7.5, 2.55, 7.6, 18);
  const sg = glassPane(r101, 0.9, 2.3); sg.rotation.y = Math.PI / 2; sg.position.set(-6.2, 1.15, 7.45); r101.add(sg);
  box(r101, 0.6, 0.15, 1.3, M.oak, -8.2, 0.95, 5.4, 0.02);
  // furniture
  bed(r101, -1.75, 6.7, -1); // head against the corridor wall, foot toward the west
  rug(r101, -4.7, 6.7, 3.6, 3.0);
  box(r101, 1.3, 0.05, 0.62, M.oak, -5.2, 0.76, 3.35, 0.02); for (const x of [-5.7, -4.7]) box(r101, 0.05, 0.74, 0.05, M.brass, x, 0.37, 3.35);
  chair(r101, -5.2, 4.0, Math.PI); box(r101, 0.4, 2.0, 1.5, M.oakDark, -2.0, 1.0, 3.35, 0.02);
  plant(r101, -8.0, 3.5, 1.3); plant(r101, -2.2, 8.0, 1.1);
  ceilLamp(r101, -3, 6); ceilLamp(r101, -6.2, 5);
  roomLight('101', -5, 2.8, 5.7);
  // timber screen that slides along z
  const screen = new THREE.Group(); r101.add(screen);
  for (let z = 3.3; z <= 8.1; z += 0.2) { const s = box(screen, 0.06, 2.65, 0.1, M.oakDark, -8.28, 1.325, z); s.castShadow = true; }
  box(screen, 0.08, 0.06, 5, M.oakDark, -8.28, 2.7, 5.7); box(screen, 0.08, 0.06, 5, M.oakDark, -8.28, 0.03, 5.7);
  // glazing behind the screen (sliding doors left open to the courtyard)
  { const f = new THREE.Group(); r101.add(f); const fr = (z) => box(f, 0.05, 2.7, 0.06, M.frame, -8.55, 1.35, z); [3.4, 5.7, 8.0].forEach(fr); box(f, 0.05, 0.06, 4.6, M.frame, -8.55, 2.7, 5.7); const gl = glassPane(f, 2.2, 2.65); gl.position.set(-8.55, 1.32, 4.55); f.add(gl); }
  // courtyard
  const court = new THREE.Group(); root.add(court);
  slab(court, -15.5, -8.5, -0.12, 0, 2.6, 9.0, M.gravel, false).receiveShadow = true;
  slab(court, -14.2, -9.6, 0, 0.02, 4.3, 7.2, M.stone, false);
  for (const [x0, x1, z0, z1] of [[-15.6, -15.4, 2.6, 9.0], [-15.5, -8.5, 2.5, 2.7], [-15.5, -8.5, 8.9, 9.1]]) slab(court, x0, x1, 0, 1.1, z0, z1, M.lime);
  // fig tree
  cyl(court, 0.14, 0.22, 2.3, M.bark, -13.3, 1.15, 3.9, 10); for (let i = 0; i < 9; i++) { const l = shadowed(new THREE.Mesh(new THREE.IcosahedronGeometry(0.75 + Math.random() * 0.4, 1), i % 2 ? M.leaf : M.leafDark)); l.position.set(-13.3 + (Math.random() - 0.5) * 2.2, 2.7 + Math.random() * 0.9, 3.9 + (Math.random() - 0.5) * 2.0); court.add(l); }
  // reading chair and side table, lamp
  chair(court, -11.4, 6.6, -Math.PI / 2 + 0.3).scale.setScalar(1.15); box(court, 0.5, 0.5, 0.5, M.oak, -11.0, 0.25, 7.6, 0.03); lampAt(court, -11.0, 0.5, 7.6);
  const bk = box(court, 0.22, 0.04, 0.3, M.linenSand, -11.0, 0.52, 7.55); bk.rotation.y = 0.4;
  plant(court, -9.2, 8.1, 1.6); plant(court, -9.2, 3.1, 1.4); plant(court, -14.8, 8.2, 1.7); plant(court, -14.9, 5.5, 1.2);
  { const l = new THREE.PointLight(0xffc27a, 0, 6, 1.5); l.position.set(-11.4, 1.5, 6.5); court.add(l); anim.lampLights.push(l); }

  // ======================================================================
  // ROOM 301 — Horizon Pool Residence (x 1.5..12.5, z 17.5..27.5, deck x 12.5..18)
  // ======================================================================
  const r301 = new THREE.Group(); root.add(r301);
  slab(r301, 1.5, 12.5, -0.05, 0, 17.5, 27.5, M.oak, false).receiveShadow = true;
  slab(r301, 1.5, 12.5, H + 0.2, H + 0.4, 17.5, 27.5, M.ceiling); slab(r301, 1.5, 12.5, H, H + 0.2, 17.5, 27.5, M.ceiling);
  wall(r301, 'x', 17.5, 1.5, 12.5, H, [], M.plaster); wall(r301, 'x', 27.5, 1.5, 12.5, H, [], M.plaster);
  wall(r301, 'z', 12.5, 17.5, 27.5, H, [{ a: 18.5, b: 26.5, y0: 0, y1: 2.9 }], M.plaster);
  wall(r301, 'x', 22, 1.5, 6.5, H, [{ a: 2.5, b: 4.5, y0: 0, y1: 2.6 }], M.plaster, 0.2);
  wall(r301, 'z', 6.5, 17.5, 22, H, [{ a: 19, b: 21, y0: 0, y1: 2.6 }], M.plaster, 0.2);
  wall(r301, 'x', 25.6, 1.5, 4.6, H, [{ a: 2.0, b: 3.1, y0: 0, y1: 2.4 }], M.plaster, 0.15); wall(r301, 'z', 4.6, 25.6, 27.5, H, [], M.plaster, 0.15);
  // king bedroom
  bed(r301, 1.9, 20, 1); rug(r301, 4.0, 20, 3.0, 3.2);
  box(r301, 0.45, 1.9, 1.8, M.oakDark, 2.0, 0.95, 17.8, 0.02);
  // twin bedroom
  for (const x of [2.3, 3.8]) { const b = bed(r301, x + 0.2, 26.7, 1); b.scale.set(0.55, 1, 0.55); b.rotation.y = -Math.PI / 2; }
  // dining
  box(r301, 2.6, 0.06, 1.1, M.oak, 4.4, 0.76, 24.2, 0.02); for (const x of [3.3, 5.5]) for (const z of [23.8, 24.6]) box(r301, 0.06, 0.74, 0.06, M.brass, x, 0.37, z);
  for (const x of [3.6, 4.4, 5.2]) { chair(r301, x, 23.2, 0).scale.setScalar(0.9); chair(r301, x, 25.2, Math.PI).scale.setScalar(0.9); }
  // living
  sofa(r301, 8.4, 19.3, 0, 2.8); sofa(r301, 8.2, 25.8, Math.PI, 2.6); rug(r301, 9.0, 22.4, 4.4, 3.4);
  box(r301, 1.4, 0.05, 0.9, M.oak, 8.8, 0.38, 22.4, 0.03); cyl(r301, 0.03, 0.03, 0.38, M.brass, 8.8, 0.19, 22.4, 8);
  plant(r301, 11.8, 18.2, 1.5); plant(r301, 11.9, 26.8, 1.4); plant(r301, 6.9, 22.8, 1.3);
  for (const [x, z] of [[4.4, 24.2], [9, 22.4], [4, 20]]) ceilLamp(r301, x, z);
  roomLight('301', 7, 2.9, 22.5);
  // sliding glass wall (three panes) — slides open for the reveal
  const gl301 = []; for (let i = 0; i < 3; i++) { const g = new THREE.Group(); r301.add(g); const z0 = 18.5 + i * 2.67, z1 = z0 + 2.67; const x = 12.4 - i * 0.07; box(g, 0.04, 2.9, 0.06, M.frame, x, 1.45, z0); box(g, 0.04, 2.9, 0.06, M.frame, x, 1.45, z1); box(g, 0.04, 0.06, 2.67, M.frame, x, 2.9, (z0 + z1) / 2); box(g, 0.04, 0.06, 2.67, M.frame, x, 0.03, (z0 + z1) / 2); const p = glassPane(g, 2.6, 2.85); p.position.set(x, 1.45, (z0 + z1) / 2); g.add(p); g.userData = { dir: i === 0 ? -1 : 1, rank: i }; gl301.push(g); }
  // deck & plunge pool
  const deck = new THREE.Group(); root.add(deck);
  slab(deck, 12.5, 18, -0.12, 0, 17.5, 27.5, M.oak, false).receiveShadow = true;
  slab(deck, 13.6, 17.4, -1.2, -0.02, 20, 25.2, M.tile, false);
  const poolWater = new THREE.Mesh(new THREE.PlaneGeometry(3.8, 5.2), M.water); poolWater.rotation.x = -Math.PI / 2; poolWater.position.set(15.5, -0.1, 22.6); deck.add(poolWater);
  // pool rim
  slab(deck, 13.5, 17.5, -0.02, 0.05, 19.9, 20.0, M.lime, false); slab(deck, 13.5, 13.6, -0.02, 0.05, 19.9, 25.3, M.lime, false); slab(deck, 13.5, 17.5, -0.02, 0.05, 25.2, 25.3, M.lime, false);
  box(deck, 0.05, 1.0, 10, M.glass, 17.95, 0.5, 22.5, 0).castShadow = false; box(deck, 0.06, 0.05, 10, M.brass, 17.95, 1.0, 22.5);
  box(deck, 5, 1.0, 0.2, M.lime, 15, 0.5, 17.6); box(deck, 5, 1.0, 0.2, M.lime, 15, 0.5, 27.4);
  for (const z of [18.9, 26.0]) { const l = new THREE.Group(); l.position.set(14.8, 0, z); deck.add(l); box(l, 1.9, 0.14, 0.7, M.linenWarm, 0, 0.32, 0, 0.05); for (const sx of [-0.85, 0.85]) box(l, 0.05, 0.28, 0.6, M.oak, sx, 0.14, 0); }
  { const l = new THREE.PointLight(0xffc27a, 0, 8, 1.5); l.position.set(14.5, 1.6, 22.5); deck.add(l); anim.lampLights.push(l); }

  // ---------- environment & lighting ----------
  const hemi = new THREE.HemisphereLight(0xf4ecdc, 0xa89878, 0.3); scene.add(hemi); const amb = new THREE.AmbientLight(0xfff1dc, 0.42); scene.add(amb);
  const sun = new THREE.DirectionalLight(0xffe2b8, 4); sun.castShadow = quality !== 'low';
  const sm = quality === 'high' ? 4096 : 2048; sun.shadow.mapSize.set(sm, sm);
  Object.assign(sun.shadow.camera, { left: -13, right: 13, top: 13, bottom: -13, near: 1, far: 120 }); sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.03; sun.shadow.radius = 4;
  scene.add(sun, sun.target);
  scene.fog = new THREE.Fog(0xcfe0e6, 60, 700);
  const pmrem = new THREE.PMREMGenerator(renderer); let envRT = null;

  const MORN = { top: 0x5f9fd6, mid: 0x9cc6e2, hor: 0xe8e4d8, sunCol: 0xffd9a0, sunDir: new THREE.Vector3(0.9, 0.3, -0.25), sunLight: 0xffe3bd, sunI: 5.2, hemiI: 0.3, hemiSky: 0xf4ecdc, sea: 0x1f6a80, interior: 0.1, lamp: 0, exposure: 1.0, fog: 0xe4dfd0 };
  const DUSK = { top: 0x2c3b72, mid: 0xb06a86, hor: 0xffa062, sunCol: 0xff9a55, sunDir: new THREE.Vector3(-0.9, 0.1, 0.2), sunLight: 0xff9852, sunI: 2.6, hemiI: 0.4, hemiSky: 0xb49cc6, sea: 0x3b4a78, interior: 0.32, lamp: 1, exposure: 1.06, fog: 0xe2a07c };
  const cA = new THREE.Color(), cB = new THREE.Color();
  const mix = (a, b, t, out) => out.copy(cA.set(a)).lerp(cB.set(b), t);
  const tmpV = new THREE.Vector3();
  let current = { t: -1, room: null };

  function setTime(t) { // 0 morning .. 1 dusk, nothing but light changes
    if (Math.abs(current.t - t) < 1e-4) return; current.t = t;
    mix(MORN.top, DUSK.top, t, skyU.top.value); mix(MORN.mid, DUSK.mid, t, skyU.mid.value); mix(MORN.hor, DUSK.hor, t, skyU.hor.value); mix(MORN.sunCol, DUSK.sunCol, t, skyU.sunCol.value);
    skyU.sunDir.value.lerpVectors(MORN.sunDir, DUSK.sunDir, t).normalize();
    // east sun for t<.5 (comes over the sea), dusk sun is in the west (courtyard side)
    sun.color.lerpColors(cA.set(MORN.sunLight), cB.set(DUSK.sunLight), t); sun.intensity = THREE.MathUtils.lerp(MORN.sunI, DUSK.sunI, t);
    hemi.intensity = THREE.MathUtils.lerp(MORN.hemiI, DUSK.hemiI, t); hemi.color.lerpColors(cA.set(MORN.hemiSky), cB.set(DUSK.hemiSky), t);
    seaMat.color.lerpColors(cA.set(MORN.sea), cB.set(DUSK.sea), t);
    scene.fog.color.lerpColors(cA.set(MORN.fog), cB.set(DUSK.fog), t);
    const lamp = t * t * (3 - 2 * t);
    for (const l of anim.lamps) { if (l.material) l.material.emissiveIntensity = 0.1 + 2.6 * lamp; }
    for (const l of anim.lampLights) l.intensity = lamp * 1.1;
    for (const k in anim.pointLights) anim.pointLights[k].intensity = THREE.MathUtils.lerp(MORN.interior, DUSK.interior, t) * 8;
    M.lamp.emissiveIntensity = 0.1 + 2.6 * lamp;
    positionSun(current.room || '204');
    if (envRT) envRT.dispose(); envRT = pmrem.fromScene(skyScene, 0.02, 0.1, 1000, { size: 128 }); scene.environment = envRT.texture;
    scene.environmentIntensity = THREE.MathUtils.lerp(0.5, 0.45, t);
  }
  const CENTER = { '101': new THREE.Vector3(-5, 0, 5.7), '204': new THREE.Vector3(7, 0, 11.5), '301': new THREE.Vector3(8, 0, 22.5), lobby: new THREE.Vector3(0, 0, -8) };
  function positionSun(room) {
    current.room = room; const c = CENTER[room] || CENTER['204'];
    sun.target.position.copy(c); sun.target.updateMatrixWorld();
    tmpV.copy(skyU.sunDir.value).multiplyScalar(60); sun.position.copy(c).add(tmpV);
    sun.shadow.camera.updateProjectionMatrix();
  }

  // ---------- per-frame animation from tour state ----------
  const lerp = THREE.MathUtils.lerp;
  function applyState(st) {
    // entrance doors part as the guest arrives
    const e = ss(0.03, 0.09, st.p); anim.entrance[0].position.x = -0.75 - e * 1.3; anim.entrance[1].position.x = 0.75 + e * 1.3;
    // corridor doors: only the selected room opens, it opens as the guest reaches it
    for (const id in anim.doors) {
      const d = anim.doors[id]; const open = id === st.room ? ss(st.doorStart, st.doorStart + 0.045, st.p) : 0;
      d.pivot.rotation.y = d.inward * open * 1.55; d.handle.rotation.z = Math.sin(Math.min(1, open * 6) * Math.PI) * 0.35;
    }
    // reveal 0..1
    const rv = st.reveal;
    // 204 curtains + glass
    const s = lerp(0.88, 0.2, rv);
    for (const m of [curt.dL, curt.sL]) { m.scale.z = s; m.position.z = m.userData.anchor + (m.userData.w * s) / 2; }
    for (const m of [curt.dR, curt.sR]) { m.scale.z = s; m.position.z = m.userData.anchor - (m.userData.w * s) / 2; }
    const slide = ss(0.35, 1, rv); gA.position.z = -slide * 1.75; gB.position.z = slide * 1.75;
    // 101 screen
    screen.position.z = rv * 4.7;
    // 301 glass wall
    gl301.forEach((g) => { g.position.z = g.userData.dir * (rv * 2.55) * (g.userData.rank === 1 ? 0 : 1); });
  }
  function setKeyNumber(n) { anim.key.mat.map.dispose(); anim.key.mat.map = numberPlate(n); anim.key.mat.needsUpdate = true; }

  return { scene, applyState, setTime, positionSun, setKeyNumber, anim, M, sun, skyU, seaMat, CENTER };
}
