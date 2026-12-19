import './style.css';
import * as THREE from 'three';
import { buildWorld } from './world.js';
import { sample, META, BED_VIEW, LABELS } from './path.js';
import { ROOMS, EXTRAS, EXPERIENCES } from './data.js';
import { validateStay, canConfirm, alternatives, estimate, compareStay, rupee, roomById, toISO } from './plan.js';

const $ = (s) => document.querySelector(s);
const params = new URLSearchParams(location.search);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const ss = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

// ---------------- state ----------------
const saved = (() => { try { return JSON.parse(localStorage.getItem('tideline-stay') || 'null'); } catch { return null; } })();
const isoOk = (v) => typeof v === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(v);
const stayOk = saved?.stay && isoOk(saved.stay.checkIn) && isoOk(saved.stay.checkOut) && Number.isInteger(saved.stay.guests);
const S = {
  room: ROOMS.some(r => r.id === saved?.room) ? saved.room : '204',
  stay: stayOk ? saved.stay : { checkIn: '2027-03-01', checkOut: '2027-03-03', guests: 2 },
  extras: saved?.extras || {}, itin: saved?.itin || [], savedRooms: saved?.savedRooms || [],
  time: 0, timeTarget: 0, p: 0, target: 0, yaw: 0, yawTarget: 0, revealOverride: null, compare: false,
};
const persist = () => { try { localStorage.setItem('tideline-stay', JSON.stringify({ room: S.room, stay: S.stay, extras: S.extras, itin: S.itin, savedRooms: S.savedRooms })); } catch {} };
const scrollMax = () => document.documentElement.scrollHeight - innerHeight;
const setScrollP = (p, smooth = true) => scrollTo({ top: p * scrollMax(), behavior: smooth && !reduce ? 'smooth' : 'auto' });
addEventListener('scroll', () => { const m = scrollMax(); S.target = m > 0 ? Math.min(1, Math.max(0, scrollY / m)) : 0; }, { passive: true });
S.target = 0;

// ---------------- captions ----------------
function captionFor(p) {
  const r = roomById(S.room); const m = META[S.room];
  if (p < 0.10) return ['Arrival', 'Under the canopy', 'Shade, stone and a door that opens for you.'];
  if (p < 0.20) return ['Reception', 'Your key', 'The number engraved on it is the room you will walk into.'];
  if (p < 0.30) return ['The corridor', `Room ${r.number}`, 'Brass numbers, oak underfoot.'];
  if (p < 0.40) return ['Threshold', r.name, ''];
  if (p < m.revealA - 0.02) return ['The room', r.name, ''];
  if (p < m.revealB + 0.02) return ['The moment', 'Look up', ''];
  return ['What you wake up to', r.view, r.reveal];
}
function updateCaption(p) {
  const [e, t, x] = captionFor(p); const cap = $('#caption');
  if ($('#capTitle').textContent !== t) { $('#capEye').textContent = e; $('#capTitle').textContent = t; $('#capText').textContent = x; }
  cap.classList.toggle('dim', p > 0.36 && p < 0.97 && !(p < META[S.room].revealA - 0.02 && false));
  if (p > 0.97) cap.classList.remove('dim');
}

// ---------------- key box (room selector) ----------------
const keysEl = $('#keys');
function buildKeys() {
  keysEl.innerHTML = '';
  ROOMS.forEach((r) => {
    const b = document.createElement('button'); b.setAttribute('aria-pressed', String(S.room === r.id));
    b.innerHTML = `<b>${r.number}</b><span>${r.name}<br><small class="small">${rupee(r.rate)} / night</small></span>`;
    b.addEventListener('click', () => { chooseRoom(r.id); });
    keysEl.appendChild(b);
  });
}
function chooseRoom(id) {
  S.room = id; persist(); buildKeys(); if (app.world) app.world.setKeyNumber(id); app.world?.positionSun(id); refreshPlan(); refreshRoomCard(); renderPlanner();
}
buildKeys();

// ---------------- room card ----------------
function refreshRoomCard() {
  const r = roomById(S.room);
  $('#rcNum').textContent = `ROOM ${r.number}`; $('#rcName').textContent = r.name; $('#rcSize').textContent = `${r.sizeM2} m²`; $('#rcOcc').textContent = `${r.maxGuests} guest${r.maxGuests > 1 ? 's' : ''}`; $('#rcRate').textContent = rupee(r.rate);
  $('#rcReveal').textContent = `${r.beds} · ${r.bathroom} · ${r.outdoor}.`;
}
refreshRoomCard();

// ---------------- floor plan ----------------
const PLAN = {
  '101': { b: [-15.5, -1.5, 2.6, 9.0], rects: [['bed', -3.9, -1.7, 5.7, 7.7], ['desk', -5.9, -4.5, 3.1, 3.6], ['shower', -8.4, -6.2, 6.8, 8.4], ['courtyard', -15.5, -8.5, 2.6, 9.0, 1]], views: [['Door', 0.30, [-1.5, 5]], ['Bedside', 0.44, [-3.2, 4.1]], ['Desk', 0.54, [-4.6, 4.4]], ['Shower', 0.64, [-5.8, 6.9]], ['Bed', 0.84, [-2.2, 6.7]], ['Courtyard', 0.97, [-10.2, 5.9]]] },
  '204': { b: [1.5, 14.5, 8, 15], rects: [['bed', 4.25, 6.5, 10.55, 12.45], ['lounge', 7.4, 10.0, 8.5, 10.4], ['bath', 1.5, 5.5, 13, 15], ['terrace', 11, 14.5, 10, 14, 1]], views: [['Door', 0.30, [1.5, 11.5]], ['Bedside', 0.44, [3.0, 10.1]], ['Lounge', 0.54, [6.0, 9.4]], ['Bath', 0.64, [4.2, 13.2]], ['Bed', 0.84, [4.3, 11.5]], ['Terrace', 0.97, [12.8, 12]]] },
  '301': { b: [1.5, 18, 17.5, 27.5], rects: [['king', 1.9, 4.1, 19, 21], ['twin', 1.5, 4.6, 25.6, 27.5], ['dining', 3.1, 5.7, 23.6, 24.8], ['living', 7, 11, 18.5, 26.5], ['pool', 13.6, 17.4, 20, 25.2, 1]], views: [['Door', 0.30, [1.5, 23]], ['Dining', 0.44, [3.9, 23.2]], ['Bedroom', 0.54, [3.4, 20.6]], ['Living', 0.64, [8.2, 23.2]], ['Deck', 0.97, [14.3, 22]]] },
};
function refreshPlan() {
  const P = PLAN[S.room], [x0, x1, z0, z1] = P.b; const W = 200, Hh = 140, pad = 10;
  const sx = (W - 2 * pad) / (x1 - x0), sz = (Hh - 2 * pad) / (z1 - z0), k = Math.min(sx, sz);
  const X = (x) => pad + (x - x0) * k, Z = (z) => pad + (z - z0) * k;
  let h = `<rect x="${X(x0)}" y="${Z(z0)}" width="${(x1 - x0) * k}" height="${(z1 - z0) * k}" fill="#efe6d2" stroke="#2a2723" stroke-width="1.5"/>`;
  P.rects.forEach(([n, a, b, c, d, out]) => { h += `<rect x="${X(a)}" y="${Z(c)}" width="${(b - a) * k}" height="${(d - c) * k}" fill="${out ? '#dde6d2' : '#faf6ee'}" stroke="#9a7c47" stroke-width="1" stroke-dasharray="${out ? '3 2' : ''}"/><text x="${X((a + b) / 2)}" y="${Z((c + d) / 2) + 3}" font-size="8" text-anchor="middle" fill="#7a7266" font-family="Georgia,serif">${n}</text>`; });
  h += `<circle id="you" r="5" fill="#9b2c1f" stroke="#fff" stroke-width="1.5"/><text id="youT" font-size="8" fill="#9b2c1f" font-family="sans-serif">You are here</text>`;
  $('#planSvg').innerHTML = h; $('#planSvg').dataset.k = JSON.stringify({ x0, z0, k, pad });
  $('#planViews').innerHTML = ''; P.views.forEach(([n, p]) => { const b = document.createElement('button'); b.textContent = n; b.dataset.p = p; b.addEventListener('click', () => jump(p)); $('#planViews').appendChild(b); });
}
function updateYouAreHere(pos, p) {
  const g = JSON.parse($('#planSvg').dataset.k || '{}'); if (!g.k) return; const P = PLAN[S.room];
  const you = $('#you'), t = $('#youT'); if (!you) return;
  const inb = p >= 0.30; $('#plan').style.opacity = inb ? 1 : 0.0; $('#plan').style.pointerEvents = inb ? 'auto' : 'none';
  const [x0, x1, z0, z1] = P.b; const cx = Math.min(x1, Math.max(x0, pos.x)), cz = Math.min(z1, Math.max(z0, pos.z));
  you.setAttribute('cx', g.pad + (cx - g.x0) * g.k); you.setAttribute('cy', g.pad + (cz - g.z0) * g.k);
  t.setAttribute('x', Math.min(150, g.pad + (cx - g.x0) * g.k + 7)); t.setAttribute('y', g.pad + (cz - g.z0) * g.k - 7);
  let best = null; P.views.forEach(([n, vp]) => { if (p >= vp - 0.04) best = vp; });
  $('#planViews').querySelectorAll('button').forEach(b => b.setAttribute('aria-current', String(best !== null && Math.abs(parseFloat(b.dataset.p) - best) < 1e-6)));
}
refreshPlan();

// ---------------- jumps and fades ----------------
let fadeTimer = 0;
function jump(p, { room, fade = true, reveal = null } = {}) {
  const go = () => { if (room) chooseRoom(room); S.revealOverride = reveal; S.p = S.target = p; setScrollP(p, false); };
  if (fade && !reduce) { $('#fade').classList.add('on'); clearTimeout(fadeTimer); fadeTimer = setTimeout(() => { go(); setTimeout(() => $('#fade').classList.remove('on'), 60); }, 330); } else go();
}
function reveal(p) { const m = META[S.room]; return S.revealOverride !== null ? S.revealOverride : ss(m.revealA, m.revealB, p); }

// ---------------- panels ----------------
const openSheet = (id) => { ['compare', 'planner', 'map'].forEach(k => { $('#' + k).hidden = k !== id; }); };
document.querySelectorAll('[data-close]').forEach(b => b.addEventListener('click', () => { $('#' + b.dataset.close).hidden = true; $('#' + b.dataset.close + 'Btn')?.focus(); }));
addEventListener('keydown', (e) => { if (e.key === 'Escape') { ['compare', 'planner', 'map'].forEach(k => $('#' + k).hidden = true); $('.lcard')?.remove(); } });
$('#btnSkip').addEventListener('click', () => { openSheet('planner'); renderPlanner(); });
$('#plannerBtn').addEventListener('click', () => { openSheet('planner'); renderPlanner(); });
$('#navDates').addEventListener('click', () => { openSheet('planner'); renderPlanner(); });
$('#navMap').addEventListener('click', () => { openSheet('map'); });
$('#navRooms').addEventListener('click', () => { openSheet('planner'); renderPlanner(); });
$('#rcEstimate').addEventListener('click', () => { openSheet('planner'); renderPlanner(); });
$('#dockCorr').addEventListener('click', () => jump(0.30));
$('#rcCompare').addEventListener('click', () => { openCompare(); });
$('#tMorn').addEventListener('click', () => setTimeOfDay(0)); $('#tDusk').addEventListener('click', () => setTimeOfDay(1));
function setTimeOfDay(v) { S.timeTarget = v; $('#tMorn').setAttribute('aria-pressed', String(v === 0)); $('#tDusk').setAttribute('aria-pressed', String(v === 1)); if (reduce) S.time = v; }

// look around
const nudge = (d) => { S.yawTarget = Math.max(-1.2, Math.min(1.2, S.yawTarget + d)); };
$('#lookL').addEventListener('click', () => nudge(0.4)); $('#lookR').addEventListener('click', () => nudge(-0.4)); $('#lookC').addEventListener('click', () => { S.yawTarget = 0; });
{ // intentional horizontal drag
  const cv = $('#gl'); let sx = null, sy = 0, base = 0, locked = false;
  cv.addEventListener('pointerdown', (e) => { sx = e.clientX; sy = e.clientY; base = S.yawTarget; locked = false; });
  addEventListener('pointermove', (e) => { if (sx === null) return; const dx = e.clientX - sx, dy = e.clientY - sy; if (!locked && Math.abs(dx) > 12 && Math.abs(dx) > Math.abs(dy) * 1.4) locked = true; if (locked) S.yawTarget = Math.max(-1.2, Math.min(1.2, base - dx * 0.006)); });
  addEventListener('pointerup', () => { sx = null; });
}

// ---------------- compare from bed ----------------
let cmpRoom = null;
function openCompare() {
  cmpRoom = cmpRoom || S.room; openSheet('compare');
  $('#cmpLead').textContent = 'Same pillow height, same framing. Tap a room to look from its bed. Prices are for your whole selected stay.';
  const tabs = $('#cmpTabs'); tabs.innerHTML = '';
  ROOMS.forEach(r => { const b = document.createElement('button'); b.setAttribute('role', 'tab'); b.setAttribute('aria-selected', String(r.id === S.room)); b.innerHTML = `<b>${r.number}</b><br><span class="small">${r.name}</span>`; b.addEventListener('click', () => { switchCompare(r.id); }); tabs.appendChild(b); });
  switchCompare(S.room, true);
}
function switchCompare(id, first) {
  const prev = S.room; $('#cmpTabs').querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-selected', String(ROOMS[i].id === id)));
  const go = () => { chooseRoom(id); S.revealOverride = 1; S.compare = true; const p = META[id].bed.p; S.p = S.target = p; setScrollP(p, false); };
  if (first || id === prev) { go(); } else if (reduce) go(); else { $('#fade').classList.add('on'); setTimeout(() => { go(); setTimeout(() => $('#fade').classList.remove('on'), 60); }, 330); }
  const cur = roomById(id), base = roomById(prev === id ? '101' : prev);
  const ref = roomById('101'); const stay = S.stay; const e = estimate(id, stay);
  const diff = id === '101' ? null : compareStay('101', id, stay);
  const ok = canConfirm(cur, stay);
  $('#cmpBody').innerHTML = `<p class="big">${cur.name}</p><p>${cur.view}. ${cur.reveal}</p><p>${stay.checkIn} → ${stay.checkOut}, ${stay.guests} guest${stay.guests > 1 ? 's' : ''}: <b>${rupee(e.base)}</b> for ${e.nights} night${e.nights > 1 ? 's' : ''} before fees.</p>${diff ? `<p><b>${rupee(diff.diffBase)} more</b> than the Garden Courtyard King for the whole stay. That buys: ${cur.outdoor.toLowerCase()}, ${cur.sizeM2 - ref.sizeM2} m² more space.</p>` : '<p>This is the starting room for comparison.</p>'}${ok.ok ? '' : `<p class="err">${ok.reason}</p>`}<div class="rcbtns"><button class="pill" id="cmpEnter">Walk into this room</button><button class="pill" id="cmpCorr">Return to the corridor</button><button class="pill solid" id="cmpEst">Go to the estimate</button></div>`;
  $('#cmpEnter').onclick = () => { $('#compare').hidden = true; S.revealOverride = null; S.compare = false; jump(0.30); };
  $('#cmpCorr').onclick = () => { $('#compare').hidden = true; S.revealOverride = null; S.compare = false; jump(0.30, { fade: true }); };
  $('#cmpEst').onclick = () => { openSheet('planner'); renderPlanner(); };
}
$('#compare').querySelector('[data-close]').addEventListener('click', () => { S.revealOverride = null; S.compare = false; });

// ---------------- planner ----------------
function renderPlanner() {
  const st = S.stay; $('#ci').value = st.checkIn; $('#co').value = st.checkOut; $('#gu').value = st.guests;
  const errs = validateStay(st, toISO(new Date())); $('#stayErr').textContent = errs[0] || '';
  const grid = $('#roomsCmp'); grid.innerHTML = '';
  const valid = errs.length === 0;
  const shown = ROOMS.slice(0, 3);
  shown.forEach((r) => {
    const div = document.createElement('div'); div.className = 'rc'; div.setAttribute('aria-pressed', String(r.id === S.room));
    const c = valid ? canConfirm(r, st) : { ok: false, reason: 'Fix the dates to see availability.' };
    const e = valid ? estimate(r.id, st) : null;
    div.innerHTML = `<b>${r.number} · ${r.name}</b><span class="small">${r.sizeM2} m² · sleeps ${r.maxGuests}</span><span class="small">${r.beds}</span>${e ? `<span><b>${rupee(e.base)}</b> <span class="small">${e.nights} night${e.nights > 1 ? 's' : ''}, before fees</span></span>` : ''}<span class="${c.ok ? 'ok' : 'no'}">${c.ok ? 'Available for your party' : c.reason}</span><ul>${r.inclusions.slice(0, 3).map(i => `<li>${i}</li>`).join('')}</ul><span class="small">${r.cancellation}</span>`;
    const pick = document.createElement('button'); pick.className = 'pill'; pick.textContent = r.id === S.room ? 'Selected' : 'Select'; pick.disabled = !c.ok;
    pick.addEventListener('click', () => { S.room = r.id; chooseRoom(r.id); renderPlanner(); });
    const sv = document.createElement('button'); sv.className = 'pill'; sv.textContent = S.savedRooms.includes(r.id) ? 'Saved ✓' : 'Save room'; sv.addEventListener('click', () => { S.savedRooms = S.savedRooms.includes(r.id) ? S.savedRooms.filter(x => x !== r.id) : [...S.savedRooms, r.id]; persist(); renderPlanner(); });
    div.append(pick, sv); grid.appendChild(div);
  });
  // diff line vs 101 and suggestions without changing the guest's choices
  const sel = roomById(S.room);
  if (valid) {
    const c = canConfirm(sel, st);
    if (!c.ok) { const alts = alternatives(st).map(a => `${a.number} ${a.name}`); $('#diffLine').textContent = `${c.reason} ${alts.length ? 'Rooms that fit: ' + alts.join(', ') + '.' : 'No room fits those dates and party size.'} Your selection has not been changed.`; }
    else if (S.room !== '101') { const d = compareStay('101', S.room, st); $('#diffLine').textContent = `${sel.name} is ${rupee(d.diffBase)} more than the Garden Courtyard King for your whole stay, before fees.`; }
    else $('#diffLine').textContent = '';
  } else $('#diffLine').textContent = '';
  // extras
  const ex = $('#extras'); ex.innerHTML = '';
  EXTRAS.forEach(x => { const l = document.createElement('label'); l.innerHTML = `<span>${x.name}<br><small class="small">${rupee(x.price)}${x.per === 'guest' ? ' per guest' : ''}</small></span>`; const i = document.createElement('input'); i.type = 'number'; i.min = 0; i.max = 5; i.value = S.extras[x.id] || 0; i.setAttribute('aria-label', x.name + ' quantity'); i.addEventListener('change', () => { S.extras[x.id] = Math.max(0, Math.min(5, parseInt(i.value || '0', 10))); persist(); renderPlanner(); }); l.appendChild(i); ex.appendChild(l); });
  // itinerary
  const it = $('#itin'); it.innerHTML = S.itin.length ? '' : '<li><span class="small">Nothing yet. Open the property map to add experiences.</span></li>';
  S.itin.forEach(id => { const x = EXPERIENCES.find(e => e.id === id); if (!x) return; const li = document.createElement('li'); li.innerHTML = `<span>${x.name}</span>`; const b = document.createElement('button'); b.textContent = 'Remove'; b.setAttribute('aria-label', 'Remove ' + x.name); b.addEventListener('click', () => { S.itin = S.itin.filter(i => i !== id); persist(); renderPlanner(); }); li.appendChild(b); it.appendChild(li); });
  // estimate
  const est = $('#est');
  if (valid && canConfirm(sel, st).ok) {
    const e = estimate(S.room, st, S.extras);
    est.innerHTML = e.lines.map(l => `<tr><td>${l.label.replace(/× (\d+)$/, '× $1')}</td><td>${rupee(l.amount)}</td></tr>`).join('') + `<tr><td>Subtotal</td><td>${rupee(e.subtotal)}</td></tr><tr><td>Service charge (demo, 10%)</td><td>${rupee(e.service)}</td></tr><tr><td>GST (demo, 18%)</td><td>${rupee(e.gst)}</td></tr><tr class="tot"><td>Estimated total</td><td>${rupee(e.total)}</td></tr>`;
    $('#btnDl').disabled = false; $('#btnSaveStay').disabled = false;
  } else { est.innerHTML = '<tr><td class="small">No estimate yet. Choose valid dates and a room that fits your party.</td></tr>'; $('#btnDl').disabled = true; $('#btnSaveStay').disabled = true; }
}
['ci', 'co'].forEach(id => $('#' + id).addEventListener('change', () => { S.stay.checkIn = $('#ci').value; S.stay.checkOut = $('#co').value; persist(); renderPlanner(); }));
$('#gu').addEventListener('change', () => { S.stay.guests = parseInt($('#gu').value, 10); persist(); renderPlanner(); });
$('#btnSaveStay').addEventListener('click', () => { persist(); $('#planMsg').textContent = 'Saved on this device. Dates, party size, extras, saved rooms and itinerary come back when you return.'; });
$('#btnDl').addEventListener('click', () => {
  const e = estimate(S.room, S.stay, S.extras); const r = e.room;
  const it = S.itin.map(id => EXPERIENCES.find(x => x.id === id)?.name).filter(Boolean);
  const html = `<!doctype html><meta charset="utf-8"><title>TIDELINE stay summary (demo)</title><style>body{font:15px/1.5 Georgia,serif;max-width:640px;margin:40px auto;padding:0 18px;color:#2a2723}h1{letter-spacing:.3em;font-weight:400}td{padding:6px 0;border-bottom:1px solid #ddd}td:last-child{text-align:right}.d{background:#efe5cf;padding:8px 12px;font:13px sans-serif}.t td{font-size:20px}</style>
<h1>TIDELINE</h1><p class="d">DEMONSTRATION ONLY. Nothing has been booked or paid. TIDELINE is a fictional hotel.</p>
<h2>${r.number} · ${r.name}</h2><p>${S.stay.checkIn} → ${S.stay.checkOut} · ${e.nights} night(s) · ${S.stay.guests} guest(s)</p>
<h3>Included</h3><ul>${r.inclusions.map(i => `<li>${i}</li>`).join('')}</ul><h3>Cancellation</h3><p>${r.cancellation}</p>
<h3>Itinerary</h3>${it.length ? `<ul>${it.map(i => `<li>${i}</li>`).join('')}</ul>` : '<p>No experiences added.</p>'}
<h3>Estimate</h3><table>${e.lines.map(l => `<tr><td>${l.label}</td><td>${rupee(l.amount)}</td></tr>`).join('')}<tr><td>Subtotal</td><td>${rupee(e.subtotal)}</td></tr><tr><td>Service charge (demo 10%)</td><td>${rupee(e.service)}</td></tr><tr><td>GST (demo 18%)</td><td>${rupee(e.gst)}</td></tr><tr class="t"><td>Estimated total</td><td>${rupee(e.total)}</td></tr></table>`;
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([html], { type: 'text/html' })); a.download = `tideline-stay-${r.number}-${S.stay.checkIn}.html`; a.click(); $('#planMsg').textContent = 'Summary downloaded.';
});

// ---------------- property map ----------------
{
  const spots = { beach: [70, 240], restaurant: [200, 110], spa: [310, 150], pool: [300, 230], r101: [130, 120], r204: [235, 175], r301: [330, 90] };
  let h = `<path d="M0 270 Q100 240 200 262 T400 250 V300 H0Z" fill="#b8d6dc"/><path d="M60 250 Q120 200 190 180 T320 150" fill="none" stroke="#9a7c47" stroke-width="2.5" stroke-dasharray="6 5"/>`;
  h += `<rect x="90" y="70" width="270" height="130" rx="10" fill="#f6efdf" stroke="#2a2723" stroke-width="2" stroke-linejoin="round"/><ellipse cx="130" cy="120" rx="30" ry="22" fill="#cfe0bb" stroke="#6f8a52" stroke-width="1.5"/><text x="130" y="152" text-anchor="middle" font-size="10" font-family="Georgia,serif" fill="#6a6256">courtyard</text>`;
  const pts = [['beach', 'Beach path'], ['restaurant', 'Restaurant'], ['spa', 'Spa'], ['pool', 'Pool'], ['r101', '101'], ['r204', '204'], ['r301', '301']];
  pts.forEach(([k, n]) => { const [x, y] = spots[k]; const exp = EXPERIENCES.find(e => e.where === k); h += `<g class="mp" tabindex="0" role="button" aria-label="${exp ? 'Add ' + exp.name : 'Room ' + n}" data-k="${k}"><circle cx="${x}" cy="${y}" r="9" fill="#fff" stroke="#2a2723" stroke-width="1.5"/><text x="${x}" y="${y + 24}" text-anchor="middle" font-size="11" font-family="Georgia,serif" fill="#2a2723">${n}</text></g>`; });
  $('#mapSvg').innerHTML = h;
  $('#mapSvg').addEventListener('click', (e) => { const g = e.target.closest('.mp'); if (!g) return; const k = g.dataset.k; const exp = EXPERIENCES.find(x => x.where === k); if (exp) addItin(exp.id); else if (/^r\d+/.test(k)) { $('#map').hidden = true; jump(0.30, { room: k.slice(1) }); } });
  $('#mapSvg').addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); e.target.closest('.mp')?.dispatchEvent(new MouseEvent('click', { bubbles: true })); } });
  const list = $('#mapList');
  EXPERIENCES.forEach(x => { const d = document.createElement('div'); d.className = 'xt'; d.innerHTML = `<span>${x.name}<br><small class="small">${x.note}</small></span>`; const b = document.createElement('button'); b.className = 'pill'; b.textContent = 'Add'; b.addEventListener('click', () => addItin(x.id)); d.appendChild(b); list.appendChild(d); });
}
function addItin(id) { if (!S.itin.includes(id)) { S.itin.push(id); persist(); } renderPlanner(); }

// ---------------- 3D ----------------
const app = { world: null };
const noGL = (() => { if (params.has('nogl')) return true; try { const c = document.createElement('canvas'); return !(c.getContext('webgl2') || c.getContext('webgl')); } catch { return true; } })();
const STILLS = ['arrival', 'key', 'door', 'bed', 'reveal'];
const stopsOf = () => [0.0, 0.15, 0.30, 0.42, 0.62, 0.74, META[S.room].revealB + 0.02, 1.0];
function stillFor(p) { if (p < 0.12) return 'arrival'; if (p < 0.22) return 'key'; if (p < 0.38) return 'door'; if (p < META[S.room].revealA) return 'bed'; return 'reveal'; }

function startStills() {
  $('#gl').style.display = 'none'; $('#poster').classList.add('gone'); const im = $('#still'); im.hidden = false; im.alt = 'A matched still view of the hotel';
  $('.lookbar').hidden = true;
  const note = document.createElement('p'); note.className = 'small'; note.style.cssText = 'position:fixed;top:64px;left:0;right:0;text-align:center;z-index:9;background:#faf6eecc;padding:4px'; note.textContent = '3D is not available here, so you are seeing matched still views. Room details, comparison and the planner all work.'; document.body.appendChild(note);
  const tick = () => { const p = S.target; const key = `${S.room}-${S.time > 0.5 ? 'dusk-' : ''}${stillFor(p)}`; const src = `./stills/${key}.jpg`; if (!im.src.endsWith(src.slice(1))) im.src = src; frameUI(p, null); requestAnimationFrame(tick); };
  im.onerror = () => { im.style.background = 'linear-gradient(#cfe0e6,#e9dcc0)'; im.removeAttribute('src'); };
  tick();
}

function frameUI(p, camPos) {
  updateCaption(p);
  $('#keybox').hidden = !(p > 0.10 && p < 0.235);
  const showCard = (p >= 0.38 && p < 0.76) || p >= 0.995; $('#roomcard').hidden = !(showCard && ($('#planner').hidden && $('#compare').hidden && $('#map').hidden));
  $('#dockCorr').hidden = p < 0.34;
  $('#lookbar').style.display = p > 0.05 ? '' : 'none';
  if (camPos) updateYouAreHere(camPos, p); else updateYouAreHere(new THREE.Vector3(), p);
  if (S.compare && $('#compare').hidden) { S.compare = false; S.revealOverride = null; }
}

if (noGL) startStills(); else start3D();

function start3D() {
  const canvas = $('#gl'); let renderer;
  try { renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: params.has('capture') }); } catch { startStills(); return; }
  const lowEnd = (navigator.hardwareConcurrency || 4) <= 4 || innerWidth < 700;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0; renderer.outputColorSpace = THREE.SRGBColorSpace;
  let dpr = Math.min(devicePixelRatio, lowEnd ? 1.5 : 2); renderer.setPixelRatio(dpr);
  const world = buildWorld(renderer, lowEnd ? 'mid' : 'high'); app.world = world;
  const { scene } = world;
  const camera = new THREE.PerspectiveCamera(58, 1, 0.05, 1500);
  function resize() { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.fov = camera.aspect < 0.8 ? 78 : camera.aspect < 1.2 ? 66 : 58; camera.updateProjectionMatrix(); }
  addEventListener('resize', resize); resize();
  world.setKeyNumber(S.room); world.setTime(0);
  window.__tide = { S, camera, world, jump, chooseRoom };

  // labels
  const layer = $('#labels'); let labelEls = [];
  function buildLabels() { layer.innerHTML = ''; labelEls = (LABELS[S.room] || []).map(l => { const b = document.createElement('button'); b.className = 'lb'; b.setAttribute('aria-label', l.title); b.addEventListener('click', () => { $('.lcard')?.remove(); const c = document.createElement('div'); c.className = 'lcard'; c.innerHTML = `<button class="x" style="position:absolute;right:2px;top:0" aria-label="Close">×</button><h3>${l.title}</h3><p>${l.text}</p>`; c.querySelector('.x').onclick = () => c.remove(); document.body.appendChild(c); }); layer.appendChild(b); b.style.pointerEvents = 'none'; return { ...l, el: b, v: new THREE.Vector3(...l.pos) }; }); }
  let labelRoom = ''; const tmp = new THREE.Vector3();
  const pos = new THREE.Vector3(), tgt = new THREE.Vector3(), dir = new THREE.Vector3();
  let last = performance.now();
  const wasReveal = { v: -1 };
  let slow = 0;
  function frame(now) {
    requestAnimationFrame(frame);
    if (window.__pause) return;
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (dt > 0.05) slow++; else slow = Math.max(0, slow - 0.05); if (slow > 40 && dpr > 1) { dpr = 1; renderer.setPixelRatio(1); resize(); slow = 0; }
    // reduced motion: snap to stops
    let tp = S.target; if (reduce) { const st = stopsOf(); tp = st.reduce((b, x) => (Math.abs(x - tp) < Math.abs(b - tp) ? x : b), st[0]); }
    S.p = reduce ? tp : S.p + (tp - S.p) * (1 - Math.exp(-dt * 5.5)); if (Math.abs(S.p - tp) < 5e-5) S.p = tp;
    S.time += (S.timeTarget - S.time) * (reduce ? 1 : 1 - Math.exp(-dt * 2.6)); if (Math.abs(S.time - S.timeTarget) < 0.002) S.time = S.timeTarget;
    S.yaw += (S.yawTarget - S.yaw) * (1 - Math.exp(-dt * 8));
    if (Math.abs(S.p - (S.lastP ?? -1)) > 0.0008 && S.yawTarget !== 0 && !S.dragHold) { S.yawTarget *= 0.9; if (Math.abs(S.yawTarget) < 0.02) S.yawTarget = 0; } S.lastP = S.p;
    world.setTime(Math.round(S.time * 500) / 500);
    const rv = reveal(S.p);
    world.applyState({ p: S.p, room: S.room, reveal: rv, doorStart: META[S.room].doorStart });
    sample(S.room, S.p, pos, tgt);
    // portrait screens: stand a touch further back outside narrow corridors is not needed; widen fov instead
    dir.copy(tgt).sub(pos); if (S.yaw) dir.applyAxisAngle(new THREE.Vector3(0, 1, 0), S.yaw);
    camera.position.copy(pos); camera.lookAt(tmp.copy(pos).add(dir));
    if (!reduce) camera.position.y += Math.sin(now / 1400) * 0.003;
    if (labelRoom !== S.room) { labelRoom = S.room; buildLabels(); }
    labelEls.forEach(l => { const on = S.p >= l.win[0] && S.p <= l.win[1]; tmp.copy(l.v).project(camera); const vis = on && tmp.z < 1 && Math.abs(tmp.x) < 1 && Math.abs(tmp.y) < 1; l.el.style.left = ((tmp.x * 0.5 + 0.5) * innerWidth) + 'px'; l.el.style.top = ((-tmp.y * 0.5 + 0.5) * innerHeight) + 'px'; l.el.classList.toggle('on', vis); l.el.style.pointerEvents = vis ? 'auto' : 'none'; });
    frameUI(S.p, pos);
    renderer.render(scene, camera);
    if (!app.ready) { app.ready = true; $('#poster').classList.add('gone'); }
  }
  requestAnimationFrame(frame);
}
