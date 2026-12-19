import './style.css';
import { CLIPS, GENRES, STUDIO } from './data.js';
import { FPS, tc, buildSequence, segmentAt, filterClips, sortClips, toggleInReel, moveInReel, runSheet } from './seq.js';
const W = 1200, H = 502;

const $ = (s, r = document) => r.querySelector(s);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const byId = (id) => CLIPS.find((c) => c.id === id);
const REDUCED = matchMedia('(prefers-reduced-motion: reduce)').matches;
const NOCANVAS = new URLSearchParams(location.search).has('nocanvas'); // test hook: force the poster fallback
const PPS = 64; // filmstrip pixels per second
const THUMB_S = 2, TW = PPS * THUMB_S, TH = Math.round(TW / 2.39);
const poster = (c) => `background:#0b0b0d url(./footage/${c.src}.jpg) center/cover no-repeat;color:#fff`;
const pad2 = (k) => String(k).padStart(2, '0');

// ---------- state ----------
const KEY = 'nightshift-v1';
const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
const saved = load();
const S = { reel: (saved.reel || []).filter(byId), genre: GENRES.includes(saved.genre) ? saved.genre : 'all', source: saved.source === 'reel' ? 'reel' : 'library', view: saved.view === 'index' ? 'index' : 'timeline', sort: saved.sort || 'order' };
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch { /* storage blocked: keep going */ } };

let seq = [], total = 0, gt = 0, playing = false, raf = 0, lastTs = 0, lastClipId = '', ended = false;
let screening = false;
const el = { mon: $('#mon'), fb: $('#fb'), tally: $('#tally'), osdTitle: $('#osdTitle'), empty: $('#emptyMsg'), end: $('#endcard'), scrub: $('#scrub'), tcOut: $('#tcOut'), tcTot: $('#tcTot'), live: $('#live'), strip: $('#strip'), wrap: $('#stripWrap'), phTc: $('#phTc'), play: $('#bPlay'), pIcon: $('#pIcon'), stage: $('#stage') };
el.fb.addEventListener('click', (e) => {
  const b = e.target.closest('[data-fb]'); if (!b) return;
  if (b.dataset.fb === 'retry') { const c = curSeg()?.clip; if (c) { const v = vids.get(c.id); if (v) { v.removeAttribute('src'); v.load(); vids.delete(c.id); } render(true); } }
  else { if (playing) lastTs = performance.now(); jumpClip(1); }
});
const ctx = NOCANVAS ? null : el.mon.getContext('2d');
const toast = (t) => { const e = $('#toast'); e.textContent = t; e.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('on'), 2400); };
const say = (t) => { el.live.textContent = t; };

// ---------- sequence ----------
function sequenceClips() {
  return S.source === 'reel' ? S.reel.map(byId) : sortClips(filterClips(CLIPS, S.genre), 'order');
}
function rebuild(keepId) {
  const b = buildSequence(sequenceClips()); seq = b.segs; total = b.total;
  const s = keepId && seq.find((x) => x.clip.id === keepId);
  gt = s ? s.start : 0; ended = false; lastClipId = '';
  el.scrub.max = Math.max(0, Math.round(total * FPS) - 1);
  el.tcTot.textContent = tc(total);
  renderStrip(); render(true);
}
const curSeg = () => segmentAt(seq, Math.min(gt, Math.max(0, total - 1e-4)));

// ---------- drawing ----------
// ---------- real footage ----------
// One hidden <video> per excerpt. The monitor draws its current frame onto the canvas; scrubbing seeks it; the strip uses frames cut from the same file.
const vids = new Map();
function vid(clip) {
  let v = vids.get(clip.id); if (v) return v;
  v = document.createElement('video'); v.muted = true; v.defaultMuted = true; v.playsInline = true; v.preload = 'auto'; v.loop = false; v.crossOrigin = 'anonymous';
  v.dataset.state = 'loading'; v.addEventListener('loadeddata', () => { v.dataset.state = 'ready'; if (!playing) render(); });
  v.addEventListener('seeked', () => { if (!playing) render(); });
  v.addEventListener('error', () => { v.dataset.state = 'failed'; render(true); });
  v.src = `./footage/${clip.src}.webm`; vids.set(clip.id, v); return v;
}
function syncVideo(v, t) {
  if (v.dataset.state !== 'ready') return;
  if (playing) { if (v.paused) v.play().catch(() => {}); if (Math.abs(v.currentTime - t) > 0.35) v.currentTime = t; }
  else { if (!v.paused) v.pause(); if (Math.abs(v.currentTime - t) > 0.03) v.currentTime = Math.min(t, v.duration || t); }
}
function paintFrame(c2d, w, clip, t) {
  const v = vid(clip);
  if (v.dataset.state === 'failed') throw new Error('footage failed');
  c2d.setTransform(1, 0, 0, 1, 0, 0); c2d.fillStyle = '#000'; c2d.fillRect(0, 0, c2d.canvas.width, c2d.canvas.height);
  syncVideo(v, t);
  if (v.dataset.state === 'ready' && v.readyState >= 2) c2d.drawImage(v, 0, 0, c2d.canvas.width, c2d.canvas.height);
  else { const im = posterImg(clip); if (im.complete && im.naturalWidth) c2d.drawImage(im, 0, 0, c2d.canvas.width, c2d.canvas.height); }
}
const posters = new Map();
function posterImg(clip) { let im = posters.get(clip.id); if (!im) { im = new Image(); im.onload = () => { if (!playing) render(); }; im.src = `./footage/${clip.src}.jpg`; posters.set(clip.id, im); } return im; }
function render(force) {
  const cur = curSeg();
  el.empty.hidden = !!seq.length; el.end.hidden = !ended;
  if (!cur) { el.osdTitle.textContent = ''; el.fb.hidden = true; if (ctx) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, el.mon.width, el.mon.height); } updateReadout(0); return; }
  let local = Math.min(gt, total) - cur.start;
  if (REDUCED && playing) local = Math.floor(local * 6) / 6; // calmer frame rate
  vids.forEach((v, id) => { if (id !== cur.clip.id && !v.paused) v.pause(); });
  let failed = !ctx;
  if (ctx) {
    try {
      paintFrame(ctx, el.mon.width, cur.clip, local);
      if (playing) { const d = cur.clip.dur, a = Math.max(0, 1 - local / 0.35, 1 - (d - local) / 0.35); if (a > 0) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = `rgba(0,0,0,${a * a})`; ctx.fillRect(0, 0, el.mon.width, el.mon.height); } }
    } catch { failed = true; }
  }
  el.fb.hidden = !failed;
  if (failed) { el.fb.style.cssText = poster(cur.clip); el.fb.innerHTML = `<span class="fbt">${esc(cur.clip.title)}</span><small>${ctx ? 'This excerpt could not be loaded. Showing its poster.' : 'Video drawing is not available here. Showing the poster.'}</small>${ctx ? '<span class="fbb"><button type="button" class="btn" data-fb="retry">Retry</button><button type="button" class="btn ghost" data-fb="skip">Skip this film</button></span>' : ''}`; }
  el.mon.hidden = failed;
  if (cur.clip.id !== lastClipId || force) {
    lastClipId = cur.clip.id; const so = cur.clip.source; el.osdTitle.textContent = `${String(cur.clip.n).padStart(2, '0')} · ${cur.clip.title} · ${cur.clip.genre} · from ${so.title} (${so.year})${so.licenceUrl ? ' · ' + so.creator + ', ' + so.licence : ''}`;
    if (playing) say(`Now playing ${cur.clip.title}, ${cur.clip.genre}.`);
    markCurrent(); syncAdd();
  }
  updateReadout(gt);
}
function updateReadout(t) {
  const s = tc(t); el.tcOut.textContent = s; el.phTc.textContent = s;
  el.scrub.value = Math.round(t * FPS); el.scrub.setAttribute('aria-valuetext', `${s}${curSeg() ? ', ' + curSeg().clip.title : ''}`);
  const cx = el.wrap.clientWidth / 2; el.strip.style.transform = `translateX(${cx - t * PPS}px)`;
}
function syncAdd() { const c = curSeg()?.clip, b = $('#bReelAdd'); b.disabled = !c; if (!c) return; const r = S.reel.includes(c.id); b.textContent = r ? '− Reel' : '+ Reel'; b.setAttribute('aria-pressed', String(r)); b.setAttribute('aria-label', `${r ? 'Remove' : 'Add'} ${c.title} ${r ? 'from' : 'to'} reel`); }
function markCurrent() {
  const id = curSeg()?.clip.id;
  document.querySelectorAll('#idxBody tr').forEach((r) => r.classList.toggle('cur', r.dataset.id === id));
  document.querySelectorAll('#reelList li').forEach((r) => r.classList.toggle('now', S.source === 'reel' && r.dataset.id === id));
}

// ---------- playback ----------
function setPlayingUI() {
  el.tally.textContent = playing ? 'Playing' : 'Stopped'; el.tally.classList.toggle('on', playing);
  el.play.setAttribute('aria-label', playing ? 'Pause' : 'Play');
  el.pIcon.setAttribute('d', playing ? 'M6 4h4v16H6zM14 4h4v16h-4z' : 'M7 4l13 8-13 8z');
}
function tick(ts) {
  if (!playing) return;
  const dt = Math.min(0.1, (ts - lastTs) / 1000); lastTs = ts; gt += dt;
  if (gt >= total) { gt = total; playing = false; ended = true; setPlayingUI(); say('End of sequence.'); render(); return; }
  render(); raf = requestAnimationFrame(tick);
}
function play() {
  if (!seq.length) { toast(S.source === 'reel' ? 'The reel is empty. Add films with “+ Reel”.' : 'No films match this filter.'); return; }
  if (gt >= total - 1e-3) gt = 0; ended = false; playing = true; lastTs = performance.now(); setPlayingUI(); cancelAnimationFrame(raf); raf = requestAnimationFrame(tick);
}
function pause() { playing = false; cancelAnimationFrame(raf); setPlayingUI(); render(); }
const toggle = () => (playing ? pause() : play());
function seek(t) { gt = Math.min(Math.max(0, t), Math.max(0, total - 1 / FPS)); ended = false; render(); }
function jumpClip(dir) {
  const cur = curSeg(); if (!cur) return; const i = seq.indexOf(cur);
  if (dir < 0) { if (gt - cur.start > 1) seek(cur.start); else seek(seq[Math.max(0, i - 1)].start); } else if (i < seq.length - 1) seek(seq[i + 1].start); else seek(total);
  if (playing) { lastTs = performance.now(); }
}
document.addEventListener('visibilitychange', () => { if (document.hidden && playing) pause(); });

// ---------- filmstrip ----------
function renderStrip() {
  el.strip.innerHTML = '';
  seq.forEach(({ clip }) => {
    const seg = document.createElement('div'); seg.className = 'seg'; seg.style.width = clip.dur * PPS + 'px'; seg.setAttribute('aria-hidden', 'true');
    const n = Math.ceil(clip.dur / THUMB_S);
    seg.innerHTML = `<div class="lab">${String(clip.n).padStart(2, '0')} ${esc(clip.title)}<i>${esc(clip.genre)}</i></div><div class="th"></div><div class="ruler">${Array.from({ length: Math.floor(clip.dur / 2) + 1 }, (_, k) => `<span style="left:${k * 2 * PPS}px">${k * 2}s</span>`).join('')}</div>`;
    const th = seg.querySelector('.th');
    for (let k = 0; k < n; k++) {
      const w = Math.min(TW, (clip.dur - k * THUMB_S) * PPS);
      const im = document.createElement('img'); im.src = `./footage/${clip.src}-s/${pad2(k)}.jpg`; im.alt = ''; im.width = TW; im.height = TH; im.loading = 'lazy'; im.draggable = false; im.style.width = w + 'px'; im.style.height = TH + 'px'; im.style.objectFit = 'cover'; im.onerror = () => { im.replaceWith(Object.assign(document.createElement('div'), { className: 'ph', style: `${poster(clip)};width:${w}px;height:${TH}px` })); }; th.appendChild(im);
    }
    el.strip.appendChild(seg);
  });
}
// drag / click on the strip
let drag = null;
el.wrap.addEventListener('pointerdown', (e) => {
  if (e.button !== 0 && e.pointerType === 'mouse') return;
  drag = { x: e.clientX, gt0: gt, moved: false, was: playing }; el.wrap.setPointerCapture(e.pointerId); el.wrap.classList.add('drag'); if (playing) pause();
});
el.wrap.addEventListener('pointermove', (e) => { if (!drag) return; const dx = e.clientX - drag.x; if (Math.abs(dx) > 4) drag.moved = true; if (drag.moved) seek(drag.gt0 - dx / PPS); });
const endDrag = (e) => {
  if (!drag) return;
  if (!drag.moved && e.type === 'pointerup') { const r = el.wrap.getBoundingClientRect(); seek(gt + (e.clientX - (r.left + r.width / 2)) / PPS); }
  el.wrap.classList.remove('drag'); const was = drag.was; drag = null; if (was) play();
};
el.wrap.addEventListener('pointerup', endDrag); el.wrap.addEventListener('pointercancel', endDrag);
el.wrap.addEventListener('keydown', (e) => {
  const step = e.shiftKey ? 1 : 1 / FPS;
  if (e.key === 'ArrowLeft') { e.preventDefault(); seek(gt - step); } else if (e.key === 'ArrowRight') { e.preventDefault(); seek(gt + step); }
  else if (e.key === 'Home') { e.preventDefault(); seek(0); } else if (e.key === 'End') { e.preventDefault(); seek(total); }
});
addEventListener('resize', () => updateReadout(gt));

// ---------- filters, source, view ----------
function renderFilters() {
  const g = $('#genres'); g.innerHTML = '';
  ['all', ...GENRES].forEach((v) => {
    const b = document.createElement('button'); b.type = 'button'; b.className = 'chip'; b.textContent = v === 'all' ? 'All' : v; b.setAttribute('aria-pressed', String(S.genre === v));
    b.addEventListener('click', () => { const id = curSeg()?.clip.id; S.genre = v; save(); renderFilters(); renderIndex(); if (S.source === 'library') rebuild(id); });
    g.appendChild(b);
  });
  g.hidden = S.source === 'reel';
}
function setSource(src) {
  if (src === S.source) return; const id = curSeg()?.clip.id; pause(); S.source = src; save(); syncChrome(); rebuild(id);
}
function setView(v) { S.view = v; save(); location.hash = v === 'index' ? '#/index' : '#/'; }
function syncChrome() {
  $('#srcLib').setAttribute('aria-pressed', String(S.source === 'library')); $('#srcReel').setAttribute('aria-pressed', String(S.source === 'reel'));
  $('#vTime').setAttribute('aria-pressed', String(S.view === 'timeline')); $('#vIndex').setAttribute('aria-pressed', String(S.view === 'index'));
  $('#stripView').hidden = S.view !== 'timeline'; $('#indexView').hidden = S.view !== 'index';
  $('#genres').hidden = S.source === 'reel';
  $('#nDesk').toggleAttribute('aria-current', S.view === 'timeline'); $('#nIndex').toggleAttribute('aria-current', S.view === 'index');
  if ($('#nDesk').hasAttribute('aria-current')) $('#nDesk').setAttribute('aria-current', 'page'); if ($('#nIndex').hasAttribute('aria-current')) $('#nIndex').setAttribute('aria-current', 'page');
  $('#reelN').textContent = S.reel.length; $('#srcN').textContent = S.reel.length;
}
$('#srcLib').addEventListener('click', () => setSource('library')); $('#srcReel').addEventListener('click', () => setSource('reel'));
$('#vTime').addEventListener('click', () => setView('timeline')); $('#vIndex').addEventListener('click', () => setView('index'));
$('#nReel').addEventListener('click', () => { $('#reel').scrollIntoView({ block: 'center' }); $('#reelPlay').focus({ preventScroll: true }); });

// ---------- index ----------
function renderIndex() {
  const list = sortClips(filterClips(CLIPS, S.genre), S.sort);
  $('#sort').value = S.sort; $('#count').textContent = `${list.length} of ${CLIPS.length} films`;
  $('#idxBody').innerHTML = list.map((c) => `<tr data-id="${c.id}"><td class="n">${String(c.n).padStart(2, '0')}</td><td class="t">${esc(c.title)}</td><td>${esc(c.genre)}</td><td class="y">${c.year}</td><td class="r">${c.dur}s</td><td><div class="acts"><button type="button" class="mini" data-a="play" aria-label="Play ${esc(c.title)}">Play</button><button type="button" class="mini" data-a="study" aria-label="Case study: ${esc(c.title)}">Study</button><button type="button" class="mini" data-a="reel" aria-pressed="${S.reel.includes(c.id)}" aria-label="${S.reel.includes(c.id) ? 'Remove from reel' : 'Add to reel'}: ${esc(c.title)}">${S.reel.includes(c.id) ? '− Reel' : '+ Reel'}</button></div></td></tr>`).join('');
  markCurrent();
}
$('#sort').addEventListener('change', (e) => { S.sort = e.target.value; save(); renderIndex(); });
$('#idxBody').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-a]'); if (!b) return; const id = b.closest('tr').dataset.id;
  if (b.dataset.a === 'play') { playClip(id); } else if (b.dataset.a === 'study') { location.hash = `#/study/${id}`; } else { reelToggle(id); }
});
function playClip(id) {
  if (S.source !== 'library') { S.source = 'library'; save(); syncChrome(); }
  if (S.genre !== 'all' && byId(id).genre !== S.genre) { S.genre = 'all'; save(); renderFilters(); renderIndex(); }
  rebuild(id); play(); el.stage.scrollIntoView({ block: 'start' });
}

// ---------- reel ----------
function renderReel() {
  $('#reelList').innerHTML = S.reel.map((id, i) => { const c = byId(id); return `<li data-id="${id}" data-i="${i}"><span class="rn">${String(i + 1).padStart(2, '0')}</span><span class="rt">${esc(c.title)}<small>${esc(c.genre)} · ${c.dur}s</small></span><span class="rb"><button type="button" data-m="-1" aria-label="Move ${esc(c.title)} earlier" ${i === 0 ? 'disabled' : ''}>↑</button><button type="button" data-m="1" aria-label="Move ${esc(c.title)} later" ${i === S.reel.length - 1 ? 'disabled' : ''}>↓</button><button type="button" data-m="x" aria-label="Remove ${esc(c.title)}">✕</button></span></li>`; }).join('');
  $('#reelEmpty').hidden = S.reel.length > 0;
  const tot = buildSequence(S.reel.map(byId)).total; $('#reelTot').textContent = S.reel.length ? `${S.reel.length} film${S.reel.length > 1 ? 's' : ''} · running time ${tc(tot)}` : '';
  $('#reelPlay').disabled = !S.reel.length; $('#reelSheet').disabled = !S.reel.length; $('#reelClear').disabled = !S.reel.length;
  syncChrome(); markCurrent(); syncAdd();
}
function reelChanged() { save(); renderReel(); renderIndex(); if (S.source === 'reel') { const id = curSeg()?.clip.id; const wasPlaying = playing; pause(); rebuild(id); if (wasPlaying && seq.length) play(); } }
function reelToggle(id) { const had = S.reel.includes(id); S.reel = toggleInReel(S.reel, id); reelChanged(); toast(had ? 'Removed from reel.' : `Added to reel (${S.reel.length}).`); }
$('#reelList').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-m]'); if (!b) return; const li = b.closest('li'), i = +li.dataset.i;
  if (b.dataset.m === 'x') S.reel = S.reel.filter((_, k) => k !== i); else S.reel = moveInReel(S.reel, i, +b.dataset.m);
  reelChanged();
  const nb = $(`#reelList li:nth-child(${Math.min(S.reel.length, b.dataset.m === 'x' ? i + 1 : i + 1 + +b.dataset.m)}) button[data-m="${b.dataset.m === 'x' ? 'x' : b.dataset.m}"]`); if (nb && !nb.disabled) nb.focus();
});
$('#reelPlay').addEventListener('click', () => { if (S.source !== 'reel') { S.source = 'reel'; save(); syncChrome(); } rebuild(); play(); el.stage.scrollIntoView({ block: 'start' }); });
$('#reelClear').addEventListener('click', () => { S.reel = []; reelChanged(); toast('Reel cleared.'); });
$('#reelSheet').addEventListener('click', () => {
  const blob = new Blob([runSheet(S.reel.map(byId))], { type: 'text/plain' }), a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'night-shift-run-sheet.txt'; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 2000); toast('Run sheet saved to your downloads.');
});

// ---------- case study ----------
const dlg = $('#study'); let opener = null;
const tcs = (x) => `${Math.floor(x / 60)}:${String(Math.floor(x % 60)).padStart(2, '0')}`;
function openStudy(id) {
  const c = byId(id); if (!c) { location.hash = S.view === 'index' ? '#/index' : '#/'; return; }
  opener = document.activeElement; const inReel = S.reel.includes(id);
  dlg.innerHTML = `<div class="st"><div class="meta">${String(c.n).padStart(2, '0')} · ${esc(c.genre)} · ${c.year} · ${c.dur}s</div><h2 id="stTitle">${esc(c.title)}</h2><img class="stp" src="./footage/${c.src}.jpg" alt="Frame from ${esc(c.title)}" width="760" height="318"><p><em>${esc(c.logline)}</em></p><div><h3>Brief</h3><p>${esc(c.study.brief)}</p></div><div><h3>Approach</h3><p>${esc(c.study.approach)}</p></div><div><h3>What went into it</h3><ul>${c.study.made.map((m) => `<li>${esc(m)}</li>`).join('')}</ul></div><p class="sm credit"><strong>Source:</strong> ${esc(c.source.title)} (${c.source.year}), ${esc(c.source.creator)}. Excerpt ${tcs(c.source.in)}\u2013${tcs(c.source.out)}. Licence: ${c.source.licenceUrl ? `<a href="${c.source.licenceUrl}" target="_blank" rel="noopener">${esc(c.source.licence)}</a>` : esc(c.source.licence)}. <a href="${c.source.page}" target="_blank" rel="noopener">Source page</a>. Cropped and re-encoded.</p><p class="sm">${esc(STUDIO.note)}</p><div class="row"><button type="button" class="btn" id="stPlay">Play this film</button><button type="button" class="btn ghost" id="stReel" aria-pressed="${inReel}">${inReel ? '− Remove from reel' : '+ Add to reel'}</button><button type="button" class="btn ghost" id="stClose">Close</button></div></div>`;
  if (!dlg.open) dlg.showModal();
  $('#stClose').addEventListener('click', closeStudy);
  $('#stPlay').addEventListener('click', () => { closeStudy(); playClip(id); });
  $('#stReel').addEventListener('click', () => { reelToggle(id); const r = S.reel.includes(id); $('#stReel').textContent = r ? '− Remove from reel' : '+ Add to reel'; });
}
function closeStudy() { if (location.hash.startsWith('#/study/')) location.hash = S.view === 'index' ? '#/index' : '#/'; else if (dlg.open) dlg.close(); }
dlg.addEventListener('cancel', (e) => { e.preventDefault(); closeStudy(); });
dlg.addEventListener('click', (e) => { if (e.target === dlg) closeStudy(); });
dlg.addEventListener('close', () => { if (opener && opener.focus) opener.focus(); });

// ---------- routing ----------
function route() {
  const h = location.hash.replace(/^#/, '') || '/';
  const m = h.match(/^\/study\/(.+)$/);
  if (h === '/index') S.view = 'index'; else if (h === '/') S.view = 'timeline';
  save(); syncChrome();
  if (m) openStudy(decodeURIComponent(m[1])); else if (dlg.open) dlg.close();
  document.title = m && byId(m[1]) ? `${byId(m[1]).title} — NIGHT SHIFT` : 'NIGHT SHIFT — an editing desk for a small film studio (concept)';
}
addEventListener('hashchange', route);

// ---------- screening mode ----------
let idleT = 0;
function wake() { document.body.classList.remove('idle'); clearTimeout(idleT); if (screening) idleT = setTimeout(() => document.body.classList.add('idle'), 2600); }
function enterScreening() {
  if (!seq.length) { toast(S.source === 'reel' ? 'The reel is empty. Add films with “+ Reel”.' : 'No films match this filter.'); return; }
  screening = true; document.body.classList.add('screening'); gt = 0; ended = false; lastClipId = '';
  try { const p = el.stage.requestFullscreen && el.stage.requestFullscreen(); if (p && p.catch) p.catch(() => {}); } catch { /* the full-window version still works */ }
  play(); wake(); $('#bExit').focus();
}
function exitScreening() {
  if (!screening) return; screening = false; document.body.classList.remove('screening', 'idle'); clearTimeout(idleT);
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); pause(); $('#bScreen').focus();
}
document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement && screening) exitScreening(); });
['pointermove', 'pointerdown', 'keydown', 'touchstart'].forEach((ev) => addEventListener(ev, () => { if (screening) wake(); }, { passive: true }));
$('#bScreen').addEventListener('click', enterScreening); $('#bExit').addEventListener('click', exitScreening);
addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && screening) { e.preventDefault(); exitScreening(); return; }
  const t = e.target, tag = t && t.tagName;
  if ((e.key === ' ' || e.code === 'Space') && (tag === 'BODY' || t === el.wrap) && !dlg.open) { e.preventDefault(); toggle(); }
});

// ---------- wire up ----------
el.play.addEventListener('click', toggle);
$('#bReelAdd').addEventListener('click', () => { const c = curSeg()?.clip; if (c) reelToggle(c.id); });
$('#bStudy').addEventListener('click', () => { const c = curSeg()?.clip; if (c) location.hash = `#/study/${c.id}`; });
$('#bPrev').addEventListener('click', () => jumpClip(-1)); $('#bNext').addEventListener('click', () => jumpClip(1));
$('#again').addEventListener('click', () => { gt = 0; play(); });
el.scrub.addEventListener('input', () => { const was = playing; if (was) pause(); seek(+el.scrub.value / FPS); if (was) play(); });
$('#note').textContent = STUDIO.note;
renderFilters(); renderReel(); renderIndex(); syncChrome();
rebuild(); route(); setPlayingUI();
window.__ns = { get gt() { return gt; }, get playing() { return playing; }, get total() { return total; }, get seq() { return seq.map((s) => s.clip.id); }, get cur() { return curSeg()?.clip.id; }, get screening() { return screening; }, S };
