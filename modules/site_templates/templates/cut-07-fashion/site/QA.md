# QA results (Playwright, Chromium headless)
Run date: 2026-12-11. `npm test` passes (4 bag tests). Browser script: 25 checks, 0 failed.

- PASS — six looks render
- PASS — look → product opens overlay; close returns to same look and scroll (2700 → 2700)
- PASS — shop lists 10 products; category filter narrows; Clear restores; price sort ascending
- PASS — sold-out size is disabled; adding without a size shows a message
- PASS — add to bag updates count; increment works; bag saved to localStorage; refresh keeps it
- PASS — total shows subtotal, shipping, 12% demo tax (₹49,800 → ₹5,976 → ₹55,776); invalid promo code shows a message
- PASS — checkout is labelled demo; placing it reaches the done page with a DEMO- reference
- PASS — no horizontal overflow at 320, 390, 768, 1440, 1920 px
- PASS — first Tab lands on the skip link
- PASS — reduced motion: page renders
- PASS — no console or page errors

Fixes during QA: header was unreadable over the shop grid (now solid on non-home pages); bag button invisible there (colour fixed); scroll position carried into the shop (now resets); "Scroll" cue overlapped the intro on phones (hidden under 600 px).
**Unverified:** real touch devices, Safari/Firefox, screen reader, Lighthouse scores, forward-and-reverse scroll feel on a real trackpad.

## Upgrade 02 (2026-12-11)
- Not changed in this round. Photography was **not sourced**.
- Round 1 checks (25 browser checks, 4 bag tests) stand for the unchanged site.
