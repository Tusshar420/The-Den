import './style.css';
import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { CONFIG } from './config.js';
import { loadCar, setWheelFinish } from './car.js';
import { buildStudio } from './studio.js';
import { sample, doorOpen, carRoll, wake, FOCUS } from './path.js';
import { drawCluster } from './screens.js';

const $ = (s) => document.querySelector(s);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const params = new URLSearchParams(location.search);
const forceNoGL = params.has('nogl');

// ---------- state ------------------------------------------------------------
const DEFAULT = { paint: 'graphite', wheels: 'turbine', trim: 'carbon', up: 'obsidian', amb: 'ember' };
const build = { ...DEFAULT };
const ui = { mode: 'comfort', live: false, screen: 0, orbit: false, compareHold: false, configOpen: false, studio: 'studio', doorManual: null, doorP0: 0, focus: null };
const history_ = [];

const byId = (list, id) => list.find(x => x.id === id) || list[0];
const keys = { paint: 'paints', wheels: 'wheels', trim: 'trims', up: 'upholstery', amb: 'ambients' };

function encode(b) { return [b.paint, b.wheels, b.trim, b.up, b.amb].map(v => v).join('.'); }
function decode(s) {
  const a = (s || '').split('.'); if (a.length !== 5) return null;
  const out = {};
  Object.keys(keys).forEach((k, i) => { out[k] = byId(CONFIG[keys[k]], a[i]).id; });
  return out;
}
function price(b) {
  return CONFIG.basePrice + ['paint', 'wheels', 'trim', 'up'].reduce((s, k) => s + (byId(CONFIG[keys[k]], b[k]).price || 0), 0);
}
const money = (n) => new Intl.NumberFormat('en-US', { style: 'currency', currency: CONFIG.currency, maximumFractionDigits: 0 }).format(n);

// restore: URL hash wins, then saved build
const hashBuild = decode((location.hash.match(/#b=([\w.-]+)/) || [])[1]);
if (hashBuild) Object.assign(build, hashBuild);
else { try { const s = decode(localStorage.getItem('velora-build')); if (s) Object.assign(build, s); } catch {} }

// ---------- chapter nav & captions (work without WebGL) ------------------------
const CAPTIONS = {
  reveal: ['Reveal', 'It wakes when you do. Scroll and the light blade traces her body as she rolls into the studio.'],
  exterior: ['Exterior', 'A low arc from the nose to the tail. Tap the markers to inspect wheels, brakes and light.'],
  enter: ['Enter', 'The door opens. The camera drops to eye level and slides behind the wheel.'],
  cockpit: ['Cockpit', 'Switch between Comfort and Sport and watch the dials, light and navigation change with it.'],
  seats: ['Seats & materials', 'Close enough to count the stitches. Change the upholstery and ambient light right here.'],
  configure: ['Make it yours', 'Paint, wheels, trim. Compare with the default, save it, share it, take the summary home.'],
};
const nav = $('#chapterNav');
CONFIG.chapters.forEach((c) => {
  const b = document.createElement('button'); b.dataset.id = c.id; b.innerHTML = `<b>${c.n}</b>${c.name}`;
  b.addEventListener('click', () => goTo(c.p, c.id)); nav.appendChild(b);
});
function chapterAt(p) {
  let cur = CONFIG.chapters[0];
  for (const c of CONFIG.chapters) if (p >= c.p - 0.02) cur = c;
  return cur;
}
function scrollMax() { return document.documentElement.scrollHeight - innerHeight; }
function goTo(p, id) {
  if (ui.orbit) setOrbit(false);
  if (id === 'configure') openConfig(true);
  window.scrollTo({ top: p * scrollMax(), behavior: reduce ? 'auto' : 'smooth' });
}
$('#btnSkip').addEventListener('click', () => goTo(0.97, 'configure'));
$('#btnConfig').addEventListener('click', () => goTo(0.97, 'configure'));
$('#cfgClose').addEventListener('click', () => { $('#config').hidden = true; ui.configOpen = false; });
function openConfig(v) { ui.configOpen = v; $('#config').hidden = !v; }

addEventListener('keydown', (e) => {
  if (e.target.matches('input,textarea')) return;
  const n = parseInt(e.key, 10);
  if (n >= 1 && n <= 6) { const c = CONFIG.chapters[n - 1]; goTo(c.p, c.id); }
  if (e.key === 'o' || e.key === 'O') setOrbit(!ui.orbit);
  if (e.key === 'Escape') { if (ui.orbit) setOrbit(false); $('#hotspotCard').hidden = true; }
});

// ---------- configurator UI --------------------------------------------------
function chips(el, list, key, extra) {
  el.innerHTML = '';
  list.forEach((o) => {
    const b = document.createElement('button'); b.className = 'chip'; b.type = 'button';
    const sw = o.color || o.base ? `<i style="background:${o.color || o.base}"></i>` : '';
    b.innerHTML = `${sw}${o.name}${o.price ? ` <small>+${money(o.price)}</small>` : ''}`;
    b.dataset.id = o.id; b.setAttribute('aria-pressed', String(build[key] === o.id));
    b.addEventListener('click', () => { if (build[key] !== o.id) history_.push({ ...build }); build[key] = o.id; refreshUI(); apply(); persistLight(); setFocus(key === 'wheels' ? 'wheel' : (key === 'trim' || key === 'up') ? 'interior' : null); });
    el.appendChild(b);
  });
}
function refreshUI() {
  chips($('#paintChips'), CONFIG.paints, 'paint'); chips($('#wheelChips'), CONFIG.wheels, 'wheels');
  chips($('#trimChips'), CONFIG.trims, 'trim');
  chips($('#upChips'), CONFIG.upholstery, 'up'); chips($('#upChips2'), CONFIG.upholstery, 'up');
  chips($('#ambChips'), CONFIG.ambients, 'amb'); chips($('#ambChips2'), CONFIG.ambients, 'amb');
  $('#price').textContent = money(price(build));
  const d = price(build) - price(DEFAULT);
  $('#priceDelta').textContent = d ? `${d > 0 ? '+' : ''}${money(d)} over the default build` : 'Default build';
  const rows = [['Paint', 'paint'], ['Wheels', 'wheels'], ['Trim', 'trim'], ['Upholstery', 'up'], ['Ambient', 'amb']];
  $('#cmp').innerHTML = '<tr><th>Option</th><th>Default</th><th>Yours</th></tr>' + rows.map(([l, k]) => {
    const a = byId(CONFIG[keys[k]], DEFAULT[k]).name, b = byId(CONFIG[keys[k]], build[k]).name;
    return `<tr class="${a !== b ? 'diff' : ''}"><td>${l}</td><td>${a}</td><td>${b}</td></tr>`;
  }).join('');
}
function setFocus(f) {
  ui.focus = f; $('#btnWhole').hidden = !f;
  if (f === 'interior') { ui.doorManual = 1; ui.doorP0 = app && app.progress !== undefined ? app.progress : 0.97; }
  else if (ui.doorManual === 1 && !f) { ui.doorManual = 0; }
}
$('#btnWhole').addEventListener('click', () => setFocus(null));
$('#btnUndo').addEventListener('click', () => { const last = history_.pop(); if (!last) { msg('Nothing to undo.'); return; } Object.assign(build, last); refreshUI(); apply(); persistLight(); msg('Undone.'); });
$('#btnReset').addEventListener('click', () => { if (JSON.stringify(build) !== JSON.stringify(DEFAULT)) history_.push({ ...build }); Object.assign(build, DEFAULT); refreshUI(); apply(); persistLight(); setFocus(null); msg('Back to the default build.'); });
const msg = (t) => { $('#cfgMsg').textContent = t; };
function persistLight() { try { localStorage.setItem('velora-build', encode(build)); } catch {} history.replaceState(null, '', '#b=' + encode(build)); }
$('#btnSave').addEventListener('click', () => { persistLight(); msg('Saved on this device. Reopen this page and it comes back.'); });
$('#btnShare').addEventListener('click', async () => {
  persistLight();
  const url = location.href;
  try { await navigator.clipboard.writeText(url); msg('Link copied. Anyone who opens it sees this exact build.'); }
  catch { prompt('Copy your link:', url); msg('Link ready above.'); }
});
$('#btnDownload').addEventListener('click', () => {
  const rows = [['Paint', 'paint'], ['Wheels', 'wheels'], ['Interior trim', 'trim'], ['Upholstery', 'up'], ['Ambient light', 'amb']];
  const line = (l, k) => { const o = byId(CONFIG[keys[k]], build[k]); return `<tr><td>${l}</td><td>${o.name}</td><td style="text-align:right">${o.price ? money(o.price) : (k === 'amb' ? '—' : 'Included')}</td></tr>`; };
  const html = `<!doctype html><meta charset="utf-8"><title>VELORA GT build summary</title><style>body{font:15px/1.5 system-ui;max-width:640px;margin:48px auto;padding:0 20px;color:#111}h1{font-weight:300;letter-spacing:.2em}table{width:100%;border-collapse:collapse}td{padding:10px 0;border-bottom:1px solid #ddd}.t{font-size:28px;margin-top:20px}small{color:#666}</style>
<h1>VELORA GT</h1><p>Build summary · ${new Date().toLocaleDateString()}</p><table><tr><td>Base VELORA GT</td><td></td><td style="text-align:right">${money(CONFIG.basePrice)}</td></tr>${rows.map(r => line(...r)).join('')}</table>
<p class="t">${money(price(build))}</p><p><small>Share code: ${encode(build)} · Open the configurator with #b=${encode(build)} to restore it.</small></p>
<p><small>Concept project by Kodeaura7. VELORA GT is fictional; prices are illustrative. This is not an order.</small></p>`;
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([html], { type: 'text/html' })); a.download = `velora-gt-build-${encode(build)}.html`; a.click();
  msg('Build summary downloaded.');
});
const holdOn = () => { ui.compareHold = true; $('#btnCompare').setAttribute('aria-pressed', 'true'); apply(); };
const holdOff = () => { ui.compareHold = false; $('#btnCompare').setAttribute('aria-pressed', 'false'); apply(); };
const cb = $('#btnCompare');
['pointerdown'].forEach(ev => cb.addEventListener(ev, holdOn));
['pointerup', 'pointerleave', 'pointercancel', 'blur'].forEach(ev => cb.addEventListener(ev, holdOff));
cb.addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); holdOn(); } });
cb.addEventListener('keyup', (e) => { if (e.key === ' ' || e.key === 'Enter') holdOff(); });

$('#btnStudio').addEventListener('click', () => { const next = ui.studio === 'studio' ? 'daylight' : 'studio'; $('#btnStudio').setAttribute('aria-pressed', String(next === 'daylight')); if (app && app.studio) { ui.studioApply(next); } else { ui.studio = next; } });
// cockpit dock
function setMode(m) { ui.mode = m; document.querySelectorAll('[data-mode]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.mode === m))); }
document.querySelectorAll('[data-mode]').forEach(b => b.addEventListener('click', () => setMode(b.dataset.mode)));
$('#btnLive').addEventListener('click', () => toggleLive());
function toggleLive() { ui.live = !ui.live; $('#btnLive').setAttribute('aria-pressed', String(ui.live)); $('#btnLive').textContent = ui.live ? 'Stop car' : 'Start car'; }
$('#btnScreen').addEventListener('click', () => { ui.screen++; });
$('#hotspotCard .x').addEventListener('click', () => { $('#hotspotCard').hidden = true; });
refreshUI();

// ---------- WebGL ------------------------------------------------------------
function hasWebGL() {
  if (forceNoGL) return false;
  try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch { return false; }
}
let app = null;
let progress = 0, target = 0;
function onScroll() { const m = scrollMax(); target = m > 0 ? Math.min(1, Math.max(0, scrollY / m)) : 0; }
addEventListener('scroll', onScroll, { passive: true }); onScroll();

function uiForProgress(p) {
  const ch = chapterAt(p);
  nav.querySelectorAll('button').forEach(b => b.setAttribute('aria-current', String(b.dataset.id === ch.id)));
  const [t, x] = CAPTIONS[ch.id];
  if ($('#capTitle').textContent !== t) { $('#capNum').textContent = ch.n + ' / 06'; $('#capTitle').textContent = t; $('#capText').textContent = x; }
  $('#caption').classList.toggle('fade', ch.id === 'configure' && ui.configOpen);
  $('#scrollHint').style.opacity = p < 0.02 ? 1 : 0;
  $('#cockpitDock').hidden = !(p >= 0.52 && p < 0.69) || ui.orbit;
  $('#seatDock').hidden = !(p >= 0.69 && p < 0.9) || ui.orbit;
  if (ch.id === 'configure' && p > 0.955 && !ui.configOpen && !ui.dismissed) openConfig(true);
  if (p < 0.92 && ui.configOpen && !ui.pinned) { openConfig(false); ui.dismissed = false; }
}
$('#cfgClose').addEventListener('click', () => { ui.dismissed = true; });
$('#btnConfig').addEventListener('click', () => { ui.dismissed = false; ui.pinned = false; });

function setOrbit(v) {
  ui.orbit = v; $('#btnOrbit').setAttribute('aria-pressed', String(v));
  if (app) app.setOrbit(v);
}
$('#btnOrbit').addEventListener('click', () => setOrbit(!ui.orbit));

function fallbackMode() {
  $('#gl').style.display = 'none'; $('#poster').classList.add('gone');
  const fb = $('#fallback'); fb.hidden = false;
  const views = ['reveal', 'exterior', 'enter', 'cockpit', 'seats', 'configure'];
  const img = document.createElement('img'); img.alt = 'VELORA GT, matched view of the chapter'; img.src = `./fallback/${views[0]}.jpg`;
  img.addEventListener('error', () => { img.remove(); fb.style.background = 'radial-gradient(ellipse at 50% 70%,#1b1f24,#0b0c0e)'; });
  fb.appendChild(img);
  const tick = () => { const ch = chapterAt(target); const src = `./fallback/${ch.id}.jpg`; if (!img.src.endsWith(src.slice(1))) img.src = src; uiForProgress(target); requestAnimationFrame(tick); };
  tick();
  $('#btnOrbit').hidden = true;
  const note = document.createElement('p'); note.className = 'small'; note.style.cssText = 'position:fixed;top:64px;left:0;right:0;z-index:7'; note.textContent = '3D is not available on this device, so you are seeing matched still views of the same car. The configurator still works.'; document.body.appendChild(note);
  // in fallback the configurator colour choices re-tint nothing, so say so
  app = { fallback: true };
}

if (!hasWebGL()) fallbackMode(); else start3D();

async function start3D() {
  const canvas = $('#gl');
  let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: params.has('capture') }); }
  catch { fallbackMode(); return; }
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  let dpr = Math.min(devicePixelRatio, 2); renderer.setPixelRatio(dpr);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(32, 1, 0.05, 80);
  const studio = buildStudio(renderer, scene);

  let loaded;
  try { loaded = await loadCar((f) => { const el = $('#poster p'); if (el) el.textContent = f < 1 ? `Loading the car ${Math.round(f * 100)}%` : 'Preparing the studio'; }); }
  catch (e) { console.error(e); fallbackMode(); return; }
  const { car, parts } = loaded;
  scene.add(car);
  setupLampLights();
  function setupLampLights() { /* spot lights live inside the car group */ }

  // apply the build to materials
  function apply() {
    const b = ui.compareHold ? DEFAULT : build;
    const pc = byId(CONFIG.paints, b.paint);
    parts.paint.color.set(pc.color);
    parts.paint.metalness = b.paint === 'glacier' ? 0.85 : 0.55;
    parts.paint.roughness = 0.22;
    parts.paint.clearcoat = 1; parts.paint.clearcoatRoughness = 0.03;
    parts.paint2.color.set(pc.color).multiplyScalar(0.28);
    if (parts.curWheel !== b.wheels) { setWheelFinish(parts, byId(CONFIG.wheels, b.wheels)); parts.curWheel = b.wheels; }
    const tr = byId(CONFIG.trims, b.trim);
    parts.trim.color.set(tr.color); parts.trim.metalness = tr.metal; parts.trim.roughness = tr.rough;
    parts.dashMat.color.set(new THREE.Color(tr.color).multiplyScalar(0.12));
    const up = byId(CONFIG.upholstery, b.up);
    parts.seatMain.color.set(up.base); parts.seatInsert.color.set(up.insert);
    const am = byId(CONFIG.ambients, b.amb);
    parts.cabinLight.color.set(am.color);
  }
  window.__apply = apply; apply();
  ui.studioApply = (m) => { ui.studio = m; studio.setMode(m); $('#btnStudio') && ($('#btnStudio').textContent = m === 'studio' ? 'Studio light' : 'Daylight'); };

  // orbit
  const controls = new OrbitControls(camera, canvas); controls.enabled = false; controls.enableDamping = true; controls.minDistance = 1.0; controls.maxDistance = 12; controls.maxPolarAngle = Math.PI * 0.5;
  let blend = 1;
  const from = { pos: new THREE.Vector3(), tgt: new THREE.Vector3() };
  function setOrbitImpl(v) {
    controls.enabled = v;
    if (v) { controls.target.set(0, 0.6, 0); if (camera.position.distanceTo(controls.target) < 2) camera.position.set(4.6, 1.3, 5.2); controls.update(); }
    else { from.pos.copy(camera.position); from.tgt.copy(controls.target); blend = 0; }
    canvas.style.cursor = v ? 'grab' : ''; canvas.style.touchAction = v ? 'none' : '';
    $('#scroller').style.pointerEvents = 'none';
  }

  // hotspots
  const hsLayer = $('#hotspots');
  const HS = [
    ...parts.hotspots.map(h => ({ ...h, win: { wheel: [0.19, 0.27], brake: [0.2, 0.27], head: [0.09, 0.19], tail: [0.3, 0.37], handle: [0.34, 0.42] }[h.id], local: true,
      action: h.id === 'handle' ? () => { ui.doorManual = ui.doorManual === 1 ? 0 : 1; ui.doorP0 = progress; } : h.id === 'wheel' ? () => { ui.pinned = true; openConfig(true); setFocus('wheel'); } : undefined, label: h.id === 'handle' ? 'Open door' : h.id === 'wheel' ? 'Change wheels' : undefined })),
    { id: 'steer', pos: new THREE.Vector3(0, 0.80, 0.69), title: 'Steering wheel', text: 'Press to switch between Comfort and Sport. The display and cabin light follow.', win: [0.54, 0.62], action: () => setMode(ui.mode === 'comfort' ? 'sport' : 'comfort'), label: 'Drive mode' },
    { id: 'nav', pos: new THREE.Vector3(0, 0.92, 1.1), title: 'Instrument display', text: 'Press to move between Drive, Energy and Navigation pages.', win: [0.6, 0.69], action: () => { ui.screen++; }, label: 'Display' },
  ];
  HS.forEach(h => {
    const b = document.createElement('button'); b.className = 'hs'; b.setAttribute('aria-label', h.title);
    b.innerHTML = `<span>${h.label || h.title.split(' ')[0]}</span>`; hsLayer.appendChild(b); h.el = b;
    b.addEventListener('click', () => {
      h.action && h.action();
      if (h.id === 'wheel') return;
      const c = $('#hotspotCard'); c.querySelector('h3').textContent = h.title; c.querySelector('p').textContent = h.text; c.hidden = false;
    });
  });
  const tmp = new THREE.Vector3();
  function updateHotspots(p) {
    HS.forEach(h => {
      const on = h.win && p >= h.win[0] && p <= h.win[1] && !ui.orbit;
      if (!on) { h.el.classList.remove('on'); h.el.style.pointerEvents = 'none'; return; }
      tmp.copy(h.pos); car.localToWorld(tmp); tmp.project(camera);
      const vis = tmp.z < 1 && Math.abs(tmp.x) < 1.1 && Math.abs(tmp.y) < 1.1;
      h.el.style.left = ((tmp.x * 0.5 + 0.5) * innerWidth) + 'px'; h.el.style.top = ((-tmp.y * 0.5 + 0.5) * innerHeight) + 'px';
      h.el.classList.toggle('on', vis); h.el.style.pointerEvents = vis ? 'auto' : 'none';
    });
  }

  function resize() {
    const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); camera.aspect = w / h;
    camera.fov = w / h < 0.8 ? 50 : w / h < 1.2 ? 40 : 32; camera.updateProjectionMatrix();
    const rt = studio.mirror.getRenderTarget(); if (rt) rt.setSize(Math.max(256, w * dpr * 0.5), Math.max(256, h * dpr * 0.5));
  }
  addEventListener('resize', resize); resize();

  let slow = 0, tPrev = performance.now();
  const pos = new THREE.Vector3(), tgt = new THREE.Vector3();
  let visible = true;
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; });
  let wheelAngle = 0, lastCarZ = -14, viewShift = 0, door = 0, focusBlend = 0, lastFocus = 'wheel';
  const tmpA = new THREE.Vector3(), tmpB = new THREE.Vector3();

  // debug / evidence: ?cam=px,py,pz,tx,ty,tz&fov=..&door=0..1&roll=1 pins the camera
  const camParam = params.get('cam') ? params.get('cam').split(',').map(Number) : null;
  if (params.get('door')) { ui.doorManual = +params.get('door'); }

  const clock = new THREE.Clock();
  function frame() {
    requestAnimationFrame(frame);
    if (!visible || window.__pause) return;
    const dt = Math.min(clock.getDelta(), 0.1), t = clock.elapsedTime;
    if (dt > 0.045) slow++; else slow = Math.max(0, slow - 0.05);
    if (slow > 40 && dpr > 1) { dpr = 1; renderer.setPixelRatio(dpr); resize(); slow = 0; }

    let tp = target;
    if (reduce) { const c = chapterAt(tp); tp = c.p; progress = tp; }
    else progress += (tp - progress) * (1 - Math.exp(-dt * 6));
    if (Math.abs(progress - tp) < 0.00005) progress = tp;
    const p = progress;

    // the car rolls in; the wheels turn by exactly the distance travelled over their radius
    const roll = (reduce || params.has('roll')) ? (p > 0.05 || params.has('roll') ? 1 : 0) : carRoll(p);
    const ease = 1 - Math.pow(1 - roll, 3);
    const z = -14 * (1 - ease);
    car.position.z = z; parts.carZ.value = z;
    wheelAngle += (z - lastCarZ) / parts.wheelRadius; lastCarZ = z;
    parts.spin.forEach((w) => { w.rotation.x = wheelAngle; });
    studio.blob.position.z = z; studio.patches.forEach((q) => { q.position.z = q.userData.dz + z; }); studio.key.position.z = 3.5 + z; studio.key.target.position.z = z; studio.key.target.updateMatrixWorld();
    // lights wake with the scroll; a light blade travels once along the body
    const w = reduce ? 1 : wake(p);
    parts.head.emissiveIntensity = parts.head.userData.base * w; parts.tail.emissiveIntensity = parts.tail.userData.base * (0.25 + 0.75 * w) * (ui.live && ui.mode === 'sport' ? 1.3 : 1);
    parts.signal.emissiveIntensity = 0;
    parts.lampLights.forEach((l) => { l.intensity = 18 * w; });
    parts.wake.value = reduce ? 0 : w * (1 - THREE.MathUtils.smoothstep(p, 0.14, 0.2));
    parts.sweep.value = reduce ? 5 : -1.1 + 2.4 * THREE.MathUtils.smoothstep(p, 0.02, 0.15);
    // one door state for scroll and for the manual action
    if (ui.doorManual !== null && Math.abs(progress - ui.doorP0) > 0.04) ui.doorManual = null;
    const dTarget = ui.doorManual !== null ? ui.doorManual : doorOpen(p);
    door += (dTarget - door) * (reduce ? 1 : 1 - Math.exp(-dt * 7));
    if (Math.abs(door - dTarget) < 0.0005) door = dTarget;
    parts.doorL.rotation.z = -door * 1.05;   // the model is Z-up inside a rotated parent: the hinge axis is local Z
    const inCab = THREE.MathUtils.smoothstep(p, 0.38, 0.5) * (1 - THREE.MathUtils.smoothstep(p, 0.9, 0.95));
    parts.cabinLight.intensity = (0.15 + 0.7 * inCab) * (ui.mode === 'sport' ? 0.85 : 1);
    parts.domeLight.intensity = 0.3 + 2.4 * inCab;

    // the configurator panel takes the right-hand side: slide the picture left of it
    const wide = innerWidth > 860;
    const wantShift = ui.configOpen ? 0.2 : 0;
    viewShift += (wantShift - viewShift) * (reduce ? 1 : 1 - Math.exp(-dt * 6));
    if (viewShift > 0.002) camera.setViewOffset(innerWidth, innerHeight, wide ? viewShift * innerWidth : 0, wide ? 0 : viewShift * innerHeight, innerWidth, innerHeight); else if (camera.view && camera.view.enabled) camera.clearViewOffset();

    if (camParam) { camera.position.set(camParam[0], camParam[1], camParam[2]); camera.lookAt(camParam[3], camParam[4], camParam[5]); if (params.get('fov')) { camera.fov = +params.get('fov'); camera.updateProjectionMatrix(); } }
    else if (!ui.orbit) {
      sample(p, pos, tgt);
      if (blend < 1) { blend = Math.min(1, blend + dt * 1.2); const e = blend * blend * (3 - 2 * blend); pos.lerpVectors(from.pos, pos, e); tgt.lerpVectors(from.tgt, tgt, e); }
      const asp = innerWidth / innerHeight;
      if (asp < 0.9) { // portrait: a separate, further-back framing outside the cabin
        const cab = THREE.MathUtils.smoothstep(p, 0.46, 0.52) * (1 - THREE.MathUtils.smoothstep(p, 0.86, 0.9));
        const k = 1 + (0.9 - asp) * 1.9 * (1 - cab);
        pos.sub(tgt).multiplyScalar(k).add(tgt);
      }
      // while a part is being edited, ease towards its close pose; back to the whole car on "See whole car"
      const want = ui.focus && p > 0.95 ? 1 : 0; focusBlend += (want - focusBlend) * (reduce ? 1 : 1 - Math.exp(-dt * 4));
      if (focusBlend > 0.002 && FOCUS[ui.focus || lastFocus]) { const F = FOCUS[ui.focus || lastFocus]; lastFocus = ui.focus || lastFocus; const e = focusBlend * focusBlend * (3 - 2 * focusBlend); pos.lerp(tmpA.set(...F.pos), e); tgt.lerp(tmpB.set(...F.tgt), e); }
      camera.position.copy(pos); camera.lookAt(tgt);
      if (!reduce) camera.position.y += Math.sin(t * 0.6) * 0.003;
    } else controls.update();

    if (p > 0.5 && p < 0.9 && t - (frame.last || 0) > 1 / 15) { frame.last = t; drawCluster(parts, { mode: ui.mode, live: ui.live, screen: ui.screen, on: p > 0.5 }, t); }
    updateHotspots(p);
    uiForProgress(p);
    renderer.render(scene, camera);
    if (!app.ready) { app.ready = true; $('#poster').classList.add('gone'); }
  }
  app = { setOrbit: setOrbitImpl, ready: false, apply, renderer, camera, car, parts, ui, build, studio, get progress() { return progress; }, setProgress(v) { target = v; progress = v; }, get door() { return door; } };
  window.__velora = app;
  drawCluster(parts, { mode: 'comfort', live: false, screen: 0, on: false }, 0);
  frame();
  if (hashBuild) setTimeout(() => goTo(0.99, 'configure'), 400);
}
function apply() { if (app && app.apply) app.apply(); }
window.__ui = ui;
