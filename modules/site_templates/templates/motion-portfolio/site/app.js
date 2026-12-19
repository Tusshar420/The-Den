const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
if (!reduce) {
  import("./vendor/motion.js").then(({ animate, scroll, inView, hover, press, stagger }) => {
    const root = document.documentElement;
    root.classList.add("js-motion");
    const curtain = document.querySelector(".curtain");

    // Page transition: curtain wipes away on enter, wipes in before leaving
    if (curtain) {
      curtain.classList.add("cover");
      animate(curtain, { transform: ["translateY(0%)", "translateY(-100%)"] }, { duration: 0.6, ease: "easeInOut" })
        .then(() => curtain.classList.remove("cover"));
      document.querySelectorAll("a[data-page]").forEach((a) => {
        a.addEventListener("click", (e) => {
          if (e.metaKey || e.ctrlKey || e.shiftKey) return;
          e.preventDefault();
          animate(curtain, { transform: ["translateY(100%)", "translateY(0%)"] }, { duration: 0.45, ease: "easeInOut" })
            .then(() => (location.href = a.href));
        });
      });
      addEventListener("pageshow", (e) => { if (e.persisted) curtain.style.transform = "translateY(100%)"; });
    }

    // Hero: staggered word slide-up, then supporting items fade in
    const words = document.querySelectorAll(".hero h1 .w span");
    if (words.length) animate(words, { transform: ["translateY(110%)", "translateY(0%)"] }, { delay: stagger(0.08, { startDelay: 0.5 }), type: "spring", bounce: 0.15, visualDuration: 0.6 });
    document.querySelectorAll(".hero-in").forEach((el, i) =>
      animate(el, { opacity: [0, 1], transform: ["translateY(16px)", "translateY(0px)"] }, { delay: 0.9 + i * 0.12, duration: 0.5, ease: "easeOut" }));

    // Scroll progress bar
    const bar = document.querySelector(".progress");
    if (bar) scroll(animate(bar, { transform: ["scaleX(0)", "scaleX(1)"] }, { ease: "linear" }));

    // Scroll reveals, staggered inside groups
    inView("[data-reveal-group]", (group) => {
      const kids = group.querySelectorAll("[data-reveal]");
      animate(kids, { opacity: [0, 1], transform: ["translateY(28px)", "translateY(0px)"] }, { delay: stagger(0.1), type: "spring", bounce: 0.1, visualDuration: 0.6 });
    }, { amount: 0.2 });
    inView("[data-reveal]:not([data-reveal-group] [data-reveal])", (el) => {
      animate(el, { opacity: [0, 1], transform: ["translateY(28px)", "translateY(0px)"] }, { duration: 0.6, ease: "easeOut" });
    }, { amount: 0.3 });

    // Hover: cards lift, artwork scales; buttons press
    document.querySelectorAll(".card").forEach((card) => {
      const art = card.querySelector(".art svg");
      hover(card, () => {
        animate(card, { transform: "translateY(-6px)" }, { type: "spring", bounce: 0.2, visualDuration: 0.35 });
        if (art) animate(art, { transform: "scale(1.12) rotate(-3deg)" }, { type: "spring", bounce: 0.25, visualDuration: 0.45 });
        return () => {
          animate(card, { transform: "translateY(0px)" }, { type: "spring", bounce: 0.1, visualDuration: 0.3 });
          if (art) animate(art, { transform: "scale(1) rotate(0deg)" }, { type: "spring", bounce: 0.1, visualDuration: 0.4 });
        };
      });
    });
    document.querySelectorAll(".btn").forEach((b) => {
      hover(b, () => { animate(b, { scale: 1.05 }, { type: "spring", bounce: 0.3, visualDuration: 0.3 }); return () => animate(b, { scale: 1 }, { type: "spring", bounce: 0.2, visualDuration: 0.3 }); });
      press(b, () => { animate(b, { scale: 0.95 }, { duration: 0.12 }); return () => animate(b, { scale: 1.05 }, { type: "spring", bounce: 0.3, visualDuration: 0.3 }); });
    });

    // Count-up numbers
    document.querySelectorAll("[data-count]").forEach((el) => {
      const to = +el.dataset.count;
      inView(el, () => { animate(0, to, { duration: 1.4, ease: "easeOut", onUpdate: (v) => (el.textContent = Math.round(v)) }); });
    });
  }).catch(() => {});
}
const f = document.querySelector("form");
if (f) f.addEventListener("submit", (e) => { e.preventDefault(); const n = f.querySelector(".note"); n.textContent = "Thanks. This is a sample form, so nothing was sent."; });
