# QA results (Playwright, Chromium headless)
Run date: 2026-12-11. `npm test` passes (2 content tests).

- PASS — hero: line drawing progresses through four stages on scroll (1,2,2,4)
- PASS — facade: fills absent at top, present at end (0.00 -> 1.00)
- PASS — archive lists all 10
- PASS — type filter Cultural → 4 projects (4 of 10 projects)
- PASS — type + years combine (Cultural, 2023–24) (2 of 10 projects)
- PASS — project page opens at top
- PASS — back to archive restores filter ({"y":200,"count":"4 of 10 projects","pressed":"Cultural"})
- PASS — back to archive restores scroll position (±40px) (200 -> 200)
- PASS — browser back keeps filter
- PASS — selecting a room on the plan swaps photograph and notes
- PASS — plan rooms work by keyboard
- PASS — room is kept in the URL (shareable)
- PASS — refresh keeps the selected room
- PASS — shortlist counter updates
- PASS — exported brief contains both projects, notes and name
- PASS — shortlist survives refresh
- PASS — no page errors
- PASS — no horizontal overflow at 390px
- PASS — no horizontal overflow at 320px
- PASS — no horizontal overflow at 768px
- PASS — no horizontal overflow at 1920px
- PASS — reduced motion: finished facade shown immediately

Widths reviewed by screenshot: 320, 390, 768, 1440, 1920. First QA pass failed two filter checks because of wrong test selectors (labels count as children); selectors fixed, app unchanged.
**Unverified:** real touch devices, Safari/Firefox, screen reader, Lighthouse scores. Plan-room labels shrink on very narrow phones.

## Upgrade 02 (2026-12-11)
- Not changed in this round. The photo rebuild was **not started**.
- Round 1 checks stand for the unchanged site.
