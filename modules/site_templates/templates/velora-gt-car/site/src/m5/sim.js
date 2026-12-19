// A small, deterministic driving simulation. One authoritative vehicle state feeds the road, wheels, mirrors, lamps, gauges and sound.
// Numbers are illustrative tuning for a demo, NOT manufacturer figures.
export const KMH = 3.6;
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const sstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
export const GEAR_VMAX = [13, 22, 31, 42, 54, 68, 84, 100];     // m/s at redline, per gear (simulated 8-speed)
export const IDLE_RPM = 760, REDLINE = 7000;
export const SIM = {
  aMax: 8.4, vCap: 50 / 1.0,              // m/s^2 launch acceleration; demo speed cap (50 m/s = 180 km/h) so the short road stays usable
  brakeDecel: 10.5, drag0: 0.22, drag2: 0.0011, engineBrake: 0.55,
  reverseMax: 3.6, reverseA: 1.7,
  steerMaxLow: 32 * Math.PI / 180, steerMaxHigh: 4.5 * Math.PI / 180,
  rearMax: 1.5 * Math.PI / 180,            // the brief: rear steering up to 1.5 degrees (illustrative blend, not BMW calibration)
  dtMax: 0.05, sub: 1 / 120,
};
export function createVehicle(geom, route) {
  // geom: wheelbase L, track T, rear axle z in car-local coords (negative), loaded radius per axle, wheel ids order [FL,FR,RL,RR]
  const v = {
    geom, route, engineOn: false, gear: 'P', gearNum: 1, shiftT: 0,
    x: 0, z: 0, yaw: 0, speed: 0, rpm: 0, throttle: 0, brake: 0,
    steerIn: 0, steerFront: 0, steerRear: 0, wheelSteer: [0, 0, 0, 0], assistGain: 1, assist: 1,
    s: 0, lat: 0, headErr: 0, contact: false, travel: [0, 0, 0, 0], spin: [0, 0, 0, 0], odometer: 0, accel: 0,
    ready: false, mMode: 'ROAD', chassis: 'COMFORT',
  };
  const p0 = route.at(0); v.x = p0.x; v.z = p0.z; v.yaw = p0.h;
  return v;
}
export function setGear(v, g) {
  const atRest = Math.abs(v.speed) < 0.15;
  if (g === 'N') { v.gear = 'N'; return true; }
  if (!v.engineOn) return false;
  if ((g === 'P' || g === 'R') && !atRest) return false;
  if (g === 'D' && !atRest && v.gear === 'R') return false;
  v.gear = g; return true;
}
export function startEngine(v) { v.engineOn = true; v.ready = true; v.rpm = IDLE_RPM; }
export function stopEngine(v) { if (Math.abs(v.speed) > 0.15) return false; v.engineOn = false; v.ready = false; v.rpm = 0; v.gear = 'P'; v.throttle = 0; return true; }
function driveAccel(v, thr) {
  const x = Math.abs(v.speed) / SIM.vCap;
  return thr * SIM.aMax * (1 - Math.pow(clamp(x, 0, 1), 1.7)) * (0.55 + 0.45 * sstep(0, 4, Math.abs(v.speed)) );
}
function ackermann(delta, L, T) {
  if (Math.abs(delta) < 1e-5) return [delta, delta];
  const R = L / Math.tan(Math.abs(delta)), s = Math.sign(delta);
  const inner = Math.atan(L / (R - T / 2)), outer = Math.atan(L / (R + T / 2));
  return s > 0 ? [inner, outer] : [-outer, -inner];     // [left wheel, right wheel]; a left turn (positive) makes the LEFT wheel the inner one
}
export function stepVehicle(v, dtRaw, input) {
  let dt = Math.min(Math.max(dtRaw, 0), SIM.dtMax);   // bounded step: a suspended tab never teleports the car
  while (dt > 1e-6) { const h = Math.min(dt, SIM.sub); sub(v, h, input); dt -= h; }
}
function sub(v, dt, inp) {
  const g = v.geom, L = g.wheelbase, T = g.track;
  v.throttle += (clamp(inp.throttle, 0, 1) - v.throttle) * (1 - Math.exp(-dt / 0.12));
  v.brake += (clamp(inp.brake, 0, 1) - v.brake) * (1 - Math.exp(-dt / 0.06));
  const thr = v.brake > 0.04 ? 0 : v.throttle;                      // brake wins
  // ---- longitudinal ----
  const sign = Math.sign(v.speed);
  let a = 0;
  if (v.engineOn) {
    if (v.gear === 'D' && v.shiftT <= 0) a += driveAccel(v, thr);
    if (v.gear === 'R') a -= thr * SIM.reverseA * (1 - clamp(-v.speed / SIM.reverseMax, 0, 1));
  }
  const drag = SIM.drag0 + SIM.drag2 * v.speed * v.speed + (v.engineOn && v.gear === 'D' && thr < 0.02 ? SIM.engineBrake : 0);
  if (v.speed > 0.02) a -= drag; else if (v.speed < -0.02) a += drag;
  if (v.brake > 0.001 && Math.abs(v.speed) > 0.001) a -= sign * v.brake * SIM.brakeDecel;
  // end of the road: a gentle automatic stop so the car never leaves the route
  const toEnd = v.route.total - v.s;
  if (v.speed > 0 && toEnd < 45) { const need = (v.speed * v.speed) / Math.max(2 * (toEnd - 1), 0.5); a -= Math.min(need, 9); }
  const ns = v.speed + a * dt;
  if ((sign > 0 && ns < 0 && a < 0) || (sign < 0 && ns > 0 && a > 0)) v.speed = 0;      // never reverse by braking; coasting stops at zero
  else v.speed = ns;
  if (v.gear === 'P' || (v.brake > 0.2 && Math.abs(v.speed) < 0.04)) { if (Math.abs(v.speed) < 0.5 || v.gear === 'P') v.speed = v.gear === 'P' || v.brake > 0.2 ? 0 : v.speed; }
  if (v.gear === 'D' && v.speed < 0) v.speed = Math.max(v.speed, 0);
  if (v.gear === 'R' && v.speed > 0) v.speed = 0;
  v.speed = clamp(v.speed, -SIM.reverseMax, SIM.vCap);
  v.accel = a;
  // ---- steering ----
  const vs = Math.abs(v.speed);
  const dMax = SIM.steerMaxLow + (SIM.steerMaxHigh - SIM.steerMaxLow) * sstep(0, 45, vs);
  const user = clamp(inp.steer, -1, 1);
  v.steerIn += (user - v.steerIn) * (1 - Math.exp(-dt / 0.07));
  // route-following assist: pure pursuit, strongest when the visitor is not steering, eased back in after release
  const pr = v.route.project(v.x, v.z, v.s);
  v.s = pr.s; v.lat = pr.lat; v.headErr = normAng(v.yaw - pr.h);
  const want = v.assist > 0 ? 1 - Math.min(1, Math.abs(user) * 1.6) : 0;
  v.assistGain += (want - v.assistGain) * (1 - Math.exp(-dt / (want > v.assistGain ? 1.4 : 0.15)));
  let dAssist = 0;
  if (v.speed > 0.3) {
    const Ld = 6 + 0.8 * vs, tp = v.route.at(Math.min(v.route.total, pr.s + Ld));
    const dx = tp.x - v.x, dz = tp.z - v.z, alpha = normAng(Math.atan2(dx, dz) - v.yaw);
    dAssist = Math.atan(2 * L * Math.sin(alpha) / Ld);
  }
  const delta = clamp(v.steerIn * dMax + dAssist * v.assistGain * v.assist, -dMax * 1.05, dMax * 1.05);
  v.steerFront += (delta - v.steerFront) * (1 - Math.exp(-dt / 0.05));
  // rear steering: opposite phase at manoeuvring speed, same phase at speed, never more than rearMax
  const ph = -1 + 2 * sstep(8, 24, vs);
  const rear = ph * SIM.rearMax * clamp(v.steerFront / (15 * Math.PI / 180), -1, 1);
  v.steerRear += (rear - v.steerRear) * (1 - Math.exp(-dt / 0.15));
  const [fl, fr] = ackermann(v.steerFront, L, T), [rl, rr] = ackermann(v.steerRear, L, T);
  v.wheelSteer = [fl, fr, rl, rr];
  // ---- kinematics (reference point: rear axle centre) ----
  const omega = v.speed * (Math.tan(v.steerFront) - Math.tan(v.steerRear)) / L;
  v.omega = omega;
  v.yaw += omega * dt;
  v.x += Math.sin(v.yaw) * v.speed * dt; v.z += Math.cos(v.yaw) * v.speed * dt;
  v.odometer += Math.abs(v.speed) * dt;
  // soft boundaries: the shoulder pushes back and scrubs speed; never through the barrier
  const lim = v.route.def.halfWidth + 1.6; v.contact = false;
  if (Math.abs(v.lat) > lim) {
    const p = v.route.at(v.s), nx = Math.cos(p.h), nz = -Math.sin(p.h), over = Math.abs(v.lat) - lim, sg = Math.sign(v.lat);
    v.x -= nx * sg * over; v.z -= nz * sg * over; v.speed *= 1 - Math.min(1, 2.5 * dt); v.contact = true;
    v.yaw += (p.h - v.yaw) * Math.min(1, 3 * dt);
  }
  // ---- wheels: rolling speed of each contact patch along its own heading; signed ----
  const ws = [[T / 2, L, fl, g.rFront], [-T / 2, L, fr, g.rFront], [T / 2, 0, rl, g.rRear], [-T / 2, 0, rr, g.rRear]];
  for (let i = 0; i < 4; i++) {
    const [xw, zw, dw, R] = ws[i];
    const roll = omega * zw * Math.sin(dw) + (v.speed - omega * xw) * Math.cos(dw);
    v.travel[i] += roll * dt; v.spin[i] += roll * dt / R;
  }
  // ---- engine: automatic gearbox and rpm (simulated) ----
  if (v.shiftT > 0) v.shiftT -= dt;
  if (v.engineOn) {
    const gv = GEAR_VMAX[v.gearNum - 1];
    const moving = v.gear === 'D' || v.gear === 'R';
    let target = IDLE_RPM;
    if (v.gear === 'D' || v.gear === 'R') target = Math.max(IDLE_RPM, Math.abs(v.speed) / gv * REDLINE);
    if (!moving || (v.gear === 'N' || v.gear === 'P')) target = IDLE_RPM + v.throttle * (REDLINE - 1500);
    if (v.gear === 'D' && vs < 3 && v.throttle > 0.05) target = Math.max(target, IDLE_RPM + v.throttle * 2200);   // launch
    const k = v.shiftT > 0 ? 0.25 : 0.1;
    v.rpm += (target - v.rpm) * (1 - Math.exp(-dt / k));
    if (v.gear === 'D' && v.shiftT <= 0) {
      const up = 6200 + 400 * v.throttle, down = 1900;
      if (v.rpm > up && v.gearNum < 8) { v.gearNum++; v.shiftT = 0.28; v.shifted = 1; }
      else if (v.rpm < down && v.gearNum > 1 && vs > 2) { v.gearNum--; v.shiftT = 0.18; }
    }
    if (vs < 1) v.gearNum = 1;
  } else v.rpm = 0;
}
export const normAng = (a) => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };
export { clamp, sstep };
