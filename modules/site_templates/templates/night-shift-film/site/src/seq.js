// Pure logic for the editing desk: timecode, sequences, reel editing. No DOM.
export const FPS = 24;

export function tc(sec, fps = FPS) {
  const f = Math.max(0, Math.floor(sec * fps + 1e-6));
  const ff = f % fps, s = Math.floor(f / fps);
  return [Math.floor(s / 3600), Math.floor(s / 60) % 60, s % 60, ff].map((n) => String(n).padStart(2, '0')).join(':');
}

/** Lay clips end to end. Returns { segs:[{clip,start,end}], total }. */
export function buildSequence(clips) {
  let t = 0;
  const segs = clips.map((clip) => { const s = { clip, start: t, end: t + clip.dur }; t += clip.dur; return s; });
  return { segs, total: t };
}

/** The segment playing at global time gt (the last one if gt is at/after the end). */
export function segmentAt(segs, gt) {
  if (!segs.length) return null;
  for (const s of segs) if (gt >= s.start && gt < s.end) return s;
  return segs[segs.length - 1];
}

export function filterClips(clips, genre) {
  return genre === 'all' ? clips.slice() : clips.filter((c) => c.genre === genre);
}

export function sortClips(clips, how) {
  const a = clips.slice();
  if (how === 'az') a.sort((x, y) => x.title.localeCompare(y.title));
  else if (how === 'short') a.sort((x, y) => x.dur - y.dur);
  else if (how === 'new') a.sort((x, y) => y.year - x.year || x.n - y.n);
  else a.sort((x, y) => x.n - y.n);
  return a;
}

export function toggleInReel(reel, id) {
  return reel.includes(id) ? reel.filter((x) => x !== id) : [...reel, id];
}

export function moveInReel(reel, i, dir) {
  const j = i + dir;
  if (i < 0 || i >= reel.length || j < 0 || j >= reel.length) return reel.slice();
  const a = reel.slice(); [a[i], a[j]] = [a[j], a[i]]; return a;
}

/** Plain-text run sheet for the reel, with running timecodes. */
export function runSheet(clips, name = 'My screening reel') {
  const { segs, total } = buildSequence(clips);
  const lines = [name, 'Concept project. The studio is fictional; every excerpt below is real footage, credited here.', ''];
  const m = (x) => `${Math.floor(x / 60)}:${String(Math.floor(x % 60)).padStart(2, '0')}`;
  segs.forEach((s, i) => {
    lines.push(`${String(i + 1).padStart(2, '0')}  ${tc(s.start)}  ${s.clip.title}  (${s.clip.genre}, ${s.clip.dur}s)`);
    const o = s.clip.source; if (o) lines.push(`      from ${o.title} (${o.year}), ${o.creator}; source ${m(o.in)}-${m(o.out)}; ${o.licence}`);
  });
  lines.push('', `Total running time ${tc(total)}`);
  return lines.join('\n');
}
