// SIMULATED engine and cabin sound, synthesised live with the Web Audio API. It is NOT a recording of any BMW.
// Layers: startup transient (plays once), idle/load engine driven by simulated rpm, intake roar, road, wind, door latch, shutdown, underpass echo.
const PREF = 'velora-m5-sound';
export class M5Audio {
  constructor() {
    this.ctx = null; this.stats = { startups: 0, latches: 0, shutdowns: 0, resumes: 0 };
    let saved = {}; try { saved = JSON.parse(localStorage.getItem(PREF)) || {}; } catch { /* storage blocked */ }
    this.muted = saved.muted === true; this.volume = typeof saved.volume === 'number' ? saved.volume : 0.8;
    this.view = 'driver'; this.engineRunning = false; this._startPlaying = false; this.blocked = false;
  }
  save() { try { localStorage.setItem(PREF, JSON.stringify({ muted: this.muted, volume: this.volume })); } catch { /* ignore */ } }
  get ready() { return !!this.ctx && this.ctx.state === 'running'; }
  // must be called from a user gesture
  async init() {
    if (this.muted) return false;                          // a muted visitor never gets an audio context started for them
    if (!this.ctx) { try { this.build(); } catch { this.blocked = true; return false; } }
    if (this.ctx.state !== 'running') { try { await this.ctx.resume(); this.stats.resumes++; } catch { /* blocked */ } }
    this.blocked = this.ctx.state !== 'running'; return !this.blocked;
  }
  build() {
    const C = this.ctx = new (window.AudioContext || window.webkitAudioContext)({ latencyHint: 'interactive' });
    const g = (v = 0) => { const n = C.createGain(); n.gain.value = v; return n; };
    this.master = g(this.muted ? 0 : this.volume); this.comp = C.createDynamicsCompressor(); this.comp.threshold.value = -14; this.comp.ratio.value = 4;
    this.master.connect(this.comp); this.comp.connect(C.destination);
    // noise source (shared)
    const len = C.sampleRate * 3, nb = C.createBuffer(1, len, C.sampleRate), d = nb.getChannelData(0); let b0 = 0, b1 = 0, b2 = 0;
    for (let i = 0; i < len; i++) { const w = Math.random() * 2 - 1; b0 = 0.997 * b0 + w * 0.029; b1 = 0.985 * b1 + w * 0.032; b2 = 0.95 * b2 + w * 0.048; d[i] = (b0 + b1 + b2 + w * 0.05) * 3.2; }
    this.noiseBuf = nb;
    const noise = () => { const s = C.createBufferSource(); s.buffer = nb; s.loop = true; s.start(0, Math.random() * 2); return s; };
    // perspective filter: everything the engine makes passes through this (cabin = closed and insulated, outside = open)
    this.persp = C.createBiquadFilter(); this.persp.type = 'lowpass'; this.persp.frequency.value = 900; this.persp.Q.value = 0.5;
    this.engineBus = g(0); this.engineBus.connect(this.persp);
    // reverb send for the underpass
    this.verb = C.createConvolver(); const irLen = Math.floor(C.sampleRate * 1.3), ir = C.createBuffer(2, irLen, C.sampleRate);
    for (let ch = 0; ch < 2; ch++) { const x = ir.getChannelData(ch); for (let i = 0; i < irLen; i++) x[i] = (Math.random() * 2 - 1) * Math.pow(1 - i / irLen, 2.6); }
    this.verb.buffer = ir; this.verbSend = g(0); this.verbOut = g(0.7); this.persp.connect(this.verbSend); this.verbSend.connect(this.verb); this.verb.connect(this.verbOut); this.verbOut.connect(this.master);
    this.dry = g(1); this.persp.connect(this.dry); this.dry.connect(this.master);
    // V8: cross-plane firing = 4 firings per crank revolution. A fundamental, a half-order rumble and two upper orders through a soft clipper.
    this.osc = [[1, 'sawtooth', 0.5], [0.5, 'square', 0.32], [2, 'sawtooth', 0.22], [3, 'triangle', 0.12]].map(([m, type, a]) => { const o = C.createOscillator(); o.type = type; o.frequency.value = 40; const gg = g(a); o.connect(gg); o.start(); return { o, g: gg, m, a }; });
    this.mix = g(0.6); this.osc.forEach((x) => x.g.connect(this.mix));
    const shaper = C.createWaveShaper(); const cur = new Float32Array(512); for (let i = 0; i < 512; i++) { const x = i / 256 - 1; cur[i] = Math.tanh(1.8 * x); } shaper.curve = cur;
    this.tone = C.createBiquadFilter(); this.tone.type = 'lowpass'; this.tone.frequency.value = 600; this.tone.Q.value = 1.1;
    this.mix.connect(shaper); shaper.connect(this.tone); this.tone.connect(this.engineBus);
    // intake / exhaust roar: filtered noise that opens with throttle
    this.roarSrc = noise(); this.roarF = C.createBiquadFilter(); this.roarF.type = 'bandpass'; this.roarF.frequency.value = 420; this.roarF.Q.value = 0.8; this.roarG = g(0);
    this.roarSrc.connect(this.roarF); this.roarF.connect(this.roarG); this.roarG.connect(this.engineBus);
    // road + wind, direct (not through the engine perspective filter)
    this.roadSrc = noise(); this.roadF = C.createBiquadFilter(); this.roadF.type = 'lowpass'; this.roadF.frequency.value = 500; this.roadG = g(0); this.roadSrc.connect(this.roadF); this.roadF.connect(this.roadG); this.roadG.connect(this.master);
    this.windSrc = noise(); this.windF = C.createBiquadFilter(); this.windF.type = 'highpass'; this.windF.frequency.value = 900; this.windG = g(0); this.windSrc.connect(this.windF); this.windF.connect(this.windG); this.windG.connect(this.master);
    // outside ambience (bay hum), faded out when the door closes
    this.ambSrc = noise(); this.ambF = C.createBiquadFilter(); this.ambF.type = 'lowpass'; this.ambF.frequency.value = 260; this.ambG = g(0); this.ambSrc.connect(this.ambF); this.ambF.connect(this.ambG); this.ambG.connect(this.master);
    this.t0 = C.currentTime;
  }
  setMuted(m) { this.muted = !!m; this.save(); if (this.ctx) { this.master.gain.cancelScheduledValues(this.ctx.currentTime); this.master.gain.setTargetAtTime(this.muted ? 0 : this.volume, this.ctx.currentTime, 0.04); } }
  setVolume(v) { this.volume = Math.min(1, Math.max(0, v)); this.save(); if (this.ctx && !this.muted) this.master.gain.setTargetAtTime(this.volume, this.ctx.currentTime, 0.05); }
  setView(v) { this.view = v; }
  burst(freq, dur, gain, type = 'bandpass', q = 1, when = 0) {
    if (!this.ready) return; const C = this.ctx, s = C.createBufferSource(); s.buffer = this.noiseBuf; const f = C.createBiquadFilter(); f.type = type; f.frequency.value = freq; f.Q.value = q; const gg = C.createGain(); const t = C.currentTime + when;
    gg.gain.setValueAtTime(0, t); gg.gain.linearRampToValueAtTime(gain, t + 0.008); gg.gain.exponentialRampToValueAtTime(0.0008, t + dur); s.connect(f); f.connect(gg); gg.connect(this.master); s.start(t, Math.random() * 2); s.stop(t + dur + 0.05);
  }
  thump(freq, dur, gain, when = 0) {
    if (!this.ready) return; const C = this.ctx, o = C.createOscillator(), gg = C.createGain(), t = C.currentTime + when; o.type = 'sine'; o.frequency.setValueAtTime(freq * 1.8, t); o.frequency.exponentialRampToValueAtTime(freq, t + dur * 0.5);
    gg.gain.setValueAtTime(0, t); gg.gain.linearRampToValueAtTime(gain, t + 0.01); gg.gain.exponentialRampToValueAtTime(0.0008, t + dur); o.connect(gg); gg.connect(this.master); o.start(t); o.stop(t + dur + 0.05);
  }
  latch() { if (!this.ready) return; this.stats.latches++; this.thump(70, 0.28, 0.5); this.burst(1800, 0.05, 0.22, 'bandpass', 3, 0.02); this.burst(900, 0.09, 0.2, 'bandpass', 2, 0.09); }
  doorOpenSound() { if (!this.ready) return; this.burst(1400, 0.06, 0.12, 'bandpass', 4); this.thump(110, 0.18, 0.18, 0.05); }
  press() { if (!this.ready) return; this.burst(2600, 0.03, 0.18, 'bandpass', 5); this.thump(90, 0.1, 0.25); }
  // one-shot starter + catch. Returns the planned rpm profile so the gauge and the sound start together.
  startupV8() {
    if (!this.ready || this._startPlaying) return false; this._startPlaying = true; this.stats.startups++;
    const C = this.ctx, t = C.currentTime;
    const o = C.createOscillator(), gg = C.createGain(), f = C.createBiquadFilter(); o.type = 'sawtooth'; f.type = 'lowpass'; f.frequency.value = 700;
    o.frequency.setValueAtTime(70, t); o.frequency.linearRampToValueAtTime(120, t + 0.55); gg.gain.setValueAtTime(0, t); gg.gain.linearRampToValueAtTime(0.16, t + 0.08); gg.gain.setValueAtTime(0.16, t + 0.5); gg.gain.exponentialRampToValueAtTime(0.0008, t + 0.7);
    o.connect(f); f.connect(gg); gg.connect(this.engineBus); o.start(t); o.stop(t + 0.75);
    this.burst(300, 0.25, 0.25, 'lowpass', 0.7, 0.55); this.thump(48, 0.7, 0.55, 0.55);
    setTimeout(() => { this._startPlaying = false; }, 2200); return true;
  }
  electricReady() { if (!this.ready) return false; const C = this.ctx, t = C.currentTime; for (const [fq, d] of [[880, 0], [1320, 0.16]]) { const o = C.createOscillator(), gg = C.createGain(); o.type = 'sine'; o.frequency.value = fq; gg.gain.setValueAtTime(0, t + d); gg.gain.linearRampToValueAtTime(0.09, t + d + 0.03); gg.gain.exponentialRampToValueAtTime(0.0008, t + d + 0.7); o.connect(gg); gg.connect(this.master); o.start(t + d); o.stop(t + d + 0.8); } return true; }
  shutdown() { if (!this.ready) return; this.stats.shutdowns++; this.thump(55, 0.35, 0.25); }
  // called every frame with the single authoritative vehicle state
  update(st) {
    if (!this.ready) return; const C = this.ctx, t = C.currentTime, k = 0.05;
    const on = st.engineOn && st.mode !== 'electric'; this.engineRunning = on;
    const rpm = Math.max(0, st.rpm), f0 = rpm / 60 * 4;                // firing frequency
    for (const x of this.osc) x.o.frequency.setTargetAtTime(Math.max(8, f0 * x.m), t, 0.025);
    const thr = st.throttle || 0, spd = Math.abs(st.speed || 0);
    const loadMix = Math.min(1, thr * 1.2);
    this.mix.gain.setTargetAtTime(on ? 0.5 + 0.35 * loadMix : 0, t, 0.06);
    this.osc[2].g.gain.setTargetAtTime(0.1 + 0.3 * loadMix, t, 0.1); this.osc[3].g.gain.setTargetAtTime(0.05 + 0.2 * loadMix, t, 0.1);
    // perspective: closed cabin vs open air; wheel view hears more tyre
    const v = st.view, cabin = v === 'driver';
    const cut = (cabin ? 520 + rpm * 0.18 : v === 'wheel' ? 1500 + rpm * 0.4 : 2200 + rpm * 0.7) * (0.8 + 0.6 * loadMix); this.persp.frequency.setTargetAtTime(cut, t, 0.12);
    this.tone.frequency.setTargetAtTime(500 + rpm * 0.5 + 900 * loadMix, t, 0.08);
    this.engineBus.gain.setTargetAtTime(on ? (cabin ? 0.5 : v === 'chase' ? 0.85 : 0.7) * (st.doorOpenOutside ? 1.5 : 1) : 0, t, 0.08);
    this.roarG.gain.setTargetAtTime(on ? (cabin ? 0.05 : 0.14) * (0.2 + loadMix) : 0, t, 0.08); this.roarF.frequency.setTargetAtTime(280 + rpm * 0.2, t, 0.1);
    this.roadG.gain.setTargetAtTime(Math.min(0.28, spd / 45 * (v === 'wheel' ? 0.5 : cabin ? 0.18 : 0.26)), t, 0.1); this.roadF.frequency.setTargetAtTime(320 + spd * 18, t, 0.15);
    this.windG.gain.setTargetAtTime(Math.min(0.2, Math.pow(spd / 60, 2) * (cabin ? 0.12 : 0.2)), t, 0.1); this.windF.frequency.setTargetAtTime(700 + spd * 22, t, 0.2);
    this.ambG.gain.setTargetAtTime(st.ambience || 0, t, 0.3);
    this.verbSend.gain.setTargetAtTime(st.underpass ? 0.8 : 0, t, 0.08);
    if (st.shifted && on) { this.burst(500, 0.12, cabin ? 0.08 : 0.16, 'lowpass', 0.8); }
  }
  stopAll() { if (!this.ctx) return; const t = this.ctx.currentTime; this.engineBus.gain.setTargetAtTime(0, t, 0.08); this.roadG.gain.setTargetAtTime(0, t, 0.08); this.windG.gain.setTargetAtTime(0, t, 0.08); this.roarG.gain.setTargetAtTime(0, t, 0.08); }
  async suspend() { if (this.ctx && this.ctx.state === 'running') { try { this.master.gain.setTargetAtTime(0, this.ctx.currentTime, 0.04); await new Promise((r) => setTimeout(r, 120)); await this.ctx.suspend(); } catch { /* ignore */ } } }
  async resumeCtx() { if (this.ctx && this.ctx.state !== 'running' && !this.muted) { try { await this.ctx.resume(); this.master.gain.setTargetAtTime(this.volume, this.ctx.currentTime, 0.1); } catch { /* ignore */ } } }
  dispose() { if (this.ctx) { try { this.ctx.close(); } catch { /* ignore */ } this.ctx = null; } }
}
