// The VELORA GT body: a real, licensed glTF model ("Car Concept", Eric Chadwick / Khronos, CC-BY 4.0, public-domain source by "Unity Fan").
// This file loads it, finds the parts that move or change (doors, wheels, paint, seats, lamps, cluster) and returns handles to them.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export const MODEL_URL = './models/CarConcept.glb';
// the model's origin sits below the ground and off-centre: these numbers put the tyres on y=0 and centre the car on z=0
const GROUND = 0.1593, CENTRE_Z = 0.24;

export async function loadCar(onProgress) {
  const gltf = await new GLTFLoader().loadAsync(MODEL_URL, (e) => { if (onProgress && e.total) onProgress(e.loaded / e.total); });
  const model = gltf.scene;
  const car = new THREE.Group(); car.add(model);
  model.position.set(0, 0, -CENTRE_Z);
  model.updateMatrixWorld(true);
  // put the lowest tyre vertex exactly on the floor (measured on real vertices, not bounding-box corners)
  let lowest = Infinity; const v = new THREE.Vector3();
  model.traverse((o) => {
    if (!o.isMesh || !/^Wheel/.test(o.parent && o.parent.name || '') || /Brake|Rim/.test(o.name)) return;
    const pa = o.geometry.attributes.position;
    for (let i = 0; i < pa.count; i++) { v.fromBufferAttribute(pa, i).applyMatrix4(o.matrixWorld); if (v.y < lowest) lowest = v.y; }
  });
  model.position.y = -(isFinite(lowest) ? lowest : -GROUND);
  model.updateMatrixWorld(true);
  car.userData.groundOffset = model.position.y;

  const mats = {}; // by glTF material name
  const meshes = [];
  model.traverse((o) => {
    if (!o.isMesh) return;
    meshes.push(o);
    (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => { if (m && m.name) mats[m.name] = m; });
    const glassy = (Array.isArray(o.material) ? o.material : [o.material]).some((m) => m && m.name === 'Glass');
    o.castShadow = !glassy; o.receiveShadow = !glassy;
    // low-detail bounding spheres from the exporter can clip big body panels while orbiting
    o.frustumCulled = false;
  });
  // The asset licence excludes logos and trademarks (Khronos / 3D Commerce). They live in the tyre-sidewall texture, the licence plate
  // and an emissive map reused by several materials. Remove all three: modification recorded in CREDITS.md.
  const seen = new Set();
  meshes.forEach((o) => (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => {
    if (!m || seen.has(m)) return; seen.add(m);
    if (m.emissiveMap && m.name !== 'Dashboard') { m.emissiveMap = null; m.emissive.set(0x000000); m.needsUpdate = true; }
  }));
  if (mats['Tireside']) { mats['Tireside'].map = null; mats['Tireside'].normalMap = null; mats['Tireside'].color.set(0x1b1b1c); mats['Tireside'].needsUpdate = true; }
  if (mats['License']) {
    const c = document.createElement('canvas'); c.width = 512; c.height = 128; const g = c.getContext('2d');
    g.fillStyle = '#e9e6dc'; g.fillRect(0, 0, 512, 128); g.fillStyle = '#16181b'; g.font = '700 64px "Helvetica Neue",Arial'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('VELORA GT', 256, 68);
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; mats['License'].map = t; mats['License'].needsUpdate = true;
  }
  const node = (n) => model.getObjectByName(n);
  const parts = { model, mats, meshes, wheels: [], spin: [], ready: true };

  // ---- paint ----
  parts.paint = mats['Paint 1 Carmine'];    // main body colour
  parts.paint2 = mats['Paint 2 Carmine'];   // roof, mirrors, hood grille: tone-on-tone with the body
  if (parts.paint.normalScale) parts.paint.normalScale.set(0.09, 0.09);   // the model's flake normal map is coarse: keep a fine sparkle only
  if (parts.paint2.normalScale) parts.paint2.normalScale.set(0.05, 0.05);
  // clearcoat + a light blade that travels once along the body when the car wakes
  const sweep = { value: -2 }, wake = { value: 0 }, carZ = { value: 0 };
  const paint = parts.paint;
  paint.onBeforeCompile = (sh) => {
    sh.uniforms.uSweep = sweep; sh.uniforms.uWake = wake; sh.uniforms.uCarZ = carZ;
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvWP = (modelMatrix * vec4(position, 1.0)).xyz;');
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec3 vWP; uniform float uSweep; uniform float uWake; uniform float uCarZ;')
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
        float zz = (vWP.z - uCarZ) / 2.2;
        float band = smoothstep(0.07, 0.0, abs(zz - uSweep));
        float belt = smoothstep(0.09, 0.0, abs(vWP.y - 0.62));
        totalEmissiveRadiance += vec3(1.0, 0.42, 0.16) * band * (0.25 + 1.6 * belt) * uWake;`);
  };
  parts.sweep = sweep; parts.wake = wake; parts.carZ = carZ;

  // ---- wheels: spin about the tyre centre, not the car origin ----
  const wheelBox = new THREE.Box3();
  for (const n of ['WheelFrontL', 'WheelFrontR', 'WheelRearL', 'WheelRearR']) {
    const w = node(n); if (!w) continue;
    const tyre = w.children.find((c) => !/Brake/.test(c.name) && !/Rim/.test(c.name));
    const rim = w.children.find((c) => /Rim/.test(c.name));
    const disc = w.children.find((c) => /BrakeDisc/.test(c.name));
    const pad = w.children.find((c) => /BrakePad/.test(c.name));
    wheelBox.setFromObject(tyre); const c = wheelBox.getCenter(new THREE.Vector3()), s = wheelBox.getSize(new THREE.Vector3());
    const local = w.worldToLocal(c.clone());
    const pivot = new THREE.Group(); pivot.position.copy(local); w.add(pivot);
    [tyre, rim, disc].forEach((m) => { if (!m) return; pivot.attach(m); });
    parts.spin.push(pivot); parts.wheels.push({ node: w, pivot, tyre, rim, disc, pad, side: n.endsWith('L') ? 1 : -1, front: n.includes('Front'), radius: Math.max(s.y, s.z) / 2 });
  }
  parts.wheelRadius = parts.wheels.length ? parts.wheels[0].radius : 0.34;

  // ---- doors (hinged; the glass, mirror and trim are children, so they follow) ----
  parts.doorL = node('BodyDoorLColor1');   // vehicle-left = +x
  parts.doorR = node('BodyDoorRColor1');
  parts.hood = node('BodyHood');

  // ---- interior ----
  parts.seatMain = mats['Interior 3 Carmine'];   // seat shells, door-card inserts, dash sides
  parts.seatInsert = mats['Interior 2'];        // seat inserts
  parts.trim = mats['Hardware'];                // pedals, steering fittings, emblem
  parts.dashMat = mats['Interior 1'];           // dash top / steering rim
  parts.cluster = { mat: mats['Dashboard'], canvas: Object.assign(document.createElement('canvas'), { width: 1024, height: 256 }) };
  parts.cluster.tex = new THREE.CanvasTexture(parts.cluster.canvas); parts.cluster.tex.colorSpace = THREE.SRGBColorSpace; parts.cluster.tex.flipY = false;
  // keep the model's own UV orientation
  const orig = parts.cluster.mat.emissiveMap; if (orig) { parts.cluster.tex.flipY = orig.flipY; parts.cluster.tex.channel = orig.channel; parts.cluster.tex.wrapS = orig.wrapS; parts.cluster.tex.wrapT = orig.wrapT; }
  parts.cluster.mat.emissiveMap = parts.cluster.tex; parts.cluster.mat.needsUpdate = true;

  // ---- lamps (emissive materials already in the model) ----
  parts.head = mats['Headlight']; parts.tail = mats['Brakelight']; parts.signal = mats['Signallight'];
  [parts.head, parts.tail, parts.signal].forEach((m) => { m.userData.base = m.emissiveIntensity; });
  parts.cluster.mat.userData.base = parts.cluster.mat.emissiveIntensity;

  // light thrown by the lamps onto the floor and the front of the car
  parts.lampLights = [];
  for (const s of [-1, 1]) {
    const l = new THREE.SpotLight(0xdbe8ff, 0, 9, 0.5, 0.9, 1.6); l.position.set(s * 0.62, 0.62, 2.0); l.target.position.set(s * 0.9, 0, 6.5); car.add(l, l.target); parts.lampLights.push(l);
  }
  parts.cabinLight = new THREE.PointLight(0xff7a45, 0.0, 1.9, 1.6); parts.cabinLight.position.set(0, 0.5, 0.35); car.add(parts.cabinLight);   // ambient colour
  parts.domeLight = new THREE.PointLight(0xfff0dd, 0.0, 3.0, 1.4); parts.domeLight.position.set(0, 1.2, -0.5); car.add(parts.domeLight);          // neutral courtesy light
  // interiors are read through glass: give them a stronger reflection response so leather and trim stay legible
  ['Interior 1', 'Interior 2', 'Interior 3 Carmine', 'Panel Sides', 'Floormat', 'Hardware'].forEach((n) => { if (mats[n]) mats[n].envMapIntensity = 2.2; });

  // hotspots (car-local, metres)
  const fw = parts.wheels.find((w) => w.front && w.side === 1);
  const fwPos = fw ? car.worldToLocal(fw.pivot.getWorldPosition(new THREE.Vector3())) : new THREE.Vector3(0.97, 0.38, 1.25);
  parts.hotspots = [
    { id: 'wheel', pos: fwPos.clone().add(new THREE.Vector3(0.18, 0, 0)), title: 'Forged wheels', text: 'Pick a finish for the wheels in the configurator. The wheel you see here updates at once.' },
    { id: 'brake', pos: fwPos.clone().add(new THREE.Vector3(0.05, -0.12, 0)), title: 'Brakes', text: 'Ventilated disc behind the spokes with a fixed caliper. It rotates with the wheel.' },
    { id: 'head', pos: new THREE.Vector3(0.55, 0.62, 2.1), title: 'Light signature', text: 'A single slim blade per side. It wakes when you do and lights the floor ahead.' },
    { id: 'tail', pos: new THREE.Vector3(0.45, 1.1, -1.85), title: 'Tail light', text: 'One unbroken bar across the tail. It glows red; brake lights are brighter.' },
    { id: 'handle', pos: new THREE.Vector3(0.98, 0.78, 0.55), title: 'Door handle', text: 'Open the driver’s door here, or keep scrolling and it opens for you.' },
  ];
  car.userData.parts = parts;
  return { car, parts };
}

// wheel finish: the model has one wheel design, so the choices are finishes, not shapes
export function setWheelFinish(parts, f) {
  const rim = parts.mats['Rim2'], rim1 = parts.mats['Rim1'];
  if (rim) { rim.color.set(f.color); rim.metalness = f.metal; rim.roughness = f.rough; rim.needsUpdate = true; }
  if (rim1) { rim1.color.set(f.dark); }
}
