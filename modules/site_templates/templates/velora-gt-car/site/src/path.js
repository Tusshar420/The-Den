// The continuous camera journey. One path, driven by scroll progress (0..1).
import * as THREE from 'three';

const V = (a) => new THREE.Vector3(...a);
export const KEYS = [
  // 01 reveal: the car is already in view, far down the studio; it rolls in while the camera settles at headlamp height
  { p: 0.00, pos: [2.4, 0.62, 7.4], tgt: [0, 0.55, -1.0] },
  { p: 0.10, pos: [3.2, 0.55, 4.4], tgt: [0, 0.55, 0.6] },
  { p: 0.135, pos: [3.2, 0.55, 4.4], tgt: [0, 0.55, 0.6] },
  // 02 exterior: arc to the side, stop at the front wheel, continue to the tail
  { p: 0.19, pos: [5.0, 0.95, 1.9], tgt: [0, 0.6, 0.2] },
  { p: 0.215, pos: [3.1, 0.6, 2.7], tgt: [0.98, 0.5, 1.25] },
  { p: 0.245, pos: [3.1, 0.6, 2.7], tgt: [0.98, 0.5, 1.25] },
  { p: 0.29, pos: [4.7, 0.95, -0.9], tgt: [0, 0.65, -0.2] },
  { p: 0.335, pos: [3.0, 0.95, -4.7], tgt: [0, 0.7, -1.3] },
  { p: 0.355, pos: [3.0, 0.95, -4.7], tgt: [0, 0.7, -1.3] },
  // 03 enter: to the driver's side, the door opens, the camera passes through the opening to a seated eye point
  { p: 0.40, pos: [4.4, 1.2, -0.5], tgt: [0.9, 0.75, 0.1] },
  { p: 0.44, pos: [3.2, 1.15, -1.15], tgt: [0.7, 0.8, -0.1] },
  { p: 0.47, pos: [1.8, 1.0, -0.85], tgt: [0.1, 0.8, 0.1] },
  { p: 0.50, pos: [0.6, 0.95, -0.35], tgt: [0, 0.82, 0.9] },
  { p: 0.525, pos: [0.0, 0.9, -0.05], tgt: [0, 0.58, 1.3] },
  // 04 cockpit: behind the wheel, then the instrument display, then a look to the side and back
  { p: 0.58, pos: [0.0, 0.9, -0.05], tgt: [0, 0.58, 1.3] },
  { p: 0.62, pos: [0.0, 0.9, 0.12], tgt: [0, 0.7, 1.35] },
  { p: 0.66, pos: [0.0, 0.9, -0.05], tgt: [-0.7, 0.55, -0.7] },
  { p: 0.69, pos: [0.0, 0.9, -0.05], tgt: [0, 0.58, 1.3] },
  // 05 seats: close on the bolster and seam, a side view, then pull back to the seating behind
  { p: 0.72, pos: [0.4, 0.75, 0.4], tgt: [0.0, 0.55, -0.2] },
  { p: 0.78, pos: [0.8, 0.85, 0.15], tgt: [0.0, 0.6, -0.25] },
  { p: 0.84, pos: [0.0, 1.0, 0.6], tgt: [0, 0.55, -0.2] },
  { p: 0.88, pos: [0.0, 0.95, 0.35], tgt: [0, 0.5, -1.2] },
  // leave through the door, door closes behind, pull out to the whole car
  { p: 0.915, pos: [1.5, 1.0, -0.8], tgt: [0.2, 0.8, 0.0] },
  { p: 0.945, pos: [3.4, 1.25, -1.7], tgt: [0.6, 0.7, 0.0] },
  { p: 0.97, pos: [5.4, 1.2, 2.6], tgt: [0, 0.5, 0.2] },
  { p: 1.0, pos: [5.6, 1.3, 6.6], tgt: [0, 0.45, 0.1] },
];
const posC = new THREE.CatmullRomCurve3(KEYS.map(k => V(k.pos)), false, 'centripetal');
const tgtC = new THREE.CatmullRomCurve3(KEYS.map(k => V(k.tgt)), false, 'centripetal');
const N = KEYS.length;

export function sample(p, outPos, outTgt) {
  p = Math.min(1, Math.max(0, p));
  let i = 0;
  while (i < N - 2 && p > KEYS[i + 1].p) i++;
  const a = KEYS[i], b = KEYS[i + 1];
  let t = (p - a.p) / (b.p - a.p);
  t = t * t * (3 - 2 * t) * 0.6 + t * 0.4; // gentle ease: settles at key frames
  const u = (i + t) / (N - 1);
  posC.getPoint(u, outPos); tgtC.getPoint(u, outTgt);
}

const sstep = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
export const doorOpen = (p) => sstep(0.385, 0.43, p) * (1 - sstep(0.925, 0.965, p));
export const carRoll = (p) => sstep(0.0, 0.10, p);               // 0..1 as the car rolls in
export const wake = (p) => sstep(0.0, 0.03, p) ;

// Poses the camera moves to while a configurator part is being edited (car-local). The visitor can always return to the whole car.
export const FOCUS = {
  wheel: { pos: [3.2, 0.62, 2.8], tgt: [0.98, 0.5, 1.25], door: 0 },
  interior: { pos: [2.5, 1.2, -0.45], tgt: [0.1, 0.78, 0.05], door: 1 },
};
