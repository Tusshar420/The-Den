// Frame-accurate renderer for one reel folder (index.html + spec.js inside it).
// Headless Chromium seeks window.renderFrame(f) and screenshots every frame into FFmpeg.
// usage: node render.mjs <reelDir> video <out.mp4> <chromePath> [ffmpeg]
//        node render.mjs <reelDir> stills <outDir> <chromePath> [ffmpeg] f1 f2 ...
import { spawn } from 'node:child_process';
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os';
const [dir, mode, out, CHROME, FFMPEG = 'ffmpeg', ...rest] = process.argv.slice(2);
const spec = JSON.parse(fs.readFileSync(path.join(dir, 'reel-spec.json'), 'utf8'));
const port = 9400 + Math.floor(Math.random() * 400);
const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'reel-chrome-'));
const ch = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${port}`, '--hide-scrollbars', '--force-color-profile=srgb',
  '--allow-file-access-from-files', '--no-first-run', '--no-default-browser-check', `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const done = code => { try { ch.kill(); } catch {} try { fs.rmSync(profile, { recursive: true, force: true }); } catch {} process.exit(code); };
let list = [];
for (let i = 0; i < 100 && !list.find(t => t.type === 'page'); i++) { try { list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); } catch {} await sleep(200); }
const page = list.find(t => t.type === 'page'); if (!page) { console.error('Chromium did not start'); done(2); }
const ws = new WebSocket(page.webSocketDebuggerUrl);
await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
let id = 0; const pend = new Map();
ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && pend.has(d.id)) { pend.get(d.id)(d); pend.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pend.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => { const r = await send('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
  if (r.result?.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || JSON.stringify(r.result.exceptionDetails)); return r; };
try {
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width: 1080, height: 1920, deviceScaleFactor: 1, mobile: false });
  await send('Page.navigate', { url: 'file://' + path.resolve(dir, 'index.html') });
  for (let i = 0; i < 50; i++) { const r = await ev('typeof window.renderFrame'); if (r.result?.result?.value === 'function') break; await sleep(200); }
  const shot = async f => { await ev(`renderFrame(${f})`); const r = await send('Page.captureScreenshot', { format: 'png', optimizeForSpeed: true }); return Buffer.from(r.result.data, 'base64'); };
  if (mode === 'stills') {
    fs.mkdirSync(out, { recursive: true });
    for (const f of rest.map(Number)) fs.writeFileSync(path.join(out, `f${String(f).padStart(4, '0')}.png`), await shot(f));
  } else {
    const N = spec.format.duration_frames;
    const ff = spawn(FFMPEG, ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', String(spec.format.fps), '-i', '-',
      '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', String(spec.format.fps), out], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let f = 0; f < N; f++) {
      const b = await shot(f); if (!ff.stdin.write(b)) await new Promise(r => ff.stdin.once('drain', r));
      if (f % 30 === 0) console.log(`PROGRESS ${f}/${N}`);
    }
    ff.stdin.end(); const code = await new Promise(r => ff.on('close', r)); if (code) throw new Error('FFmpeg failed: ' + code);
  }
  ws.close(); done(0);
} catch (e) { console.error(String(e && e.message || e)); done(1); }
