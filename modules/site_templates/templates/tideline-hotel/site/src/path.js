// Camera routes. Global progress p (0..1): arrival 0-0.22, corridor to the door 0.22-0.30, room route 0.30-1.0.
import * as THREE from 'three';

const V = (a) => new THREE.Vector3(...a);
const ARRIVAL = [
  { p: 0.00, pos: [0, 1.7, -14.6], tgt: [0, 1.5, -6] },
  { p: 0.05, pos: [0, 1.7, -13.2], tgt: [0, 1.5, -4] },
  { p: 0.10, pos: [0, 1.66, -8.5], tgt: [1.5, 1.45, -1.5] },
  { p: 0.15, pos: [1.0, 1.6, -5.9], tgt: [3.2, 1.15, -4.9] },   // at the desk: the key
  { p: 0.19, pos: [1.2, 1.6, -5.4], tgt: [3.3, 1.1, -5.0] },
  { p: 0.22, pos: [0, 1.65, -1.2], tgt: [0, 1.6, 6] },
];
const DOOR = {
  '101': { pos: [0.55, 1.65, 5], tgt: [-4, 1.5, 5], via: [[0, 1.65, 2.2]] },
  '204': { pos: [-0.55, 1.65, 11.5], tgt: [4, 1.5, 11.5], via: [[0, 1.65, 4], [0, 1.65, 8.5]] },
  '301': { pos: [-0.55, 1.65, 23], tgt: [4, 1.5, 23], via: [[0, 1.65, 5], [0, 1.65, 12], [0, 1.65, 18]] },
};
const ROUTES = {
  '204': [
    { p: 0.30, pos: [-0.55, 1.65, 11.5], tgt: [4, 1.5, 11.5] },
    { p: 0.335, pos: [-0.15, 1.63, 11.5], tgt: [4.5, 1.2, 11.5] },
    { p: 0.38, pos: [1.55, 1.62, 11.5], tgt: [5, 1.0, 11.5] },            // threshold
    { p: 0.42, pos: [3.0, 1.55, 10.1], tgt: [5.2, 0.6, 11.4] },          // beside the bed
    { p: 0.46, pos: [3.0, 1.55, 10.1], tgt: [5.2, 0.6, 11.4] },
    { p: 0.52, pos: [6.0, 1.55, 9.4], tgt: [8.6, 0.8, 9.8] },            // lounge
    { p: 0.56, pos: [6.0, 1.55, 9.4], tgt: [8.6, 0.8, 9.8] },
    { p: 0.62, pos: [4.2, 1.55, 13.2], tgt: [2.9, 0.6, 14.3] },          // bathroom, tub
    { p: 0.66, pos: [4.2, 1.55, 13.2], tgt: [2.9, 0.6, 14.3] },
    { p: 0.74, pos: [4.3, 0.86, 11.5], tgt: [10, 1.05, 11.5] },          // pillow height, curtains
    { p: 0.78, pos: [4.3, 0.86, 11.5], tgt: [10, 1.05, 11.5] },
    { p: 0.84, pos: [4.3, 0.86, 11.5], tgt: [10, 1.05, 11.5] },          // curtains open
    { p: 0.90, pos: [8.2, 1.4, 11.5], tgt: [14, 1.5, 11.5] },
    { p: 0.96, pos: [12.8, 1.62, 12], tgt: [20, 1.55, 12] },             // terrace
    { p: 1.00, pos: [12.9, 1.62, 12], tgt: [20, 1.55, 12] },
  ],
  '101': [
    { p: 0.30, pos: [0.55, 1.65, 5], tgt: [-4, 1.5, 5] },
    { p: 0.335, pos: [0.15, 1.63, 5], tgt: [-4.5, 1.2, 5.3] },
    { p: 0.38, pos: [-1.55, 1.62, 5], tgt: [-5, 1.0, 5.8] },
    { p: 0.42, pos: [-3.2, 1.55, 4.1], tgt: [-4.0, 0.6, 6.6] },
    { p: 0.46, pos: [-3.2, 1.55, 4.1], tgt: [-4.0, 0.6, 6.6] },
    { p: 0.52, pos: [-4.6, 1.55, 4.4], tgt: [-5.4, 0.8, 3.2] },
    { p: 0.56, pos: [-4.6, 1.55, 4.4], tgt: [-5.4, 0.8, 3.2] },
    { p: 0.62, pos: [-5.8, 1.55, 6.9], tgt: [-7.6, 1.2, 7.7] },
    { p: 0.66, pos: [-5.8, 1.55, 6.9], tgt: [-7.6, 1.2, 7.7] },
    { p: 0.74, pos: [-2.2, 0.84, 6.7], tgt: [-8, 1.3, 6.0] },
    { p: 0.78, pos: [-2.2, 0.84, 6.7], tgt: [-8, 1.3, 6.0] },
    { p: 0.84, pos: [-2.2, 0.84, 6.7], tgt: [-8, 1.3, 6.0] },
    { p: 0.90, pos: [-7.0, 1.5, 6.0], tgt: [-12, 1.1, 6.0] },
    { p: 0.96, pos: [-10.2, 1.45, 5.9], tgt: [-16, 1.0, 6.0] },
    { p: 1.00, pos: [-10.3, 1.45, 5.9], tgt: [-16, 1.0, 6.0] },
  ],
  '301': [
    { p: 0.30, pos: [-0.55, 1.65, 23], tgt: [4, 1.5, 23] },
    { p: 0.335, pos: [-0.15, 1.63, 23], tgt: [4.5, 1.3, 23.4] },
    { p: 0.38, pos: [1.55, 1.62, 23], tgt: [6, 1.3, 23.8] },
    { p: 0.42, pos: [3.9, 1.6, 23.2], tgt: [5.0, 0.8, 25.2] },           // dining
    { p: 0.46, pos: [3.9, 1.6, 23.2], tgt: [5.0, 0.8, 25.2] },
    { p: 0.52, pos: [3.4, 1.55, 20.6], tgt: [2.8, 0.6, 19.5] },          // king bedroom
    { p: 0.56, pos: [3.4, 1.55, 20.6], tgt: [2.8, 0.6, 19.5] },
    { p: 0.62, pos: [8.2, 1.6, 23.2], tgt: [12.5, 1.3, 22.8] },          // living room
    { p: 0.66, pos: [8.2, 1.6, 23.2], tgt: [12.5, 1.3, 22.8] },
    { p: 0.74, pos: [9.0, 1.6, 22.5], tgt: [13.5, 1.3, 22.5] },
    { p: 0.78, pos: [9.0, 1.6, 22.5], tgt: [13.5, 1.3, 22.5] },
    { p: 0.86, pos: [9.0, 1.6, 22.5], tgt: [13.5, 1.3, 22.5] },          // glass wall open
    { p: 0.92, pos: [12.9, 1.62, 22.5], tgt: [20, 1.3, 22.5] },
    { p: 0.97, pos: [14.3, 1.65, 22.0], tgt: [26, 1.0, 22.0] },          // deck, horizon
    { p: 1.00, pos: [14.4, 1.65, 22.0], tgt: [26, 1.0, 22.0] },
  ],
};
// where reveals begin/end and the bed-height comparison view for each room
export const META = {
  '101': { revealA: 0.78, revealB: 0.84, bed: { p: 0.85 }, doorStart: 0.30 },
  '204': { revealA: 0.78, revealB: 0.84, bed: { p: 0.85 }, doorStart: 0.30 },
  '301': { revealA: 0.78, revealB: 0.86, bed: { p: 0.87 }, doorStart: 0.30 },
};
// comparison view from the bed, pillow height, reveal complete
export const BED_VIEW = {
  '101': { pos: [-2.2, 0.84, 6.7], tgt: [-8, 1.3, 6.0] },
  '204': { pos: [4.3, 0.86, 11.5], tgt: [10, 1.05, 11.5] },
  '301': { pos: [2.3, 0.88, 20.0], tgt: [14, 1.1, 21.2] },
};
// tappable labels pinned to real objects
export const LABELS = {
  '204': [
    { id: 'bed', win: [0.40, 0.48], pos: [5.3, 0.72, 11.5], title: 'King bed', text: '180 × 200 cm. Washed-linen sheets, two pillow weights. Included.' },
    { id: 'lounge', win: [0.50, 0.58], pos: [8.6, 0.6, 9.4], title: 'Separate lounge', text: 'Sofa, writing desk and a reading chair. Included.' },
    { id: 'tub', win: [0.60, 0.68], pos: [2.9, 0.62, 14.35], title: 'Soaking tub', text: 'Stone-finish tub with its own tap. Bath salts included; spa credit costs extra.' },
    { id: 'terr', win: [0.88, 1.0], pos: [13.2, 0.45, 12.0], title: '14 m² terrace', text: 'Two loungers, private, east-facing. Breakfast on the terrace is included. Private dinner costs extra.' },
  ],
  '101': [
    { id: 'bed', win: [0.40, 0.48], pos: [-2.8, 0.72, 6.7], title: 'King bed', text: '180 × 200 cm, linen on pale oak. Included.' },
    { id: 'desk', win: [0.50, 0.58], pos: [-5.2, 0.8, 3.35], title: 'Reading desk', text: 'A quiet place for the morning paper. Included.' },
    { id: 'shower', win: [0.60, 0.68], pos: [-7.4, 1.3, 7.6], title: 'Rain shower', text: 'Overhead brass rose, stone floor. Toiletries included.' },
    { id: 'chair', win: [0.88, 1.0], pos: [-11.4, 0.7, 6.6], title: 'Reading chair', text: 'Your own courtyard under the fig tree. Late-checkout lounge access costs extra.' },
  ],
  '301': [
    { id: 'dining', win: [0.40, 0.48], pos: [4.4, 0.8, 24.2], title: 'Dining for six', text: 'Breakfast for four is included. A private chef costs extra.' },
    { id: 'king', win: [0.50, 0.58], pos: [2.9, 0.7, 20], title: 'King bedroom', text: 'Opens through to the living room. Included.' },
    { id: 'living', win: [0.60, 0.7], pos: [8.4, 0.7, 19.3], title: 'Living room', text: 'Sofas for six facing a glass wall that slides away. Included.' },
    { id: 'pool', win: [0.93, 1.0], pos: [15.5, 0.1, 22.6], title: 'Private plunge pool', text: '3.8 × 5.2 m, heated on request. Included. Poolside dining costs extra.' },
  ],
};

const cache = {};
export function route(room) {
  if (cache[room]) return cache[room];
  const d = DOOR[room];
  // corridor keys, then the room route
  const corr = [
    { p: 0.22, pos: [0, 1.65, -1.2], tgt: [0, 1.6, 6] },
    ...d.via.map((v, i) => ({ p: 0.22 + (0.07 * (i + 1)) / (d.via.length + 1), pos: v, tgt: [v[0] + (d.tgt[0] > 0 ? 3 : -3) * 0.15, 1.55, v[2] + 4] })),
  ];
  const keys = [...ARRIVAL.slice(0, -1), ...corr, ...ROUTES[room]];
  const posC = new THREE.CatmullRomCurve3(keys.map(k => V(k.pos)), false, 'centripetal');
  const tgtC = new THREE.CatmullRomCurve3(keys.map(k => V(k.tgt)), false, 'centripetal');
  return (cache[room] = { keys, posC, tgtC });
}
export function sample(room, p, outPos, outTgt) {
  const { keys, posC, tgtC } = route(room); const N = keys.length;
  p = Math.min(1, Math.max(0, p)); let i = 0;
  while (i < N - 2 && p > keys[i + 1].p) i++;
  const a = keys[i], b = keys[i + 1]; let t = (p - a.p) / Math.max(1e-6, b.p - a.p);
  t = t * t * (3 - 2 * t) * 0.65 + t * 0.35;
  const u = (i + t) / (N - 1); posC.getPoint(u, outPos); tgtC.getPoint(u, outTgt);
}
