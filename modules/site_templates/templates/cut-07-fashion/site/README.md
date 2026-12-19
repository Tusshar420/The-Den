# CUT 07 — shoppable fashion editorial (concept)

A fictional label. No framework: vanilla JS + SVG + Vite. Concept project by **Kodeaura7**; the brand, products, prices and stock are invented.

## Run
```bash
npm ci
npm run dev       # dev server
npm run build     # production build in dist/
npm run preview   # serve the build
npm test          # bag logic tests (node:test): stock limits, totals, shipping, tax
```

## What it does
- **Looks as a scrolling editorial.** Six full-height looks. Tap any garment (or its tag) to open the product.
- **Close returns you to the same look**, at the same scroll position. Browser Back does the same.
- **Shop.** Filter by category, size, colour and "in stock only"; sort by price or A–Z. Filters are remembered.
- **Product page.** Colour and size pickers with live stock: "2 left", "sold out" (disabled). Adding without a size shows a message.
- **Bag drawer.** Quantity is capped at stock. Subtotal, free shipping over ₹15,000, demo tax (12%), promo-code field. Saved on your device, kept after refresh.
- **Demo checkout.** Clearly labelled as a demonstration: no payment, no personal details, no order.

## Customise
Products, colours, stock, looks: `src/data.js`. Bag maths: `src/cart.js` (pure functions, tested). Garment drawings: `src/garments.js`. Colours/type: CSS variables at the top of `src/style.css`.

## Status after upgrade 02: NOT UPGRADED (still drawn garments)
The brief asks for real fashion photography, fabric zoom and variant imagery, with the bag and checkout kept. **Imagery was not replaced.** The bag, stock-aware sizes and demo checkout still work as before.

What is missing, exactly:
- **Rights-cleared fashion photographs** per look: 3 looks x (front, detail, fabric close-up) and one image per colour variant, about 30 images. Candidates to check, not yet checked: Wikimedia Commons fashion and runway photographs, and free-licence stock sites (terms to be read and recorded). Photos of identifiable people also need model-release terms, which many free sources do not give; that is the main risk.
- A fabric-zoom view and variant switching that swaps the photo.

Where it goes: `public/img/looks/`, referenced from `src/data.js`, logged in CREDITS.md. How to verify: switch each variant and compare the picture, zoom the fabric, buy a garment and return to the same look.

## Known gaps (honest)
- Garments are **generated SVG drawings**, not photographs. They are stylised flat illustrations.
- Checkout is a demo only. There is no payment, no shipping and no live URL.
- Not tested on real touch devices, Safari, Firefox, or with a screen reader.
