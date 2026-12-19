(function () {
  var root = document.documentElement;
  root.classList.add('js');
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Headline: cyan and magenta plates snap into register once.
  var reg = document.querySelector('[data-reg]');
  if (reg) {
    if (reduce) reg.classList.add('is-set');
    else requestAnimationFrame(function () { setTimeout(function () { reg.classList.add('is-set'); }, 250); });
  }

  // Work tiles print in as they scroll into view. Visible by default without JS.
  var tiles = document.querySelectorAll('[data-reg-tile]');
  if (reduce || !('IntersectionObserver' in window)) {
    tiles.forEach(function (t) { t.classList.add('is-set'); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.querySelector('[data-reg-tile]').classList.add('is-set'); io.unobserve(e.target); }
      });
    }, { threshold: 0.12 });
    document.querySelectorAll('.tile').forEach(function (t) { io.observe(t); });
  }

  var emailOk = function (v) { return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v); };

  // Hero brief: carries the email into the full form.
  var brief = document.getElementById('brief');
  var briefEmail = document.getElementById('brief-email');
  var briefErr = document.getElementById('brief-err');
  brief.addEventListener('submit', function (e) {
    e.preventDefault();
    var v = briefEmail.value.trim();
    if (!emailOk(v)) {
      briefErr.hidden = false;
      briefEmail.setAttribute('aria-invalid', 'true');
      briefEmail.setAttribute('aria-describedby', 'brief-err');
      briefEmail.focus();
      return;
    }
    briefErr.hidden = true;
    briefEmail.removeAttribute('aria-invalid');
    document.getElementById('f-email').value = v;
    document.getElementById('contact').scrollIntoView({ behavior: reduce ? 'auto' : 'smooth' });
    document.getElementById('f-name').focus({ preventScroll: true });
  });

  // Contact form: checks fields, then confirms. No server: replace with your own endpoint.
  var form = document.getElementById('contact-form');
  var status = document.getElementById('form-status');
  var fields = [
    { id: 'f-name', ok: function (v) { return v.length > 1; } },
    { id: 'f-email', ok: emailOk },
    { id: 'f-msg', ok: function (v) { return v.length > 5; } }
  ];
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var firstBad = null;
    fields.forEach(function (f) {
      var el = document.getElementById(f.id);
      var err = document.getElementById(f.id + '-err');
      var good = f.ok(el.value.trim());
      err.hidden = good;
      if (good) { el.removeAttribute('aria-invalid'); el.removeAttribute('aria-describedby'); }
      else { el.setAttribute('aria-invalid', 'true'); el.setAttribute('aria-describedby', f.id + '-err'); if (!firstBad) firstBad = el; }
    });
    status.className = 'form__status';
    if (firstBad) { status.textContent = 'Please fix the fields marked above.'; firstBad.focus(); return; }
    status.textContent = 'Proof received. We reply within two working days.';
    status.className = 'form__status is-ok';
    form.reset();
  });
})();
