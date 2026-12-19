# Studio Impeccable (sample template)

A landing page for a creative studio: hero, work grid, services, process and contact.
All names, projects and prices are fictional sample content. Replace them with your own.

## Preview

No install needed. Either open `index.html` in a browser, or run a tiny server in this folder:

    python3 -m http.server 8000

then visit http://localhost:8000.

## Files

- `index.html` the page
- `styles.css` colours, type and layout (change the inks in `:root`)
- `script.js` registration animation, form checks
- `assets/` six sample project images (SVG, drawn for this template)

## Notes

- The forms check input and show a confirmation, but send nothing. Connect `#contact-form` to your own form service or email endpoint.
- Fonts load from Google Fonts (Bricolage Grotesque, Hanken Grotesk, Red Hat Mono). Offline, the page falls back to system fonts.
- Motion is switched off when the visitor prefers reduced motion.
- Works from 360px phones up. Keyboard and screen reader friendly.
