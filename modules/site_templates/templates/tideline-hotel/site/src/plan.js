// Pure stay-planner logic: no DOM. Tested in tests/plan.test.js.
import { ROOMS, EXTRAS, FEES } from './data.js';

export const toISO = (d) => d.toISOString().slice(0, 10);
export const parseISO = (s) => { const [y, m, d] = s.split('-').map(Number); return new Date(Date.UTC(y, m - 1, d)); };
export const nightsBetween = (a, b) => Math.round((parseISO(b) - parseISO(a)) / 86400000);
export function nightList(checkIn, checkOut) {
  const out = []; let d = parseISO(checkIn); const end = parseISO(checkOut);
  while (d < end) { out.push(toISO(d)); d = new Date(d.getTime() + 86400000); }
  return out;
}
export const roomById = (id) => ROOMS.find(r => r.id === id);

export function validateStay({ checkIn, checkOut, guests }, today = '2026-12-12') {
  const errors = [];
  if (!checkIn || !checkOut) { errors.push('Choose your arrival and departure dates.'); return errors; }
  if (checkIn < today) errors.push('Arrival cannot be in the past.');
  const n = nightsBetween(checkIn, checkOut);
  if (n < 1) errors.push('Departure must be at least one night after arrival.');
  if (n > 30) errors.push('Stays are limited to 30 nights in this demo.');
  if (!Number.isInteger(guests) || guests < 1) errors.push('At least one guest is needed.');
  if (guests > 4) errors.push('This demo hotel hosts up to 4 guests per stay.');
  return errors;
}

export function availability(room, { checkIn, checkOut }) {
  const nights = nightList(checkIn, checkOut);
  const clash = nights.filter(n => room.blocked.some(([a, b]) => n >= a && n < b));
  return clash.length ? { ok: false, reason: `${room.name} is not available on ${clash[0]}${clash.length > 1 ? ` and ${clash.length - 1} other night${clash.length > 2 ? 's' : ''}` : ''}.` } : { ok: true };
}
export function capacity(room, guests) {
  return guests <= room.maxGuests ? { ok: true } : { ok: false, reason: `${room.name} sleeps up to ${room.maxGuests}. Your party of ${guests} needs a larger room.` };
}
export function canConfirm(room, stay) {
  const v = validateStay(stay); if (v.length) return { ok: false, reason: v[0] };
  const c = capacity(room, stay.guests); if (!c.ok) return c;
  const a = availability(room, stay); if (!a.ok) return a;
  return { ok: true };
}
// Suggested alternatives. Never changes the guest's choices; only lists options.
export function alternatives(stay) {
  return ROOMS.filter(r => canConfirm(r, stay).ok);
}

export function estimate(roomId, stay, extraSel = {}) {
  const room = roomById(roomId); const nights = nightList(stay.checkIn, stay.checkOut);
  const base = nights.length * room.rate; // single nightly rate per night (editable per-night later)
  const lines = [{ label: `${room.name} · ${nights.length} night${nights.length > 1 ? 's' : ''} × ${room.rate}`, amount: base }];
  let extras = 0;
  for (const e of EXTRAS) {
    const q = extraSel[e.id] || 0; if (!q) continue;
    const mult = e.per === 'guest' ? stay.guests * q : q;
    const amt = e.price * mult; extras += amt;
    lines.push({ label: `${e.name} × ${mult}`, amount: amt });
  }
  const subtotal = base + extras;
  const service = Math.round(subtotal * FEES.serviceChargePct / 100);
  const gst = Math.round((subtotal + service) * FEES.gstPct / 100);
  return { room, nights: nights.length, base, extras, subtotal, service, gst, total: subtotal + service + gst, lines };
}
export const rupee = (n) => '₹' + Math.round(n).toLocaleString('en-IN');
// Compare the stay cost (before fees) of two rooms
export function compareStay(a, b, stay) { const ea = estimate(a, stay), eb = estimate(b, stay); return { a: ea, b: eb, diffBase: eb.base - ea.base, diffTotal: eb.total - ea.total }; }
