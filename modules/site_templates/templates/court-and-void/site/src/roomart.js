// Generated one-point-perspective "photographs" of each room. They are concept illustrations (labelled as such), not photography.
import { MATS } from './data.js';
const NS = 'http://www.w3.org/2000/svg';
function rng(seed) { let s = [...seed].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7); return () => (s = (s * 1664525 + 1013904223) >>> 0) / 4294967296; }

export function roomSVG(project, room, w = 800, h = 600) {
  const r = rng(project.slug + room.id); const [m1, m2] = MATS[room.mat] || MATS.lime; const [paper, ink, acc] = project.palette;
  const vx = w * (0.4 + r() * 0.2), vy = h * 0.46;
  const ceilN = Math.min(1, room.ceil / 12); const bx0 = w * (0.2 + 0.05 * (1 - ceilN)), bx1 = w * 0.8, by0 = h * (0.16 + 0.22 * (1 - ceilN)), by1 = h * 0.74;
  let s = `<svg xmlns="${NS}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Concept illustration of ${room.name}, ${project.name}"><defs>`;
  s += `<linearGradient id="lt${room.id}" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff6d8" stop-opacity="${room.light === 'none' ? 0 : .8}"/><stop offset="1" stop-color="#fff6d8" stop-opacity="0"/></linearGradient>`;
  s += `<linearGradient id="fl${room.id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${m2}"/><stop offset="1" stop-color="${m1}"/></linearGradient>`;
  s += `<linearGradient id="vg${room.id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#000" stop-opacity=".35"/><stop offset=".4" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".25"/></linearGradient></defs>`;
  s += `<rect width="${w}" height="${h}" fill="${paper}"/>`;
  // ceiling, floor, side walls
  s += `<polygon points="0,0 ${w},0 ${bx1},${by0} ${bx0},${by0}" fill="${room.light === 'top' ? '#f4efe2' : '#d9d2c1'}"/>`;
  s += `<polygon points="0,${h} ${w},${h} ${bx1},${by1} ${bx0},${by1}" fill="url(#fl${room.id})"/>`;
  s += `<polygon points="0,0 ${bx0},${by0} ${bx0},${by1} 0,${h}" fill="${m1}" opacity=".92"/><polygon points="${w},0 ${bx1},${by0} ${bx1},${by1} ${w},${h}" fill="${m2}" opacity=".92"/>`;
  s += `<rect x="${bx0}" y="${by0}" width="${bx1 - bx0}" height="${by1 - by0}" fill="${m1}"/>`;
  // light source
  if (room.light === 'left' || room.light === 'right') {
    const L = room.light === 'left'; const wx = L ? 0 : w; const dir = L ? 1 : -1; const wy0 = h * 0.18, wy1 = h * 0.6;
    s += `<polygon points="${wx},${wy0} ${wx},${wy1} ${wx + dir * w * 0.55},${h * 0.92} ${wx + dir * w * 0.3},${h * 0.8}" fill="url(#lt${room.id})" transform="${L ? '' : `translate(${w},0) scale(-1,1) translate(${-w},0)`}" opacity=".0"/>`;
    s += `<polygon points="${L ? 0 : w},${wy0} ${L ? 0 : w},${wy1} ${L ? w * 0.55 : w * 0.45},${h * 0.9} ${L ? w * 0.25 : w * 0.75},${h * 0.82}" fill="#fff4cf" opacity=".28"/>`;
    s += `<rect x="${L ? 0 : w - 20}" y="${wy0}" width="20" height="${wy1 - wy0}" fill="#fffaf0"/>`;
  } else if (room.light === 'top') {
    s += `<polygon points="${w * 0.4},${by0 * 0.9} ${w * 0.6},${by0 * 0.9} ${w * 0.78},${h * 0.9} ${w * 0.22},${h * 0.9}" fill="#fff4cf" opacity=".34"/><rect x="${w * 0.38}" y="${by0 * 0.5}" width="${w * 0.24}" height="${by0 * 0.4}" fill="#fffaf0"/>`;
  }
  // back wall opening / feature by material
  const ox = bx0 + (bx1 - bx0) * (0.25 + r() * 0.2), ow = (bx1 - bx0) * (0.2 + r() * 0.2), oh = (by1 - by0) * 0.74;
  s += `<rect x="${ox}" y="${by1 - oh}" width="${ow}" height="${oh}" fill="${room.light === 'none' ? ink : '#cfe0e3'}" stroke="${ink}" stroke-width="3"/>`;
  if (room.light !== 'none') s += `<rect x="${ox}" y="${by1 - oh}" width="${ow}" height="${oh * 0.5}" fill="#eaf3f2"/><line x1="${ox + ow / 2}" y1="${by1 - oh}" x2="${ox + ow / 2}" y2="${by1}" stroke="${ink}" stroke-width="2"/>`;
  // material detail
  if (room.mat === 'timber' || room.mat === 'teak') for (let i = 0; i < 12; i++) s += `<line x1="${bx0 + (bx1 - bx0) * i / 12}" y1="${by0}" x2="${bx0 + (bx1 - bx0) * i / 12}" y2="${by1}" stroke="${ink}" stroke-opacity=".18"/>`;
  if (room.mat === 'brick') for (let y = by0; y < by1; y += 14) s += `<line x1="${bx0}" y1="${y}" x2="${bx1}" y2="${y}" stroke="#2a130b" stroke-opacity=".25"/>`;
  if (room.mat === 'concrete') for (let i = 1; i < 5; i++) s += `<line x1="${bx0}" y1="${by0 + (by1 - by0) * i / 5}" x2="${bx1}" y2="${by0 + (by1 - by0) * i / 5}" stroke="${ink}" stroke-opacity=".14"/>`;
  // a single piece of furniture, a figure for scale, and an accent
  const fx = bx0 + (bx1 - bx0) * (0.55 + r() * 0.3); s += `<rect x="${fx}" y="${by1 - 54}" width="${(bx1 - bx0) * 0.14}" height="54" fill="${ink}"/><rect x="${fx - 6}" y="${by1 - 60}" width="${(bx1 - bx0) * 0.14 + 12}" height="8" fill="${acc}"/>`;
  s += `<g stroke="${acc}" stroke-width="3" fill="none"><circle cx="${bx0 + 60}" cy="${by1 - 96}" r="7"/><path d="M${bx0 + 60} ${by1 - 89} v38 M${bx0 + 60} ${by1 - 80} l-12 18 M${bx0 + 60} ${by1 - 80} l12 18 M${bx0 + 60} ${by1 - 52} l-8 30 M${bx0 + 60} ${by1 - 52} l8 30"/></g>`;
  s += `<rect width="${w}" height="${h}" fill="url(#vg${room.id})"/></svg>`;
  return s;
}
export function projectSVG(project, w = 800, h = 1000) { // tall teaser: facade abstraction in the project palette
  const [paper, ink, acc] = project.palette; const r = rng(project.slug);
  let s = `<svg xmlns="${NS}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Concept elevation of ${project.name}"><rect width="${w}" height="${h}" fill="${paper}"/>`;
  const floors = 3 + Math.floor(r() * 3), bays = 3 + Math.floor(r() * 3); const bw = 520 / bays, fh = 440 / floors; const x0 = 140, base = 760;
  s += `<rect x="${x0}" y="${base - floors * fh}" width="${bays * bw}" height="${floors * fh}" fill="${MATS[project.rooms[0].mat]?.[0] || '#d9d2c4'}" stroke="${ink}" stroke-width="3"/>`;
  for (let j = 0; j < floors; j++) for (let i = 0; i < bays; i++) if (r() > 0.18) { const ww = bw * (0.35 + r() * 0.4), wh = fh * (0.4 + r() * 0.4); s += `<rect x="${x0 + i * bw + (bw - ww) / 2}" y="${base - (j + 1) * fh + (fh - wh) / 2}" width="${ww}" height="${wh}" fill="${ink}" opacity="${0.55 + r() * 0.35}"/>`; }
  s += `<rect x="${x0 + bw * Math.floor(bays / 2)}" y="${base - floors * fh * 0.46}" width="${bw}" height="${floors * fh * 0.1}" fill="${acc}"/>`;
  s += `<rect x="0" y="${base}" width="${w}" height="${h - base}" fill="${ink}" opacity=".12"/><line x1="0" y1="${base}" x2="${w}" y2="${base}" stroke="${ink}" stroke-width="3"/></svg>`;
  return s;
}
