import './style.css';
import { BRAND, COLORS, CATEGORIES, PRODUCTS, LOOKS, BAG_RULES } from './data.js';
import { garment, garmentSVG } from './garments.js';
import { product, stockOf, stockState, addToBag, setQty, totals, lineKey, inr } from './cart.js';

const $ = (s, r = document) => r.querySelector(s);
const main = $('#main'), overlay = $('#overlay'), bagEl = $('#bag');
const esc = (s) => String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const load = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
const S = { bag: load('cut07-bag', []).filter(l => product(l.slug)), code: load('cut07-code', ''), filters: load('cut07-filters', { cat: [], size: [], color: [], inStock: false, sort: 'new' }), lastLook: 0 };
const save = () => { localStorage.setItem('cut07-bag', JSON.stringify(S.bag)); localStorage.setItem('cut07-code', JSON.stringify(S.code)); localStorage.setItem('cut07-filters', JSON.stringify(S.filters)); };
const toast = (t) => { const e = $('#toast'); e.textContent = t; e.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('on'), 2400); };

// ---------------- routing ----------------
function parse() {
  const raw = location.hash.replace(/^#/, '') || '/'; const [path, qs] = raw.split('?'); const q = new URLSearchParams(qs || '');
  return { path, q };
}
let homeBuilt = false;
function route() {
  const { path, q } = parse();
  closeBag(false);
  const isP = path.startsWith('/p/');
  $('#nLooks').removeAttribute('aria-current'); $('#nShop').removeAttribute('aria-current');
  if (path === '/shop' || (isP && q.get('from') === 'shop')) { if (!main.querySelector('.shop')) viewShop(); $('#nShop').setAttribute('aria-current', 'page'); }
  else if (path === '/checkout') { viewCheckout(); }
  else if (path === '/done') { viewDone(); }
  else { if (!homeBuilt || !main.querySelector('.look')) viewHome(); $('#nLooks').setAttribute('aria-current', 'page'); }
  document.body.classList.toggle('plain', !(path === '/' || (isP && q.get('from') !== 'shop')));
  if (isP) openProduct(path.slice(3), q); else closeOverlay();
  if (!isP && path === '/' && q.get('look')) { const el = $(`#look-${q.get('look')}`); if (el) el.scrollIntoView({ block: 'start' }); }
}
addEventListener('hashchange', route);

// ---------------- home: looks ----------------
function viewHome() {
  homeBuilt = true; document.title = 'CUT 07 — Season 07, Slow Cuts';
  const looks = LOOKS.map((L, i) => {
    const items = L.items.map((it, k) => { const p = product(it.p); return `<g class="item" tabindex="0" role="link" aria-label="Open ${esc(p.name)}, look ${L.n}" data-slug="${p.slug}" data-color="${it.c}" data-look="${i}" transform="translate(${it.x} ${it.y}) scale(${it.s * 0.78})">${garment(p.type, COLORS[it.c][1])}<title>${esc(p.name)}</title></g>`; }).join('');
    const hots = L.items.map((it) => { const p = product(it.p); return `<button class="hot" data-slug="${p.slug}" data-color="${it.c}" data-look="${i}" style="left:${(it.x / 600) * 100}%;top:${(it.y / 900) * 100}%" aria-label="Open ${esc(p.name)}"><i></i><span>${esc(p.name)} · ${inr(p.price)}</span></button>`; }).join('');
    return `<section class="look" id="look-${i}" data-i="${i}" style="background:${L.bg};color:${L.ink}" aria-label="Look ${L.n}: ${esc(L.title)}"><div class="num" aria-hidden="true">${L.n}</div><svg class="art" viewBox="${L.crop.join(' ')}" preserveAspectRatio="xMidYMid slice" role="group" aria-label="Look ${L.n}">${items}</svg>${hots}<div class="meta"><div class="no">LOOK ${L.n} / 06</div><h2>${esc(L.title)}</h2><p>${esc(L.line)}</p></div></section>`;
  }).join('');
  main.innerHTML = `<section class="intro"><h1>Slow<br>Cuts<em>.</em></h1><p>${BRAND.season}. Six looks. Tap any garment to open it. Close it and you are exactly where you were.</p><div class="cue" aria-hidden="true">Scroll ↓</div></section>${looks}<nav class="lookbar" aria-label="Looks">${LOOKS.map((L, i) => `<a href="#/?look=${i}" data-i="${i}">${L.n}</a>`).join('')}</nav>`;
  main.querySelectorAll('.hot, .art g.item').forEach(el => { const go = () => { S.lastLook = +el.dataset.look; location.hash = `#/p/${el.dataset.slug}?from=look&look=${el.dataset.look}&c=${el.dataset.color}`; }; el.addEventListener('click', go); el.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } }); });
  const lb = [...main.querySelectorAll('.lookbar a')]; const io = new IntersectionObserver((es) => es.forEach(e => { if (e.isIntersecting) { lb.forEach(a => a.setAttribute('aria-current', String(a.dataset.i === e.target.dataset.i))); S.lastLook = +e.target.dataset.i; } }), { threshold: 0.6 }); main.querySelectorAll('.look').forEach(l => io.observe(l));
  const { q } = parse(); if (q.get('look')) requestAnimationFrame(() => $(`#look-${q.get('look')}`)?.scrollIntoView({ block: 'start' }));
}

// ---------------- shop ----------------
function matches(p) {
  const f = S.filters;
  if (f.cat.length && !f.cat.includes(p.cat)) return false;
  if (f.color.length && !p.colors.some(c => f.color.includes(c))) return false;
  if (f.size.length && !p.sizes.some(s => f.size.includes(s))) return false;
  if (f.inStock) { const any = p.colors.some(c => (!f.color.length || f.color.includes(c)) && p.sizes.some(s => (!f.size.length || f.size.includes(s)) && stockOf(p.slug, c, s) > 0)); if (!any) return false; }
  return true;
}
export const visibleProducts = () => { const l = PRODUCTS.filter(matches); const s = S.filters.sort; return l.sort((a, b) => s === 'low' ? a.price - b.price : s === 'high' ? b.price - a.price : s === 'az' ? a.name.localeCompare(b.name) : 0); };
const allSizes = ['XS', 'S', 'M', 'L', 'XL', '38', '39', '40', '41', '42', 'One size'];
function viewShop() {
  homeBuilt = false; document.title = 'Shop — CUT 07'; scrollTo(0, 0);
  main.innerHTML = `<section class="shop"><h1>Shop<br>the cut</h1><div class="filters" role="group" aria-label="Filters"><div class="fg" id="fCat"><span class="l">Category</span></div><div class="fg" id="fSize"><span class="l">Size</span></div><div class="fg" id="fColor"><span class="l">Colour</span></div><div class="fg" id="fMore"><span class="l">Show</span></div></div><p class="count" id="count" role="status"></p><div class="grid" id="grid"></div></section>`;
  const tog = (arr, v) => arr.includes(v) ? arr.filter(x => x !== v) : [...arr, v];
  const mk = (id, vals, key, label = (v) => v) => { const g = $(id); vals.forEach(v => { const b = document.createElement('button'); b.className = 'chip'; b.textContent = label(v); b.setAttribute('aria-pressed', String(S.filters[key].includes(v))); b.addEventListener('click', () => { S.filters[key] = tog(S.filters[key], v); b.setAttribute('aria-pressed', String(S.filters[key].includes(v))); save(); draw(); }); g.appendChild(b); }); };
  mk('#fCat', CATEGORIES, 'cat'); mk('#fSize', allSizes, 'size');
  Object.keys(COLORS).forEach(c => { const b = document.createElement('button'); b.className = 'chip sw'; b.style.background = COLORS[c][1]; b.setAttribute('aria-label', COLORS[c][0]); b.title = COLORS[c][0]; b.setAttribute('aria-pressed', String(S.filters.color.includes(c))); b.addEventListener('click', () => { S.filters.color = tog(S.filters.color, c); b.setAttribute('aria-pressed', String(S.filters.color.includes(c))); save(); draw(); }); $('#fColor').appendChild(b); });
  const stock = document.createElement('button'); stock.className = 'chip'; stock.textContent = 'In stock only'; stock.setAttribute('aria-pressed', String(S.filters.inStock)); stock.addEventListener('click', () => { S.filters.inStock = !S.filters.inStock; stock.setAttribute('aria-pressed', String(S.filters.inStock)); save(); draw(); }); $('#fMore').appendChild(stock);
  [['new', 'Featured'], ['low', 'Price ↑'], ['high', 'Price ↓'], ['az', 'A–Z']].forEach(([v, l]) => { const b = document.createElement('button'); b.className = 'chip'; b.textContent = l; b.dataset.s = v; b.setAttribute('aria-pressed', String(S.filters.sort === v)); b.addEventListener('click', () => { S.filters.sort = v; $('#fMore').querySelectorAll('[data-s]').forEach(x => x.setAttribute('aria-pressed', String(x.dataset.s === v))); save(); draw(); }); $('#fMore').appendChild(b); });
  const clear = document.createElement('button'); clear.className = 'chip'; clear.textContent = 'Clear'; clear.addEventListener('click', () => { S.filters = { cat: [], size: [], color: [], inStock: false, sort: 'new' }; save(); viewShop(); }); $('#fMore').appendChild(clear);
  function draw() {
    const list = visibleProducts(); $('#count').textContent = `${list.length} of ${PRODUCTS.length} pieces`;
    const grid = $('#grid'); grid.innerHTML = list.length ? '' : '<p class="empty" style="grid-column:1/-1;background:var(--paper);padding:40px 16px">Nothing in that cut. Clear a filter.</p>';
    list.forEach(p => {
      const col = S.filters.color.find(c => p.colors.includes(c)) || p.colors[0]; const total = p.colors.reduce((a, c) => a + p.sizes.reduce((x, s) => x + stockOf(p.slug, c, s), 0), 0); const colTotal = p.sizes.reduce((x, s) => x + stockOf(p.slug, col, s), 0);
      const st = total === 0 ? '<span class="st">Sold out</span>' : colTotal === 0 ? '<span class="st">Sold out in ' + COLORS[col][0] + '</span>' : colTotal <= 3 ? '<span class="st low">Few left</span>' : '';
      const a = document.createElement('a'); a.className = 'card'; a.href = `#/p/${p.slug}?from=shop&c=${col}`; a.setAttribute('aria-label', `${p.name}, ${inr(p.price)}`);
      a.innerHTML = `${st}<div class="im" style="background:${shadeBg(COLORS[col][1])}">${garmentSVG(p.type, COLORS[col][1], 300, 300, '-260 -400 520 800')}</div><div class="t"><h3>${esc(p.name)}</h3><div class="p">${inr(p.price)}</div><div class="sws">${p.colors.map(c => `<i style="background:${COLORS[c][1]}" title="${COLORS[c][0]}"></i>`).join('')}</div></div>`;
      grid.appendChild(a);
    });
  }
  draw();
}
const shadeBg = (hex) => { const n = parseInt(hex.slice(1), 16); const l = (0.3 * (n >> 16) + 0.59 * ((n >> 8) & 255) + 0.11 * (n & 255)) / 255; return l > 0.5 ? '#d8d8d0' : '#ecebe4'; };
window.addEventListener('scroll', () => {}, { passive: true });

// ---------------- product overlay ----------------
function openProduct(slug, q) {
  const p = product(slug); if (!p) { location.hash = '#/shop'; return; }
  const fromLook = q.get('from') === 'look' ? +q.get('look') : null;
  let color = p.colors.includes(q.get('c')) ? q.get('c') : p.colors[0]; let size = null;
  overlay.hidden = false; document.body.style.overflow = 'hidden'; document.title = `${p.name} — CUT 07`;
  const inLooks = LOOKS.map((L, i) => ({ L, i })).filter(({ L }) => L.items.some(it => it.p === slug));
  function render() {
    const colorTotal = (c) => p.sizes.reduce((a, s) => a + stockOf(slug, c, s), 0);
    overlay.innerHTML = `<button class="po-close" id="poClose">${fromLook !== null ? `← Back to look ${LOOKS[fromLook].n}` : '← Close'}</button><div class="po-img" style="background:${fromLook !== null ? LOOKS[fromLook].bg : shadeBg(COLORS[color][1])}">${garmentSVG(p.type, COLORS[color][1], 600, 700, '-260 -400 520 800')}</div>
    <div class="po-body"><div class="lab">${esc(p.cat)}</div><h1>${esc(p.name)}</h1><div class="price">${inr(p.price)} <span class="lab" style="display:inline">+ demo tax at checkout</span></div><p>${esc(p.note)}</p>
    <div><div class="lab">Colour — ${COLORS[color][0]}</div><div class="fg" id="pc">${p.colors.map(c => `<button class="chip sw" data-c="${c}" style="background:${COLORS[c][1]}" aria-label="${COLORS[c][0]}${colorTotal(c) === 0 ? ', sold out' : ''}" aria-pressed="${c === color}" ${colorTotal(c) === 0 ? 'style="opacity:.5"' : ''}></button>`).join('')}</div></div>
    <div><div class="lab">Size</div><div class="sizes" id="ps">${p.sizes.map(s => { const n = stockOf(slug, color, s); const stt = stockState(n); return `<button class="sz" data-s="${s}" aria-pressed="${s === size}" ${stt === 'sold-out' ? 'disabled' : ''} aria-label="${s}${stt === 'sold-out' ? ', sold out' : stt === 'low' ? ', only ' + n + ' left' : ''}">${s}${stt === 'low' ? `<small>${n} left</small>` : stt === 'sold-out' ? '<small>sold out</small>' : ''}</button>`; }).join('')}</div></div>
    <p class="err" id="pErr" role="alert"></p><div style="display:flex;gap:8px;flex-wrap:wrap"><button class="btn" id="add">Add to bag</button><button class="btn ghost" id="openBag">View bag (${S.bag.reduce((a, l) => a + l.qty, 0)})</button></div>
    ${inLooks.length ? `<div class="where"><div class="lab">Worn in</div>${inLooks.map(({ L, i }) => `<a href="#/?look=${i}" data-look="${i}">Look ${L.n} · ${esc(L.title)}</a>`).join('')}</div>` : ''}</div>`;
    $('#poClose').addEventListener('click', closeProduct);
    $('#pc').querySelectorAll('.sw').forEach(b => b.addEventListener('click', () => { color = b.dataset.c; if (size && stockOf(slug, color, size) <= 0) size = null; render(); }));
    $('#ps').querySelectorAll('.sz').forEach(b => b.addEventListener('click', () => { size = b.dataset.s; $('#ps').querySelectorAll('.sz').forEach(x => x.setAttribute('aria-pressed', String(x === b))); $('#pErr').textContent = ''; }));
    $('#add').addEventListener('click', () => { if (!size && p.sizes.length > 1) { $('#pErr').textContent = 'Choose a size first.'; return; } const r = addToBag(S.bag, slug, color, size || p.sizes[0]); if (r.error) { $('#pErr').textContent = r.error; return; } S.bag = r.bag; save(); updateBagN(); toast(`${p.name} added to your bag`); render(); });
    $('#openBag').addEventListener('click', () => openBag());
    overlay.querySelectorAll('.where a').forEach(a => a.addEventListener('click', () => { document.body.style.overflow = ''; }));
    $('#poClose').focus({ preventScroll: true });
  }
  render();
}
function closeProduct() { const { q } = parse(); const fromLook = q.get('from') === 'look' ? q.get('look') : null; if (fromLook !== null) location.hash = `#/?look=${fromLook}`; else if (q.get('from') === 'shop') location.hash = '#/shop'; else location.hash = '#/'; }
function closeOverlay() { if (!overlay.hidden) { overlay.hidden = true; overlay.innerHTML = ''; document.body.style.overflow = ''; } }
addEventListener('keydown', (e) => { if (e.key === 'Escape') { if (!bagEl.hidden) closeBag(); else if (!overlay.hidden) closeProduct(); } });

// ---------------- bag ----------------
function updateBagN() { $('#bagN').textContent = S.bag.reduce((a, l) => a + l.qty, 0); }
function openBag() { bagEl.hidden = false; renderBag(); $('#bagX')?.focus(); }
function closeBag(refocus = true) { if (!bagEl.hidden) { bagEl.hidden = true; if (refocus) $('#bagBtn').focus(); } }
function renderBag() {
  const t = totals(S.bag, S.code);
  bagEl.innerHTML = `<h2>Bag <button class="x" id="bagX" aria-label="Close bag">×</button></h2><p class="demo">Demonstration: nothing is charged and no order is placed.</p>
  ${S.bag.length ? S.bag.map(l => { const p = product(l.slug); const k = lineKey(l); return `<div class="line" data-k="${esc(k)}"><div class="im">${garmentSVG(p.type, COLORS[l.color][1], 80, 100, '-260 -400 520 800')}</div><div><h3>${esc(p.name)}</h3><div class="sub">${COLORS[l.color][0]} · ${esc(l.size)} · ${inr(p.price)}</div><div class="qty"><button data-d="-1" aria-label="Decrease quantity">−</button><span aria-live="polite">${l.qty}</span><button data-d="1" aria-label="Increase quantity">+</button></div></div><div style="text-align:right"><div class="sub">${inr(p.price * l.qty)}</div><button class="rm" data-rm>Remove</button></div></div>`; }).join('') : '<p class="empty">Your bag is empty.</p>'}
  <div class="code"><input id="codeIn" aria-label="Promo code" placeholder="Code (try SLOW10)" value="${esc(S.code)}"><button class="btn ghost" id="codeBtn" style="min-height:44px;padding:8px 14px">Apply</button></div><p class="err" id="codeMsg" role="status">${S.code && !t.discount ? 'That code is not valid.' : t.discount ? `Code applied: −${inr(t.discount)}` : ''}</p>
  <div class="tot"><div><span>Subtotal</span><span>${inr(t.subtotal)}</span></div>${t.discount ? `<div><span>Discount</span><span>−${inr(t.discount)}</span></div>` : ''}<div><span>Shipping ${t.subtotal && !t.shipping ? '(free over ' + inr(BAG_RULES.freeOver) + ')' : ''}</span><span>${t.shipping ? inr(t.shipping) : 'Free'}</span></div><div><span>Demo tax (${BAG_RULES.taxPct}%)</span><span>${inr(t.tax)}</span></div><div class="g"><span>Total</span><span>${inr(t.total)}</span></div></div>
  <a class="btn" href="#/checkout" style="text-align:center;text-decoration:none;${S.bag.length ? '' : 'pointer-events:none;opacity:.4'}">Checkout (demo)</a>`;
  $('#bagX').addEventListener('click', () => closeBag());
  bagEl.querySelectorAll('.line').forEach(el => { const k = el.dataset.k; el.querySelectorAll('[data-d]').forEach(b => b.addEventListener('click', () => { const l = S.bag.find(x => lineKey(x) === k); const want = l.qty + parseInt(b.dataset.d, 10); const next = setQty(S.bag, k, want); const nl = next.find(x => lineKey(x) === k); if (want > l.qty && nl && nl.qty === l.qty) toast('No more in stock in this size'); S.bag = next; save(); updateBagN(); renderBag(); })); el.querySelector('[data-rm]').addEventListener('click', () => { S.bag = setQty(S.bag, k, 0); save(); updateBagN(); renderBag(); }); });
  $('#codeBtn').addEventListener('click', () => { S.code = $('#codeIn').value.trim(); save(); renderBag(); });
}
$('#bagBtn').addEventListener('click', () => openBag());

// ---------------- checkout (demo) ----------------
function viewCheckout() {
  homeBuilt = false; document.title = 'Checkout (demo) — CUT 07'; const t = totals(S.bag, S.code);
  if (!S.bag.length) { main.innerHTML = `<section class="co"><h1>Bag is empty</h1><p><a href="#/shop">Shop the cut →</a></p></section>`; return; }
  main.innerHTML = `<section class="co"><h1>Checkout</h1><p class="demo">Demonstration only. No payment details or personal information are collected, and no order is placed.</p>${S.bag.map(l => { const p = product(l.slug); return `<div class="line" style="grid-template-columns:1fr auto"><div><h3>${esc(p.name)}</h3><div class="sub">${COLORS[l.color][0]} · ${esc(l.size)} × ${l.qty}</div></div><div class="sub">${inr(p.price * l.qty)}</div></div>`; }).join('')}<div class="tot"><div><span>Subtotal</span><span>${inr(t.subtotal)}</span></div>${t.discount ? `<div><span>Discount (${esc(S.code.toUpperCase())})</span><span>−${inr(t.discount)}</span></div>` : ''}<div><span>Shipping</span><span>${t.shipping ? inr(t.shipping) : 'Free'}</span></div><div><span>Demo tax (${BAG_RULES.taxPct}%)</span><span>${inr(t.tax)}</span></div><div class="g"><span>Total</span><span id="coTotal">${inr(t.total)}</span></div></div><div style="display:flex;gap:8px;flex-wrap:wrap"><a class="btn ghost" href="#/shop" style="text-decoration:none">Keep shopping</a><button class="btn" id="place">Place demo order</button></div></section>`;
  $('#place').addEventListener('click', () => { const id = 'DEMO-' + Math.random().toString(36).slice(2, 7).toUpperCase(); sessionStorage.setItem('cut07-last', JSON.stringify({ id, total: t.total, count: t.count })); S.bag = []; S.code = ''; save(); updateBagN(); location.hash = '#/done'; });
  scrollTo(0, 0);
}
function viewDone() { homeBuilt = false; const o = load('cut07-last', null) || (() => { try { return JSON.parse(sessionStorage.getItem('cut07-last')); } catch { return null; } })(); main.innerHTML = `<section class="co"><h1>Demo order ${o ? esc(o.id) : ''}</h1><p class="demo">This was a demonstration. Nothing was ordered, charged or shipped.</p>${o ? `<p>${o.count} piece(s) · total shown at checkout: <b>${inr(o.total)}</b></p>` : ''}<p><a class="btn" href="#/" style="text-decoration:none;display:inline-block">Back to the looks</a></p></section>`; scrollTo(0, 0); }

updateBagN();
window.__cut = { S, visibleProducts, route };
route();
