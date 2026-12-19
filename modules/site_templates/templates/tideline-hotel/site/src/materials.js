// Surface library: warm limestone, pale oak, linen, weathered brass. All textures are drawn in code.
import * as THREE from 'three';

function tex(draw, size = 512, repeat = [1, 1]) {
  const c = document.createElement('canvas'); c.width = c.height = size; const g = c.getContext('2d'); draw(g, size);
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; return t;
}
const noise = (g, s, n, a, tone = 0) => {
  for (let i = 0; i < n; i++) { const v = tone + (Math.random() - 0.5) * 255; g.fillStyle = `rgba(${v > 127 ? '255,255,255' : '0,0,0'},${Math.random() * a})`; g.fillRect(Math.random() * s, Math.random() * s, 1 + Math.random() * 2, 1 + Math.random() * 2); }
};


// ---- real, CC0 photographic surfaces (Poly Haven, see CREDITS.md), mapped in world space so a 31 m corridor does not stretch one photo ----
const loader = new THREE.TextureLoader();
function pbr(name, metres) {
  const load = (suffix, srgb) => { const t = loader.load(`./assets/tex/${name}_${suffix}.jpg`); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; if (srgb) t.colorSpace = THREE.SRGBColorSpace; return t; };
  return { map: load('diff', true), normalMap: load('nor', false), roughnessMap: load('rough', false), metres };
}
function worldMapped(mat, metres) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uMetres = { value: metres };
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nuniform float uMetres;')
      .replace('#include <uv_vertex>', `#include <uv_vertex>
        { vec4 wp_ = modelMatrix * vec4(position, 1.0); vec3 wn_ = abs(normalize(mat3(modelMatrix) * normal));
          vec2 w_ = (wn_.y > 0.6) ? wp_.xz : ((wn_.x > wn_.z) ? wp_.zy : wp_.xy); w_ /= uMetres;
          #ifdef USE_MAP
            vMapUv = w_;
          #endif
          #ifdef USE_NORMALMAP
            vNormalMapUv = w_;
          #endif
          #ifdef USE_ROUGHNESSMAP
            vRoughnessMapUv = w_;
          #endif
        }`);
  };
  mat.customProgramCacheKey = () => 'wm' + metres;
  return mat;
}

export function makeMaterials() {
  const limeTex = tex((g, s) => { g.fillStyle = '#e4d9c3'; g.fillRect(0, 0, s, s); noise(g, s, 9000, 0.06); g.strokeStyle = 'rgba(120,100,70,.10)'; for (let i = 0; i < 30; i++) { g.beginPath(); g.moveTo(Math.random() * s, Math.random() * s); g.lineTo(Math.random() * s, Math.random() * s); g.stroke(); } }, 512, [3, 3]);
  const tileTex = tex((g, s) => { g.fillStyle = '#e0d5be'; g.fillRect(0, 0, s, s); noise(g, s, 6000, 0.07); g.strokeStyle = 'rgba(110,92,64,.35)'; g.lineWidth = 2; g.strokeRect(0, 0, s, s); g.beginPath(); g.moveTo(s / 2, 0); g.lineTo(s / 2, s); g.moveTo(0, s / 2); g.lineTo(s, s / 2); g.stroke(); }, 512, [6, 6]);
  const oakTex = tex((g, s) => { g.fillStyle = '#c4a174'; g.fillRect(0, 0, s, s); for (let i = 0; i < 8; i++) { g.fillStyle = `rgba(${90 + Math.random() * 30},${60 + Math.random() * 30},30,${0.08 + Math.random() * 0.1})`; g.fillRect(0, i * s / 8, s, s / 8); g.fillStyle = 'rgba(70,45,20,.55)'; g.fillRect(0, i * s / 8, s, 1.5); } for (let i = 0; i < 700; i++) { g.strokeStyle = `rgba(80,50,20,${Math.random() * 0.15})`; g.beginPath(); const y = Math.random() * s; g.moveTo(0, y); g.lineTo(s, y + (Math.random() - 0.5) * 4); g.stroke(); } }, 512, [2, 2]);
  const linenTex = tex((g, s) => { g.fillStyle = '#efe9dc'; g.fillRect(0, 0, s, s); g.strokeStyle = 'rgba(140,125,100,.10)'; for (let i = 0; i < s; i += 3) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, s); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(s, i); g.stroke(); } noise(g, s, 2500, 0.05); }, 256, [6, 6]);
  const plasterTex = tex((g, s) => { g.fillStyle = '#eee6d6'; g.fillRect(0, 0, s, s); noise(g, s, 7000, 0.035); }, 512, [2, 2]);
  const waterTex = tex((g, s) => { g.fillStyle = '#7a9aa8'; g.fillRect(0, 0, s, s); for (let i = 0; i < 1400; i++) { g.fillStyle = `rgba(255,255,255,${Math.random() * 0.12})`; g.fillRect(Math.random() * s, Math.random() * s, 8 + Math.random() * 24, 1); } }, 512, [40, 40]);
  const PL = pbr('beige_wall_001', 2.4), MB = pbr('marble_01', 1.6), OK = pbr('oak_wood_planks', 1.8);
  const m = {
    lime: worldMapped(new THREE.MeshStandardMaterial({ ...(({ metres, ...r }) => r)(PL), color: 0xf0e6d2, roughness: 1, normalScale: new THREE.Vector2(0.6, 0.6) }), PL.metres),
    plaster: worldMapped(new THREE.MeshStandardMaterial({ ...(({ metres, ...r }) => r)(PL), color: 0xfff7e8, roughness: 1, normalScale: new THREE.Vector2(0.5, 0.5) }), PL.metres),
    tile: worldMapped(new THREE.MeshStandardMaterial({ ...(({ metres, ...r }) => r)(MB), color: 0xf1e6d0, roughness: 1, normalScale: new THREE.Vector2(0.6, 0.6) }), MB.metres),
    oak: worldMapped(new THREE.MeshStandardMaterial({ ...(({ metres, ...r }) => r)(OK), color: 0xffffff, roughness: 1 }), OK.metres),
    oakDark: worldMapped(new THREE.MeshStandardMaterial({ ...(({ metres, ...r }) => r)(OK), color: 0xc9a77c, roughness: 1 }), OK.metres),
    linen: new THREE.MeshStandardMaterial({ map: linenTex, roughness: 1 }),
    linenWarm: new THREE.MeshStandardMaterial({ map: linenTex, color: 0xd9cdb6, roughness: 1 }),
    linenSand: new THREE.MeshStandardMaterial({ map: linenTex, color: 0xbdae93, roughness: 1 }),
    brass: new THREE.MeshStandardMaterial({ color: 0xa6874f, metalness: 1, roughness: 0.38 }),
    glass: new THREE.MeshPhysicalMaterial({ color: 0xcfe0e6, metalness: 0, roughness: 0.04, transparent: true, opacity: 0.14, side: THREE.DoubleSide, depthWrite: false, envMapIntensity: 1.2 }),
    frame: new THREE.MeshStandardMaterial({ color: 0x2a2724, roughness: 0.5, metalness: 0.5 }),
    sheer: new THREE.MeshStandardMaterial({ map: linenTex, color: 0xfaf4e8, roughness: 1, side: THREE.DoubleSide, transparent: true, opacity: 0.88 }),
    drape: new THREE.MeshStandardMaterial({ map: linenTex, color: 0xe7dcc7, roughness: 1, side: THREE.DoubleSide }),
    ceiling: new THREE.MeshStandardMaterial({ color: 0xf3ede1, roughness: 1 }),
    stone: new THREE.MeshStandardMaterial({ map: limeTex, color: 0xcfc3ab, roughness: 0.95 }),
    leaf: new THREE.MeshStandardMaterial({ color: 0x5d7448, roughness: 0.85 }),
    leafDark: new THREE.MeshStandardMaterial({ color: 0x3e5a3a, roughness: 0.9 }),
    bark: new THREE.MeshStandardMaterial({ color: 0x6b5a45, roughness: 1 }),
    gravel: new THREE.MeshStandardMaterial({ color: 0xcfc4ae, roughness: 1 }),
    water: new THREE.MeshPhysicalMaterial({ color: 0x4fa3b0, roughness: 0.06, metalness: 0, transparent: true, opacity: 0.82, envMapIntensity: 1.6, clearcoat: 1 }),
    lamp: new THREE.MeshStandardMaterial({ color: 0xf6e2b9, emissive: 0xffc878, emissiveIntensity: 0, roughness: 0.6 }),
    white: new THREE.MeshStandardMaterial({ color: 0xf6f2ea, roughness: 0.5 }),
    seaTex: waterTex,
  };
  return m;
}
export function numberPlate(num, size = 256) {
  const c = document.createElement('canvas'); c.width = size; c.height = size / 2; const g = c.getContext('2d');
  g.fillStyle = '#9a7c47'; g.fillRect(0, 0, c.width, c.height);
  const grad = g.createLinearGradient(0, 0, c.width, c.height); grad.addColorStop(0, 'rgba(255,240,200,.35)'); grad.addColorStop(1, 'rgba(0,0,0,.25)'); g.fillStyle = grad; g.fillRect(0, 0, c.width, c.height);
  g.fillStyle = '#2d2112'; g.font = '600 78px Georgia, serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(num, c.width / 2, c.height / 2 + 4);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
