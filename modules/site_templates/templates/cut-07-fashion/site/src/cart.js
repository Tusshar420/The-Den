// Pure bag logic: no DOM. Tested in tests/cart.test.js.
import { PRODUCTS, BAG_RULES } from './data.js';
export const product = (slug) => PRODUCTS.find(p => p.slug === slug);
export const stockOf = (slug, color, size) => product(slug)?.stock?.[color]?.[size] ?? 0;
export const stockState = (n) => n <= 0 ? 'sold-out' : n <= 2 ? 'low' : 'in';
export const lineKey = (l) => `${l.slug}|${l.color}|${l.size}`;
export function addToBag(bag, slug, color, size, qty = 1) {
  const p = product(slug); if (!p) return { bag, error: 'That product no longer exists.' };
  if (!p.colors.includes(color)) return { bag, error: 'Choose a colour.' };
  if (!p.sizes.includes(size)) return { bag, error: 'Choose a size.' };
  const have = stockOf(slug, color, size); if (have <= 0) return { bag, error: 'That size is sold out in this colour.' };
  const key = lineKey({ slug, color, size }); const cur = bag.find(l => lineKey(l) === key); const nq = (cur?.qty || 0) + qty;
  const cap = Math.min(have, BAG_RULES.maxPerLine);
  if (nq > cap) return { bag, error: `Only ${cap} available in this size${have < BAG_RULES.maxPerLine ? '' : ' per order'}.` };
  const next = cur ? bag.map(l => lineKey(l) === key ? { ...l, qty: nq } : l) : [...bag, { slug, color, size, qty: nq }];
  return { bag: next };
}
export function setQty(bag, key, qty) {
  return bag.flatMap(l => { if (lineKey(l) !== key) return [l]; if (qty <= 0) return []; const cap = Math.min(stockOf(l.slug, l.color, l.size), BAG_RULES.maxPerLine); return [{ ...l, qty: Math.min(qty, cap) }]; });
}
export function totals(bag, code = '') {
  const subtotal = bag.reduce((a, l) => a + product(l.slug).price * l.qty, 0);
  const pct = code.trim().toUpperCase() === BAG_RULES.demoCode.code ? BAG_RULES.demoCode.pct : 0;
  const discount = Math.round(subtotal * pct / 100); const net = subtotal - discount;
  const shipping = net === 0 || net >= BAG_RULES.freeOver ? 0 : BAG_RULES.shippingFlat;
  const tax = Math.round((net + shipping) * BAG_RULES.taxPct / 100);
  return { subtotal, discount, shipping, tax, total: net + shipping + tax, count: bag.reduce((a, l) => a + l.qty, 0) };
}
export const inr = (n) => '₹' + Math.round(n).toLocaleString('en-IN');
