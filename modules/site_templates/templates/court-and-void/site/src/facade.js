// A facade drawn in code: construction lines -> outline -> fills -> shadow. progress 0..1 drives every layer.
const NS = 'http://www.w3.org/2000/svg';
const el = (n, a = {}, p) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (p) p.appendChild(e); return e; };

export function buildFacade(svg) {
  svg.setAttribute('viewBox', '0 0 800 600'); svg.innerHTML = '';
  const W = 800, H = 600, gx = 60, gy = 40, base = 520;
  const bays = 6, floors = 5, bw = 100, fh = 82, x0 = 100, top = base - floors * fh;
  const L = { construct: el('g', { stroke: '#1b1a17', 'stroke-opacity': .22, fill: 'none', 'stroke-width': 1 }, svg), fills: el('g', {}, svg), glass: el('g', {}, svg), shade: el('g', {}, svg), lines: el('g', { stroke: '#1b1a17', fill: 'none', 'stroke-width': 1.6, 'stroke-linecap': 'square' }, svg), people: el('g', {}, svg) };
  const paths = [];   // stroke-drawn paths
  const line = (g, d, to) => { const p = el('path', { d }, g); if (to !== false) paths.push(p); return p; };
  // construction grid
  for (let i = 0; i <= bays; i++) line(L.construct, `M${x0 + i * bw} ${base + 30} V${top - 40}`, false);
  for (let j = 0; j <= floors; j++) line(L.construct, `M${x0 - 40} ${base - j * fh} H${x0 + bays * bw + 40}`, false);
  line(L.construct, `M${x0 - 40} ${base} H${x0 + bays * bw + 40}`, false);
  for (let i = 0; i <= bays; i++) { el('text', { x: x0 + i * bw, y: base + 48, 'text-anchor': 'middle', 'font-family': 'ui-monospace,monospace', 'font-size': 10, fill: '#7a7366' }, L.construct).textContent = String.fromCharCode(65 + i); }
  // dimension line
  line(L.construct, `M${x0} ${top - 28} H${x0 + bays * bw} M${x0} ${top - 34} V${top - 22} M${x0 + bays * bw} ${top - 34} V${top - 22}`, false);
  el('text', { x: x0 + bays * bw / 2, y: top - 34, 'text-anchor': 'middle', 'font-family': 'ui-monospace,monospace', 'font-size': 10, fill: '#7a7366' }, L.construct).textContent = '36 000';
  // main outline + floor slabs
  line(L.lines, `M${x0} ${base} V${top} H${x0 + bays * bw} V${base} Z`);
  for (let j = 1; j < floors; j++) line(L.lines, `M${x0} ${base - j * fh} H${x0 + bays * bw}`);
  // cantilever box at floors 3-4, bays 2-4
  const cx = x0 + 2 * bw - 30, cw = 3 * bw + 60, cy = base - 4 * fh, ch = 2 * fh;
  const cant = [];
  // windows: deep reveals; the cantilever has a continuous ribbon window
  const wins = [];
  for (let j = 0; j < floors; j++) for (let i = 0; i < bays; i++) {
    const wx = x0 + i * bw + 14, wy = base - (j + 1) * fh + 14, ww = bw - 28, wh = fh - 30;
    const inCant = j >= 3 && i >= 2 && i <= 4; if (inCant) continue;
    const isDoor = j === 0 && (i === 2 || i === 3);
    wins.push({ x: wx, y: wy, w: ww, h: isDoor ? fh - 14 : wh, j, i });
  }
  wins.forEach(w => { line(L.lines, `M${w.x} ${w.y} h${w.w} v${w.h} h${-w.w} Z M${w.x + w.w / 2} ${w.y} v${w.h}`); });
  line(L.lines, `M${cx} ${cy} h${cw} v${ch} h${-cw} Z`); line(L.lines, `M${cx} ${cy + ch * 0.38} h${cw} M${cx} ${cy + ch * 0.62} h${cw}`);
  // brise-soleil fins above the ribbon window
  for (let k = 0; k <= 14; k++) line(L.lines, `M${cx + 8 + k * (cw - 16) / 14} ${cy + 4} v${ch * 0.3}`);
  // entrance canopy
  line(L.lines, `M${x0 + 2 * bw - 10} ${base - fh + 6} h${2 * bw + 20}`); line(L.lines, `M${x0 + 2 * bw + 20} ${base - fh + 6} v-12 M${x0 + 4 * bw - 20} ${base - fh + 6} v-12`);
  // fills
  const panel = (x, y, w, h, c, o = 1) => el('rect', { x, y, width: w, height: h, fill: c, 'fill-opacity': o, opacity: 0 }, L.fills);
  const fillEls = [];
  for (let j = 0; j < floors; j++) for (let i = 0; i < bays; i++) { const r = panel(x0 + i * bw, base - (j + 1) * fh, bw, fh, (i + j) % 2 ? '#e3d8c1' : '#e9dfca'); r.dataset.d = String((i * 0.04 + (floors - j) * 0.05)); fillEls.push(r); }
  const slab = el('rect', { x: cx, y: cy, width: cw, height: ch, fill: '#cdbf9f', opacity: 0 }, L.fills); slab.dataset.d = '0.4'; fillEls.push(slab);
  const gfills = [];
  wins.forEach(w => { const r = el('rect', { x: w.x, y: w.y, width: w.w, height: w.h, fill: 'url(#gl)', opacity: 0 }, L.glass); r.dataset.d = String(0.1 + (w.i + w.j) * 0.03); gfills.push(r); });
  const rib = el('rect', { x: cx + 4, y: cy + ch * 0.38, width: cw - 8, height: ch * 0.24, fill: 'url(#gl)', opacity: 0 }, L.glass); rib.dataset.d = '0.45'; gfills.push(rib);
  // gradients
  const defs = el('defs', {}, svg);
  const g = el('linearGradient', { id: 'gl', x1: 0, y1: 0, x2: 1, y2: 1 }, defs); el('stop', { offset: 0, 'stop-color': '#9fb6bd' }, g); el('stop', { offset: .55, 'stop-color': '#5a7480' }, g); el('stop', { offset: 1, 'stop-color': '#2f3f47' }, g);
  const sg = el('linearGradient', { id: 'sh', x1: 0, y1: 0, x2: 1, y2: 0 }, defs); el('stop', { offset: 0, 'stop-color': '#1b1a17', 'stop-opacity': .22 }, sg); el('stop', { offset: 1, 'stop-color': '#1b1a17', 'stop-opacity': 0 }, sg);
  // shade under cantilever + side reveals
  const sh1 = el('rect', { x: cx, y: cy + ch, width: cw, height: 26, fill: 'url(#sh)', opacity: 0, transform: 'skewX(0)' }, L.shade); const sh2 = el('rect', { x: x0 + bays * bw, y: top, width: 60, height: base - top, fill: '#1b1a17', 'fill-opacity': .12, opacity: 0 }, L.shade);
  const ground = el('rect', { x: 0, y: base, width: W, height: H - base, fill: '#d6cdb8', opacity: 0 }, L.shade);
  // people (tiny figures) for scale
  const ppl = []; [[x0 + 2.4 * bw, 'f'], [x0 + 3.2 * bw, 'f'], [x0 + 5.4 * bw, 'f']].forEach(([x], k) => { const f = el('path', { d: `M${x} ${base} v-26 m0 0 a4 4 0 1 1 0.01 0 M${x} ${base - 22} l-5 10 M${x} ${base - 22} l5 10`, stroke: '#b5432a', fill: 'none', 'stroke-width': 2, opacity: 0 }, L.people); ppl.push(f); });
  // measure path lengths
  paths.forEach(p => { const len = p.getTotalLength ? p.getTotalLength() : 600; p.dataset.len = len; p.style.strokeDasharray = len; p.style.strokeDashoffset = len; });
  const sorted = paths.map((p, i) => ({ p, i }));
  return {
    set(t) { // t 0..1
      const draw = Math.min(1, t / 0.45);
      paths.forEach((p, i) => { const delay = (i / paths.length) * 0.55; const k = Math.min(1, Math.max(0, (draw - delay) / 0.45)); p.style.strokeDashoffset = (1 - k) * p.dataset.len; });
      L.construct.style.opacity = 1 - Math.min(1, Math.max(0, (t - 0.55) / 0.3)) * 0.7;
      const f = Math.min(1, Math.max(0, (t - 0.42) / 0.38));
      fillEls.forEach(r => { r.setAttribute('opacity', Math.min(1, Math.max(0, (f - parseFloat(r.dataset.d)) / 0.5)) * 1); });
      const gl = Math.min(1, Math.max(0, (t - 0.6) / 0.3));
      gfills.forEach(r => r.setAttribute('opacity', Math.min(1, Math.max(0, (gl - parseFloat(r.dataset.d) * 0.6) / 0.4))));
      const s = Math.min(1, Math.max(0, (t - 0.82) / 0.15)); [sh1, sh2, ground].forEach(r => r.setAttribute('opacity', s)); ppl.forEach((p, k) => p.setAttribute('opacity', Math.min(1, Math.max(0, (s * 3 - k) / 1))));
      L.lines.setAttribute('stroke-width', 1.6 + 0.4 * f);
    },
    stage(t) { return t < 0.45 ? 0 : t < 0.8 ? 1 : t < 0.95 ? 2 : 3; },
  };
}
