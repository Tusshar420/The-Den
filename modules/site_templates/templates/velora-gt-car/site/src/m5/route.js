// The private test road: one continuous, traffic-free route described by its curvature. Pure maths, no rendering.
// s = distance along the road in metres. +x is the car's left, heading 0 = +z, positive heading turns left.
export const ROAD = {
  halfWidth: 4.2,            // tarmac half-width (two lanes)
  // [length m, curvature 1/m]  pit exit and straight, sweeping left, short straight, right-hand bend, straight into the underpass, open return stretch
  legs: [[34, 0], [26, 0], [96, 1 / 72], [46, 0], [88, -1 / 58], [64, 0], [70, 1 / 150], [110, 0]],
  pitExitS: 22,              // the bay opening: the car's nose crosses it at about this distance
  underpass: [300, 336],     // s range where the road runs under a bridge
  reverseClearS: 140,        // reversing is only offered on the clear first section
};
const STEP = 0.5;
export function buildRoute(def = ROAD) {
  const xs = [0], zs = [0], hs = [0], ss = [0];
  let x = 0, z = 0, h = 0, s = 0;
  const ks = [];
  for (const [len, k] of def.legs) {
    const n = Math.round(len / STEP);
    for (let i = 0; i < n; i++) { const hm = h + k * STEP * 0.5; x += Math.sin(hm) * STEP; z += Math.cos(hm) * STEP; h += k * STEP; s += STEP; xs.push(x); zs.push(z); hs.push(h); ss.push(s); ks.push(k); }
  }
  ks.push(ks[ks.length - 1] || 0);
  const total = s;
  const clampI = (i) => Math.min(xs.length - 1, Math.max(0, i));
  function at(sv) {                       // pose at distance sv (extrapolates straight before 0 and after the end)
    if (sv <= 0) return { x: Math.sin(0) * sv, z: sv, h: 0, k: 0 };
    if (sv >= total) { const h0 = hs[hs.length - 1], d = sv - total; return { x: xs[xs.length - 1] + Math.sin(h0) * d, z: zs[zs.length - 1] + Math.cos(h0) * d, h: h0, k: 0 }; }
    const f = sv / STEP, i = Math.floor(f), t = f - i, j = clampI(i + 1);
    return { x: xs[i] + (xs[j] - xs[i]) * t, z: zs[i] + (zs[j] - zs[i]) * t, h: hs[i] + (hs[j] - hs[i]) * t, k: ks[clampI(i)] };
  }
  // nearest point on the road to (px,pz), searching near a hint; returns s, signed lateral offset (+ = left of the road direction) and heading
  function project(px, pz, hint = 0) {
    let best = Infinity, bs = hint;
    const lo = Math.max(0, hint - 40), hi = Math.min(total, hint + 40);
    for (let sv = lo; sv <= hi; sv += 1) { const p = at(sv); const d = (p.x - px) ** 2 + (p.z - pz) ** 2; if (d < best) { best = d; bs = sv; } }
    for (let sv = bs - 1; sv <= bs + 1; sv += 0.1) { const p = at(Math.min(total, Math.max(0, sv))); const d = (p.x - px) ** 2 + (p.z - pz) ** 2; if (d < best) { best = d; bs = Math.min(total, Math.max(0, sv)); } }
    const p = at(bs), nx = Math.cos(p.h), nz = -Math.sin(p.h);   // left normal of heading (sin h, cos h) is (cos h, -sin h)
    return { s: bs, lat: (px - p.x) * nx + (pz - p.z) * nz, h: p.h, k: p.k, x: p.x, z: p.z };
  }
  return { total, at, project, def };
}
