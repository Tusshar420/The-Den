# Motion Portfolio

A two-page animated portfolio built with the Motion library (animate, scroll, inView, hover, press, stagger). Sample content for a fictional designer.

## Preview
No install needed. Motion is bundled in `vendor/motion.js` (Motion 15). Browsers block modules from file://, so serve the folder:

    python3 -m http.server 8000

Then open http://localhost:8000.

## What moves
- Hero words slide up with a spring stagger
- Scroll progress bar, scroll reveals, count-up numbers
- Card and button hover and press springs
- Curtain wipe between pages

With "reduce motion" on, none of it runs and everything shows at once.
