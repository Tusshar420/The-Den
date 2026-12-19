// VELORA GT · M5 page. One camera owner, one authoritative vehicle state, one cancellable start sequence.
import * as THREE from 'three';
import { loadCar, setWheelFinish } from '../car.js';
import { KEYS, doorOpen as doorOpenOld, wake as wakeOld } from '../path.js';
import { buildRoute, ROAD } from './route.js';
import { createVehicle, stepVehicle, setGear, startEngine, stopEngine, KMH, IDLE_RPM, REDLINE } from './sim.js';
import { createWorld } from './world.js';
import { M5Audio } from './audio.js';
import { FACTS, SOURCES, PAINTS, LEATHERS, WHEELS, AMBIENTS, DEFAULT_BUILD, BUILD_VERSION, encodeBuild, decodeBuild } from './record.js';

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const params = new URLSearchParams(location.search);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
const ease = (t) => t * t * (3 - 2 * t);
const toast = (t, ms = 2600) => { const e = $('#toast'); e.textContent = t; e.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('on'), ms); };

const hasGL = (() => { try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')); } catch { return false; } })();
if (!hasGL || params.has('nogl')) { $('#nogl').hidden = false; } else start().catch((e) => { console.error(e); $('#nogl').hidden = false; });

// ---------- the tour path: the earlier VELORA path, mirrored so the visitor enters by the RIGHT-hand door (driver's side, right-hand drive) ----------
const mir = (a) => [-a[0], a[1], a[2]];
const TK = KEYS.map((k) => ({ p: k.p, pos: mir(k.pos), tgt: mir(k.tgt) }));
TK[0] = { p: 0, pos: [-2.3, 0.6, 3.7], tgt: [0, 0.55, -2.6] };   // the car now rolls a shorter distance, so the first frame is closer
const V = (a) => new THREE.Vector3(...a);
const posC = new THREE.CatmullRomCurve3(TK.map((k) => V(k.pos)), false, 'centripetal'), tgtC = new THREE.CatmullRomCurve3(TK.map((k) => V(k.tgt)), false, 'centripetal');
function sampleTour(p, outPos, outTgt) {
  p = clamp(p, 0, 1); let i = 0; while (i < TK.length - 2 && p > TK[i + 1].p) i++;
  const a = TK[i], b = TK[i + 1]; let t = (p - a.p) / (b.p - a.p); t = t * t * (3 - 2 * t) * 0.6 + t * 0.4;
  const u = (i + t) / (TK.length - 1); posC.getPoint(u, outPos); tgtC.getPoint(u, outTgt);
}
// scroll to path warp: 35% more scroll than before overall (the page is taller) and about 50% more through the door and cockpit approach
const WARP = (() => { const N = 800, cum = [0]; for (let i = 1; i <= N; i++) { const p = i / N, w = 1 + 0.5 * sstep(0.34, 0.40, p) * (1 - sstep(0.56, 0.62, p)); cum.push(cum[i - 1] + w); } const T = cum[N]; return { toPath(f) { const target = f * T; let lo = 0, hi = N; while (lo < hi) { const m = (lo + hi) >> 1; if (cum[m] < target) lo = m + 1; else hi = m; } return lo / N; }, toScroll(p) { const x = p * N, i = Math.floor(x); return (cum[i] + (cum[Math.min(N, i + 1)] - cum[i]) * (x - i)) / T; } }; })();
const CHAPTERS = [
  { id: 'reveal', n: '01', name: 'Reveal', p: 0.0, h: 'Low and close', t: 'Scroll to wake the lights. The car rolls into its mark.' },
  { id: 'exterior', n: '02', name: 'Exterior', p: 0.14, h: 'Around the car', t: 'Wheels, brakes and light. Use the buttons to steer the front wheels and look closer.' },
  { id: 'enter', n: '03', name: 'Enter', p: 0.36, h: 'Through the door', t: 'The right-hand door opens. The camera ducks in and sits you down.' },
  { id: 'cockpit', n: '04', name: 'Cockpit', p: 0.55, h: 'Eyes on the road', t: 'The wheel, the cluster and the Start/Stop button. Press Start to drive.' },
  { id: 'seats', n: '05', name: 'Seats', p: 0.70, h: 'Seat and trim', t: 'Leather, stitching and ambient light.' },
  { id: 'configure', n: '06', name: 'Configure', p: 0.91, h: 'Your build', t: 'Pick paint, wheels, leather and light. Then drive that exact car.' },
];
const chapterAt = (p) => { let c = CHAPTERS[0]; for (const x of CHAPTERS) if (p >= x.p - 1e-6) c = x; return c; };

async function start() {
  const canvas = $('#gl');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: params.has('capture') });
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.outputColorSpace = THREE.SRGBColorSpace; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  let dpr = Math.min(devicePixelRatio, 2); renderer.setPixelRatio(dpr);
  const scene = new THREE.Scene(); const camera = new THREE.PerspectiveCamera(36, 1, 0.05, 5000);
  const quality = params.get('q') || (innerWidth < 800 ? 'low' : 'high');
  const route = buildRoute(); const world = createWorld(scene, renderer, route, quality);
  const { car, parts } = await loadCar(); scene.add(car);
  window.__loadedCar = car;

  // ---------- rig: steering pivots, calibrated rotation signs, door, pedals, steering wheel, console button ----------
  car.updateMatrixWorld(true);
  const wp = (o) => o.getWorldPosition(new THREE.Vector3());
  const names = ['FL', 'FR', 'RL', 'RR']; const order = [['WheelFrontL', 'FL'], ['WheelFrontR', 'FR'], ['WheelRearL', 'RL'], ['WheelRearR', 'RR']];
  const wheels = order.map(([n]) => parts.wheels.find((w) => w.node.name === n));
  const axes = { x: new THREE.Vector3(1, 0, 0), y: new THREE.Vector3(0, 1, 0), z: new THREE.Vector3(0, 0, 1) };
  const bestAxis = (obj, world) => { let best = 'x', score = -1; for (const k of ['x', 'y', 'z']) { const d = axes[k].clone().transformDirection(obj.matrixWorld); const s = Math.abs(d.dot(world)); if (s > score) { score = s; best = k; } } return best; };
  const sgn = (v) => (v >= 0 ? 1 : -1);
  // rotate a group about a local axis, find which way a marker point moves about a world axis: handles mirrored (negatively scaled) meshes correctly
  function calibrate(group, axisName, markerLocal, worldAxis) {
    const r0 = group.rotation[axisName]; group.updateMatrixWorld(true); const c0 = wp(group), a = group.localToWorld(markerLocal.clone()).sub(c0);
    group.rotation[axisName] = r0 + 0.05; group.updateMatrixWorld(true); const b = group.localToWorld(markerLocal.clone()).sub(wp(group));
    group.rotation[axisName] = r0; group.updateMatrixWorld(true);
    return sgn(a.clone().cross(b).dot(worldAxis));
  }
  const rig = { wheels: [], doorR: parts.doorR };
  wheels.forEach((w) => {
    // steer group lives in the car's own frame (world-vertical axis through the wheel centre), so +yaw = turn left for every wheel, whatever the wheel mesh's own frame is
    const steer = new THREE.Group(); const centre = car.worldToLocal(wp(w.pivot)); steer.position.copy(centre); car.add(steer); steer.updateMatrixWorld(true);
    steer.attach(w.node);
    const spinAxis = bestAxis(w.pivot, axes.x);
    const spinSign = calibrate(w.pivot, spinAxis, new THREE.Vector3().setComponent('xyz'.indexOf(spinAxis === 'y' ? 'z' : 'y'), 0.3), axes.x);
    rig.wheels.push({ steer, spin: w.pivot, steerAxis: 'y', spinAxis, steerSign: 1, spinSign, radius: w.radius, pos: centre.clone(), front: w.front });
  });
  const fl = rig.wheels[0], fr = rig.wheels[1], rl = rig.wheels[2];
  const geom = { wheelbase: fl.pos.z - rl.pos.z, track: fl.pos.x - fr.pos.x, rFront: fl.radius, rRear: rl.radius, rearZ: rl.pos.z };
  const doorR = parts.doorR; let doorSign = 1;
  if (doorR) { doorR.updateMatrixWorld(true); const box = new THREE.Box3(); const x0 = box.setFromObject(doorR).getCenter(new THREE.Vector3()).x; const r0 = doorR.rotation.z; doorR.rotation.z = r0 + 0.5; doorR.updateMatrixWorld(true); const x1 = box.setFromObject(doorR).getCenter(new THREE.Vector3()).x; doorR.rotation.z = r0; doorR.updateMatrixWorld(true); doorSign = x1 < x0 ? 1 : -1; }   // the right door is at -x: opening moves its centre outward (more negative)
  const swNode = car.getObjectByName('InteriorSteeringCylinder'); const swAxis = swNode ? bestAxis(swNode, new THREE.Vector3(0, 0, 1)) : 'z'; const swBase = swNode ? swNode.rotation[swAxis] : 0;
  const pedAcc = car.getObjectByName('InteriorPedalAccelArm'), pedBrk = car.getObjectByName('InteriorPedalBrakeArm');
  const pedAxis = (o) => (o ? bestAxis(o, axes.x) : 'x'); const pa = { acc: pedAxis(pedAcc), brk: pedAxis(pedBrk), accBase: pedAcc ? pedAcc.rotation[pedAxis(pedAcc)] : 0, brkBase: pedBrk ? pedBrk.rotation[pedAxis(pedBrk)] : 0 };
  // Start/Stop button: a small red switch on the console, driver's left (+x)
  const startBtn = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.02, 24), new THREE.MeshStandardMaterial({ color: 0xc4161c, emissive: 0xe22d37, emissiveIntensity: 0.25, roughness: 0.4 }));
  startBtn.position.set(0.2, 0.46, 0.36); startBtn.name = 'startStop'; car.add(startBtn);
  const startBtnBase = startBtn.position.y;
  window.__rig = rig;

  // ---------- state ----------
  const S = { mode: 'tour', owner: 'tour', view: 'driver', build: { ...DEFAULT_BUILD }, history: [], compare: false, daylight: false, muted: false, door: 0, doorManual: null, doorForce: null, paused: false, assist: true, seq: null, started: false, moveHold: 0 };
  const veh = createVehicle(geom, route); window.__veh = veh;
  veh.x = 0; veh.z = geom.rearZ; veh.yaw = 0;
  const audio = new M5Audio(); S.muted = audio.muted;
  let scrollFrac = 0, pathP = 0, pathTarget = 0, lastScrollP = 0;
  const tourPos = new THREE.Vector3(), tourTgt = new THREE.Vector3();
  const rendered = { pos: new THREE.Vector3(-2.3, 0.6, 3.7), tgt: new THREE.Vector3(0, 0.55, -2.6), fov: 36 };
  let blend = null; const orbit = { yaw: 0, pitch: 0.12, dist: 7, tgt: new THREE.Vector3(0, 0.6, 0.3), vyaw: 0, view: 'front' };

  function setOwner(o, ms = 600) { if (S.owner === o) return; blend = (ms > 0 && !reduce) ? { t: 0, dur: ms, pos: rendered.pos.clone(), tgt: rendered.tgt.clone(), fov: rendered.fov } : null; S.owner = o; document.body.classList.toggle('drive', o === 'drive'); }
  // align the scroll anchor with whatever pose the camera is in now, so handing control back to the tour never snaps
  function nearestTourP() { const a = new THREE.Vector3(), b = new THREE.Vector3(); let best = 0, d = Infinity; for (let i = 0; i <= 300; i++) { sampleTour(i / 300, a, b); const dd = a.distanceToSquared(rendered.pos) + 0.3 * b.distanceToSquared(rendered.tgt); if (dd < d) { d = dd; best = i / 300; } } return best; }
  function returnToTour(p = null) {
    const pp = p == null ? nearestTourP() : p; const frac = WARP.toScroll(pp); muteScroll = true;
    window.scrollTo(0, frac * (document.documentElement.scrollHeight - innerHeight)); pathTarget = pathP = pp; scrollFrac = frac; setTimeout(() => { muteScroll = false; }, 80);
    setOwner('tour', 700);
  }
  let muteScroll = false;
  addEventListener('scroll', () => { if (muteScroll) return; const max = document.documentElement.scrollHeight - innerHeight; scrollFrac = max > 0 ? scrollY / max : 0; const np = WARP.toPath(scrollFrac);
    if (S.owner === 'orbit' && Math.abs(np - lastScrollP) > 0.002) returnToTour(np);       // the visitor took the scroll back: hand over without a jump
    if (S.owner !== 'tour' && S.owner !== 'orbit') { lastScrollP = np; return; }
    if (S.owner === 'tour') { pathTarget = np; S.doorManual = null; } lastScrollP = np; }, { passive: true });

  // ---------- appearance ----------
  const wheelFinish = { gunmetal: { color: 0x2b2d30, metal: 0.9, rough: 0.4, dark: 0x151618 }, machined: { color: 0xb9bcc0, metal: 1, rough: 0.28, dark: 0x3a3c40 } };
  function applyBuild(b) {
    const P = PAINTS.find((x) => x.id === b.paint) || PAINTS[0]; parts.paint.color.setHex(P.hex); parts.paint2.color.setHex(0x0b0c0d);   // M Carbon roof, mirror caps and spoiler: dark, not body colour
    const L = LEATHERS.find((x) => x.id === b.leather) || LEATHERS[0]; parts.seatMain.color.setHex(L.seat); if (parts.seatInsert) parts.seatInsert.color.setHex(L.insert);
    const W = WHEELS.find((x) => x.id === b.wheels) || WHEELS[0]; setWheelFinish(parts, wheelFinish[W.finish]);
    const A = AMBIENTS.find((x) => x.id === b.amb) || AMBIENTS[0]; parts.cabinLight.color.setHex(A.hex);
    $$('#paintChips .chip').forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.id === b.paint))); $$('#wheelChips .chip').forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.id === b.wheels)));
    $$('#leatherChips .chip').forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.id === b.leather))); $$('#ambChips .chip').forEach((c) => c.setAttribute('aria-pressed', String(c.dataset.id === b.amb)));
  }
  const shown = () => (S.compare ? DEFAULT_BUILD : S.build);
  const refresh = () => applyBuild(shown());
  function setBuild(patch, focus) { S.history.push({ ...S.build }); S.build = { ...S.build, ...patch }; refresh(); writeHash(); if (focus === 'wheel') gotoNamed('wheel'); }
  function writeHash() { try { history.replaceState(null, '', `#m5=${encodeBuild(S.build)}`); } catch { /* sandboxed */ } }
  // chips
  const mkChips = (el, list, key, fn) => { el.innerHTML = ''; list.forEach((o) => { const b = document.createElement('button'); b.type = 'button'; b.className = 'chip'; b.dataset.id = o.id; b.textContent = o.name; b.setAttribute('aria-pressed', 'false'); b.addEventListener('click', () => fn(o)); el.appendChild(b); }); };
  mkChips($('#paintChips'), PAINTS, 'paint', (o) => setBuild({ paint: o.id })); mkChips($('#wheelChips'), WHEELS, 'wheels', (o) => setBuild({ wheels: o.id }, 'wheel'));
  mkChips($('#leatherChips'), LEATHERS, 'leather', (o) => setBuild({ leather: o.id })); mkChips($('#ambChips'), AMBIENTS, 'amb', (o) => setBuild({ amb: o.id }));
  $('#wheelNote').textContent = 'Only the 951 M Black double-spoke wheel is the hero build. The second entry is a finish preview on the development rig and is not a verified factory option.';
  $('#facts').innerHTML = `<b>${FACTS.name} · ${FACTS.variant}</b><br>${FACTS.output.kw} kW (${FACTS.output.hp} hp) combined · ${FACTS.torque.nm} Nm combined<br>0–100 km/h in ${FACTS.accel.to100} s · limited to ${FACTS.topSpeed.standard} km/h (up to ${FACTS.topSpeed.withDriversPackage} km/h with the optional M Driver’s Package)<br>Manufacturer figures, sources: ${FACTS.refs.map((r) => `<a href="${SOURCES[r].url}" target="_blank" rel="noopener" style="color:#8aa7cf">[${r}]</a>`).join(' ')}.<br><i>Driving in this page is a simulation and does not reproduce these figures.</i>`;
  const given = decodeBuild((location.hash.match(/m5=([^&]+)/) || [])[1] || (location.hash.match(/b=([^&]+)/) || [])[1]); S.build = given.build; given.notes.forEach((n, i) => setTimeout(() => toast(n, 5000), 800 + i * 1200));
  refresh();

  // ---------- cluster canvas (the cabin display): P / 0 km/h, READY, speed, rpm ----------
  const cl = parts.cluster; const g2 = cl.canvas.getContext('2d');
  function drawCluster() {
    const W = cl.canvas.width, H = cl.canvas.height; g2.fillStyle = '#04070b'; g2.fillRect(0, 0, W, H);
    if (!veh.engineOn && !S.screensOn) { cl.tex.needsUpdate = true; return; }
    const spd = Math.round(Math.abs(veh.speed) * KMH), rpm = displayRpm();
    g2.textAlign = 'center'; g2.fillStyle = '#eaf1fa'; g2.font = '700 110px "Helvetica Neue",Arial'; g2.fillText(String(spd), W * 0.5, 138);
    g2.font = '600 24px "Helvetica Neue",Arial'; g2.fillStyle = '#7fb4ff'; g2.fillText('km/h', W * 0.5, 172);
    g2.fillStyle = '#fff'; g2.font = '700 64px "Helvetica Neue",Arial'; g2.fillText(veh.gear, W * 0.5, 236);
    g2.lineWidth = 12; g2.lineCap = 'round'; g2.strokeStyle = '#17304f'; g2.beginPath(); g2.arc(W * 0.17, 140, 90, Math.PI * 0.75, Math.PI * 2.25); g2.stroke();
    g2.strokeStyle = '#e22d37'; g2.beginPath(); g2.arc(W * 0.17, 140, 90, Math.PI * 0.75, Math.PI * (0.75 + 1.5 * clamp(rpm / REDLINE, 0, 1))); g2.stroke();
    g2.fillStyle = '#9fb6d4'; g2.font = '600 22px "Helvetica Neue",Arial'; g2.fillText(`${Math.round(rpm / 100) / 10} x1000`, W * 0.17, 150);
    g2.textAlign = 'left'; g2.fillStyle = veh.ready ? '#5fd7a0' : '#aab'; g2.font = '700 34px "Helvetica Neue",Arial'; g2.fillText(veh.ready ? 'READY' : '', W * 0.7, 120);
    g2.fillStyle = '#cfe3ff'; g2.font = '600 24px "Helvetica Neue",Arial'; g2.fillText(`${veh.mMode} · ${veh.chassis}`, W * 0.7, 160); g2.fillText(veh.gear === 'D' ? `D${veh.gearNum}` : '', W * 0.7, 196);
    cl.tex.needsUpdate = true;
  }
  S.screensOn = false;
  const startupRpm = { t: -1, kind: 'v8' };       // while t>=0 the crank/catch profile overrides the displayed rpm; gauge and sound share it
  function displayRpm() { if (startupRpm.t >= 0) { const t = startupRpm.t; if (t < 0.55) return 140 + t * 900; if (t < 0.7) return 640; if (t < 1.1) return 640 + (1550 - 640) * sstep(0.7, 0.85, t); return 1550 + (IDLE_RPM - 1550) * sstep(1.1, 2.0, t); } return veh.rpm; }

  // ---------- one cancellable sequence runner ----------
  class Cancelled extends Error {}
  function makeSeq() { const q = { cancelled: false, skip: false, tasks: new Set() };
    q.wait = (ms) => new Promise((res, rej) => { const t = { ms: q.skip && ms > 0 ? Math.min(ms, 60) : ms, res, rej }; q.tasks.add(t); const iv = setInterval(() => { if (q.cancelled) { clearInterval(iv); rej(new Cancelled()); } }, 30); t.iv = iv; t.start = performance.now(); t.ms = ms; const poll = () => { if (q.cancelled) { clearInterval(iv); q.tasks.delete(t); return rej(new Cancelled()); } if (performance.now() - t.start >= (q.skip ? 0 : t.ms) || reduce) { clearInterval(iv); q.tasks.delete(t); return res(); } requestAnimationFrame(poll); }; poll(); });
    q.tween = (ms, fn) => new Promise((res, rej) => { const t0 = performance.now(); const step = () => { if (q.cancelled) return rej(new Cancelled()); const k = (q.skip || reduce || ms <= 0) ? 1 : clamp((performance.now() - t0) / ms, 0, 1); fn(k); if (k >= 1) return res(); requestAnimationFrame(step); }; step(); });
    q.cancel = () => { q.cancelled = true; }; return q; }
  const SEAT_P = 0.525;                      // tour progress at the seated eye point (inside the car, door behind)
  const EYE = new THREE.Vector3(0, 0.93, 0.0), EYE_LOOK = new THREE.Vector3(0, 0.3, 6);
  const seqPose = { pos: new THREE.Vector3(), tgt: new THREE.Vector3(), fov: 36 };
  function seatedPoseNow(out) { const eye = car.localToWorld(EYE.clone()), look = car.localToWorld(EYE_LOOK.clone()); out.pos.copy(eye); out.tgt.copy(look); }

  async function startCommand(opts = {}) {
    // one press is enough; presses during a running sequence are ignored
    if (S.seq) return;
    if (S.mode === 'driving' || S.mode === 'paused') { toast('Pause or exit the drive first. The engine stays on while moving.'); return; }
    if (veh.engineOn && (S.mode === 'ready' || S.mode === 'parked')) { if (stopEngine(veh)) { audio.shutdown(); S.screensOn = false; setMode('parked'); status('Engine off'); syncHud(); } return; }
    const sound = opts.sound !== false && !audio.muted; S.pendingSound = sound;
    const q = S.seq = makeSeq(); q.sound = sound; $('#seq').hidden = false; $('#seqText').textContent = 'Starting…';
    saved = saved || { frac: scrollFrac, p: pathP, owner: S.owner, build: { ...S.build } };
    if (sound) { await audio.init(); if (audio.blocked) toast('Sound is blocked by the browser. Use “Enable sound” in the Sound button.'); }
    audio.press && audio.press();
    try {
      setMode('entering'); closeConfigIfOpen(); hideHeroAndDocks(); $('#cabin').hidden = true;
      setOwner('sequence', 0); S.carFrozen = true; carZTour = 0;
      const seatedAlready = S.view === 'driver' && (S.owner0 === 'drive');
      const p0 = S.owner0Tour != null ? S.owner0Tour : nearestTourPFromLast();
      const fromP = clamp(p0, 0, SEAT_P);
      // 1) approach and enter along the same path the scroll uses; the door opens and then closes behind us
      if (fromP < SEAT_P - 0.01) {
        $('#seqText').textContent = 'Entering…'; let doorSnd = false;
        const dur = 1600 + 2400 * (SEAT_P - fromP) / SEAT_P;
        await q.tween(dur, (k) => { const p = fromP + (SEAT_P - fromP) * ease(k); sampleTour(p, seqPose.pos, seqPose.tgt); seqPose.fov = 36 + 0; const open = sstep(0.34, 0.40, p) * (1 - sstep(0.5, 0.53, p)); S.doorForce = open; if (open > 0.15 && !doorSnd) { doorSnd = true; audio.doorOpenSound(); } });
      }
      // settle at the driver's eye point and look at the road
      const startPose = { pos: seqPose.pos.clone(), tgt: seqPose.tgt.clone() }; const endPose = { pos: new THREE.Vector3(), tgt: new THREE.Vector3() }; seatedPoseNow(endPose);
      await q.tween(900, (k) => { const e = ease(k); seqPose.pos.lerpVectors(startPose.pos, endPose.pos, e); seqPose.tgt.lerpVectors(startPose.tgt, endPose.tgt, e); seqPose.fov = 36 + (70 - 36) * e; });
      // 2) the door closes with a soft latch; outside ambience fades; a brief beat of hush
      $('#seqText').textContent = 'Door closing…'; await q.tween(650, (k) => { S.doorForce = 1 - ease(k) < 0.001 ? 0 : (1 - ease(k)) * (S.doorForce > 0 ? Math.min(S.doorForce, 1) : 1); }); S.doorForce = 0; audio.latch(); S.ambience = 0;
      await q.wait(sound ? 700 : 350);
      // 3) only now: the red button depresses, the display wakes, the engine catches
      $('#seqText').textContent = 'Starting…'; S.screensOn = true; await q.tween(200, (k) => { startBtn.position.y = startBtnBase - 0.009 * Math.sin(k * Math.PI); startBtn.material.emissiveIntensity = 0.25 + 1.2 * k; });
      if (S.ignitionDone) throw new Cancelled();
      S.ignitionDone = true; const kind = opts.kind === 'electric' ? 'electric' : 'v8';
      if (kind === 'v8') { startupRpm.t = 0; startupRpm.kind = 'v8'; if (sound) audio.startupV8(); S.sound = 'v8'; } else { if (sound) audio.electricReady(); S.sound = 'electric'; startEngine(veh); veh.rpm = 0; }
      if (kind === 'v8') await q.tween(1250, () => {}), startEngine(veh), await q.tween(900, () => {}), startupRpm.t = -1;
      veh.ready = true; veh.engineOn = true; veh.electricOnly = kind === 'electric'; if (kind === 'electric') veh.rpm = 0;
      setGear(veh, 'P'); S.ignitionDone = false;
      setMode('ready'); status('READY · P · 0 km/h · Select D to drive'); syncHud();
      setOwner('drive', 0); S.view = 'driver'; S.seq = null; $('#seq').hidden = true; S.doorForce = null; S.doorManual = 0; $('#hud').hidden = false;
    } catch (e) { if (!(e instanceof Cancelled)) throw e; cancelCleanup(); }
  }
  let saved = null, carZTour = 0;
  function nearestTourPFromLast() { return S.owner === 'tour' ? pathP : nearestTourP(); }
  function cancelCleanup() {
    startupRpm.t = -1; S.ignitionDone = false; S.seq = null; $('#seq').hidden = true; S.doorForce = null; S.carFrozen = false; S.screensOn = veh.engineOn; startBtn.position.y = startBtnBase;
    audio.stopAll(); S.doorManual = 0; setMode('tour'); veh.engineOn = false; veh.ready = false; veh.rpm = 0; setGear(veh, 'N'); veh.gear = 'P';
    const p = saved ? saved.p : pathP; saved = null; returnToTour(p); showTourUi();
  }
  function cancelSeq() { if (S.seq) { S.seq.cancel(); } }
  $('#seqCancel').addEventListener('click', cancelSeq); $('#seqSkip').addEventListener('click', () => { if (S.seq) S.seq.skip = true; });
  addEventListener('keydown', (e) => { if (e.key === 'Escape' && S.seq) { e.preventDefault(); cancelSeq(); } });

  // ---------- modes, hud ----------
  function setMode(m) { S.mode = m; document.body.dataset.mode = m; }
  function status(t) { $('#hudStatus').textContent = t; }
  function syncHud() {
    $$('.gear').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.gear === veh.gear)));
    $('#btnStart').textContent = veh.engineOn ? 'Stop engine' : 'Start engine · with sound';
    $('#btnAssist').textContent = `Route assist: ${veh.assist ? 'on' : 'off'}`; $('#btnAssist').setAttribute('aria-pressed', String(!!veh.assist));
    $('#btnSound').textContent = audio.muted ? 'Sound off' : 'Sound on'; $('#btnSound').setAttribute('aria-pressed', String(!audio.muted)); $('#btnMuteHud').textContent = audio.muted ? 'Unmute' : 'Mute';
  }
  function hideHeroAndDocks() { $('#hero').classList.add('gone'); $('#ext').hidden = true; $('#caption').classList.add('hide'); }
  function showTourUi() { $('#hud').hidden = true; $('#hero').classList.toggle('gone', pathP > 0.04); $('#caption').classList.remove('hide'); document.body.classList.remove('drive'); }
  function closeConfigIfOpen() { $('#config').hidden = true; }
  const gearBtns = $$('.gear'); gearBtns.forEach((b) => b.addEventListener('click', () => { const g = b.dataset.gear; if (!veh.engineOn && g !== 'N') { toast('Start the engine first.'); return; } if (!setGear(veh, g)) toast('Stop the car first to select ' + g + '.'); else { status(g === 'D' ? 'Drive · press the accelerator' : g === 'R' ? 'Reverse · rear view on' : g === 'P' ? 'Park' : 'Neutral'); if (S.mode === 'ready' && g !== 'P') setMode('driving'); } syncHud(); }));

  // ---------- inputs (one authoritative set; every release path clears them) ----------
  const keys = new Set(), pointers = new Map(); const inp = { throttle: 0, brake: 0, steer: 0 }; let keyThr = 0, keyStr = 0, keyBrk = 0, dialSteer = 0;
  const driveActive = () => (S.mode === 'ready' || S.mode === 'driving') && S.owner === 'drive' && !S.paused;
  function clearInputs() { keys.clear(); pointers.clear(); keyThr = keyBrk = keyStr = dialSteer = 0; inp.throttle = inp.brake = inp.steer = 0; $$('.pedal').forEach((p) => p.classList.remove('on')); $('#tWheel').style.transform = ''; }
  const typing = (t) => t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.isContentEditable);
  const DRIVE_KEYS = new Set(['w', 'a', 's', 'd', 'c', 'm', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright']);
  addEventListener('keydown', (e) => {
    if (!driveActive() || typing(e.target)) return; const k = e.key.toLowerCase();
    if (e.key === 'Escape') { e.preventDefault(); pauseDrive(); return; }
    if (!DRIVE_KEYS.has(k) || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target && e.target.tagName === 'BUTTON' && (e.key === ' ' || e.key === 'Enter')) return;
    e.preventDefault(); if (k === 'm') { toggleMute(); return; } if (k === 'c') { cycleCam(); return; } keys.add(k);
  });
  addEventListener('keyup', (e) => { keys.delete(e.key.toLowerCase()); });
  addEventListener('blur', () => { clearInputs(); if (S.mode === 'driving') pauseDrive('Paused: the window lost focus.'); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) { clearInputs(); if (S.mode === 'driving' || S.mode === 'ready') pauseDrive('Paused: the tab was hidden.'); audio.suspend(); } });
  addEventListener('pagehide', clearInputs);
  // touch / pointer pedals
  function pedalBind(el, kind) {
    el.addEventListener('pointerdown', (e) => { if (!driveActive()) return; e.preventDefault(); try { el.setPointerCapture(e.pointerId); } catch { /* not capturable */ } pointers.set(e.pointerId, { kind, t0: performance.now() }); el.classList.add('on'); });
    const up = (e) => { if (pointers.delete(e.pointerId)) { if (![...pointers.values()].some((p) => p.kind === kind)) el.classList.remove('on'); } };
    ['pointerup', 'pointercancel', 'lostpointercapture', 'pointerleave'].forEach((n) => el.addEventListener(n, up));
  }
  pedalBind($('#pAccel'), 'accel'); pedalBind($('#pBrake'), 'brake');
  const dial = $('#tWheel'); let dialId = null, dialX0 = 0;
  dial.addEventListener('pointerdown', (e) => { if (!driveActive()) return; e.preventDefault(); dialId = e.pointerId; dialX0 = e.clientX; try { dial.setPointerCapture(e.pointerId); } catch { /* ignore */ } });
  dial.addEventListener('pointermove', (e) => { if (e.pointerId !== dialId) return; dialSteer = clamp((e.clientX - dialX0) / 70, -1, 1) * -1; dial.style.transform = `rotate(${-dialSteer * 120}deg)`; dial.setAttribute('aria-valuenow', String(Math.round(-dialSteer * 100))); });
  const dialUp = (e) => { if (e.pointerId === dialId) { dialId = null; dialSteer = 0; dial.style.transform = ''; dial.setAttribute('aria-valuenow', '0'); } };
  ['pointerup', 'pointercancel', 'lostpointercapture'].forEach((n) => dial.addEventListener(n, dialUp));
  dial.addEventListener('keydown', (e) => { if (e.key === 'ArrowLeft') { dialSteer = 1; e.preventDefault(); } if (e.key === 'ArrowRight') { dialSteer = -1; e.preventDefault(); } }); dial.addEventListener('keyup', () => { dialSteer = 0; });
  function pollInputs(dt) {
    if (!driveActive()) { inp.throttle = inp.brake = inp.steer = 0; keyThr = keyBrk = keyStr = 0; return; }
    const up = keys.has('w') || keys.has('arrowup'), dn = keys.has('s') || keys.has('arrowdown'), lf = keys.has('a') || keys.has('arrowleft'), rt = keys.has('d') || keys.has('arrowright');
    keyThr += ((up ? 1 : 0) - keyThr) * (1 - Math.exp(-dt / (up ? 0.45 : 0.12))); keyBrk += ((dn ? 1 : 0) - keyBrk) * (1 - Math.exp(-dt / (dn ? 0.18 : 0.08)));
    const st = (lf ? 1 : 0) - (rt ? 1 : 0); keyStr += (st - keyStr) * (1 - Math.exp(-dt / (st ? 0.22 : 0.15)));
    let pt = 0, pb = 0; for (const p of pointers.values()) { const held = (performance.now() - p.t0) / 1000, pr = 0.28 + 0.72 * clamp(held / 0.6, 0, 1); if (p.kind === 'accel') pt = Math.max(pt, pr); else pb = Math.max(pb, pr); }
    inp.throttle = Math.max(keyThr, pt); inp.brake = Math.max(keyBrk, pb); inp.steer = clamp(keyStr + dialSteer, -1, 1);
    if (S.autoBrake) { inp.brake = 1; inp.throttle = 0; }
  }
  function toggleMute() { audio.setMuted(!audio.muted); S.muted = audio.muted; syncHud(); toast(audio.muted ? 'Sound muted' : 'Sound on'); if (!audio.muted) audio.init(); }
  function pauseDrive(msg) { if (S.paused) return; S.paused = true; clearInputs(); setMode('paused'); $('#pauseCard').hidden = false; audio.suspend(); if (msg) toast(msg); }
  async function resumeDrive() { S.paused = false; $('#pauseCard').hidden = true; setMode(Math.abs(veh.speed) > 0.1 || veh.gear !== 'P' ? 'driving' : 'ready'); await audio.resumeCtx(); }
  $('#btnPause').addEventListener('click', () => pauseDrive()); $('#btnResume').addEventListener('click', resumeDrive); $('#btnPauseExit').addEventListener('click', () => exitDrive()); $('#btnExit').addEventListener('click', () => exitDrive());
  $('#btnMuteHud').addEventListener('click', toggleMute); $('#btnSound').addEventListener('click', () => { if (audio.muted) { audio.setMuted(false); audio.init(); } else audio.setMuted(true); syncHud(); });
  $('#btnAssist').addEventListener('click', () => { veh.assist = veh.assist ? 0 : 1; syncHud(); });
  // end the drive: brake to rest first (never kill the engine mid-corner), then return to the studio with the build intact
  async function exitDrive() {
    if (S.exiting) return; S.exiting = true; S.paused = false; $('#pauseCard').hidden = true; clearInputs(); S.autoBrake = true; status('Braking to a stop…');
    const t0 = performance.now(); while (Math.abs(veh.speed) > 0.05 && performance.now() - t0 < 12000) await new Promise((r) => setTimeout(r, 60)); S.autoBrake = false;
    $('#fade').classList.add('on'); await new Promise((r) => setTimeout(r, 380));
    stopEngineNow(); resetCarToStart(); setMode('tour'); S.screensOn = false; S.doorManual = 0; $('#hud').hidden = true; S.exiting = false; S.owner0 = null;
    const p = saved ? saved.p : 0; const fr = saved ? saved.frac : 0; saved = null; returnToTour(p); showTourUi(); $('#fade').classList.remove('on'); syncHud(); audio.stopAll();
  }
  function stopEngineNow() { veh.speed = 0; if (veh.engineOn) { stopEngine(veh); audio.shutdown(); } veh.engineOn = false; veh.ready = false; veh.gear = 'P'; veh.rpm = 0; }
  function resetCarToStart() { Object.assign(veh, { x: 0, z: geom.rearZ, yaw: 0, speed: 0, s: 0, lat: 0, steerFront: 0, steerRear: 0, steerIn: 0 }); S.carFrozen = false; }
  window.__exitDrive = exitDrive;

  // ---------- camera views ----------
  const driveCams = ['driver', 'chase', 'front', 'wheel']; function cycleCam() { const i = driveCams.indexOf(S.view); setView(driveCams[(i + 1) % driveCams.length]); }
  function setView(v) { if (S.view === v) return; S.view = v; blend = reduce ? null : { t: 0, dur: 600, pos: rendered.pos.clone(), tgt: rendered.tgt.clone(), fov: rendered.fov }; audio.setView(v); $$('[data-cam]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.cam === v))); }
  $$('[data-cam]').forEach((b) => b.addEventListener('click', () => setView(b.dataset.cam))); $('#btnBackDriver').addEventListener('click', () => setView('driver'));
  const cp = { pos: new THREE.Vector3(), tgt: new THREE.Vector3(), fov: 60 }; const lagPos = new THREE.Vector3(), lagTgt = new THREE.Vector3(); let lagInit = false;
  function drivePose(dt) {
    car.updateMatrixWorld(true); const L = (x, y, z) => car.localToWorld(new THREE.Vector3(x, y, z));
    const pitch = clamp(-veh.accel * 0.0035, -0.03, 0.03);
    if (S.view === 'driver') { cp.pos.copy(L(EYE.x, EYE.y, EYE.z)); const la = L(0, 0.3 + 6 * Math.tan(pitch), 6); cp.tgt.copy(la); cp.fov = 70; lagInit = false; }
    else {
      let p, t, f; if (S.view === 'chase') { p = L(0, 2.0 - pitch * 8, -7.6); t = L(0, 1.0, 4); f = 50; } else if (S.view === 'front') { p = L(2.2, 0.5, 6.2); t = L(0, 0.6, 1.2); f = 46; } else { p = L(-2.6, 0.5, 2.3); t = L(-0.98, 0.42, 1.25); f = 42; }
      if (!lagInit) { lagPos.copy(p); lagTgt.copy(t); lagInit = true; } const a = 1 - Math.exp(-dt / 0.09); lagPos.lerp(p, a); lagTgt.lerp(t, a); cp.pos.copy(lagPos); cp.tgt.copy(lagTgt); cp.fov = f;
    }
    return cp;
  }
  // named views and orbit
  function gotoNamed(v) {
    S.owner0Tour = null; if (S.owner !== 'orbit') setOwner('orbit', 700); orbit.view = v; $('#hero').classList.add('gone');
    const tgt = new THREE.Vector3(0, 0.6, 0.3); orbit.tgt.copy(tgt);
    if (v === 'front') { orbit.yaw = 0.5; orbit.pitch = 0.1; orbit.dist = 7.4; } else if (v === 'side') { orbit.yaw = -Math.PI / 2; orbit.pitch = 0.08; orbit.dist = 8; } else if (v === 'rear') { orbit.yaw = Math.PI - 0.4; orbit.pitch = 0.1; orbit.dist = 7.4; }
    else if (v === 'wheel') { orbit.yaw = -1.25; orbit.pitch = 0.08; orbit.dist = 3.4; orbit.tgt.set(-0.98, 0.45, 1.25); }
    else if (v === 'tour') { returnToTour(); return; }
    $$('[data-view]').forEach((b) => b.setAttribute('aria-current', String(b.dataset.view === v)));
  }
  $$('[data-view]').forEach((b) => b.addEventListener('click', () => gotoNamed(b.dataset.view)));
  $('#btnExplore').addEventListener('click', () => { window.scrollTo({ top: WARP.toScroll(0.16) * (document.documentElement.scrollHeight - innerHeight), behavior: reduce ? 'auto' : 'smooth' }); });
  // pointer orbit: horizontal drags only on touch (vertical stays native scroll); mouse may drag freely
  let drag = null;
  canvas.addEventListener('pointerdown', (e) => {
    if (S.owner === 'drive' || S.owner === 'sequence') { const r = canvas.getBoundingClientRect(); ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1), camera); if (ray.intersectObject(startBtn).length) { startCommand({}); } return; }
    if (e.pointerType === 'mouse' && e.button !== 0) return; drag = { x: e.clientX, y: e.clientY, id: e.pointerId, moved: false, mouse: e.pointerType === 'mouse', yaw0: orbit.yaw, pitch0: orbit.pitch };
  });
  const ray = new THREE.Raycaster();
  addEventListener('pointermove', (e) => { if (!drag || e.pointerId !== drag.id) return; const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
    if (!drag.moved) { if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return; if (!drag.mouse && Math.abs(dy) > Math.abs(dx)) { drag = null; return; } drag.moved = true; if (S.owner !== 'orbit') { orbit.yaw = 0.5; setOwner('orbit', 300); if (S.owner0Tour == null) { /* take the pose we are in */ } const v = new THREE.Vector3().subVectors(rendered.pos, rendered.tgt); orbit.tgt.copy(rendered.tgt); orbit.dist = clamp(v.length(), 2.2, 9); orbit.yaw = Math.atan2(v.x, v.z); orbit.pitch = clamp(Math.asin(v.y / Math.max(v.length(), 0.01)), -0.1, 0.6); drag.yaw0 = orbit.yaw; drag.pitch0 = orbit.pitch; $('#hero').classList.add('gone'); } }
    orbit.yaw = drag.yaw0 - dx * 0.006; if (drag.mouse) orbit.pitch = clamp(drag.pitch0 + dy * 0.004, -0.05, 0.6); });
  addEventListener('pointerup', () => { drag = null; }); addEventListener('pointercancel', () => { drag = null; });

  // exterior controls
  const doorToggle = () => { S.doorManual = S.doorManual === 1 ? 0 : 1; if (S.doorManual === 1) audio.init().then(() => audio.doorOpenSound()); $('#btnDoor').textContent = S.doorManual === 1 ? 'Close driver’s door' : 'Open driver’s door'; };
  $('#btnDoor').addEventListener('click', doorToggle);
  let parkedSteer = 0; const setParkedSteer = (v) => { parkedSteer = clamp(v, -1, 1); $('#stRange').value = String(Math.round(parkedSteer * 100)); };
  $('#stL').addEventListener('click', () => setParkedSteer(1)); $('#stR').addEventListener('click', () => setParkedSteer(-1)); $('#stC').addEventListener('click', () => setParkedSteer(0));
  $('#stRange').addEventListener('input', (e) => { parkedSteer = -(+e.target.value) / 100; }); // slider right = steer right
  $('#btnWheels').addEventListener('click', () => { openConfig(true); gotoNamed('wheel'); });
  // cockpit looks
  const lookOffsets = { mirror: [0.0, 1.22, 0.25], console: [0.25, 0.5, 0.3], pass: [-0.8, 0.8, 0.15], foot: [0, 0.35, 0.5] };
  let lookTgt = null; $$('[data-look]').forEach((b) => b.addEventListener('click', () => { const o = { mirror: [0, 1.3, -0.4], console: [0.2, 0.46, 0.38], pass: [-1.2, 0.8, -0.1], foot: [0, 0.2, 0.55] }[b.dataset.look]; lookTgt = car.localToWorld(new THREE.Vector3(...o)); }));
  $('#btnFace').addEventListener('click', () => { lookTgt = null; });
  // M mode, chassis, presets
  const presets = { 1: { m: 'ROAD', c: 'COMFORT' }, 2: { m: 'SPORT', c: 'SPORT' } };
  const setMM = (m) => { veh.mMode = m; $$('[data-mm]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.mm === m))); }; const setCH = (c) => { veh.chassis = c; $$('[data-ch]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.ch === c))); };
  $$('[data-mm]').forEach((b) => b.addEventListener('click', () => setMM(b.dataset.mm))); $$('[data-ch]').forEach((b) => b.addEventListener('click', () => setCH(b.dataset.ch)));
  $$('[data-preset]').forEach((b) => { let t = null, held = false; b.addEventListener('pointerdown', () => { held = false; t = setTimeout(() => { held = true; presets[b.dataset.preset] = { m: veh.mMode, c: veh.chassis }; toast(`Saved current modes to M${b.dataset.preset}`); }, 700); }); const end = () => clearTimeout(t); b.addEventListener('pointerup', end); b.addEventListener('pointerleave', end); b.addEventListener('click', () => { if (held) return; const p = presets[b.dataset.preset]; setMM(p.m); setCH(p.c); toast(`M${b.dataset.preset}: ${p.m} · ${p.c}`); }); });
  // chapters nav
  const nav = $('#chapters'); CHAPTERS.forEach((c) => { const b = document.createElement('button'); b.type = 'button'; b.innerHTML = `<b>${c.n}</b>${c.name}`; b.dataset.id = c.id; b.addEventListener('click', () => goChapter(c)); nav.appendChild(b); });
  function goChapter(c) { if (S.owner === 'drive' || S.seq) return; if (c.id === 'configure') openConfig(true); setOwner('tour', 500); window.scrollTo({ top: WARP.toScroll(c.p) * (document.documentElement.scrollHeight - innerHeight), behavior: reduce ? 'auto' : 'smooth' }); }
  $('#btnSkip').addEventListener('click', () => goChapter(CHAPTERS[5]));
  $('#btnConfig').addEventListener('click', () => { openConfig(!(!$('#config').hidden)); });
  function openConfig(v) { $('#config').hidden = !v; if (v && S.owner === 'tour' && pathP < 0.88) { /* direct Configure: pull back to the whole car */ gotoNamed('front'); orbit.yaw = -0.7; orbit.dist = 8.6; } }
  $('#cfgClose').addEventListener('click', () => openConfig(false));
  $('#btnWhole').addEventListener('click', () => { gotoNamed('front'); orbit.yaw = -0.7; orbit.dist = 8.6; });
  $('#btnUndo').addEventListener('click', () => { const h = S.history.pop(); if (h) { S.build = h; refresh(); writeHash(); } }); $('#btnReset').addEventListener('click', () => { S.history.push({ ...S.build }); S.build = { ...DEFAULT_BUILD }; refresh(); writeHash(); });
  const cmp = $('#btnCompare'); const cmpOn = (v) => { S.compare = v; cmp.setAttribute('aria-pressed', String(v)); refresh(); };
  cmp.addEventListener('pointerdown', () => cmpOn(true)); ['pointerup', 'pointerleave', 'pointercancel', 'blur'].forEach((n) => cmp.addEventListener(n, () => cmpOn(false))); cmp.addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); cmpOn(!S.compare); } });
  $('#btnStudio').addEventListener('click', () => { S.daylight = !S.daylight; $('#btnStudio').textContent = S.daylight ? 'Daylight' : 'Studio light'; });
  $('#btnSave').addEventListener('click', () => { try { localStorage.setItem('velora-m5-build', JSON.stringify({ v: BUILD_VERSION, code: encodeBuild(S.build) })); toast('Build saved on this device'); } catch { toast('Saving is blocked in this browser'); } });
  $('#btnCopy').addEventListener('click', async () => { const url = `${location.origin}${location.pathname}#m5=${encodeBuild(S.build)}`; try { await navigator.clipboard.writeText(url); toast('Build link copied'); } catch { prompt('Copy this link', url); } });
  $('#btnDownload').addEventListener('click', () => {
    const b = S.build, P = PAINTS.find((x) => x.id === b.paint), W = WHEELS.find((x) => x.id === b.wheels), Lh = LEATHERS.find((x) => x.id === b.leather), A = AMBIENTS.find((x) => x.id === b.amb);
    const html = `<!doctype html><meta charset="utf-8"><title>M5 build summary</title><body style="font:16px/1.5 system-ui;max-width:640px;margin:40px auto;padding:0 16px"><h1>BMW M5 Sedan · M HYBRID — build summary</h1><p><b>Paint:</b> ${P.name}<br><b>Wheels:</b> ${W.name}${W.unverified ? ' (finish preview, not a verified factory option)' : ''}<br><b>Leather:</b> ${Lh.name}<br><b>Ambient light:</b> ${A.name}</p><p>Hero equipment: carbon-fibre roof, mirror caps and rear spoiler; M Carbon ceramic brakes; Black Full Leather Merino; M Driver’s Package and M Drive Professional (optional equipment — check availability and package compatibility for your market).</p><p>Manufacturer figures: ${FACTS.output.kw} kW (${FACTS.output.hp} hp), ${FACTS.torque.nm} Nm combined; 0–100 km/h in ${FACTS.accel.to100} s. Driving on the page is a simulation.</p><p><small>Rendered on a development rig with a stand-in body: it is not the BMW M5 model. Format v${BUILD_VERSION}, code ${encodeBuild(b)}. Independent interactive concept by Kodeaura7. Not affiliated with or endorsed by BMW AG.</small></p>`;
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([html], { type: 'text/html' })); a.download = `m5-build-${encodeBuild(b)}.html`; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  });
  $('#btnDriveBuild').addEventListener('click', () => { openConfig(false); startCommand({ sound: !audio.muted }); });
  // start buttons
  $('#btnStart').addEventListener('click', () => { if (veh.engineOn) startCommand({}); else { audio.muted && audio.setMuted(false); startCommand({ sound: true }); } });
  $('#btnStartMuted').addEventListener('click', () => startCommand({ sound: false }));
  $$('.startdock').forEach((b) => b.addEventListener('click', () => startCommand({ sound: !audio.muted })));
  $('#seqText'); window.__start = startCommand;

  // ---------- audio perspective feed + resize ----------
  function resize() { const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
  addEventListener('resize', resize); resize();

  // ---------- mirror / rear view: a second camera on the same road, drawn flipped into an inset ----------
  const rt = new THREE.WebGLRenderTarget(512, 256, { samples: 0 }); const rearCam = new THREE.PerspectiveCamera(55, 2, 0.1, 1200);
  const mScene = new THREE.Scene(); const mCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1); const mTex = rt.texture; mTex.wrapS = THREE.RepeatWrapping; mTex.repeat.x = -1; mTex.offset.x = 1;
  mScene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), new THREE.MeshBasicMaterial({ map: mTex, toneMapped: true, depthTest: false })));
  function drawMirror() {
    const R = veh.gear === 'R'; if (!(S.owner === 'drive' && S.view === 'driver' && (R || S.mode === 'driving' && Math.abs(veh.speed) > 0.3))) return;
    car.updateMatrixWorld(true); rearCam.position.copy(car.localToWorld(new THREE.Vector3(0, 1.05, -2.4))); rearCam.lookAt(car.localToWorld(new THREE.Vector3(0, 0.8, -40))); rearCam.fov = R ? 62 : 48;
    const W = innerWidth, H = innerHeight; const mw = Math.round(W * (R ? 0.46 : 0.26)), mh = Math.round(mw / 2.2), mx = Math.round((W - mw) / 2), my = H - mh - Math.round(H * 0.11);
    rt.setSize(R ? 640 : 384, Math.round((R ? 640 : 384) / 2.2)); rearCam.aspect = 2.2; rearCam.updateProjectionMatrix();
    const vis = car.visible; renderer.setRenderTarget(rt); renderer.clear(); renderer.render(scene, rearCam); renderer.setRenderTarget(null);
    renderer.autoClear = false; renderer.setScissorTest(true); renderer.setViewport(mx, my, mw, mh); renderer.setScissor(mx, my, mw, mh); renderer.clearDepth(); renderer.render(mScene, mCam); renderer.setScissorTest(false); renderer.setViewport(0, 0, W, H); renderer.autoClear = true;
  }

  // ---------- frame loop ----------
  const clock = new THREE.Clock(); let hudT = 0, awaitingFirst = true; const tmpP = new THREE.Vector3(), tmpT = new THREE.Vector3(); let prevShift = 0;
  const CAR_ROLL = 4.0;
  function frame() {
    requestAnimationFrame(frame); if (window.__pause) return;
    const dt = Math.min(clock.getDelta(), 0.1);
    pollInputs(dt);
    // --- simulation: only while driving; one state feeds everything ---
    const simOn = (S.mode === 'driving' || S.mode === 'ready') && !S.paused && S.owner === 'drive';
    if (simOn) {
      stepVehicle(veh, dt, { throttle: inp.throttle, brake: inp.brake, steer: inp.steer });
      if (S.mode === 'ready' && (Math.abs(veh.speed) > 0.05 || veh.gear !== 'P')) setMode('driving');
      if (S.mode === 'driving' && veh.gear === 'P' && Math.abs(veh.speed) < 0.05) setMode('ready');
    }
    if (startupRpm.t >= 0) startupRpm.t += dt;
    // --- tour progress: one frame-rate independent damper (time constant ~85 ms) ---
    if (S.owner === 'tour') pathP += (pathTarget - pathP) * (reduce ? 1 : 1 - Math.exp(-dt / 0.085)); if (Math.abs(pathTarget - pathP) < 1e-5) pathP = pathTarget;
    // --- car placement and wheels ---
    const driving = S.owner === 'drive' || S.carFrozen === 'sim' || S.mode === 'driving' || S.mode === 'ready' || S.mode === 'paused';
    let tourSpinTravel = null;
    if (driving) {
      const c = Math.cos(veh.yaw), s = Math.sin(veh.yaw); car.position.set(veh.x + s * (-geom.rearZ), 0, veh.z + c * (-geom.rearZ)); car.rotation.y = veh.yaw;
    } else {
      const roll = S.seq || S.owner === 'sequence' ? 1 : sstep(0.0, 0.1, pathP); const z = -CAR_ROLL * (1 - roll * roll * (3 - 2 * roll) * 0 - 0) * 0; const e = 1 - Math.pow(1 - roll, 3); const zc = -CAR_ROLL * (1 - e);
      car.position.set(0, 0, zc); car.rotation.y = 0; tourSpinTravel = zc + CAR_ROLL;
    }
    for (let i = 0; i < 4; i++) {
      const w = rig.wheels[i];
      let sp; if (driving) { sp = veh.spin[i] + (S.spinOff ? S.spinOff[i] : 0); } else { sp = tourSpinTravel / w.radius + (S.tourSpinBase || 0); if (!S.spinOff) S.spinOff = [0, 0, 0, 0]; S.spinOff[i] = sp - veh.spin[i]; }
      w.spin.rotation[w.spinAxis] = w.spinSign * sp;
      const sv = driving ? veh.wheelSteer[i] : (i < 2 ? parkedSteerAngle(i) : 0);
      w.steer.rotation[w.steerAxis] = w.steerSign * sv;
    }
    // steering wheel, pedals, console button
    const steerVis = driving ? clamp(veh.steerFront / (32 * Math.PI / 180), -1, 1) : parkedSteer; if (swNode) swNode.rotation[swAxis] = swBase + steerVis * 2.4 * -1;
    const thrV = driving ? inp.throttle : 0, brkV = driving ? inp.brake : 0; if (pedAcc) pedAcc.rotation[pa.acc] = pa.accBase + thrV * 0.28; if (pedBrk) pedBrk.rotation[pa.brk] = pa.brkBase + brkV * 0.28;
    // --- door: one shared state; priority: sequence > manual > scroll ---
    const tourDoor = S.owner === 'tour' ? sstep(0.385, 0.43, pathP) * (1 - sstep(0.5, 0.53, pathP)) : 0;
    const dTarget = S.doorForce != null ? S.doorForce : (S.doorManual != null ? S.doorManual : tourDoor);
    if (S.doorForce != null) S.door = S.doorForce; else S.door += (dTarget - S.door) * (reduce ? 1 : 1 - Math.exp(-dt / 0.14));
    if (doorR) doorR.rotation.z = doorSign * S.door * 1.05;
    // --- lights ---
    const wk = S.owner === 'tour' ? wakeOld(pathP) : 1; const dusk = world.mode === 'dusk'; const lampsOn = veh.engineOn || (S.owner === 'tour' && wk > 0);
    parts.head.emissiveIntensity = parts.head.userData.base * (veh.engineOn ? (dusk ? 1.8 : 1) : wk);
    const brk = veh.brake > 0.05 && Math.abs(veh.speed) > 0.05 || veh.brake > 0.5; parts.tail.emissiveIntensity = parts.tail.userData.base * (veh.engineOn ? (brk ? 2.2 : 0.55) : 0.2 + 0.4 * wk);
    parts.signal.emissiveIntensity = veh.gear === 'R' && veh.engineOn ? 2.2 : 0; parts.signal.emissive.setHex(veh.gear === 'R' ? 0xffffff : 0xff9a2a);
    parts.lampLights.forEach((l) => { l.intensity = (veh.engineOn ? (dusk ? 90 : 14) : 0) * 1; });
    parts.wake.value = S.owner === 'tour' ? wk * (1 - sstep(0.14, 0.2, pathP)) : 0; parts.sweep.value = S.owner === 'tour' ? -1.1 + 2.4 * sstep(0.02, 0.15, pathP) : 5;
    parts.carZ.value = car.position.z;
    const inCab = S.owner === 'drive' || S.owner === 'sequence' ? 1 : sstep(0.38, 0.5, pathP) * (1 - sstep(0.9, 0.95, pathP)); parts.cabinLight.intensity = (0.15 + 0.7 * inCab); parts.domeLight.intensity = 0.3 + 1.4 * inCab * (S.door > 0.3 ? 1 : 0.4);
    startBtn.material.emissiveIntensity = veh.engineOn ? 1.1 : 0.25;
    // --- world light follows the car's nose ---
    const nose = car.localToWorld(new THREE.Vector3(0, 0, 2.5)); world.update(car.position, nose.z);
    if (S.daylight && world.outside < 0.5) { scene.environment = world.envs.day; scene.environmentIntensity = 0.9; }
    // --- camera: exactly one owner writes the pose ---
    let want;
    if (S.owner === 'tour') { sampleTour(pathP, tmpP, tmpT); want = { pos: tmpP, tgt: tmpT, fov: 36 + 0 * 1 }; }
    else if (S.owner === 'sequence') want = seqPose;
    else if (S.owner === 'orbit') { orbit.yaw += 0; const cy = Math.cos(orbit.pitch), p = new THREE.Vector3(Math.sin(orbit.yaw) * cy, Math.sin(orbit.pitch), Math.cos(orbit.yaw) * cy).multiplyScalar(orbit.dist).add(orbit.tgt); want = { pos: p, tgt: orbit.tgt, fov: 36 }; }
    else { want = drivePose(dt); if (lookTgt && S.view === 'driver') { want = { pos: cp.pos, tgt: lookTgt, fov: 70 }; } }
    let rp = want.pos, rt2 = want.tgt, rf = want.fov;
    if (blend) { blend.t += dt * 1000 / blend.dur; const e = ease(clamp(blend.t, 0, 1)); rp = blend.pos.clone().lerp(want.pos, e); rt2 = blend.tgt.clone().lerp(want.tgt, e); rf = blend.fov + (want.fov - blend.fov) * e; if (blend.t >= 1) blend = null; }
    rendered.pos.copy(rp); rendered.tgt.copy(rt2); rendered.fov = rf;
    camera.position.copy(rp); camera.lookAt(rt2); if (Math.abs(camera.fov - rf) > 0.01) { camera.fov = rf; camera.updateProjectionMatrix(); }
    // --- audio from the same state ---
    const inUnder = veh.s > route.def.underpass[0] && veh.s < route.def.underpass[1] && driving;
    const shifted = veh.shiftT > 0 && prevShift <= 0; prevShift = veh.shiftT;
    S.ambience += ((S.owner === 'sequence' && S.door > 0.1 || S.owner === 'tour' ? 0.05 : 0) - (S.ambience || 0)) * 0.05;
    audio.update({ engineOn: veh.engineOn && !veh.electricOnly, rpm: displayRpm(), throttle: S.paused ? 0 : veh.throttle, speed: veh.speed, view: S.owner === 'drive' ? S.view : 'exterior', underpass: inUnder, shifted: !!shifted, ambience: S.ambience, mode: veh.electricOnly ? 'electric' : 'v8', doorOpenOutside: S.owner === 'tour' && S.door > 0.3 });
    // --- hud / cluster (cluster drawn at 15 Hz) ---
    hudT += dt; if (hudT > 0.066) { hudT = 0; drawCluster(); $('#hudSpd').textContent = String(Math.round(Math.abs(veh.speed) * KMH)); $('#hudRpm').style.width = `${clamp(displayRpm() / REDLINE, 0, 1) * 100}%`;
      if (S.owner === 'drive' && !S.paused) { const st = veh.engineOn ? (veh.gear === 'P' && Math.abs(veh.speed) < 0.05 && !S.exiting ? 'READY · P · 0 km/h · Select D to drive' : veh.contact ? 'Shoulder: ease off' : `${veh.gear}${veh.gear === 'D' ? veh.gearNum : ''} · ${Math.round(Math.abs(veh.speed) * KMH)} km/h`) : 'Engine off'; if ($('#hudStatus').textContent !== st && !S.exiting) status(st); }
      const ch = chapterAt(pathP); $$('#chapters button').forEach((b) => b.setAttribute('aria-current', String(b.dataset.id === ch.id && S.owner === 'tour')));
      if (S.owner === 'tour') { $('#capN').textContent = `${ch.n} / 06`; $('#capH').textContent = ch.h; $('#capP').textContent = ch.t; }
      const showExt = S.owner === 'orbit' || (S.owner === 'tour' && pathP > 0.13 && pathP < 0.37 && $('#config').hidden); if ($('#ext').hidden === showExt && !S.seq && S.owner !== 'drive') $('#ext').hidden = !showExt;
      const showCab = S.owner === 'tour' && pathP > 0.52 && pathP < 0.9; if ($('#cabin').hidden === showCab && !S.seq && S.owner !== 'drive') $('#cabin').hidden = !showCab; if (S.owner === 'drive') $('#cabin').hidden = S.mode === 'driving' ? true : false;
      if (S.owner === 'tour') $('#hero').classList.toggle('gone', pathP > 0.04 || !$('#config').hidden);
      if (S.owner === 'tour') $('#hud').hidden = true; }
    // --- render ---
    renderer.render(scene, camera); drawMirror();
    if (awaitingFirst) { awaitingFirst = false; document.body.dataset.ready = '1'; }
  }
  function parkedSteerAngle(i) { const d = parkedSteer * 28 * Math.PI / 180; const [l, r] = (function () { if (Math.abs(d) < 1e-5) return [0, 0]; const R = geom.wheelbase / Math.tan(Math.abs(d)), s = Math.sign(d), T = geom.track; const inn = Math.atan(geom.wheelbase / (R - T / 2)), out = Math.atan(geom.wheelbase / (R + T / 2)); return s > 0 ? [inn, out] : [-out, -inn]; })(); return i === 0 ? l : r; }

  // identity line: honest about what is on screen
  (async () => { let g90 = false; try { const r = await fetch('./m5/g90.glb', { method: 'HEAD' }); g90 = r.ok && /model|octet/.test(r.headers.get('content-type') || 'x'); } catch { /* none */ } $('#ident').textContent = g90 ? 'BMW M5 Sedan · M HYBRID' : 'BMW M5 Sedan · M HYBRID — model pending'; })();
  syncHud(); setView('driver'); audio.setView('exterior');
  if (params.has('debug')) { window.__m5 = { S, veh, route, car, parts, world, audio, camera, rendered, geom, rig, setProgress(p) { pathTarget = pathP = p; }, get pathP() { return pathP; }, startCommand, setView, gotoNamed, orbit, inp, setParkedSteer, WARP, setMode, exitDrive }; }
  window.__m5 = window.__m5 || { S, veh, route, car, rig, audio, startCommand, get pathP() { return pathP; }, setProgress(p) { pathTarget = pathP = p; }, geom, inp, rendered, camera, world, parts, setView, gotoNamed, orbit, setParkedSteer, exitDrive, WARP };
  frame();
}
