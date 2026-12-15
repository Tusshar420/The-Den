// The Den 2.0 - shared data layer for the design components (*.dc.html).
// Every component reads live data from window.Den instead of the mock
// constants it shipped with, and calls Den.act() where the prototype showed a
// toast. Plain script (no modules) so it is ready before support.js boots.
(function () {
  'use strict';
  const KEY_STORAGE = 'cq_api_key';           // same key the old dashboard kept - nobody re-enters it
  const C = { coral: '#FF7B5C', amber: '#FFB547', teal: '#45E0C8', err: '#FF5470', blue: '#7FB2FF', violet: '#A58BFF', green: '#6FCF97' };
  const PALETTE = ['#FF7B5C', '#7FB2FF', '#E6C07B', '#7FD1B9', '#A58BFF', '#45E0C8', '#FFB547', '#E8825A', '#4F9DE8', '#C9B8FF'];
  const POLL_MS = 5000;

  // The last errors this page hit - the Status screens show and report them (Den 2.1).
  const errors = [];
  const keepError = (msg, stack) => { errors.push({ at: new Date().toISOString(), text: String(stack || msg || 'Unknown error').slice(0, 4000) + '\n    ' + location.hash + ' · ' + navigator.userAgent }); if (errors.length > 20) errors.shift(); };
  window.addEventListener('error', e => keepError(e.message, e.error && e.error.stack));
  window.addEventListener('unhandledrejection', e => { const r = e.reason; keepError(r && r.message ? r.message : String(r), r && r.stack); });
  // A page that failed to draw (support.js catches it and shows a red line): keep it here and send it once
  // per page load to the ui_errors module, so it can be looked into from the Den, not only from this tab.
  const sentRender = new Set();
  window.__dcRenderError = (page, e) => {
    const message = String((e && e.message) || e || 'Unknown error'), key = page + '|' + message;
    if (sentRender.has(key)) return; sentRender.add(key);
    const stack = String((e && e.stack) || '').slice(0, 6000);
    keepError(page + ': ' + message, stack);
    api('/modules/commands/den-ui-error', { method: 'POST', body: { arg: JSON.stringify({ page, message, stack, hash: location.hash, agent: navigator.userAgent }) } }).catch(() => {});
  };

  // Pages also call fetch() themselves (downloads, exports, reports). Every request to this Den carries the
  // workspace on screen too, so no answer can mix in another workspace (see den_scope.py on the server).
  const rawFetch = window.fetch.bind(window);
  window.fetch = (input, init) => {
    try {
      const url = typeof input === 'string' ? input : (input && input.url) || '';
      const sameDen = !/^[a-z]+:\/\//i.test(url) || url.startsWith(location.origin) || (Den.base() && url.startsWith(Den.base()));
      if (sameDen && typeof input === 'string') {
        const h = new Headers((init && init.headers) || {});
        if (!h.has('X-Den-Area')) h.set('X-Den-Area', curArea());
        init = { ...(init || {}), headers: h };
      }
    } catch (e) {}
    return rawFetch(input, init);
  };

  const subs = new Set();
  let emitQueued = false;
  const emit = () => {
    if (emitQueued) return;
    emitQueued = true;
    Promise.resolve().then(() => { emitQueued = false; subs.forEach(fn => { try { fn(); } catch (e) { console.error(e); } }); });
  };

  const store = {
    loaded: false, needKey: false, offline: false,
    projects: [], tasks: [], approvals: [], status: null, settings: null, models: [], summary: null, service: null,
  };
  // Lazily loaded resources: name -> { data, at, busy, path, ttl }
  const cache = {};

  const tint = (hex, a) => { if (!hex || hex[0] !== '#') return hex; const n = parseInt(hex.slice(1), 16); return `rgba(${n >> 16},${(n >> 8) & 255},${n & 255},${a})`; };

  async function api(path, { method = 'GET', body, raw, headers } = {}) {
    // Signed out (or the server refused us): don't keep asking - 10 refusals a minute lock this device out (429).
    if (store.needKey) { const err = new Error('Sign-in needed'); err.status = 401; throw err; }
    // The session cookie goes with every request by itself; a browser that still keeps the old key sends that too.
    // Every request names the workspace on screen: the server answers with that workspace's data only.
    const h = { ...(Den.key() ? { 'X-API-Key': Den.key() } : {}), 'X-Den-Area': curArea(), ...(headers || {}) };
    const opts = { method, headers: h };
    if (body !== undefined) {
      if (raw) opts.body = body;
      else { h['Content-Type'] = 'application/json'; opts.body = JSON.stringify(body); }
    }
    let res;
    try { res = await fetch(Den.base() + path, opts); } catch (e) { store.offline = true; emit(); throw new Error('The Den is not reachable'); }
    if (store.offline) { store.offline = false; emit(); }
    if (!res.ok) {
      let detail = res.statusText;
      try { const j = await res.json(); detail = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail || j); } catch (e) {}
      // Only a refused API key means "sign in again" - a wrong PIN or a locked vault (401/403 too) must not.
      if (res.status === 401 && /X-API-Key/i.test(detail || '')) {
        store.needKey = true; emit();
        const err = new Error('Sign-in needed'); err.status = res.status; throw err;
      }
      const err = new Error(detail || ('HTTP ' + res.status)); err.status = res.status; throw err;
    }
    if (res.status === 204) return null;
    const ct = res.headers.get('content-type') || '';
    return ct.includes('json') ? res.json() : res.text();
  }

  async function refresh() {
    const g = areaGen;
    const [projects, tasks, approvals, status, settings, models, summary] = await Promise.all([
      api('/projects'), api('/tasks?limit=300'), api('/approvals'), api('/queue/status'),
      api('/settings').catch(() => store.settings), api('/octopus/models').catch(() => store.models),
      api('/usage/summary').catch(() => store.summary),
    ]);
    if (g !== areaGen) return;   // asked for before a workspace switch: that workspace's data must not show here
    Object.assign(store, { projects, tasks, approvals, status, settings, models, summary, loaded: true, needKey: false });
    migrateWorkspaces();
    cur();                                     // window.denCur for the pages that read it directly
    emit();
  }

  // Workspaces used to be other Dens by address; they're working areas now. Turn any old entries (like
  // "Cmentor") into areas once, then forget the addresses. Waits quietly until the server has /den/areas.
  let migrating = false;
  function migrateWorkspaces() {
    const old = (prefs().workspaces || []); if (!old.length || migrating) return; migrating = true;
    Promise.all(old.map(w => api('/den/areas', { method: 'POST', body: { name: w.name } }).catch(e => { if (e.status !== 409) throw e; })))
      .then(() => { setPref('workspaces', []); invalidate('areas'); }).catch(() => {}).finally(() => { migrating = false; });
  }

  let pollId = null, hiddenTicks = 0;
  // In a background tab only approvals are checked (every 20s), so a new one can still raise a desktop alert.
  function pollApprovals() {
    api('/approvals').then(a => {
      const sig = x => (x || []).map(y => y.id + ':' + y.status).join();
      if (sig(a) !== sig(store.approvals)) { store.approvals = a; emit(); }
    }).catch(() => {});
  }
  // ---------------------------------------------------------------- signing in (login.py)
  // A username and password give this browser a session cookie the page's scripts can't read. A browser
  // that still keeps the old API key swaps it for a session as soon as a login exists, then forgets the key.
  const forgetKey = () => { try { localStorage.removeItem(KEY_STORAGE); } catch (e) {} };
  async function authPost(path, body) {
    const h = { 'Content-Type': 'application/json', ...(Den.key() ? { 'X-API-Key': Den.key() } : {}) };
    let res;
    try { res = await fetch(base() + path, { method: 'POST', headers: h, body: JSON.stringify(body || {}) }); }
    catch (e) { const err = new Error('The Den isn’t reachable right now.'); err.status = 0; throw err; }
    let j = null; try { j = await res.json(); } catch (e) {}
    if (!res.ok) { const err = new Error((j && typeof j.detail === 'string' && j.detail) || ('HTTP ' + res.status)); err.status = res.status; throw err; }
    return j;
  }
  function authState() {
    return fetch(base() + '/auth/state', { headers: Den.key() ? { 'X-API-Key': Den.key() } : {} })
      .then(r => r.ok ? r.json() : Promise.reject(new Error('HTTP ' + r.status))).then(a => { store.auth = a; emit(); return a; });
  }
  function signedIn(j) {
    forgetKey();
    store.auth = { ...(store.auth || {}), configured: true, signed_in: true, via: 'session', username: j && j.username };
    store.needKey = false; start(); emit();
    return j;
  }
  const auth = {
    state: authState,
    login: (username, password, remember) => authPost('/auth/login', { username, password, remember: remember !== false }).then(signedIn),
    // body: { username, password, remember, key | current_password } - creates the login, or replaces it
    setup: body => authPost('/auth/setup', body).then(signedIn),
    later: () => { store.authLater = true; emit(); },
    logout: everywhere => authPost('/auth/logout', { everywhere: !!everywhere }).catch(() => {}).then(() => { forgetKey(); location.reload(); }),
  };
  function boot() {
    authState().then(a => {
      if (!a.signed_in) { store.needKey = true; emit(); return; }
      if (a.via === 'key' && a.configured) authPost('/auth/key-session').then(signedIn).catch(() => {});
      start();
    }, () => start());
  }

  function start() {
    refresh().catch(e => console.warn('[den]', e.message));
    clearInterval(pollId);
    pollId = setInterval(() => {
      if (store.needKey) return;
      if (document.hidden) { if (store.loaded && ++hiddenTicks % 4 === 0) pollApprovals(); return; }
      refresh().catch(() => {});
      // keep lazily loaded resources that are on screen fresh too
      const now = Date.now();
      Object.keys(cache).forEach(k => { const c = cache[k]; if (c.live && now - c.at > c.ttl) load(k); });
    }, POLL_MS);
  }

  // need(name, path, ttl): the cached value (undefined until first load); fetches when stale.
  function need(name, path, ttl = 30000) {
    let c = cache[name];
    if (!c) c = cache[name] = { data: undefined, at: 0, busy: false, path, ttl, live: true };
    if (path && c.path !== path) { c.path = path; c.at = 0; c.data = undefined; }
    c.ttl = ttl;
    if (!c.busy && Date.now() - c.at > ttl) load(name);
    return scoped(name, c.data);
  }
  // The workspace switcher: lists that belong to projects only show the chosen workspace's (General is in all).
  // The result is remembered per workspace so the same array comes back until the data or the workspace changes.
  const byProject = (list, f = x => x.project_id) => (Array.isArray(list) ? list.filter(x => inArea(f(x) == null ? null : projectById(f(x)))) : list);
  const SCOPED = new Set(['timeline', 'schedules', 'followups', 'wkfu', 'activity', 'rpMessages', 'pad', 'checklist', 'wkruns']);
  function scoped(name, data) {
    /* only the lists above: area() reads 'areas' through need(), so filtering every name looped forever once a workspace was picked */
    if (!data || !SCOPED.has(name)) return data;
    const c = cache[name];
    if (c.scopedFrom === data && c.scopedArea === area() && c.scopedN === store.projects.length) return c.scopedOut;
    let out = data;
    if (name === 'timeline' && Array.isArray(data.events)) {
      out = { ...data, events: byProject(data.events), health: Object.fromEntries(Object.entries(data.health || {}).filter(([id]) => inArea(projectById(Number(id))))) };
    } else if (name === 'schedules' || name === 'followups' || name === 'wkfu') {
      out = Array.isArray(data) ? data.filter(x => (x.subject && x.subject !== 'project') || inArea(x.project_id == null && x.subject_id == null ? null : projectById(x.project_id != null ? x.project_id : x.subject_id))) : data;
    } else if (name === 'activity' && Array.isArray(data.events)) out = { ...data, events: byProject(data.events) };
    else if (name === 'rpMessages' && Array.isArray(data.chats)) out = { ...data, chats: byProject(data.chats) };
    else if (name === 'pad' && Array.isArray(data.items)) out = { ...data, items: byProject(data.items) };
    else if (name === 'checklist' && Array.isArray(data.items)) out = { ...data, items: byProject(data.items) };
    else if (name === 'wkruns' && Array.isArray(data.runs)) out = { ...data, runs: byProject(data.runs) };
    c.scopedFrom = data; c.scopedArea = area(); c.scopedN = store.projects.length; c.scopedOut = out;
    return out;
  }
  function load(name) {
    const c = cache[name];
    if (!c || c.busy || !c.path || store.needKey) return Promise.resolve(c && c.data);   // retried after sign-in
    c.busy = true; const g = areaGen;
    return api(c.path).then(d => { if (g === areaGen) { c.data = d; c.err = null; } })
      .catch(e => { if (g === areaGen) { c.err = e.message; if (c.data === undefined) c.data = null; } })
      .finally(() => { c.busy = false; c.at = g === areaGen ? Date.now() : 0; emit(); });
  }
  function invalidate(...names) {
    names.flat().forEach(n => {
      Object.keys(cache).forEach(k => { if (k === n || k.startsWith(n + ':')) { cache[k].at = 0; load(k); } });
    });
  }

  // act: run a mutation, then refresh what it touched. Shows a toast on success/failure.
  // at: show it as the small pill at the bottom of that panel instead ('cc', 'pm', 'queue'; see Home's pill()).
  async function act(promiseOrFn, { ok, fail = 'Something went wrong', reload = [], core = true, at } = {}) {
    const say = (t, s, c) => at && Den.pill ? Den.pill(at, t, s, c) : Den.say(t, s, c);
    try {
      const r = await (typeof promiseOrFn === 'function' ? promiseOrFn() : promiseOrFn);
      if (ok) { const [t, s, c] = typeof ok === 'function' ? ok(r) : ok; say(t, s, c); }
      if (core) refresh().catch(() => {});
      if (reload.length) invalidate(reload);
      return r;
    } catch (e) {
      say(fail, e.message, C.err);
      throw e;
    }
  }

  // ---------------------------------------------------------------- formatting
  const pad2 = n => String(n).padStart(2, '0');
  const parseT = iso => (iso ? new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) || iso.length <= 10 ? iso : iso + 'Z') : null);
  function ago(iso, short = true) {
    const d = parseT(iso); if (!d) return '';
    const s = Math.max(0, (Date.now() - d.getTime()) / 1000);
    if (s < 45) return short ? 'now' : 'just now';
    if (s < 3600) return Math.round(s / 60) + 'm' + (short ? '' : ' ago');
    if (s < 86400) return Math.round(s / 3600) + 'h' + (short ? '' : ' ago');
    if (s < 86400 * 7) return Math.round(s / 86400) + 'd' + (short ? '' : ' ago');
    return d.toLocaleDateString([], { day: 'numeric', month: 'short' });
  }
  const clock = iso => { const d = parseT(iso); return d ? pad2(d.getHours()) + ':' + pad2(d.getMinutes()) : ''; };
  // 14:32 today, "Yesterday 14:32", "Mon 14:32" within a week either way, else "12 Oct 14:32".
  const dayClock = iso => { const d = parseT(iso); if (!d) return ''; const today = new Date(); const same = d.toDateString() === today.toDateString();
    if (same) return clock(iso); if (d.toDateString() === new Date(today.getTime() - 864e5).toDateString()) return 'Yesterday ' + clock(iso);
    return (Math.abs(today - d) < 6 * 864e5 ? d.toLocaleDateString([], { weekday: 'short' }) : d.toLocaleDateString([], { day: 'numeric', month: 'short' })) + ' ' + clock(iso); };
  const dur = ms => { if (!ms && ms !== 0) return ''; const s = Math.round(ms / 1000); if (s < 60) return s + 's'; const m = Math.round(s / 60); if (m < 60) return m + 'm'; return Math.floor(m / 60) + 'h ' + (m % 60) + 'm'; };
  // Settings › Money: one currency symbol for the whole Den (symbol only - amounts are never converted).
  // A deal stored in another currency than USD keeps its own symbol.
  const CURRENCIES = { USD: '$', INR: '₹', EUR: '€', GBP: '£', AED: 'AED ', AUD: 'A$' };
  const currency = () => { const c = (prefs() || {}).currency; return CURRENCIES[c] ? c : 'USD'; };
  const cur = () => { const sym = CURRENCIES[currency()]; window.denCur = sym; return sym; };
  const money = (v, code) => { if (v == null) return ''; const sym = code && code !== 'USD' && CURRENCIES[code] ? CURRENCIES[code] : cur(); return sym + (Math.abs(v) >= 1000 ? Math.round(v).toLocaleString() : Number(v).toFixed(2)); };
  const today = () => { const d = new Date(); return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); };
  const ymd = d => d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate());
  // Model replies are Markdown; the design shows plain text, so drop the markup characters.
  const plain = t => String(t || '').replace(/```[a-z]*\n?/gi, '').replace(/\*\*(.+?)\*\*/g, '$1').replace(/__(.+?)__/g, '$1').replace(/`([^`]+)`/g, '$1').replace(/^#{1,6}\s+/gm, '').replace(/^\s*[-*]\s+/gm, '• ');
  const firstLine = (s, n = 90) => { const l = String(s || '').trim().split('\n')[0]; return l.length > n ? l.slice(0, n - 1) + '…' : l; };

  // A running task's live line (the worker's "Reading x", "Searching for y" - see describe_tool) split into
  // a verb for the chat's typing indicator and what it's on. No line yet, or between steps, reads "Thinking".
  const LIVE_VERBS = [[/^Running /, 'Running'], [/^Reading /, 'Reading'], [/^Editing /, 'Editing'], [/^Writing /, 'Writing'],
    [/^Searching the web for /, 'Searching the web'], [/^Searching for /, 'Searching'], [/^Looking for files matching /, 'Looking for files'],
    [/^Listing /, 'Looking around'], [/^Fetching /, 'Fetching'], [/^Delegating: /, 'Delegating'], [/^Updating its plan/, 'Planning'],
    [/^Waiting for your OK: /, 'Waiting for you'], [/^You approved · /, 'Resuming'], [/^Claude account: /, 'Starting up'], [/^Using /, 'Using']];
  const liveStep = (text, dot) => { const t = String(text || '').trim(); let verb = 'Working', what = t;
    if (!t || /^(Thinking|Working|Getting started)\b/i.test(t)) { verb = 'Thinking'; what = ''; }
    else { const m = LIVE_VERBS.find(([re]) => re.test(t)); if (m) { verb = m[1]; what = t.replace(m[0], ''); } }
    return { you:false, bot:false, step:false, live:true, verb, what:firstLine(what, 140), text:t, dot:dot || C.teal }; };
  // What happened during a task, in order, for the chat: the small step lines (only the last `n`) plus
  // everything Claude said while working ("say" events), which show up the moment they are saved. A say that
  // is just the final answer again is left out, since the answer is shown on its own at the end.
  const threadFlow = (events, t, n) => {
    const all = (events || []).filter(e => e.kind !== 'result'); const sum = String((t && t.result_summary) || '');
    const steps = all.filter(e => e.kind !== 'say'); const keep = new Set(steps.slice(-n));
    return all.filter(e => e.kind === 'say' ? !(sum && sum.includes(String(e.text).slice(0, 200))) : keep.has(e))
      .map(e => ({ say: e.kind === 'say', e }));
  };
  // Restart the Den and make it feel like one: cover the page, wait until the Den really starts again
  // (/health gives a new boot id each start), then reload the page so everything is fresh.
  let restarting = false;
  const restartDen = (hard) => {
    if (restarting) return Promise.resolve(); restarting = true;
    const veil = document.createElement('div');
    veil.style.cssText = 'position:fixed;inset:0;z-index:99999;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;background:rgba(10,14,20,0.94);color:#E8EEF4;font-family:Inter,system-ui,sans-serif;text-align:center;backdrop-filter:blur(12px)';
    veil.innerHTML = '<style>@keyframes denrs{to{transform:rotate(360deg)}}</style><div style="width:38px;height:38px;border-radius:50%;border:3px solid rgba(255,255,255,0.14);border-top-color:#FF7B5C;animation:denrs .9s linear infinite"></div>'
      + '<div style="font-size:18px;font-weight:650">' + (hard ? 'Force restarting The Den…' : 'Restarting The Den…') + '</div>'
      + '<div id="denrs-sub" style="font-size:13px;color:#A3B0BE;max-width:340px">' + (hard ? 'Stopping now. Your running task goes back to the queue.' : 'Waiting for running tasks to finish first.') + '</div>';
    document.body.appendChild(veil);
    const health = () => fetch('/health', { cache:'no-store' }).then(r => r.ok ? r.json() : null).catch(() => null);
    const t0 = Date.now();
    return health().then(h0 => {
      const before = h0 && h0.boot; let gone = false, failedAt = 0;
      const poll = () => health().then(h => {
        if (!h) gone = true;
        if (h && (gone || (before && h.boot !== before))) { const sub = veil.querySelector('#denrs-sub'); if (sub) sub.textContent = 'Back. Refreshing…'; return setTimeout(() => location.reload(), 400); }
        if (failedAt && Date.now() - failedAt > 15000) { veil.remove(); restarting = false; return Den.say('Couldn’t restart', 'The Den did not respond.', C.err); }
        if (Date.now() - t0 > 600000) { veil.remove(); restarting = false; return; }
        setTimeout(poll, 1000); });
      return api('/service/restart', { method:'POST', body:{ hard:!!hard } }).then(() => setTimeout(poll, 800))
        .catch(() => { failedAt = Date.now(); poll(); });   // a hard restart can cut the reply short, so keep watching
    });
  };
  // A running task the worker's stuck watch flagged (worker.flag_stuck): no output for a while, not paused, not waiting on you.
  const isStuck = t => !!(t && t.status === 'running' && t.stuck_reason && !t.paused);
  const stuckFor = t => dur(Date.now() - (parseT(t.stuck_since) || new Date()).getTime());
  // The live line for a running task: liveStep, or a red "Stuck" one when it's gone quiet.
  const taskLive = t => (isStuck(t) ? { ...liveStep(t.current_step, C.err), verb:'Stuck', what:'no output for ' + stuckFor(t) + ' · stop or retry it', text:t.stuck_reason } : liveStep(t.current_step));

  // ---------------------------------------------------------------- domain helpers
  const projectById = id => store.projects.find(p => p.id === id) || null;
  const projColor = p => (p ? (p.is_general ? C.green : p.color || PALETTE[(p.id || 0) % PALETTE.length]) : C.green);
  const projName = p => (p ? p.name : 'General');
  // The address names a project, not its number: #/projects/the-den/chats. Two projects with the same name get "-<id>" on the end.
  const slugify = n => String(n || '').toLowerCase().trim().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  const projSlug = p => { const b = slugify(p && p.name); if (!b) return String(p.id); return store.projects.some(q => q.id !== p.id && slugify(q.name) === b) ? b + '-' + p.id : b; };
  // A project from the address: its name, or its number (older links, notifications). null when no project matches.
  const projectFromSlug = key => { const k = decodeURIComponent(String(key || '')).toLowerCase(); if (!k) return null;
    return store.projects.find(p => projSlug(p) === k) || (/^\d+$/.test(k) ? projectById(+k) : null) || null; };
  // ---------------------------------------------------------------- workspaces (working areas in this Den)
  // Pick one workspace and you see only its data, on every screen; "All workspaces" ('all') is the deliberate
  // overview that shows everything. A project's category is its workspace; a chat or note in General keeps the
  // workspace it was made in. Every request names the workspace on screen (X-Den-Area) and the server sends back
  // only its data (den_scope.py; 'all' = not cut); the checks here are a second guard.
  // The choice is per device.
  const AREA_KEY = 'den.area';
  const DEFAULT_AREAS = [{ id: 'work', name: 'Work', color: '#7FB2FF' }, { id: 'personal', name: 'Personal', color: '#FF7B5C' }];
  let areaGen = 0;          // goes up on every switch: answers to older requests are thrown away
  let knownAreas = null;    // the last list from the server (curArea must not call need(), api() uses it)
  const areas = () => { const a = need('areas', '/den/areas', 60000); if (Array.isArray(a) && a.length) knownAreas = a; return knownAreas || DEFAULT_AREAS; };
  const pickArea = (list, want) => (want === 'all' || !want ? 'all' : list.some(x => x.id === want) ? want : 'all');
  const storedArea = () => { try { return localStorage.getItem(AREA_KEY) || ''; } catch (e) { return ''; } };
  const curArea = () => pickArea(knownAreas || DEFAULT_AREAS, storedArea());
  const area = () => pickArea(areas(), storedArea());
  // Switching: forget everything the other workspace sent before anything is drawn, then load this one's.
  const setArea = id => {
    id = id || 'all';
    const before = curArea();
    try { localStorage.setItem(AREA_KEY, id); } catch (e) {}
    if (curArea() === before) { emit(); return; }
    areaGen++;
    Object.assign(store, { projects: [], tasks: [], approvals: [], summary: null, status: null });
    Object.keys(cache).forEach(k => { if (k === 'areas') return; const c = cache[k]; c.data = undefined; c.err = null; c.at = 0; c.busy = false; c.scopedFrom = null; c.scopedOut = null; });
    emit();
    refresh().catch(() => {});
    Object.keys(cache).forEach(k => { if (k !== 'areas' && cache[k].live) load(k); });
  };
  const areaById = id => areas().find(x => x.id === id) || null;
  const generalArea = () => { const g = store.projects.find(p => p.is_general); return (g && g.category) || 'personal'; };
  const inArea = p => area() === 'all' || !p || !!p.is_general || (p.category || 'personal') === area();
  // A task in General belongs to the workspace it was started in (its own area).
  const taskInArea = t => { if (!t) return false; if (area() === 'all') return true; const p = projectById(t.project_id); if (!p) return false;
    return p.is_general ? (t.area || generalArea()) === area() : inArea(p); };
  const allVisibleProjects = () => store.projects.filter(p => p.active !== 0 && p.active !== false && !p.hidden);
  const visibleProjects = () => allVisibleProjects().filter(inArea);
  const generalProject = () => store.projects.find(p => p.is_general) || null;
  const taskTitle = t => (t ? t.title || firstLine(t.prompt, 80) || ('Task #' + t.id) : '');
  const modelById = id => store.models.find(m => m.id === id) || null;
  const modelLabel = id => { if (!id || id === 'auto') return 'Auto'; const m = modelById(id); return m ? m.label : id; };
  const laneLabel = t => (t.lane === 'agent' ? 'Claude Code' : modelLabel(t.model_id) || (t.lane === 'assistant' ? 'assistant' : 'API'));
  const PRIO = { 2: 'Urgent', 1: 'High', 0: 'Normal', '-1': 'Low' };
  const PRIO_N = { Urgent: 2, High: 1, Normal: 0, Low: -1 };
  const prioLabel = n => PRIO[n] || (n > 2 ? 'Urgent' : n < -1 ? 'Low' : 'Normal');
  const pendingApprovals = () => (store.approvals || []).filter(a => a.status === 'pending');
  const taskById = id => store.tasks.find(t => t.id === id) || null;
  const roots = () => store.tasks.filter(t => !t.thread_id && taskInArea(t));
  const running = () => store.tasks.filter(t => t.status === 'running' && taskInArea(t)).sort((a, b) => (a.lane === 'agent' ? 0 : 1) - (b.lane === 'agent' ? 0 : 1));
  const queued = () => store.tasks.filter(t => t.status === 'queued' && taskInArea(t)).sort((a, b) => (a.queue_pos ?? 1e12) - (b.queue_pos ?? 1e12) || a.id - b.id);
  // Runs that ended by asking you something (awaiting_reply) aren't finished - they wait for your answer.
  const waitingOnYou = () => store.tasks.filter(t => t.status === 'done' && t.awaiting_reply && taskInArea(t));
  const finished = () => store.tasks.filter(t => ['done', 'error', 'needs_review'].includes(t.status) && !t.awaiting_reply && taskInArea(t)).sort((a, b) => (b.finished_at || b.created_at || '').localeCompare(a.finished_at || a.created_at || ''));
  // The Stop button (modules/stop_reply): a chat is busy while a message in it runs or waits in line.
  const BUSY = ['running', 'queued', 'rate_limited'];
  const chatBusy = tasks => (tasks || []).some(t => t && BUSY.includes(t.status));
  // Stops everything under way in the chat task t belongs to, so no more tokens are spent on it.
  const stopChat = (t, o = {}) => act(() => api('/modules/commands/stop-reply', { method: 'POST', body: { arg: JSON.stringify({ task_id: t.id }) } }).then(r => {
    const x = r && r.result; if (!x || x.error) throw new Error((x && x.error) || 'The stop_reply module isn’t running'); return x; }),
  { ok: x => ['Stopped', x.stopped.length ? 'No more tokens are spent on this reply' : 'The waiting message won’t run', C.err], fail: 'Couldn’t stop it', ...o });
  const accounts = () => (store.settings && store.settings.claude_accounts) || [];
  const acctName = a => (a ? a.alias || (a.kind === 'mac' ? a.org || 'Mac login' : a.label || a.email || 'Account') : '');
  const acctWin = (a, k) => { const u = a && a.usage && a.usage.windows ? a.usage.windows[k] : null; return u || null; };
  const pct = w => (w && w.utilization != null ? Math.min(100, Math.round(w.utilization * 100)) : 0);
  const usageColor = n => (n >= 95 ? C.violet : n >= 80 ? C.amber : C.teal);
  const resetLabel = (iso, weekly) => { const d = parseT(iso); if (!d) return '—'; return (weekly ? d.toLocaleDateString([], { weekday: 'short' }) + ' ' : '') + clock(iso); };

  // A task as the design's queue row expects it.
  function row(t, extra) {
    const p = projectById(t.project_id);
    const st = t.status;
    const stuck = isStuck(t);
    const sc = st === 'error' || stuck ? C.err : st === 'needs_review' ? C.blue : st === 'running' ? C.teal : st === 'cancelled' ? '#93A1B0' : C.green;
    return {
      id: '#' + t.id, tid: t.id, title: taskTitle(t), project: projName(p), pid: t.project_id, pc: projColor(p),
      l: t.lane || 'agent', lane: laneLabel(t), prio: prioLabel(t.priority || 0),
      meta: stuck ? 'Stuck · ' + stuckFor(t) : st === 'running' ? dur(Date.now() - (parseT(t.started_at) || new Date()).getTime()) : st === 'needs_review' ? 'review' : st === 'queued' ? '' : dur(t.duration_ms),
      step: t.current_step || '', sc, st: tint(sc, 0.14), status: st, stuck, task: t, ...(extra || {}),
    };
  }

  // Pictures (uploads) need the API key, so <img> can't load them directly: fetch once, show a blob URL.
  const imgCache = {};
  function imgUrl(id) {
    if (!id) return '';
    const c = imgCache[id]; if (c) return c.url;
    imgCache[id] = { url: '' };
    fetch(base() + '/uploads/' + encodeURIComponent(id), { headers: { 'X-API-Key': Den.key() } })
      .then(r => (r.ok ? r.blob() : null)).then(b => { if (b) { imgCache[id].url = URL.createObjectURL(b); emit(); } }).catch(() => {});
    return '';
  }

  // Picture viewer: opens on the same page in a modal. Left/Right arrows (keys or buttons) move between the pictures, Esc closes.
  // items = [{ id, name }] (upload ids), start = which one to show first.
  let lbEl = null;
  function lightbox(items, start) {
    items = (items || []).filter(x => x && x.id); if (!items.length) return;
    if (lbEl) lbEl.close();
    let i = Math.max(0, Math.min(start || 0, items.length - 1)); let off = null;
    const root = document.createElement('div');
    root.setAttribute('role', 'dialog'); root.setAttribute('aria-modal', 'true');
    root.style.cssText = 'position:fixed;inset:0;z-index:100000;display:flex;align-items:center;justify-content:center;background:rgba(5,9,14,0.88);backdrop-filter:blur(8px);animation:denRise .18s ease-out;';
    const mk = (txt, css, title) => { const b = document.createElement('button'); b.textContent = txt; b.title = title; b.setAttribute('aria-label', title);
      b.style.cssText = 'position:absolute;width:44px;height:44px;border-radius:50%;border:1px solid rgba(255,255,255,0.14);background:rgba(20,28,38,0.8);color:#E8EEF3;font-size:22px;line-height:1;cursor:pointer;display:grid;place-items:center;' + css; root.appendChild(b); return b; };
    const img = document.createElement('img'); img.alt = '';
    img.style.cssText = 'max-width:90vw;max-height:80vh;object-fit:contain;border-radius:12px;box-shadow:0 30px 80px -20px rgba(0,0,0,0.8);background:rgba(255,255,255,0.04);';
    const cap = document.createElement('div'); cap.style.cssText = 'position:absolute;bottom:22px;left:0;right:0;text-align:center;font:600 13px Inter,system-ui,sans-serif;color:#C2CDD8;pointer-events:none;';
    const x = mk('×', 'top:20px;right:20px;', 'Close (Esc)'), prev = mk('‹', 'left:20px;top:50%;margin-top:-22px;', 'Previous (←)'), next = mk('›', 'right:20px;top:50%;margin-top:-22px;', 'Next (→)');
    root.insertBefore(img, root.firstChild); root.appendChild(cap);
    const show = () => { const it = items[i]; const u = imgUrl(it.id); img.style.opacity = u ? '1' : '0.3'; if (u && img.getAttribute('src') !== u) img.src = u;
      cap.textContent = (it.name || '') + (items.length > 1 ? '   ·   ' + (i + 1) + ' / ' + items.length : '');
      prev.style.display = next.style.display = items.length > 1 ? 'grid' : 'none'; };
    const go = d => { i = (i + d + items.length) % items.length; show(); };
    const key = e => { if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); } else if (e.key === 'ArrowRight') { e.preventDefault(); e.stopPropagation(); go(1); } else if (e.key === 'ArrowLeft') { e.preventDefault(); e.stopPropagation(); go(-1); } };
    function close() { document.removeEventListener('keydown', key, true); if (off) off(); root.remove(); if (lbEl && lbEl.root === root) lbEl = null; }
    x.onclick = close; prev.onclick = e => { e.stopPropagation(); go(-1); }; next.onclick = e => { e.stopPropagation(); go(1); };
    root.onclick = e => { if (e.target === root) close(); };
    document.addEventListener('keydown', key, true);
    subs.add(show); off = () => subs.delete(show);   // pictures load in the background; refresh when one arrives
    show(); document.body.appendChild(root); lbEl = { root, close };
  }

  // ---------------------------------------------------------------- conversations: what's new, where to scroll
  // Like the big messengers: a chat opens at the first reply you haven't seen (under a "New messages" line), or at
  // the bottom; it follows new replies while you're at the bottom, and offers "↓ new" when you've scrolled up.
  // What you've seen is remembered per chat on this device (the time of the newest reply you were shown).
  const SEEN_KEY = 'den.seen';
  const seenMap = () => { try { return JSON.parse(localStorage.getItem(SEEN_KEY) || '{}'); } catch (e) { return {}; } };
  const replyAt = t => (t.result_summary || t.error_message) ? (t.finished_at || t.started_at || t.created_at || '') : '';
  // The first reply in this chat newer than what you saw last time (null = nothing new, or never opened here).
  function firstUnread(rootId, tasks) {
    const seen = seenMap()[rootId];
    const list = (tasks || []).filter(t => replyAt(t));
    if (seen) return (list.find(t => replyAt(t) > seen) || {}).id || null;
    return (list.find(t => t.kind === 'message' && !t.read_at) || {}).id || null;     // never opened here: the Den's own read flag
  }
  function markSeen(rootId, tasks) {
    const newest = (tasks || []).map(replyAt).filter(Boolean).sort().pop(); if (!newest) return;
    const m = seenMap(); if ((m[rootId] || '') >= newest) return;
    m[rootId] = newest; const keys = Object.keys(m); if (keys.length > 400) keys.slice(0, keys.length - 400).forEach(k => delete m[k]);
    try { localStorage.setItem(SEEN_KEY, JSON.stringify(m)); } catch (e) {}
  }
  // Call after every render with the chat's scroll box and which chat it shows. Bubbles carry data-msg; the first
  // new one data-new-start="1". onJump(n) is told how many replies arrived below the visible part (0 = none).
  function chatScroll(el, key, { top = 0, onJump, onReply } = {}) {
    if (!el || key == null) return;
    const st = el.__denChat || (el.__denChat = { key: null });
    if (!st.bound) { st.bound = true; el.addEventListener('scroll', () => { st.near = el.scrollHeight - el.scrollTop - el.clientHeight < 90; if (st.near && st.jump) { st.jump = 0; st.onJump && st.onJump(0); } }, { passive: true });
      const unpin = () => { st.pin = 0; }; el.addEventListener('wheel', unpin, { passive: true }); el.addEventListener('touchstart', unpin, { passive: true }); }
    st.onJump = onJump;
    const msgs = el.querySelectorAll('[data-msg]').length, replies = el.querySelectorAll('[data-reply]').length;
    if (st.key !== key) { st.key = key; st.opened = false; st.jump = 0; onJump && onJump(0); }
    if (!st.opened) {
      if (!msgs) return;                                               // the chat hasn't loaded yet
      st.opened = true; st.msgs = msgs; st.replies = replies;
      const mark = el.querySelector('[data-new-start="1"]');
      el.scrollTop = mark ? Math.max(0, mark.getBoundingClientRect().top - el.getBoundingClientRect().top + el.scrollTop - top - 10) : el.scrollHeight;
      st.near = el.scrollHeight - el.scrollTop - el.clientHeight < 90; st.h = el.scrollHeight;
      return;
    }
    if (msgs > st.msgs || el.scrollHeight > st.h + 4) {
      const added = Math.max(0, msgs - st.msgs);
      const pinned = st.pin > Date.now(); if (pinned && added) st.pin = 0;              // you just sent: follow to your message even if you'd scrolled up
      if (st.near || pinned) { el.scrollTop = el.scrollHeight; st.near = true; if (replies > st.replies) onReply && onReply(replies - st.replies); }
      else if (added) { st.jump = (st.jump || 0) + added; onJump && onJump(st.jump); }
    }
    st.msgs = msgs; st.replies = replies; st.h = el.scrollHeight;
  }
  // Call when you send a message: jumps to the bottom now, and again when your message lands (for up to 15s).
  const chatSent = el => { if (!el) return; el.scrollTop = el.scrollHeight; const st = el.__denChat; if (st) { st.pin = Date.now() + 15000; st.near = true; if (st.jump) { st.jump = 0; st.onJump && st.onJump(0); } } };
  const chatToEnd = el => { if (!el) return; el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' }); const st = el.__denChat; if (st) { st.jump = 0; st.near = true; st.onJump && st.onJump(0); } };

  // ---------------------------------------------------------- edit a sent message, quote a reply
  // Like ChatGPT: a message you sent can be edited and sent again once nothing in its chat is under
  // way. modules/chat_edit bins it and everything after it (restorable) and drops the Claude Code
  // session, then the edited text goes out like any reply. A chat's first message can't be binned on
  // its own, so editing that one starts the chat again as a new chat and bins the old one.
  // One message is edited at a time, Den-wide; its box is uncontrolled (read on send), so typing
  // doesn't redraw the whole page.
  const msgEdit = { id: null, el: null };
  const EDITABLE = ['done', 'error', 'needs_review', 'cancelled'];
  const rewindChat = id => api('/modules/commands/chat-rewind', { method: 'POST', body: { arg: JSON.stringify({ task_id: id }) } }).then(r => r.result || {});
  async function rerunEdited(t, tasks, text, extras) {
    const root = tasks[0] || t; const imgs = (t.images || []).length ? { images: t.images } : {};
    if (t.id !== root.id) {
      const rw = await rewindChat(t.id); if (rw.error) throw new Error(rw.error);
      const task = await api('/projects/' + t.project_id + '/tasks', { method: 'POST', body: { prompt: text, thread_id: root.id, ...imgs, ...extras } });
      return { task, newChat: false };
    }
    // New chat first, then bin the old one, so a failed send loses nothing.
    const kind = root.lane === 'api' && root.model_id ? { kind: 'message', model: root.model_id } : {};
    const task = await api('/projects/' + t.project_id + '/tasks', { method: 'POST', body: { prompt: text, ...(root.env_id ? { env_id: root.env_id } : {}), ...(root.permission_mode ? { permission_mode: root.permission_mode } : {}), ...imgs, ...kind, ...extras } });
    if (root.important) api('/tasks/' + task.id + '/important?important=true', { method: 'POST', body: {} }).catch(() => {});
    const rw = await rewindChat(root.id).catch(e => ({ error: e.message }));
    if (rw.error) Den.say('Sent as a new chat', 'The old chat stayed: ' + rw.error, C.amber);
    return { task, newChat: true };
  }
  // A message you sent can start with quoted passages ("> …" lines, from Quote); shown apart from what you wrote.
  function quoteSplit(text) {
    const m = /^((?:>[^\n]*(?:\n|$))+)\s*([\s\S]*)$/.exec(String(text || ''));
    return m ? { quote: m[1].replace(/^> ?/gm, '').trim(), body: m[2] } : { quote: '', body: String(text || '') };
  }
  // The fields a "you" message needs for Edit and for showing its quote. opts: extras() = the reply
  // box's model/mode picks, reload = cache keys to refresh, at = the panel for the toast, onNew(task)
  // = open the new chat when the first message was edited.
  function msgEditVals(t, tasks, opts = {}) {
    const { quote, body } = quoteSplit(t.prompt);
    const root = (tasks && tasks[0]) || t; const first = t.id === root.id;
    const canEdit = !!t.id && !!t.project_id && EDITABLE.includes(t.status) && !(tasks || []).some(x => x.status === 'running' || x.status === 'rate_limited')
      && (!first || ['agent', 'api'].includes(root.lane || 'agent'));
    const editing = canEdit && msgEdit.id === t.id;
    const cancel = () => { msgEdit.id = null; msgEdit.el = null; emit(); };
    const send = () => {
      const el = msgEdit.el; const text = (el && el.__denEditFor === t.id ? el.value : '').trim();
      if (!text) return Den.say('Write something first', '', C.amber);
      cancel();
      act(() => rerunEdited(t, tasks || [t], text, opts.extras ? opts.extras() : {}), { ok: r => [r.newChat ? 'Started again as a new chat' : 'Sent again', firstLine(text, 50), C.coral],
        reload: ['thread:' + root.id, ...(opts.reload || [])], at: opts.at }).then(r => { if (r && r.newChat && opts.onNew) opts.onNew(r.task); }).catch(() => {});
    };
    return { text: body, quote, hasQuote: !!quote, canEdit, editing, editBtn: canEdit && !editing, shown: !editing, boxW: editing ? '85%' : 'auto',
      editNote: first ? 'Starts this chat again as a new chat. The old one goes to the recycle bin.' : 'This message and everything after it go to the recycle bin.',
      startEdit: () => { msgEdit.id = t.id; msgEdit.el = null; emit(); },
      editRef: el => { if (!el) return; msgEdit.el = el; if (el.__denEditFor !== t.id) { el.__denEditFor = t.id; el.value = t.prompt || ''; el.focus(); el.setSelectionRange(el.value.length, el.value.length); } },
      editKey: e => { if (e.key === 'Escape') { e.preventDefault(); cancel(); } else if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } },
      editCancel: cancel, editSend: send };
  }
  // Select part of a reply (anything marked data-reply="1") and a "Quote" button appears; it puts the
  // passage, as "> " lines, at the top of that chat's reply box (the data-composer textarea in the
  // reply's panel), after any quotes already there.
  function quoteInto(ta, passage) {
    const q = passage.replace(/\n{3,}/g, '\n\n').split('\n').map(l => '> ' + l).join('\n') + '\n';
    const m = /^((?:>[^\n]*\n)*)\s*([\s\S]*)$/.exec(ta.value || '');
    const val = (m[1] || '') + q + '\n' + m[2];
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set.call(ta, val);
    ta.dispatchEvent(new Event('input', { bubbles: true }));               // React's onChange, and the box's auto-grow
    ta.focus(); ta.setSelectionRange(val.length, val.length);
  }
  if (typeof document !== 'undefined') {
    let btn = null, pending = null, t = null;
    const hide = () => { pending = null; if (btn) btn.style.display = 'none'; };
    const composerFor = el => { for (let p = el.parentElement; p; p = p.parentElement) { const ta = p.querySelector('textarea[data-composer]'); if (ta) return ta; } return null; };
    const check = () => {
      const sel = window.getSelection(); const text = sel && !sel.isCollapsed ? sel.toString().trim() : '';
      const at = n => n && (n.nodeType === 1 ? n : n.parentElement);
      const reply = text && at(sel.anchorNode) && at(sel.anchorNode).closest('[data-reply="1"]');
      const box = reply && at(sel.focusNode) && at(sel.focusNode).closest('[data-reply="1"]') && composerFor(reply);
      if (!box) return hide();
      if (!btn) {
        btn = document.createElement('button'); btn.type = 'button'; btn.title = 'Quote this in your reply';
        btn.innerHTML = '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" style="stroke-width:2; stroke-linecap:round; stroke-linejoin:round;"><path d="M9 7H5v6h4v-2a4 4 0 0 1-4 4M19 7h-4v6h4v-2a4 4 0 0 1-4 4"></path></svg>Quote';
        btn.style.cssText = 'position:fixed; z-index:9999; display:none; align-items:center; gap:6px; height:32px; padding:0 12px; border-radius:999px; border:1px solid rgba(255,123,92,0.45); background:rgba(20,28,38,0.97); box-shadow:0 12px 30px -10px rgba(0,0,0,0.85); cursor:pointer; font-family:inherit; font-size:12.5px; font-weight:650; color:#FFA48C;';
        btn.addEventListener('mousedown', e => e.preventDefault());       // keep the selection
        btn.addEventListener('click', () => { const p = pending; hide(); if (p && p.box.isConnected) { quoteInto(p.box, p.text); window.getSelection().removeAllRanges(); } });
        document.body.appendChild(btn);
      }
      pending = { text, box }; btn.style.fontFamily = getComputedStyle(box).fontFamily;
      const r = sel.getRangeAt(0).getBoundingClientRect();
      btn.style.display = 'inline-flex';
      const w = btn.offsetWidth, top = r.bottom + 44 < innerHeight ? r.bottom + 8 : Math.max(8, r.top - 40);
      btn.style.top = top + 'px'; btn.style.left = Math.min(innerWidth - w - 8, Math.max(8, r.left + r.width / 2 - w / 2)) + 'px';
    };
    document.addEventListener('selectionchange', () => { clearTimeout(t); t = setTimeout(check, 180); });
    // Reply boxes grow with what's in them (up to their max-height, else 200px), so a quote stays in
    // view. Ones that size themselves (__grow, the project chat's) are left alone. The page clears a
    // box after sending without an input event, so every box is re-fitted shortly after a click or Enter.
    const fit = ta => { if (ta.__grow) return; const cs = getComputedStyle(ta); const pad = cs.boxSizing === 'border-box' ? 0 : parseFloat(cs.paddingTop) + parseFloat(cs.paddingBottom);
      ta.style.height = 'auto'; ta.style.height = Math.min(parseFloat(cs.maxHeight) || 200, ta.scrollHeight) - pad + 'px'; };
    const fitAll = () => setTimeout(() => document.querySelectorAll('textarea[data-composer]').forEach(fit), 60);
    document.addEventListener('input', e => { if (e.target.matches && e.target.matches('textarea[data-composer]')) fit(e.target); }, true);
    document.addEventListener('click', fitAll, true);
    document.addEventListener('keydown', e => { if (e.key === 'Enter') fitAll(); }, true);
    document.addEventListener('scroll', e => { if (pending && !(btn && btn.contains(e.target))) hide(); }, true);
  }

  // What an approval wants to run, in words ("git push origin main", or an assistant's sentence).
  function commandOf(a) {
    try {
      const x = JSON.parse(a.tool_input);
      if (x && typeof x === 'object' && x.describe) return String(x.describe);
      if (x && typeof x === 'object') return String(x.command ?? x.url ?? x.file_path ?? JSON.stringify(x));
    } catch (e) {}
    return a.tool_input || '';
  }

  // ---------------------------------------------------------------- layout prefs
  // Saved on the server (settings.ui_prefs) so the layout follows you across
  // devices; a local copy makes the first paint right before the server answers.
  const PREFS_LOCAL = 'den.prefs';
  let prefsCache = (() => { try { return JSON.parse(localStorage.getItem(PREFS_LOCAL) || '{}'); } catch (e) { return {}; } })();
  let prefsDirty = false, prefsTimer = null;
  function prefs() {
    const sp = store.settings && store.settings.ui_prefs;
    if (!prefsDirty && sp && typeof sp === 'object' && JSON.stringify(sp) !== JSON.stringify(prefsCache) && Object.keys(sp).length) {
      prefsCache = { ...sp };
      try { localStorage.setItem(PREFS_LOCAL, JSON.stringify(prefsCache)); } catch (e) {}
    }
    return prefsCache;
  }
  function setPref(k, v) {
    prefsCache = { ...prefsCache, [k]: v }; prefsDirty = true;
    try { localStorage.setItem(PREFS_LOCAL, JSON.stringify(prefsCache)); } catch (e) {}
    clearTimeout(prefsTimer);
    prefsTimer = setTimeout(() => {
      api('/settings', { method: 'PATCH', body: { ui_prefs: prefsCache } })
        .then(s => { if (s && store.settings) store.settings.ui_prefs = s.ui_prefs || prefsCache; })
        .catch(() => {}).finally(() => { prefsDirty = false; });
    }, 600);
    emit();
  }

  // ---------------------------------------------------------------- shortcuts (rebindable in Settings)
  const SHORTCUT_DEFAULTS = { 'Command palette': '⌘K', 'New task': 'N', 'Approve next': 'A', 'Deny next': 'D', 'Focus view': 'F', 'Toggle sidebar': '[' };
  const keyFor = name => (prefs().shortcuts || {})[name] || SHORTCUT_DEFAULTS[name] || '';
  const shortcut = (name, key) => { const k = keyFor(name); return !!k && k !== '—' && k.length === 1 && k.toLowerCase() === String(key).toLowerCase(); };

  // ---------------------------------------------------------------- workspaces
  // Other Dens (another Mac) you can jump to: just a name and an address, kept
  // in the layout prefs so every device lists them. Switching opens that Den's
  // own dashboard - its API key stays on its own page (asked once there), and
  // no Den has to accept requests from another's page.
  const workspaces = () => (prefs().workspaces || []);
  const workspace = () => null;   // this page always shows the Den it is served from
  // A workspace is another Den, on another Mac - never this one under another address.
  function workspaceUrl(url) {
    url = String(url || '').trim().replace(/\/+$/, '').replace(/\/dashboard(\/new)?$/, '');
    if (!/^https?:\/\//.test(url)) url = 'http://' + url;
    let u; try { u = new URL(url); } catch (e) { throw new Error('That isn’t a web address'); }
    const here = new Set([location.host, ...((need('den-conn') || {}).services || []).filter(x => x.id === 'tailscale' && x.url).map(x => new URL(x.url).host)]);
    const port = u.port || (u.protocol === 'https:' ? '443' : '80');
    if (here.has(u.host) || ((u.hostname === 'localhost' || u.hostname === '127.0.0.1') && port === (location.port || '80')))
      throw new Error('That’s this Den itself - a workspace is another Den on another Mac');
    return url;
  }
  function addWorkspace(name, url) {
    try { url = workspaceUrl(url); } catch (e) { return Promise.reject(e); }
    const w = { id: 'w' + Date.now().toString(36), name: name || url.replace(/^https?:\/\//, ''), url };
    setPref('workspaces', [...workspaces(), w]);
    return Promise.resolve(w);
  }
  function updateWorkspace(id, patch) {
    const list = workspaces(); const w = list.find(x => x.id === id); if (!w) return Promise.reject(new Error('No such workspace'));
    const next = { ...w };
    if (patch.name != null) { const n = String(patch.name).trim(); if (!n) return Promise.reject(new Error('Give it a name')); next.name = n.slice(0, 40); }
    if (patch.url != null) { try { next.url = workspaceUrl(patch.url); } catch (e) { return Promise.reject(e); } }
    setPref('workspaces', list.map(x => (x.id === id ? next : x)));
    return Promise.resolve(next);
  }
  function useWorkspace(id) {
    const w = workspaces().find(x => x.id === id);
    if (w) window.location.href = w.url + '/dashboard';
  }
  const removeWorkspace = id => setPref('workspaces', workspaces().filter(w => w.id !== id));
  const base = () => '';

  // ---------------------------------------------------------------- meeting notes
  // A note tied to a calendar item (pad_notes.event_id). A meeting's "Meeting notes" button opens its
  // newest note, or starts one; the Notes page picks up focusNote and opens it.
  const MEETING_KINDS = ['meeting', 'demo', 'presentation'];
  const meetingNotes = eventId => ((need('pad', '/pad', 15000) || {}).items || []).filter(n => n.event_id === eventId);
  function openNote(id) { Den.focusNote = id; Den.go('notes'); emit(); }
  function openMeetingNote(ev) {   // ev: { id, title, project_id } of a timeline event
    // Asked fresh, so a note made on another device isn't doubled.
    return api('/pad').then(r => {
      const have = ((r && r.items) || []).filter(n => n.event_id === ev.id);
      if (have.length) return have[0];   // newest first
      return api('/pad', { method: 'POST', body: { title: ev.title || 'Meeting notes', body: '', project_id: ev.project_id || null, event_id: ev.id } });
    }).then(n => { invalidate('pad'); openNote(n.id); return n; });
  }

  // ---------------------------------------------------------------- usage tracking (product analytics)
  // Records ONLY which section is open and for how long (active seconds while the window is visible),
  // plus a session count. No content ever leaves here - just section ids and times. It is sent to the
  // den_usage module, which keeps daily totals. If that module isn't installed the calls 404 and are
  // ignored. Never blocks or breaks the UI; every failure is swallowed.
  const usage = (() => {
    const pend = {};                  // section -> { opens, seconds }
    let cur = null, since = 0, timer = null, sessionNew = true;
    const visible = () => typeof document === 'undefined' || document.visibilityState !== 'hidden';
    const bucket = s => (pend[s] || (pend[s] = { opens: 0, seconds: 0 }));
    function addElapsed() {
      if (cur && since && visible()) { const secs = Math.round((Date.now() - since) / 1000); if (secs > 0 && secs < 7200) bucket(cur).seconds += secs; }
      since = Date.now();
    }
    function track(section) {
      if (!section || typeof section !== 'string' || section === cur) return;
      addElapsed(); cur = section; since = Date.now(); bucket(section).opens += 1;
      if (!timer) timer = setTimeout(flush, 15000);
    }
    function flush() {
      addElapsed(); clearTimeout(timer); timer = null;
      const events = Object.entries(pend).filter(([, v]) => v.opens || v.seconds).map(([section, v]) => ({ section, opens: v.opens, seconds: v.seconds }));
      for (const k in pend) delete pend[k];
      if (store.needKey || store.offline) return;              // not signed in / unreachable: hold until next time
      if (!events.length && !sessionNew) return;
      const payload = { events, new_session: sessionNew }; sessionNew = false;
      api('/modules/commands/den-usage-track', { method: 'POST', body: { arg: JSON.stringify(payload) } }).catch(() => {});
    }
    if (typeof document !== 'undefined') {
      document.addEventListener('visibilitychange', () => { addElapsed(); since = Date.now(); if (document.visibilityState === 'hidden') flush(); });
      window.addEventListener('pagehide', flush);
      setInterval(() => { if (cur) flush(); }, 60000);
    }
    return { track, flush };
  })();


  // The Skill menu in every chat box (skill_picker module lists the skills installed on this computer). One pick per
  // chat box key (e.g. 'cc:12'); skillPrompt() adds "Use the X skill" in front of what is sent. Names are flat (p + 'SkShow'...).
  const skills = { list: undefined, busy: false, sel: {}, open: null };
  function skillMenu(p, key, rerender) {
    if (skills.list === undefined && !skills.busy) {
      skills.busy = true;
      api('/modules/commands/skills-list', { method: 'POST', body: { arg: '' } }).then(r => { let v = r && r.result !== undefined ? r.result : r; if (typeof v === 'string') { try { v = JSON.parse(v); } catch (e) { v = null; } } skills.list = (v && v.skills) || []; rerender && rerender(); })
        .catch(() => { skills.list = []; rerender && rerender(); });
    }
    const list = skills.list || []; const sel = skills.sel[key] || null; const set = n => { if (n) skills.sel[key] = n; else delete skills.sel[key]; skills.open = null; rerender && rerender(); };
    return { [p + 'SkShow']: list.length > 0, [p + 'SkOpen']: skills.open === key, [p + 'SkToggle']: () => { skills.open = skills.open === key ? null : key; rerender && rerender(); }, [p + 'SkClose']: () => { skills.open = null; rerender && rerender(); },
      [p + 'SkLabel']: sel ? '\u2726 ' + sel : '\u2726 Skill', [p + 'SkBd']: sel ? 'rgba(255,123,92,0.6)' : 'rgba(255,255,255,0.1)',
      [p + 'SkOpts']: (() => { const out = [{ hd: 'none', bn: 'block', name: 'No skill', desc: 'Let Claude decide', head: '', bg: !sel ? 'rgba(255,123,92,0.08)' : 'transparent', pick: () => set(null) }]; let g = null;
        list.forEach(k => { const grp = k.group || 'Other'; out.push({ hd: grp !== g ? 'block' : 'none', head: grp, bn: 'block', name: k.name, desc: k.description || '', bg: sel === k.name ? 'rgba(255,123,92,0.08)' : 'transparent', pick: () => set(k.name) }); g = grp; });
        return out; })() };
  }
  const skillPrompt = (key, text, clear) => { const n = skills.sel[key]; if (clear) delete skills.sel[key]; return (n ? 'Use the "' + n + '" skill for this request.\n\n' : '') + text; };
  const Den = {
    C, PALETTE, tint, store, api, refresh, start, need, load, invalidate, act, emit, track: usage.track,
    commandOf, skillMenu, skillPrompt, imgUrl, lightbox, firstUnread, markSeen, chatScroll, chatToEnd, chatSent, msgEditVals, quoteSplit, lastError: () => errors[errors.length - 1] || null, prefs, setPref, keyFor, shortcut, SHORTCUT_DEFAULTS, workspaces, workspace, addWorkspace, updateWorkspace, useWorkspace, removeWorkspace, base,
    auth, key: () => { try { return localStorage.getItem(KEY_STORAGE) || ''; } catch (e) { return ''; } },
    setKey: k => { try { localStorage.setItem(KEY_STORAGE, k.trim()); } catch (e) {} store.needKey = false; start(); },
    on: fn => { subs.add(fn); return () => subs.delete(fn); },
    // Subscribe a DC component to store changes for its lifetime.
    use(comp) { const off = Den.on(() => comp.forceUpdate()); const prev = comp.componentWillUnmount ? comp.componentWillUnmount.bind(comp) : null; comp.componentWillUnmount = () => { off(); prev && prev(); }; return off; },
    say: (t, s, c) => console.info('[den]', t, s || ''),    // replaced by the shell's toast
    go: () => {},                                           // replaced by the shell's router
    openChat: () => {},                                     // replaced by the shell's chat panel
    focusNote: null, openNote, openMeetingNote, meetingNotes, MEETING_KINDS,
    ago, clock, dayClock, dur, money, cur, currency, CURRENCIES, today, ymd, pad2, parseT, firstLine, plain, threadFlow, restartDen, liveStep, isStuck, stuckFor, taskLive,
    projectById, projColor, projName, projSlug, projectFromSlug, visibleProjects, allVisibleProjects, areas, area, setArea, areaById, inArea, taskInArea, generalProject, taskTitle, taskById, modelById, modelLabel, laneLabel,
    prioLabel, PRIO_N, pendingApprovals, roots, running, queued, finished, waitingOnYou, chatBusy, stopChat, accounts, acctName, acctWin, pct, usageColor, resetLabel, row,
  };
  // New chat messages ease in (fade, slide up a little, settle) like in ChatGPT. Chat areas carry data-thread;
  // we watch for messages added to one. Opening or switching a chat, or a screen redraw, shows its messages
  // plainly: only a message that is new to a chat already on screen animates.
  (() => {
    if (!window.MutationObserver) return;
    const reduce = matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    const seen = new WeakMap(), born = new WeakMap();
    const sig = el => (el.textContent || '').slice(0, 160) + '|' + el.childElementCount;
    const watch = () => new MutationObserver(recs => {
      const now = Date.now();
      for (const r of recs) {
        const c = r.target; if (!c.hasAttribute || !c.hasAttribute('data-thread')) continue;
        if (!born.has(c)) born.set(c, now);
        let set = seen.get(c); if (!set) seen.set(c, set = new Set());
        const added = [...r.addedNodes].filter(n => n.nodeType === 1);
        const removed = [...r.removedNodes].filter(n => n.nodeType === 1).length;
        const calm = !reduce && now - born.get(c) > 900 && removed < 2 && added.length <= 4;
        added.forEach(n => {
          const k = sig(n); const fresh = !set.has(k); set.add(k);
          if (!calm || !fresh || !n.animate) return;
          // iMessage feel: the bubble grows out of its own bottom corner with a gentle spring overshoot.
          // Sent ones (right) rise from the composer; received ones (left) and steps from the left.
          const sent = getComputedStyle(n).alignSelf === 'flex-end';
          n.style.transformOrigin = sent ? 'bottom right' : 'bottom left';
          n.animate(sent
            ? [{ opacity:0, transform:'translateY(22px) scale(0.82)' }, { opacity:1, transform:'translateY(0) scale(1)' }]
            : [{ opacity:0, transform:'translateY(12px) scale(0.9)' }, { opacity:1, transform:'translateY(0) scale(1)' }],
            { duration: sent ? 460 : 520, easing:'cubic-bezier(0.34, 1.32, 0.64, 1)', fill:'backwards', delay: sent ? 0 : 60 });
          // Glide down to it if the reader was already at the bottom, instead of jumping.
          const near = c.scrollHeight - c.scrollTop - c.clientHeight < 260 + n.offsetHeight;
          if (near && c.scrollTo) requestAnimationFrame(() => c.scrollTo({ top:c.scrollHeight, behavior:'smooth' }));
        });
        if (removed >= 2) { set.clear(); born.set(c, now); }   // another chat opened: start calm again
      }
    }).observe(document.documentElement, { childList:true, subtree:true });
    watch();
  })();

  window.Den = Den;

  // Dropdowns open on whichever side of their button has room. Each component's menus are
  // absolute boxes at top:calc(100% + Npx) (opens down) or bottom:calc(100% + Npx) (opens up);
  // when the designed side doesn't fit and the other side has more room, flip it. "Room" stops at
  // the window edge and at any scrolling panel the menu sits in (which would clip it). If neither
  // side fits it takes the roomier one and scrolls. Re-checked whenever the page redraws or scrolls.
  const EDGE = 8, orig = new WeakMap();
  const atCalc = v => { const m = /^calc\(100% \+ (\d+(?:\.\d+)?)px\)$/.exec(v || ''); return m ? +m[1] : null; };
  function placeMenu(el) {
    let o = orig.get(el);
    if (!o) { o = { top: el.style.top, bottom: el.style.bottom, maxHeight: el.style.maxHeight, overflowY: el.style.overflowY }; orig.set(el, o); }
    Object.assign(el.style, o);
    const btn = el.offsetParent;
    if (!btn) return;
    const down = atCalc(o.top) != null, gap = down ? atCalc(o.top) : atCalc(o.bottom);
    let top = EDGE, bottom = innerHeight - EDGE;
    for (let p = el.parentElement; p && p !== document.documentElement; p = p.parentElement) {
      if (getComputedStyle(p).overflowY === 'visible') continue;
      const r = p.getBoundingClientRect();
      top = Math.max(top, r.top); bottom = Math.min(bottom, r.bottom);
    }
    const a = btn.getBoundingClientRect(), h = el.offsetHeight;
    const below = bottom - a.bottom - gap, above = a.top - top - gap;
    const flip = down ? h > below && above > below : h > above && below > above;
    if (flip) Object.assign(el.style, down ? { top: 'auto', bottom: `calc(100% + ${gap}px)` } : { top: `calc(100% + ${gap}px)`, bottom: 'auto' });
    const room = down !== flip ? below : above;
    if (h > room && room >= 80) Object.assign(el.style, { maxHeight: `${Math.floor(room)}px`, overflowY: 'auto' });
  }
  function placeMenus() {
    for (const el of document.querySelectorAll('[style*="calc(100% +"]')) {
      if (el.style.position !== 'absolute') continue;
      const o = orig.get(el) || el.style;
      if ((atCalc(o.top) != null) !== (atCalc(o.bottom) != null)) placeMenu(el);
    }
  }
  let placeSoon = false;
  const later = () => { if (!placeSoon) { placeSoon = true; requestAnimationFrame(() => { placeSoon = false; placeMenus(); }); } };
  new MutationObserver(placeMenus).observe(document.documentElement, { childList: true, subtree: true });
  addEventListener('scroll', later, true);
  addEventListener('resize', later);

  boot();
})();
