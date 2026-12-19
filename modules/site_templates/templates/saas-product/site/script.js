(function(){
  var d=document,root=d.documentElement;
  var still=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  // Scroll reveal (skipped when the visitor asks for less motion)
  if(!still&&'IntersectionObserver' in window){
    root.classList.add('js');
    var els=d.querySelectorAll('.glass,.plan,details,.mock');
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){e.target.classList.add('in');io.unobserve(e.target);}});},{threshold:.1});
    els.forEach(function(el){el.classList.add('rv');io.observe(el);});
  }
  // Monthly / yearly toggle
  var bm=d.getElementById('bm'),by=d.getElementById('by'),note=d.getElementById('billnote');
  function set(y){
    bm.setAttribute('aria-pressed',String(!y));by.setAttribute('aria-pressed',String(y));
    d.querySelectorAll('.price b[data-m]').forEach(function(b){b.textContent='$'+(y?b.dataset.y:b.dataset.m);});
    note.textContent=y?'Billed yearly. Prices in US dollars.':'Billed monthly. Prices in US dollars.';
  }
  bm.addEventListener('click',function(){set(false);});
  by.addEventListener('click',function(){set(true);});
  // Sign-up form (demo only, nothing is sent)
  var f=d.querySelector('.signup'),i=d.getElementById('email'),m=d.getElementById('msg');
  f.addEventListener('submit',function(e){
    e.preventDefault();
    var ok=/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(i.value);
    i.setAttribute('aria-invalid',String(!ok));
    m.className='msg '+(ok?'ok':'err');
    m.textContent=ok?'Thanks. This is a demo, so no account was made.':'Please enter a valid email, like you@company.com.';
    if(!ok)i.focus();
  });
})();
