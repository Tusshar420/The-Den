import './style.css';
import { Engine } from './audio.js';
import { LAYERS, PRESETS } from './presets.js';
import { createViz, createFlatViz } from './viz.js';

const $ = (s) => document.querySelector(s);
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const params = new URLSearchParams(location.search);
const eng = new Engine();

// ----- UI build -----
const presetSel = $('#preset'); Object.keys(PRESETS).forEach(n => { const o = document.createElement('option'); o.value = o.textContent = n; presetSel.appendChild(o); });
const strips = $('#strips'); const meters = {};
LAYERS.forEach(l => {
  const d = document.createElement('div'); d.className = 'strip'; d.style.setProperty('--c', l.color);
  d.innerHTML = `<h3>${l.name}</h3><div class="rowm"><div class="meter" aria-hidden="true"><i></i></div><input class="fader" type="range" min="0" max="1" step="0.01" orient="vertical" aria-label="${l.name} level"></div><div class="msbtns"><button data-k="mute" aria-pressed="false" aria-label="Mute ${l.name}" title="Mute">M</button><button data-k="solo" aria-pressed="false" aria-label="Isolate ${l.name}" title="Isolate (solo)">S</button></div><p class="hint">${l.hint}</p>`;
  d.querySelector('.fader').addEventListener('input', (e) => eng.setLevel(l.id, parseFloat(e.target.value)));
  d.querySelector('[data-k=mute]').addEventListener('click', () => eng.setMute(l.id, !eng.mix[l.id].mute));
  d.querySelector('[data-k=solo]').addEventListener('click', () => eng.setSolo(l.id, !eng.mix[l.id].solo));
  strips.appendChild(d); meters[l.id] = { el: d.querySelector('.meter i'), fader: d.querySelector('.fader'), m: d.querySelector('[data-k=mute]'), s: d.querySelector('[data-k=solo]') };
});
function syncUI() {
  LAYERS.forEach(l => { const m = eng.mix[l.id], u = meters[l.id]; u.fader.value = m.level; u.m.setAttribute('aria-pressed', String(m.mute)); u.s.setAttribute('aria-pressed', String(m.solo)); });
  $('#fxF').value = eng.fx.filter; $('#fxS').value = eng.fx.space; presetSel.value = eng.preset;
  const p = $('#play'); p.textContent = eng.playing ? 'Pause' : 'Play'; p.setAttribute('aria-pressed', String(eng.playing));
  $('#idle').style.display = eng.ctx ? 'none' : '';
  $('#live').textContent = eng.ctx ? `${eng.preset} · ${PRESETS[eng.preset].bpm} BPM · ${eng.playing ? (eng.anySolo() ? 'isolating a layer' : 'playing') : 'paused'}` : '';
}
eng.on(syncUI);
$('#fxF').addEventListener('input', (e) => eng.setFx('filter', parseFloat(e.target.value)));
$('#fxS').addEventListener('input', (e) => eng.setFx('space', parseFloat(e.target.value)));
presetSel.addEventListener('change', () => eng.loadPreset(presetSel.value));
$('#reset').addEventListener('click', () => { eng.reset(); msg('Mix reset to the preset.'); });
$('#start').addEventListener('click', async () => { await eng.play(); });
$('#play').addEventListener('click', async () => { eng.playing ? await eng.pause() : await eng.play(); });
addEventListener('keydown', (e) => { if (e.code === 'Space' && !/INPUT|SELECT|TEXTAREA|BUTTON/.test(document.activeElement.tagName)) { e.preventDefault(); eng.playing ? eng.pause() : eng.play(); } });
const msg = (t) => { $('#msg').textContent = t; };

// ----- saved mixes -----
const KEY = 'phaseform-mixes';
const mixes = () => { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch { return []; } };
function renderMixes() {
  const ul = $('#mixList'); const list = mixes(); ul.innerHTML = list.length ? '' : '<li class="small">No saved mixes yet.</li>';
  list.forEach((m, i) => { const li = document.createElement('li'); const nm = document.createElement('span'); nm.textContent = `${m.name} · ${m.state.preset}`; const r = document.createElement('button'); r.textContent = 'Replay'; r.setAttribute('aria-label', 'Replay ' + m.name); r.addEventListener('click', async () => { eng.setState(m.state); await eng.replayFromStart(); msg(`Replaying “${m.name}” from the start.`); }); const d = document.createElement('button'); d.textContent = 'Delete'; d.setAttribute('aria-label', 'Delete ' + m.name); d.addEventListener('click', () => { const l = mixes(); l.splice(i, 1); localStorage.setItem(KEY, JSON.stringify(l)); renderMixes(); }); li.append(nm, r, d); ul.appendChild(li); });
}
$('#saveMix').addEventListener('click', () => { const name = ($('#mixName').value || '').trim() || `Mix ${mixes().length + 1}`; const l = mixes(); l.push({ name, state: eng.getState(), at: Date.now() }); localStorage.setItem(KEY, JSON.stringify(l.slice(-12))); $('#mixName').value = ''; renderMixes(); msg(`Saved “${name}”.`); });
renderMixes(); syncUI();

// ----- visuals -----
let viz; const canvas = $('#viz');
function hasGL() { try { const c = document.createElement('canvas'); return !!(c.getContext('webgl2') || c.getContext('webgl')) && !params.has('nogl'); } catch { return false; } }
viz = hasGL() ? createViz(canvas, { reduce, capture: params.has('capture') }) : createFlatViz(canvas);
let last = performance.now(); let lv = { bass: 0, rhythm: 0, melody: 0, voice: 0 };
function frame(now) {
  requestAnimationFrame(frame); if (window.__pause) return; const dt = Math.min(0.1, (now - last) / 1000); last = now;
  for (const l of LAYERS) { lv[l.id] = eng.level(l.id); meters[l.id].el.style.height = Math.round(lv[l.id] * 100) + '%'; }
  viz.update(dt, lv); viz.render();
}
requestAnimationFrame(frame);
window.__pf = { eng, lv, viz, get levels() { return { ...lv }; }, vizState: () => ({ ...viz.state }) };
