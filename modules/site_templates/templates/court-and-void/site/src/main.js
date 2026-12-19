import './style.css';
import { STUDIO, TYPES, PROJECTS } from './data.js';
import { buildFacade } from './facade.js';
import { roomSVG, projectSVG } from './roomart.js';

const $ = (s, r = document) => r.querySelector(s);
const main = $('#main');
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

// ---------- persistent state ----------
const load = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
const state = {
  shortlist: load('cv-short', []).filter(s => PROJECTS.some(p => p.slug === s)),
  filter: load('cv-filter', { type: 'All', era: 'All', sort: 'new' }),
  brief: load('cv-brief', { name: '', text: '' }),
};
const save = () => { localStorage.setItem('cv-short', JSON.stringify(state.shortlist)); localStorage.setItem('cv-filter', JSON.stringify(state.filter)); localStorage.setItem('cv-brief', JSON.stringify(state.brief)); };
const ERAS = { All: [0, 9999], '2025–26': [2025, 2026], '2023–24': [2023, 2024], '2021–22': [2021, 2022] };
export const visible = (f = state.filter) => PROJECTS.filter(p => (f.type === 'All' || p.type === f.type) && p.year >= ERAS[f.era][0] && p.year <= ERAS[f.era][1]).sort((a, b) => f.sort === 'new' ? b.year - a.year || a.name.localeCompare(b.name) : a.name.localeCompare(b.name));

// ---------- router ----------
let archiveScroll = 0; let facadeCtl = null; let heroCleanup = null;
function route() {
  const h = location.hash.replace(/^#\/?/, '');
  heroCleanup?.(); heroCleanup = null;
  document.querySelectorAll('.bar nav a').forEach(a => a.removeAttribute('aria-current'));
  if (h.startsWith('p/')) return viewProject(h.slice(2).split('/')[0], h.split('/')[2]);
  if (h === 'archive') { document.querySelector('.bar nav a[href="#/archive"]').setAttribute('aria-current', 'page'); return viewArchive(); }
  if (h === 'studio') { document.querySelector('.bar nav a[href="#/studio"]').setAttribute('aria-current', 'page'); return viewStudio(); }
  return viewHome();
}
addEventListener('hashchange', route);

// ---------- home with the line→facade hero ----------
function viewHome() {
  document.title = 'COURT & VOID — Rooms are made of what we leave out';
  main.innerHTML = `<section class="hero" id="hero" aria-label="A drawing becomes a facade"><div class="stick"><div><h1>Rooms are made of what we <em>leave out.</em></h1><p class="cap">Scroll. A line drawing becomes a building. Concept studio, fictional projects.</p><div class="steps" id="steps"><span>01 Grid</span><span>02 Line</span><span>03 Mass &amp; glass</span><span>04 Shadow</span></div></div><svg id="facade" role="img" aria-label="Elevation drawing becoming a finished facade"></svg></div><div class="scrollcue" aria-hidden="true">Scroll ↓</div><button class="skipf" id="skipHero">Skip to archive</button></section>
  <section class="intro"><h2>We design the quiet between things: a court, a slot of light, a threshold you can feel with your shoulder.</h2><p>Ten concept projects across housing, culture, work and landscape. Every project page lets you navigate by its plan: pick a room, read why it is the way it is.</p><div class="counts"><div><b>${PROJECTS.length}</b>Projects</div><div><b>${TYPES.length}</b>Types</div><div><b>${PROJECTS.reduce((a, p) => a + p.rooms.length, 0)}</b>Rooms to enter</div><div><b>1</b>Brief to export</div></div></section>
  <section class="arch" style="min-height:0;padding-top:0"><p class="note">Recent work</p><ul class="rows" style="list-style:none;padding:0">${PROJECTS.slice(0, 4).map((p, i) => `<li><a class="row" href="#/p/${p.slug}"><span class="no">${String(i + 1).padStart(2, '0')}</span><span class="t">${esc(p.name)}</span><span class="m y">${p.year}</span><span class="m">${p.type}</span></a></li>`).join('')}</ul><p style="margin-top:24px"><a class="btn" style="text-decoration:none;display:inline-block" href="#/archive">Open the archive</a></p></section>`;
  const svg = $('#facade'); facadeCtl = buildFacade(svg);
  const hero = $('#hero'); const steps = [...document.querySelectorAll('#steps span')];
  const upd = () => {
    const r = hero.getBoundingClientRect(); const t = reduce ? 1 : Math.min(1, Math.max(0, -r.top / (hero.offsetHeight - innerHeight)));
    facadeCtl.set(t); const st = facadeCtl.stage(t); steps.forEach((s, i) => s.classList.toggle('on', i <= st));
  };
  upd(); const on = () => requestAnimationFrame(upd); addEventListener('scroll', on, { passive: true }); addEventListener('resize', on);
  heroCleanup = () => { removeEventListener('scroll', on); removeEventListener('resize', on); };
  $('#skipHero').addEventListener('click', () => { location.hash = '#/archive'; });
  scrollTo(0, 0);
}

// ---------- archive ----------
function viewArchive(restore = true) {
  document.title = 'Archive — COURT & VOID';
  main.innerHTML = `<section class="arch"><h1>Archive</h1><div class="filters" role="group" aria-label="Filters"><div class="grp" id="gType"><span class="lab">Type</span></div><div class="grp" id="gEra"><span class="lab">Years</span></div><div class="grp" id="gSort"><span class="lab">Sort</span></div></div><p class="count" id="count" role="status"></p><div class="list"><ul class="rows" id="rows"></ul><aside class="preview" id="preview" aria-hidden="true"></aside></div></section>`;
  const mk = (id, vals, key) => { const g = $(id); vals.forEach(([v, l]) => { const b = document.createElement('button'); b.className = 'chip'; b.dataset.v = v; b.textContent = l; b.setAttribute('aria-pressed', String(state.filter[key] === v)); b.addEventListener('click', () => { state.filter[key] = v; save(); g.querySelectorAll('.chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.v === v))); draw(); }); g.appendChild(b); }); };
  mk('#gType', [['All', 'All'], ...TYPES.map(t => [t, t])], 'type'); mk('#gEra', Object.keys(ERAS).map(e => [e, e === 'All' ? 'All' : e]), 'era'); mk('#gSort', [['new', 'Newest'], ['az', 'A–Z']], 'sort');
  function draw() {
    const list = visible(); $('#count').textContent = `${list.length} of ${PROJECTS.length} projects`;
    const rows = $('#rows'); rows.innerHTML = list.length ? '' : '<li class="empty">Nothing matches those filters. Clear one to see more.</li>';
    list.forEach((p, i) => {
      const li = document.createElement('li'); li.innerHTML = `<div class="row"><span class="no">${String(i + 1).padStart(2, '0')}</span><a class="t" href="#/p/${p.slug}">${esc(p.name)}</a><span class="m">${p.type} · ${p.year}</span><button class="star" aria-pressed="${state.shortlist.includes(p.slug)}" aria-label="Add ${esc(p.name)} to design brief">${state.shortlist.includes(p.slug) ? 'Added' : 'Add'}</button></div>`;
      const show = () => { $('#preview').innerHTML = projectSVG(p) + `<span class="pc">${esc(p.name)} · concept elevation</span>`; };
      li.addEventListener('mouseenter', show); li.addEventListener('focusin', show);
      li.querySelector('.star').addEventListener('click', (e) => { toggleShort(p.slug); const b = e.currentTarget; b.setAttribute('aria-pressed', String(state.shortlist.includes(p.slug))); b.textContent = state.shortlist.includes(p.slug) ? 'Added' : 'Add'; });
      rows.appendChild(li);
    });
    if (list[0]) $('#preview').innerHTML = projectSVG(list[0]) + `<span class="pc">${esc(list[0].name)} · concept elevation</span>`; else $('#preview').innerHTML = '';
  }
  draw();
  if (restore) requestAnimationFrame(() => scrollTo(0, history.state?.arch ?? archiveScroll));
}
addEventListener('scroll', () => { if (location.hash === '#/archive') { archiveScroll = scrollY; history.replaceState({ ...(history.state || {}), arch: scrollY }, ''); } }, { passive: true });

// ---------- project ----------
function viewProject(slug, roomId) {
  const i = PROJECTS.findIndex(p => p.slug === slug); const p = PROJECTS[i];
  if (!p) { location.hash = '#/archive'; return; }
  document.title = `${p.name} — COURT & VOID`;
  const prev = PROJECTS[(i + PROJECTS.length - 1) % PROJECTS.length], next = PROJECTS[(i + 1) % PROJECTS.length];
  const cur = p.rooms.find(r => r.id === roomId) || p.rooms[0];
  const W = 14, Hh = 11, k = 100 / 14;
  main.innerHTML = `<article class="proj"><button class="back" id="back">← Back to archive</button><h1>${esc(p.name)}</h1>
  <div class="facts"><div><b>Type</b>${p.type}</div><div><b>Year</b>${p.year}</div><div><b>Place</b>${esc(p.place)}</div><div><b>Area</b>${p.area.toLocaleString('en-IN')} m²</div><div><b>Status</b>Concept</div></div>
  <p class="lead">${esc(p.brief)}</p>
  <div class="planwrap"><div><div class="plan"><svg id="planSvg" viewBox="0 0 ${W * 10} ${Hh * 10}" role="group" aria-label="Floor plan. Choose a room."></svg></div><div class="rbtns" id="rbtns" role="group" aria-label="Rooms"></div></div>
  <div><div class="photo" id="photo"></div><div class="notes" id="notes" aria-live="polite"></div></div></div>
  <nav class="pn" aria-label="Projects"><a href="#/p/${prev.slug}">← ${esc(prev.name)}</a><button class="star" id="addBtn" aria-pressed="${state.shortlist.includes(p.slug)}">${state.shortlist.includes(p.slug) ? 'In design brief' : 'Add to design brief'}</button><a href="#/p/${next.slug}">${esc(next.name)} →</a></nav></article>`;
  const svg = $('#planSvg');
  p.rooms.forEach(r => { const g = document.createElementNS('http://www.w3.org/2000/svg', 'g'); g.setAttribute('class', 'rm'); g.setAttribute('tabindex', '0'); g.setAttribute('role', 'button'); g.setAttribute('aria-label', `${r.name}, open photograph and notes`); g.dataset.id = r.id; g.innerHTML = `<rect x="${r.x * 10}" y="${r.y * 10}" width="${r.w * 10}" height="${r.h * 10}"/><text x="${(r.x + r.w / 2) * 10}" y="${(r.y + r.h / 2) * 10 + 2.5}">${esc(r.name)}</text>`; g.addEventListener('click', () => pick(r.id)); g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(r.id); } }); svg.appendChild(g); const b = document.createElement('button'); b.textContent = r.name; b.dataset.id = r.id; b.addEventListener('click', () => pick(r.id)); $('#rbtns').appendChild(b); });
  function pick(id) { const r = p.rooms.find(x => x.id === id); svg.querySelectorAll('.rm').forEach(g => g.setAttribute('aria-selected', String(g.dataset.id === id))); $('#rbtns').querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.id === id))); $('#photo').innerHTML = roomSVG(p, r) + `<span class="pc">${esc(r.name)} · concept illustration</span>`; $('#notes').innerHTML = `<h3>${esc(r.name)}</h3><p>${esc(r.notes)}</p><p class="note">Ceiling ${r.ceil} m · ${r.light === 'none' ? 'no daylight' : 'light from ' + r.light} · ${r.mat}</p>`; history.replaceState(history.state, '', `#/p/${p.slug}/${id}`); }
  pick(cur.id);
  $('#back').addEventListener('click', () => { const hs = history.state; location.hash = '#/archive'; });
  $('#addBtn').addEventListener('click', (e) => { toggleShort(p.slug); e.currentTarget.setAttribute('aria-pressed', String(state.shortlist.includes(p.slug))); e.currentTarget.textContent = state.shortlist.includes(p.slug) ? 'In design brief' : 'Add to design brief'; });
  scrollTo(0, 0);
}

function viewStudio() {
  document.title = 'Studio — COURT & VOID';
  main.innerHTML = `<section class="studio"><h1>Studio</h1><p>COURT &amp; VOID is a concept studio. It does not exist, and neither do its clients: every project, place and figure on this site is invented to show how an architecture practice can present work online.</p><p>The site is built to do three things well: let a drawing become a building as you scroll, let you move through a project by its plan, and let you collect what you like into a design brief you can send to a real architect.</p><p class="note">Imagery on this site is generated in code (concept illustrations), not photography. No stock images, fonts or text have been copied from other sites.</p></section>`;
  scrollTo(0, 0);
}

// ---------- shortlist & brief ----------
function toggleShort(slug) { state.shortlist = state.shortlist.includes(slug) ? state.shortlist.filter(s => s !== slug) : [...state.shortlist, slug]; save(); updateShort(); }
function updateShort() {
  $('#shortN').textContent = state.shortlist.length;
  const ul = $('#shortList'); ul.innerHTML = state.shortlist.length ? '' : '<li class="note">Nothing yet. Add projects from the archive or a project page.</li>';
  state.shortlist.forEach(s => { const p = PROJECTS.find(x => x.slug === s); const li = document.createElement('li'); li.innerHTML = `<a href="#/p/${p.slug}">${esc(p.name)}</a>`; const b = document.createElement('button'); b.className = 'chip'; b.textContent = 'Remove'; b.setAttribute('aria-label', 'Remove ' + p.name); b.addEventListener('click', () => toggleShort(s)); li.appendChild(b); ul.appendChild(li); });
  $('#bDl').disabled = !state.shortlist.length;
}
const drawer = $('#drawer');
$('#shortBtn').addEventListener('click', () => { drawer.hidden = !drawer.hidden; if (!drawer.hidden) $('#bName').focus(); });
$('#drawerX').addEventListener('click', () => { drawer.hidden = true; $('#shortBtn').focus(); });
addEventListener('keydown', (e) => { if (e.key === 'Escape' && !drawer.hidden) { drawer.hidden = true; $('#shortBtn').focus(); } });
$('#bName').value = state.brief.name; $('#bText').value = state.brief.text;
['bName', 'bText'].forEach(id => $('#' + id).addEventListener('input', () => { state.brief = { name: $('#bName').value, text: $('#bText').value }; save(); }));
$('#bClear').addEventListener('click', () => { state.shortlist = []; save(); updateShort(); route(); });
export function briefHTML(s = state) {
  const items = s.shortlist.map(x => PROJECTS.find(p => p.slug === x)).filter(Boolean);
  return `<!doctype html><meta charset="utf-8"><title>Design brief</title><style>body{font:16px/1.55 Georgia,serif;max-width:680px;margin:40px auto;padding:0 20px;color:#1b1a17}h1{font-weight:400;letter-spacing:.04em}h2{font-weight:400;margin-bottom:0}.m{font:12px ui-monospace,monospace;letter-spacing:.1em;text-transform:uppercase;color:#7a7366}</style>
<h1>Design brief</h1><p class="m">Prepared ${new Date().toLocaleDateString('en-GB')} · from COURT &amp; VOID (concept site)</p>
${s.brief.name ? `<p><b>For:</b> ${esc(s.brief.name)}</p>` : ''}${s.brief.text ? `<h3>What I am building</h3><p>${esc(s.brief.text).replace(/\n/g, '<br>')}</p>` : ''}
<h3>References I like</h3>${items.map(p => `<h2>${esc(p.name)}</h2><p class="m">${p.type} · ${p.year} · ${esc(p.place)} · ${p.area} m²</p><p>${esc(p.brief)}</p><p><b>Rooms I want to borrow from:</b> ${p.rooms.map(r => esc(r.name)).join(', ')}</p>`).join('')}
<p class="m">COURT &amp; VOID is a fictional studio; references are concept projects.</p>`;
}
$('#bDl').addEventListener('click', () => { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([briefHTML()], { type: 'text/html' })); a.download = 'design-brief.html'; a.click(); $('#bMsg').textContent = `Brief with ${state.shortlist.length} reference(s) downloaded.`; });
updateShort();
window.__cv = { state, visible, briefHTML, route };
route();
