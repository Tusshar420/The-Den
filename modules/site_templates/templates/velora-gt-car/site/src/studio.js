// The photographic studio around the car: seamless floor and backdrop, soft light sources, two reflection environments.
import * as THREE from 'three';
import { Reflector } from 'three/examples/jsm/objects/Reflector.js';

function softbox(scene, w, h, x, y, z, rx, ry, val) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color().setScalar(val), side: THREE.DoubleSide }));
  m.position.set(x, y, z); m.rotation.set(rx, ry, 0); scene.add(m);
}
function studioEnv() {
  const s = new THREE.Scene(); s.background = new THREE.Color(0x0a0b0d);
  // one long overhead strip (the shoulder reflection), two side strips, a low front fill and a dim floor
  softbox(s, 14, 1.4, 0, 6.5, 0.4, Math.PI / 2, 0, 11);
  softbox(s, 14, 1.0, 0, 6.2, 3.4, Math.PI / 2, 0, 5);
  softbox(s, 1.2, 5.5, -7.5, 3.0, 0, 0, Math.PI / 2, 5.5);
  softbox(s, 1.2, 5.5, 7.5, 3.0, 0, 0, Math.PI / 2, 5.5);
  softbox(s, 9, 0.6, 0, 1.6, 9, 0, 0, 2.2);
  softbox(s, 9, 0.5, 0, 1.4, -9, 0, 0, 2.5);
  softbox(s, 40, 40, 0, -0.02, 0, -Math.PI / 2, 0, 0.12);
  return s;
}
function dayEnv() {
  const s = new THREE.Scene();
  const sky = new THREE.Mesh(new THREE.SphereGeometry(30, 32, 16), new THREE.ShaderMaterial({
    side: THREE.BackSide, depthWrite: false,
    vertexShader: 'varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.0);} ',
    fragmentShader: 'varying vec3 vP; void main(){ float h = normalize(vP).y; vec3 horizon = vec3(1.25,1.2,1.1); vec3 zenith = vec3(0.35,0.55,1.0)*1.6; vec3 ground = vec3(0.22,0.21,0.2); vec3 c = h>0.0 ? mix(horizon, zenith, pow(h,0.55)) : mix(horizon*0.5, ground, clamp(-h*3.0,0.0,1.0)); gl_FragColor = vec4(c,1.0);} ',
  }));
  s.add(sky);
  softbox(s, 3, 3, 9, 14, 6, Math.PI / 2.8, 0.5, 30);    // the sun
  return s;
}

export function buildStudio(renderer, scene) {
  const pm = new THREE.PMREMGenerator(renderer);
  const env = { studio: pm.fromScene(studioEnv(), 0.025).texture, daylight: pm.fromScene(dayEnv(), 0.02).texture };
  scene.environment = env.studio;

  // seamless backdrop: a vertical gradient texture
  const bg = document.createElement('canvas'); bg.width = 4; bg.height = 256;
  const g = bg.getContext('2d'); const gr = g.createLinearGradient(0, 0, 0, 256); gr.addColorStop(0, '#0b0c0f'); gr.addColorStop(0.55, '#15171b'); gr.addColorStop(1, '#1d2025'); g.fillStyle = gr; g.fillRect(0, 0, 4, 256);
  const bgTex = new THREE.CanvasTexture(bg); bgTex.colorSpace = THREE.SRGBColorSpace; scene.background = bgTex;
  scene.fog = new THREE.Fog(0x15171b, 16, 42);

  // floor: satin dark resin with a soft pool of light under the car
  const pool = document.createElement('canvas'); pool.width = pool.height = 512;
  const pg = pool.getContext('2d'); const rg = pg.createRadialGradient(256, 256, 20, 256, 256, 256);
  rg.addColorStop(0, '#2a2d32'); rg.addColorStop(0.3, '#1c1e22'); rg.addColorStop(0.7, '#101215'); rg.addColorStop(1, '#0a0b0d'); pg.fillStyle = rg; pg.fillRect(0, 0, 512, 512);
  const poolTex = new THREE.CanvasTexture(pool); poolTex.colorSpace = THREE.SRGBColorSpace;
  // a real planar reflection of the car sits just under a dark, slightly transparent resin floor: the floor shows ~15% of it
  const mirror = new Reflector(new THREE.CircleGeometry(30, 96), { clipBias: 0.003, textureWidth: Math.round(innerWidth * 0.5), textureHeight: Math.round(innerHeight * 0.5), color: 0xffffff });
  mirror.rotation.x = -Math.PI / 2; mirror.position.y = -0.0008; scene.add(mirror);
  const floorMat = new THREE.MeshStandardMaterial({ map: poolTex, roughness: 0.5, metalness: 0.0, envMapIntensity: 0.4, transparent: true, opacity: 0.86, side: THREE.FrontSide });
  const floor = new THREE.Mesh(new THREE.CircleGeometry(30, 96), floorMat); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);

  // soft contact shadow under the body (kept: it fakes the ambient occlusion a shadow map misses)
  const sc = document.createElement('canvas'); sc.width = sc.height = 256;
  { const c = sc.getContext('2d'); const r = c.createRadialGradient(128, 128, 6, 128, 128, 128); r.addColorStop(0, 'rgba(0,0,0,.85)'); r.addColorStop(0.5, 'rgba(0,0,0,.45)'); r.addColorStop(1, 'rgba(0,0,0,0)'); c.fillStyle = r; c.fillRect(0, 0, 256, 256); }
  const blob = new THREE.Mesh(new THREE.PlaneGeometry(2.9, 5.6), new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(sc), transparent: true, depthWrite: false }));
  blob.rotation.x = -Math.PI / 2; blob.position.y = 0.003; scene.add(blob);

  // four small dark contact patches so the tyres sit on the floor
  const patches = [];
  for (const [x, z] of [[0.98, 1.25], [-0.98, 1.25], [0.98, -1.55], [-0.98, -1.55]]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 1.1), new THREE.MeshBasicMaterial({ map: blob.material.map, transparent: true, depthWrite: false, opacity: 0.9 }));
    m.rotation.x = -Math.PI / 2; m.position.set(x, 0.004, z); m.userData.dz = z; scene.add(m); patches.push(m);
  }
  // key light: broad, from above and slightly forward, casts the soft shadow
  const key = new THREE.DirectionalLight(0xfff1e0, 1.5); key.position.set(-3.5, 7.5, 3.5); key.target.position.set(0, 0, 0);
  key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = 6; key.shadow.bias = -0.0004; key.shadow.normalBias = 0.02;
  Object.assign(key.shadow.camera, { left: -4.5, right: 4.5, top: 4.5, bottom: -4.5, near: 1, far: 20 });
  scene.add(key, key.target);
  const fill = new THREE.DirectionalLight(0xc9d8ff, 0.5); fill.position.set(5, 3, -3); scene.add(fill);
  const hemi = new THREE.HemisphereLight(0xdde6f5, 0x1a1c20, 0.35); scene.add(hemi);

  function setMode(mode) {
    const day = mode === 'daylight';
    scene.environment = day ? env.daylight : env.studio;
    key.color.set(day ? 0xfff4e6 : 0xfff1e0); key.intensity = day ? 3.0 : 1.5; key.position.set(day ? -4 : -3.5, day ? 9 : 7.5, day ? 5 : 3.5);
    hemi.intensity = day ? 0.8 : 0.35; fill.intensity = day ? 0.9 : 0.5;
    floorMat.envMapIntensity = day ? 0.7 : 0.4; floorMat.opacity = day ? 0.92 : 0.86;
    floorMat.color.set(day ? 0xc9c4bb : 0xffffff);
    const top = day ? '#9fb4c8' : '#0b0c0f', mid = day ? '#cdd6dc' : '#15171b', bot = day ? '#e4e2dc' : '#1d2025';
    const c = bg.getContext('2d'); const gg = c.createLinearGradient(0, 0, 0, 256); gg.addColorStop(0, top); gg.addColorStop(0.55, mid); gg.addColorStop(1, bot); c.fillStyle = gg; c.fillRect(0, 0, 4, 256); bgTex.needsUpdate = true;
    scene.fog.color.set(mid);
    poolTex.needsUpdate = true;
    return day;
  }
  return { env, floor, mirror, blob, patches, key, fill, hemi, setMode, dispose() { pm.dispose(); } };
}
