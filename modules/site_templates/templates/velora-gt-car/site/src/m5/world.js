// The world around the car: a dark presentation bay that opens onto a daylight private test road.
// Everything here is prototype scenery generated in code (no external assets). It follows the route so road, bay and landmarks stay in one coordinate system.
import * as THREE from 'three';

const rnd = (() => { let a = 20241121; return () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; })();
function canvasTex(w, h, draw, repeat, srgb = true) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; if (repeat) t.repeat.set(...repeat); t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t;
}
function asphalt() {
  return canvasTex(512, 512, (g, w, h) => {
    g.fillStyle = '#2d2e30'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 26000; i++) { const v = 40 + rnd() * 70; g.fillStyle = `rgba(${v},${v},${v + 2},${0.1 + rnd() * 0.3})`; g.fillRect(rnd() * w, rnd() * h, 1 + rnd() * 1.6, 1 + rnd() * 1.6); }
    // tyre-wear bands in the two lanes, a darker patch and a couple of repair seams
    for (const cx of [0.27, 0.73]) { const gr = g.createLinearGradient((cx - 0.09) * w, 0, (cx + 0.09) * w, 0); gr.addColorStop(0, 'rgba(20,20,22,0)'); gr.addColorStop(0.5, 'rgba(20,20,22,.28)'); gr.addColorStop(1, 'rgba(20,20,22,0)'); g.fillStyle = gr; g.fillRect((cx - 0.09) * w, 0, 0.18 * w, h); }
    g.fillStyle = 'rgba(18,18,20,.5)'; g.fillRect(0, 0.31 * h, w, 3); g.fillRect(0, 0.74 * h, w * 0.55, 2);
    g.fillStyle = 'rgba(55,55,58,.35)'; g.fillRect(0.55 * w, 0.74 * h - 2, 0.45 * w, 5);
    g.fillStyle = 'rgba(22,22,24,.35)'; g.beginPath(); g.ellipse(0.62 * w, 0.52 * h, 70, 38, 0.3, 0, 7); g.fill();
  }, [1, 1]);
}
function ribbon(route, s0, s1, off0, off1, y, step = 1.5, uvScale = 6) {
  const pos = [], uv = [], idx = []; let k = 0;
  for (let s = s0; s <= s1 + 1e-6; s += step) {
    const p = route.at(s), nx = Math.cos(p.h), nz = -Math.sin(p.h);
    pos.push(p.x + nx * off0, y, p.z + nz * off0, p.x + nx * off1, y, p.z + nz * off1); uv.push(0, s / uvScale, 1, s / uvScale);
    if (k > 0) { const a = (k - 1) * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); } k++;
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.setIndex(idx); g.computeVertexNormals();
  // keep normals up
  const n = g.attributes.normal; for (let i = 0; i < n.count; i++) n.setXYZ(i, 0, 1, 0);
  return g;
}

export function createWorld(scene, renderer, route, quality = 'high') {
  const W = route.def.halfWidth, T = route.total, world = new THREE.Group(); scene.add(world);
  const std = (o) => new THREE.MeshStandardMaterial(o);
  const concrete = std({ color: 0x23262a, roughness: 0.8 });

  // ---------- road ----------
  const at = asphalt(); const roadMat = std({ map: at, roughness: 0.92, bumpMap: at, bumpScale: 0.5, color: 0xdddddd });
  const road = new THREE.Mesh(ribbon(route, -10, T + 30, -W, W, 0.004, 1.5, 8), roadMat); road.receiveShadow = true; world.add(road);
  const lineMat = new THREE.MeshStandardMaterial({ color: 0xe9e8e0, roughness: 0.7, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  for (const sg of [-1, 1]) { const m = new THREE.Mesh(ribbon(route, -10, T + 30, sg * (W - 0.55) - 0.07, sg * (W - 0.55) + 0.07, 0.012, 1.5), lineMat); m.receiveShadow = true; world.add(m); }
  const dash = canvasTex(8, 64, (g, w, h) => { g.clearRect(0, 0, w, h); g.fillStyle = '#fff'; g.fillRect(0, 0, w, h * 0.35); }, null, false);
  const dashMesh = new THREE.Mesh(ribbon(route, -10, T + 30, -0.08, 0.08, 0.012, 1.5, 9), new THREE.MeshStandardMaterial({ color: 0xe9e8e0, roughness: 0.7, alphaMap: dash, transparent: true, alphaTest: 0.5, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
  world.add(dashMesh);
  // shoulders and ground
  const gravel = std({ color: 0x6a6a5c, roughness: 1 }); const grass = std({ color: 0x4d5a3a, roughness: 1 });
  for (const sg of [-1, 1]) {
    world.add(Object.assign(new THREE.Mesh(ribbon(route, -10, T + 30, sg * W, sg * (W + 2.4), 0.0, 3), gravel), { receiveShadow: true }));
    world.add(Object.assign(new THREE.Mesh(ribbon(route, -10, T + 30, sg * (W + 2.4), sg * (W + 60), -0.01, 6), grass), { receiveShadow: true }));
  }
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(3000, 3000), std({ color: 0x59633f, roughness: 1 })); ground.rotation.x = -Math.PI / 2; ground.position.y = -0.06; ground.receiveShadow = true; world.add(ground);

  // ---------- bay (presentation space) ----------
  const bay = new THREE.Group(); world.add(bay);
  const floorM = std({ color: 0x17191c, roughness: 0.28, metalness: 0.15 }); const wallM = std({ color: 0x1b1d21, roughness: 0.75 });
  const box = (w, h, d, m, x, y, z, parent = bay, cast = true) => { const b = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), m); b.position.set(x, y, z); b.castShadow = cast; b.receiveShadow = true; parent.add(b); return b; };
  box(18, 0.1, 25, floorM, 0, -0.05, 1.5, bay, false);
  box(0.6, 5.6, 25, wallM, -9, 2.8, 1.5); box(0.6, 5.6, 25, wallM, 9, 2.8, 1.5); box(18.6, 5.6, 0.6, wallM, 0, 2.8, -11);
  box(18.6, 0.6, 25.6, wallM, 0, 5.6, 1.5);                           // ceiling
  box(3.6, 5.6, 0.6, wallM, -7.2, 2.8, 14); box(3.6, 5.6, 0.6, wallM, 7.2, 2.8, 14); box(11, 1.2, 0.6, wallM, 0, 5.0, 14);   // front wall, opening 11 m x 4.4 m
  const stripM = new THREE.MeshBasicMaterial({ color: new THREE.Color(6, 6.2, 6.6) }); const strips = [];
  for (const x of [-4.5, 0, 4.5]) for (let z = -8; z <= 12; z += 4) { const s = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.06, 2.4), stripM); s.position.set(x, 5.27, z); bay.add(s); strips.push(s); }
  // coloured guide lines on the floor lead to the exit
  const guide = new THREE.MeshStandardMaterial({ color: 0x1f6bff, emissive: 0x0a2a88, emissiveIntensity: 0.8, roughness: 0.4 });
  for (const x of [-4, 4]) box(0.12, 0.012, 24, guide, x, 0.005, 2, bay, false);
  const bayLights = []; for (const z of [-4, 2, 8]) { const l = new THREE.SpotLight(0xdfe8ff, 120, 18, 0.9, 0.7, 1.6); l.position.set(0, 5.3, z); l.target.position.set(0, 0, z); bay.add(l, l.target); bayLights.push(l); }
  const hemi = new THREE.HemisphereLight(0x9fb4d6, 0x15171a, 0.25); bay.add(hemi);

  // ---------- landmarks: pit-exit gantry (red/white) and a control tower ahead ----------
  const stripes = canvasTex(256, 32, (g, w, h) => { for (let i = 0; i < 16; i++) { g.fillStyle = i % 2 ? '#f4f4f0' : '#c4161c'; g.fillRect(i * 16, 0, 16, h); } }, [1, 1]);
  const stripeM = std({ map: stripes, roughness: 0.5 });
  box(0.9, 7, 0.9, stripeM, -7.2, 3.5, 22, world); box(0.9, 7, 0.9, stripeM, 7.2, 3.5, 22, world); box(15.3, 0.9, 0.9, stripeM, 0, 7.2, 22, world);
  const tower = new THREE.Group(); const tw = std({ color: 0xd9dcdf, roughness: 0.6 }); const glass = std({ color: 0x24313f, roughness: 0.15, metalness: 0.6 });
  const tp = route.at(70); tower.position.set(tp.x - 26, 0, tp.z + 8);
  box(5, 19, 5, tw, 0, 9.5, 0, tower); box(8.6, 3.2, 8.6, glass, 0, 20.6, 0, tower); box(9.4, 0.5, 9.4, tw, 0, 22.4, 0, tower); box(0.25, 6, 0.25, tw, 0, 25.4, 0, tower); world.add(tower);
  const flag = std({ color: 0xc4161c }); box(0.05, 1.4, 2.2, flag, 0, 27.6, 1.2, tower);

  // ---------- barriers and posts ----------
  const barrierM = std({ color: 0x9aa1a8, roughness: 0.45, metalness: 0.7 }); const postM = std({ color: 0xc4161c, roughness: 0.5 });
  const slots = []; for (let s = 48; s < T - 4; s += 2) if (!(s > route.def.underpass[0] - 4 && s < route.def.underpass[1] + 4)) slots.push(s);
  const barr = new THREE.InstancedMesh(new THREE.BoxGeometry(0.12, 0.38, 2.04), barrierM, slots.length * 2); barr.castShadow = true; barr.receiveShadow = true;
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), e = new THREE.Euler(), v3 = new THREE.Vector3(), sc = new THREE.Vector3(1, 1, 1); let bi = 0;
  for (const s of slots) for (const sg of [-1, 1]) { const p = route.at(s), off = sg * (W + 2.1); e.set(0, p.h, 0); q.setFromEuler(e); v3.set(p.x + Math.cos(p.h) * off, 0.5, p.z - Math.sin(p.h) * off); m4.compose(v3, q, sc); barr.setMatrixAt(bi++, m4); }
  world.add(barr);
  const posts = []; for (let s = 60; s < T; s += 25) for (const sg of [-1, 1]) posts.push([s, sg]);
  const pm = new THREE.InstancedMesh(new THREE.BoxGeometry(0.1, 0.8, 0.1), postM, posts.length); posts.forEach(([s, sg], i) => { const p = route.at(s), off = sg * (W + 1.9); e.set(0, p.h, 0); q.setFromEuler(e); v3.set(p.x + Math.cos(p.h) * off, 0.4, p.z - Math.sin(p.h) * off); m4.compose(v3, q, sc); pm.setMatrixAt(i, m4); }); world.add(pm);

  // ---------- trees: instanced, in clusters at different distances for parallax ----------
  const trees = []; for (let s = 30; s < T + 20; s += 5 + rnd() * 9) for (const sg of [-1, 1]) { if (rnd() < 0.18) continue; const off = W + 8 + rnd() * rnd() * 70; const p = route.at(s); const x = p.x + Math.cos(p.h) * sg * off, z = p.z - Math.sin(p.h) * sg * off; if (z < 30 && Math.abs(x) < 40) continue; if (s > route.def.underpass[0] - 12 && s < route.def.underpass[1] + 12 && off < 22) continue; trees.push([x, z, 5 + rnd() * 7]); }
  const trunk = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.18, 0.3, 1, 7), std({ color: 0x4a3a2a, roughness: 1 }), trees.length);
  const canopy = new THREE.InstancedMesh(new THREE.ConeGeometry(1, 1, 9), std({ color: 0xffffff, roughness: 0.95 }), trees.length * 2); canopy.castShadow = quality !== 'low'; canopy.receiveShadow = true;
  const col = new THREE.Color(); trees.forEach(([x, z, h], i) => {
    sc.set(1, h * 0.35, 1); v3.set(x, h * 0.175, z); m4.compose(v3, q.identity(), sc); trunk.setMatrixAt(i, m4);
    for (let k = 0; k < 2; k++) { const r = h * (k ? 0.2 : 0.3), hh = h * (k ? 0.5 : 0.62); sc.set(r, hh, r); v3.set(x, h * 0.3 + (k ? h * 0.34 : 0) + hh * 0.5, z); m4.compose(v3, q.identity(), sc); canopy.setMatrixAt(i * 2 + k, m4); col.setHSL(0.27 + rnd() * 0.06, 0.35, 0.16 + rnd() * 0.07); canopy.setColorAt(i * 2 + k, col); }
  }); world.add(trunk, canopy);
  // far hills ring
  const hillM = std({ color: 0x4d6a7a, roughness: 1, fog: true }); for (let i = 0; i < 18; i++) { const a = i / 18 * Math.PI * 2, r = 900 + rnd() * 200, h = 60 + rnd() * 120; const hl = new THREE.Mesh(new THREE.ConeGeometry(180 + rnd() * 180, h, 7), hillM); hl.position.set(Math.sin(a) * r, h / 2 - 5, Math.cos(a) * r); world.add(hl); }

  // ---------- underpass ----------
  const [u0, u1] = route.def.underpass, um = route.at((u0 + u1) / 2); const under = new THREE.Group(); under.position.set(um.x, 0, um.z); under.rotation.y = um.h; world.add(under);
  const ulen = u1 - u0, hw = W + 1.9;
  box(0.7, 5.8, ulen, concrete, -hw - 0.35, 2.9, 0, under); box(0.7, 5.8, ulen, concrete, hw + 0.35, 2.9, 0, under); box(hw * 2 + 1.8, 0.7, ulen, concrete, 0, 5.85, 0, under);
  const tunnelLights = []; for (let i = 0; i < 6; i++) { const m = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.05, 1.4), new THREE.MeshBasicMaterial({ color: new THREE.Color(4, 3.6, 2.6) })); m.position.set(0, 5.46, -ulen / 2 + (i + 0.5) * ulen / 6); under.add(m); tunnelLights.push(m); }

  // ---------- sky ----------
  const skyU = { top: { value: new THREE.Color(0x3d78c4) }, hor: { value: new THREE.Color(0xcfdbe6) }, sun: { value: new THREE.Vector3(0.5, 0.45, 0.7).normalize() }, sunCol: { value: new THREE.Color(0xfff2d8) } };
  const sky = new THREE.Mesh(new THREE.SphereGeometry(2400, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide, depthWrite: false, fog: false, uniforms: skyU,
    vertexShader: 'varying vec3 vD; void main(){ vD = normalize(position); gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0);}',
    fragmentShader: 'varying vec3 vD; uniform vec3 top; uniform vec3 hor; uniform vec3 sun; uniform vec3 sunCol; void main(){ float h = max(vD.y,0.0); vec3 c = mix(hor, top, pow(h,0.55)); float s = max(dot(normalize(vD), sun),0.0); c += sunCol*(pow(s,900.0)*3.0 + pow(s,10.0)*0.18); c = mix(c, hor*0.7, smoothstep(0.0,-0.25,vD.y)); gl_FragColor = vec4(c,1.0); }' }));
  sky.renderOrder = -10; scene.add(sky);

  // ---------- environment maps (reflections): bay interior, daylight, dusk ----------
  const pm2 = new THREE.PMREMGenerator(renderer);
  const envScene = (fn) => { const s = new THREE.Scene(); fn(s); const rt = pm2.fromScene(s, 0.02, 0.1, 1000, { size: 256 }); s.traverse((o) => { if (o.geometry) o.geometry.dispose(); }); return rt.texture; };
  const soft = (s, w, h, x, y, z, rx, ry, val, tint = [1, 1, 1]) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color(tint[0] * val, tint[1] * val, tint[2] * val), side: THREE.DoubleSide })); m.position.set(x, y, z); m.rotation.set(rx, ry, 0); s.add(m); };
  const envBay = envScene((s) => { s.background = new THREE.Color(0x07080a); for (const x of [-4.5, 0, 4.5]) soft(s, 0.8, 22, x, 5.2, 1, Math.PI / 2, 0, 9, [0.95, 1, 1.1]); soft(s, 11, 4.4, 0, 2.2, 14, 0, 0, 3.2, [1.0, 1.05, 1.15]); soft(s, 22, 5, -8.8, 2.5, 1, 0, Math.PI / 2, 0.12); soft(s, 22, 5, 8.8, 2.5, 1, 0, Math.PI / 2, 0.12); soft(s, 40, 40, 0, -0.02, 0, -Math.PI / 2, 0, 0.1); });
  const envDay = envScene((s) => { const g = new THREE.Mesh(new THREE.SphereGeometry(50, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide, vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0);}', fragmentShader: 'varying vec3 vP; void main(){ float h = normalize(vP).y; vec3 c = h>0.0 ? mix(vec3(1.25,1.25,1.2), vec3(0.4,0.62,1.1)*1.5, pow(h,0.5)) : mix(vec3(0.5,0.5,0.44), vec3(0.16,0.17,0.15), pow(-h,0.4)); gl_FragColor = vec4(c,1.0);}' })); s.add(g); soft(s, 6, 6, 16, 26, 20, Math.PI / 2.6, 0.5, 40, [1, 0.95, 0.85]); });
  const envDusk = envScene((s) => { const g = new THREE.Mesh(new THREE.SphereGeometry(50, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide, vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0);}', fragmentShader: 'varying vec3 vP; void main(){ float h = normalize(vP).y; vec3 c = h>0.0 ? mix(vec3(1.4,0.62,0.3), vec3(0.08,0.12,0.3)*1.2, pow(h,0.45)) : mix(vec3(0.2,0.12,0.1), vec3(0.05,0.04,0.05), pow(-h,0.4)); gl_FragColor = vec4(c,1.0);}' })); s.add(g); soft(s, 4, 4, 30, 8, 10, 1.3, 1.2, 25, [1, 0.5, 0.2]); });

  // ---------- sun ----------
  const sunLight = new THREE.DirectionalLight(0xfff0d8, 3.2); sunLight.castShadow = quality !== 'low';
  const sm = quality === 'high' ? 2048 : 1024; sunLight.shadow.mapSize.set(sm, sm); Object.assign(sunLight.shadow.camera, { left: -13, right: 13, top: 13, bottom: -13, near: 1, far: 140 });
  sunLight.shadow.bias = -0.0004; sunLight.shadow.normalBias = 0.03; scene.add(sunLight, sunLight.target);
  const sunAmbient = new THREE.HemisphereLight(0xbcd2f0, 0x5a5a48, 0.35); scene.add(sunAmbient);
  scene.fog = new THREE.Fog(0xcfdbe6, 160, 1400);

  const MODES = {
    day: { sunI: 3.2, sunDir: new THREE.Vector3(0.45, 0.55, 0.62), sunCol: 0xfff0d8, top: 0x3d78c4, hor: 0xcfdbe6, fog: 0xcfdbe6, amb: 0.35, env: envDay, envI: 0.9, exposure: 1.0 },
    dusk: { sunI: 1.1, sunDir: new THREE.Vector3(-0.2, 0.12, 0.9), sunCol: 0xff9c5a, top: 0x1b2a58, hor: 0xe9915a, fog: 0xb98a70, amb: 0.22, env: envDusk, envI: 0.7, exposure: 1.1 },
  };
  let mode = 'day', outside = 0;             // outside: 0 inside the bay .. 1 fully on the road
  function setMode(m) { mode = m; const c = MODES[m]; skyU.top.value.set(c.top); skyU.hor.value.set(c.hor); skyU.sun.value.copy(c.sunDir).normalize(); skyU.sunCol.value.set(c.sunCol); scene.fog.color.set(c.fog); sunLight.color.set(c.sunCol); sunAmbient.intensity = c.amb; }
  function update(carPos, carZForward) {      // carZForward: world z of the car's nose
    const c = MODES[mode];
    const o = THREE.MathUtils.smoothstep(carZForward, 12, 22); outside = o;
    scene.environment = o > 0.5 ? c.env : envBay; scene.environmentIntensity = (o > 0.5 ? c.envI : 0.9) * (0.55 + 0.45 * Math.abs(o - 0.5) * 2);
    sunLight.intensity = c.sunI;
    sunLight.position.copy(carPos).addScaledVector(c.sunDir.clone().normalize(), 70); sunLight.target.position.copy(carPos); sunLight.target.updateMatrixWorld();
    for (const l of bayLights) l.intensity = 120 * (1 - o * 0.85);
    renderer.toneMappingExposure = c.exposure;
  }
  setMode('day');
  return { envs: { bay: envBay, day: envDay, dusk: envDusk }, world, bay, road, setMode, update, get mode() { return mode; }, get outside() { return outside; }, sky, skyU, tower, sunLight, tunnelLights, strips, envBay, hemi, dispose() { world.traverse((o) => { if (o.geometry) o.geometry.dispose(); }); } };
}
