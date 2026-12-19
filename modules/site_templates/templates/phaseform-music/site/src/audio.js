// Web Audio engine: four synthesised layers on a lookahead step sequencer. Nothing starts without a user gesture.
import { LAYERS, PRESETS, DEFAULT_PRESET, semi } from './presets.js';

export class Engine {
  constructor() {
    this.ctx = null; this.preset = DEFAULT_PRESET; this.playing = false; this.step = 0; this.nextTime = 0; this.timer = null; this.bar = 0;
    const P = PRESETS[this.preset];
    this.mix = Object.fromEntries(LAYERS.map(l => [l.id, { level: P.levels[l.id], mute: false, solo: false }]));
    this.fx = { filter: P.filter, space: P.space };
    this.listeners = new Set();
  }
  on(fn) { this.listeners.add(fn); } emit() { this.listeners.forEach(f => f()); }
  anySolo() { return Object.values(this.mix).some(m => m.solo); }
  audible(id) { const m = this.mix[id]; if (m.mute) return 0; if (this.anySolo() && !m.solo) return 0; return m.level; }
  ensure() {
    if (this.ctx) return;
    const AC = window.AudioContext || window.webkitAudioContext; const ctx = this.ctx = new AC({ latencyHint: 'interactive' });
    this.master = ctx.createGain(); this.master.gain.value = 0.9;
    this.comp = ctx.createDynamicsCompressor(); this.comp.threshold.value = -14; this.comp.ratio.value = 4;
    this.lp = ctx.createBiquadFilter(); this.lp.type = 'lowpass'; this.lp.Q.value = 0.7;
    this.out = ctx.createGain();
    this.lp.connect(this.comp); this.comp.connect(this.master); this.master.connect(ctx.destination);
    this.masterAnalyser = ctx.createAnalyser(); this.masterAnalyser.fftSize = 1024; this.master.connect(this.masterAnalyser);
    // space: tempo-synced feedback delay
    this.delay = ctx.createDelay(1.5); this.fb = ctx.createGain(); this.fb.gain.value = 0.42; this.wet = ctx.createGain();
    this.delayIn = ctx.createGain(); this.delayIn.connect(this.delay); this.delay.connect(this.fb); this.fb.connect(this.delay); this.delay.connect(this.wet); this.wet.connect(this.lp);
    const dl = ctx.createBiquadFilter(); dl.type = 'lowpass'; dl.frequency.value = 2600; this.delay.connect(dl); // darker repeats
    this.layer = {};
    for (const l of LAYERS) {
      const g = ctx.createGain(); g.gain.value = 0; const a = ctx.createAnalyser(); a.fftSize = 1024; a.smoothingTimeConstant = 0.6;
      g.connect(a); g.connect(this.lp);
      const send = ctx.createGain(); send.gain.value = l.id === 'melody' || l.id === 'voice' ? 0.6 : 0.0; g.connect(send); send.connect(this.delayIn);
      this.layer[l.id] = { gain: g, analyser: a, buf: new Float32Array(1024) };
    }
    // noise buffer
    const len = ctx.sampleRate * 1; this.noise = ctx.createBuffer(1, len, ctx.sampleRate); const d = this.noise.getChannelData(0); for (let i = 0; i < len; i++) d[i] = Math.random() * 2 - 1;
    this.applyMix(true);
  }
  applyMix(now = false) {
    if (!this.ctx) return; const t = this.ctx.currentTime;
    for (const l of LAYERS) this.layer[l.id].gain.gain.setTargetAtTime(this.audible(l.id), t, now ? 0.001 : 0.02);
    this.lp.frequency.setTargetAtTime(300 * Math.pow(60, this.fx.filter), t, 0.03);
    this.wet.gain.setTargetAtTime(this.fx.space * 0.9, t, 0.03);
    this.delay.delayTime.setTargetAtTime((60 / PRESETS[this.preset].bpm) * 0.75, t, 0.05);
  }
  setLevel(id, v) { this.mix[id].level = v; this.applyMix(); this.emit(); }
  setMute(id, v) { this.mix[id].mute = v; this.applyMix(); this.emit(); }
  setSolo(id, v) { this.mix[id].solo = v; this.applyMix(); this.emit(); }
  setFx(k, v) { this.fx[k] = v; this.applyMix(); this.emit(); }
  loadPreset(name, keepMix = false) {
    const P = PRESETS[name]; if (!P) return; this.preset = name;
    if (!keepMix) { for (const l of LAYERS) this.mix[l.id] = { level: P.levels[l.id], mute: false, solo: false }; this.fx = { filter: P.filter, space: P.space }; }
    this.step = 0; this.bar = 0; this.applyMix(); this.emit();
  }
  reset() { this.loadPreset(this.preset); }
  getState() { return { preset: this.preset, mix: JSON.parse(JSON.stringify(this.mix)), fx: { ...this.fx } }; }
  setState(s) { if (!PRESETS[s.preset]) return; this.preset = s.preset; for (const l of LAYERS) if (s.mix?.[l.id]) this.mix[l.id] = { level: +s.mix[l.id].level, mute: !!s.mix[l.id].mute, solo: !!s.mix[l.id].solo }; this.fx = { filter: +s.fx.filter, space: +s.fx.space }; this.step = 0; this.bar = 0; this.applyMix(); this.emit(); }

  async play() { this.ensure(); await this.ctx.resume(); if (this.playing) return; this.playing = true; this.nextTime = this.ctx.currentTime + 0.06; this.timer = setInterval(() => this.tick(), 25); this.emit(); }
  async pause() { if (!this.ctx || !this.playing) return; this.playing = false; clearInterval(this.timer); this.timer = null; const t = this.ctx.currentTime; for (const l of LAYERS) this.layer[l.id].gain.gain.cancelScheduledValues(t); this.master.gain.setTargetAtTime(0, t, 0.02); await new Promise(r => setTimeout(r, 120)); await this.ctx.suspend(); this.master.gain.value = 0.9; this.emit(); }
  async replayFromStart() { if (this.playing) await this.pause(); this.step = 0; this.bar = 0; this.applyMix(true); await this.play(); }
  tick() {
    const P = PRESETS[this.preset]; const spb = 60 / P.bpm / 4;
    while (this.nextTime < this.ctx.currentTime + 0.14) {
      const swing = this.step % 2 ? P.swing * spb : 0; this.schedule(this.step, this.nextTime + swing, P, spb);
      this.nextTime += spb; this.step = (this.step + 1) % 16; if (this.step === 0) this.bar++;
    }
  }
  schedule(s, t, P, spb) {
    const L = this.layer; const ctx = this.ctx;
    if (P.kick[s]) this.kick(t, L.rhythm.gain);
    if (P.snare[s]) this.snare(t, L.rhythm.gain);
    if (P.hat[s]) this.hat(t, L.rhythm.gain, s % 4 === 2 && P.hat[(s + 1) % 16] === 0);
    if (P.bass[s] !== null) this.bassNote(t, semi(P.root, P.bass[s]), spb * 2.2, L.bass.gain);
    if (P.melody[s] !== null) this.melNote(t, semi(P.root * 2, P.melody[s]), spb * 1.8, L.melody.gain);
    if (s % 4 === 0) { const chord = P.voice[Math.floor(s / 4) % P.voice.length]; this.voiceChord(t, chord.map(c => semi(P.root * 4, c)), spb * 4, L.voice.gain, (this.bar + s) % 2); }
  }
  env(g, t, a, peak, d, end = 0.0001) { g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(Math.max(peak, 0.0002), t + a); g.gain.exponentialRampToValueAtTime(end, t + a + d); }
  kick(t, out) { const c = this.ctx; const o = c.createOscillator(), g = c.createGain(); o.frequency.setValueAtTime(160, t); o.frequency.exponentialRampToValueAtTime(42, t + 0.12); this.env(g, t, 0.002, 1, 0.3); o.connect(g); g.connect(out); o.start(t); o.stop(t + 0.35); }
  snare(t, out) { const c = this.ctx; const n = c.createBufferSource(); n.buffer = this.noise; const f = c.createBiquadFilter(); f.type = 'bandpass'; f.frequency.value = 1900; f.Q.value = 0.8; const g = c.createGain(); this.env(g, t, 0.002, 0.7, 0.16); n.connect(f); f.connect(g); g.connect(out); n.start(t, Math.random() * 0.5); n.stop(t + 0.2); const o = c.createOscillator(), og = c.createGain(); o.frequency.value = 190; this.env(og, t, 0.001, 0.35, 0.09); o.connect(og); og.connect(out); o.start(t); o.stop(t + 0.12); }
  hat(t, out, open) { const c = this.ctx; const n = c.createBufferSource(); n.buffer = this.noise; const f = c.createBiquadFilter(); f.type = 'highpass'; f.frequency.value = 7500; const g = c.createGain(); this.env(g, t, 0.001, open ? 0.28 : 0.2, open ? 0.2 : 0.045); n.connect(f); f.connect(g); g.connect(out); n.start(t, Math.random() * 0.5); n.stop(t + 0.25); }
  bassNote(t, freq, dur, out) { const c = this.ctx; const o = c.createOscillator(), s = c.createOscillator(), f = c.createBiquadFilter(), g = c.createGain(); o.type = 'sawtooth'; s.type = 'sine'; o.frequency.value = freq; s.frequency.value = freq / 2; f.type = 'lowpass'; f.Q.value = 6; f.frequency.setValueAtTime(900, t); f.frequency.exponentialRampToValueAtTime(140, t + dur); this.env(g, t, 0.006, 0.8, dur); o.connect(f); s.connect(f); f.connect(g); g.connect(out); o.start(t); s.start(t); o.stop(t + dur + 0.05); s.stop(t + dur + 0.05); }
  melNote(t, freq, dur, out) { const c = this.ctx; const o = c.createOscillator(), o2 = c.createOscillator(), f = c.createBiquadFilter(), g = c.createGain(); o.type = 'triangle'; o2.type = 'square'; o.frequency.value = freq; o2.frequency.value = freq * 1.003; f.type = 'lowpass'; f.frequency.setValueAtTime(5000, t); f.frequency.exponentialRampToValueAtTime(700, t + dur); const g2 = c.createGain(); g2.gain.value = 0.35; this.env(g, t, 0.004, 0.55, dur); o.connect(f); o2.connect(g2); g2.connect(f); f.connect(g); g.connect(out); o.start(t); o2.start(t); o.stop(t + dur + 0.05); o2.stop(t + dur + 0.05); }
  voiceChord(t, freqs, dur, out, vowel) {
    const c = this.ctx; const g = c.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.5, t + dur * 0.35); g.gain.exponentialRampToValueAtTime(0.0001, t + dur * 1.15);
    const f1 = c.createBiquadFilter(), f2 = c.createBiquadFilter(); f1.type = f2.type = 'bandpass'; f1.Q.value = f2.Q.value = 5; const A = vowel ? [800, 1150] : [350, 2000]; const B = vowel ? [350, 2000] : [800, 1150];
    f1.frequency.setValueAtTime(A[0], t); f1.frequency.linearRampToValueAtTime(B[0], t + dur); f2.frequency.setValueAtTime(A[1], t); f2.frequency.linearRampToValueAtTime(B[1], t + dur);
    const mix = c.createGain(); mix.gain.value = 1.0; f1.connect(mix); f2.connect(mix); mix.connect(g); g.connect(out);
    for (const fr of freqs) for (const dt of [-7, 7]) { const o = c.createOscillator(); o.type = 'sawtooth'; o.frequency.value = fr; o.detune.value = dt; const og = c.createGain(); og.gain.value = 0.42; o.connect(og); og.connect(f1); og.connect(f2); o.start(t); o.stop(t + dur * 1.2); }
  }
  level(id) { // RMS 0..1 of the layer after its fader, mute and solo
    if (!this.ctx || this.ctx.state !== 'running') return 0;
    const l = this.layer[id]; l.analyser.getFloatTimeDomainData(l.buf); let s = 0; for (let i = 0; i < l.buf.length; i++) s += l.buf[i] * l.buf[i]; return Math.min(1, Math.sqrt(s / l.buf.length) * 3.2);
  }
  stepNow() { return this.step; }
}
