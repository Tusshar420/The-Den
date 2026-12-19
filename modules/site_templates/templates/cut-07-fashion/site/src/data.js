// Editable catalogue. All products are fictional. Prices in INR, excluding the demo tax added at checkout.
export const BRAND = { name: 'CUT 07', season: 'Season 07 — Slow Cuts' };
export const COLORS = {
  ink: ['Ink', '#1c1d22'], bone: ['Bone', '#e9e3d4'], clay: ['Clay', '#b4684a'], moss: ['Moss', '#5b6a4a'], lilac: ['Lilac', '#b9a6d3'], sand: ['Sand', '#cdb78f'], rust: ['Rust', '#9a3f27'], sky: ['Sky', '#9db9cf'],
};
export const CATEGORIES = ['Outerwear', 'Knitwear', 'Shirts', 'Trousers', 'Accessories'];
const S = ['XS', 'S', 'M', 'L', 'XL']; const ONE = ['One size'];
// stock: quantity per size and colour (missing = 0)
export const PRODUCTS = [
  { slug: 'long-coat', name: 'Long Coat', cat: 'Outerwear', type: 'coat', price: 24900, colors: ['ink', 'clay', 'bone'], sizes: S, stock: { ink: { XS: 3, S: 5, M: 2, L: 0, XL: 1 }, clay: { XS: 0, S: 2, M: 4, L: 3, XL: 0 }, bone: { XS: 1, S: 1, M: 0, L: 0, XL: 0 } }, note: 'Wool-blend, cut long and straight, dropped shoulder, one hidden button.' },
  { slug: 'short-coat', name: 'Cropped Overshirt', cat: 'Outerwear', type: 'jacket', price: 14900, colors: ['moss', 'sand', 'ink'], sizes: S, stock: { moss: { XS: 2, S: 6, M: 6, L: 3, XL: 2 }, sand: { XS: 0, S: 1, M: 2, L: 2, XL: 0 }, ink: { XS: 4, S: 4, M: 4, L: 4, XL: 4 } }, note: 'Heavy cotton twill with a boxy hem. Worn open or buttoned to the neck.' },
  { slug: 'rib-knit', name: 'Rib Knit Sweater', cat: 'Knitwear', type: 'knit', price: 11900, colors: ['bone', 'lilac', 'rust'], sizes: S, stock: { bone: { XS: 5, S: 5, M: 5, L: 5, XL: 5 }, lilac: { XS: 0, S: 0, M: 2, L: 1, XL: 0 }, rust: { XS: 2, S: 3, M: 3, L: 0, XL: 0 } }, note: 'Merino-cotton rib, long in the body, with a high neck that holds its shape.' },
  { slug: 'fine-knit', name: 'Fine Knit Vest', cat: 'Knitwear', type: 'vest', price: 8900, colors: ['ink', 'sky'], sizes: S, stock: { ink: { XS: 3, S: 3, M: 3, L: 3, XL: 3 }, sky: { XS: 1, S: 0, M: 0, L: 0, XL: 0 } }, note: 'Lightweight, close fit, made to be layered over a shirt.' },
  { slug: 'poplin-shirt', name: 'Poplin Shirt', cat: 'Shirts', type: 'shirt', price: 7900, colors: ['bone', 'sky', 'lilac'], sizes: S, stock: { bone: { XS: 4, S: 8, M: 8, L: 4, XL: 2 }, sky: { XS: 2, S: 3, M: 3, L: 2, XL: 0 }, lilac: { XS: 0, S: 2, M: 1, L: 0, XL: 0 } }, note: 'Crisp cotton poplin, oversized sleeve, a collar that stands without starch.' },
  { slug: 'wide-trouser', name: 'Wide Trouser', cat: 'Trousers', type: 'trouser', price: 12900, colors: ['ink', 'sand', 'moss'], sizes: S, stock: { ink: { XS: 2, S: 4, M: 5, L: 4, XL: 2 }, sand: { XS: 0, S: 2, M: 2, L: 2, XL: 0 }, moss: { XS: 1, S: 1, M: 1, L: 0, XL: 0 } }, note: 'High waist, one pleat, a leg that falls straight from the hip.' },
  { slug: 'pleat-skirt', name: 'Long Pleat Skirt', cat: 'Trousers', type: 'skirt', price: 10900, colors: ['clay', 'ink', 'lilac'], sizes: S, stock: { clay: { XS: 2, S: 2, M: 2, L: 2, XL: 0 }, ink: { XS: 3, S: 3, M: 3, L: 3, XL: 3 }, lilac: { XS: 0, S: 0, M: 0, L: 0, XL: 0 } }, note: 'Knife pleats from a flat waistband, hem at the ankle.' },
  { slug: 'tote', name: 'Day Tote', cat: 'Accessories', type: 'bag', price: 9900, colors: ['ink', 'clay', 'bone'], sizes: ONE, stock: { ink: { 'One size': 9 }, clay: { 'One size': 2 }, bone: { 'One size': 0 } }, note: 'Structured leather-free tote that holds a laptop and stays upright.' },
  { slug: 'ankle-boot', name: 'Ankle Boot', cat: 'Accessories', type: 'boot', price: 15900, colors: ['ink', 'rust'], sizes: ['38', '39', '40', '41', '42'], stock: { ink: { '38': 2, '39': 3, '40': 3, '41': 2, '42': 1 }, rust: { '38': 0, '39': 1, '40': 1, '41': 0, '42': 0 } }, note: 'Square toe, low stack heel, rubber sole.' },
  { slug: 'scarf', name: 'Square Scarf', cat: 'Accessories', type: 'scarf', price: 4900, colors: ['lilac', 'rust', 'sky', 'sand'], sizes: ONE, stock: { lilac: { 'One size': 12 }, rust: { 'One size': 12 }, sky: { 'One size': 1 }, sand: { 'One size': 0 } }, note: 'Wool-silk, hand-rolled edge, 90 cm.' },
];
// Full-screen looks: each has a background colour, big numeral, and the garments worn in it (with default colours and art-directed crop)
export const LOOKS = [
  { n: '01', title: 'Slow Coat', bg: '#c9bfe0', ink: '#16161a', crop: [0, 0, 600, 900], items: [{ p: 'long-coat', c: 'ink', x: 300, y: 470, s: 1.0 }, { p: 'scarf', c: 'rust', x: 245, y: 215, s: 0.5 }], line: 'A coat that does the talking.' },
  { n: '02', title: 'Ribs & Pleats', bg: '#d6a98d', ink: '#16161a', crop: [0, 0, 600, 900], items: [{ p: 'rib-knit', c: 'bone', x: 300, y: 330, s: 0.95 }, { p: 'pleat-skirt', c: 'ink', x: 300, y: 700, s: 1.0 }], line: 'Soft on top, sharp below.' },
  { n: '03', title: 'Open Twill', bg: '#aebc98', ink: '#16161a', crop: [0, 0, 600, 900], items: [{ p: 'short-coat', c: 'sand', x: 300, y: 330, s: 1.0 }, { p: 'wide-trouser', c: 'ink', x: 300, y: 720, s: 1.0 }], line: 'Worn open, worn often.' },
  { n: '04', title: 'Pale Poplin', bg: '#e6e0cf', ink: '#16161a', crop: [0, 0, 600, 900], items: [{ p: 'poplin-shirt', c: 'sky', x: 300, y: 320, s: 1.0 }, { p: 'fine-knit', c: 'ink', x: 300, y: 340, s: 0.78 }, { p: 'tote', c: 'clay', x: 480, y: 600, s: 0.6 }], line: 'Layers without bulk.' },
  { n: '05', title: 'Night Cut', bg: '#1b1c20', ink: '#f2f2ee', crop: [0, 0, 600, 900], items: [{ p: 'long-coat', c: 'bone', x: 300, y: 470, s: 1.0 }, { p: 'ankle-boot', c: 'ink', x: 300, y: 830, s: 0.6 }], line: 'Bone against black.' },
  { n: '06', title: 'Rust & Lilac', bg: '#b4684a', ink: '#16161a', crop: [0, 0, 600, 900], items: [{ p: 'rib-knit', c: 'lilac', x: 300, y: 330, s: 0.95 }, { p: 'wide-trouser', c: 'sand', x: 300, y: 720, s: 1.0 }, { p: 'scarf', c: 'sky', x: 460, y: 180, s: 0.5 }], line: 'The two colours nobody pairs.' },
];
export const BAG_RULES = { shippingFlat: 250, freeOver: 15000, taxPct: 12, maxPerLine: 5, demoCode: { code: 'SLOW10', pct: 10 } };
