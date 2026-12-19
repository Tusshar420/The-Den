// Garments drawn as flat-lay SVG. Each returns markup centred on (0,0). Colour is a parameter, so a swatch changes the garment itself.
let uid = 0;
const clamp = (v) => Math.max(0, Math.min(255, Math.round(v)));
export function shade(hex, amt) { const n = parseInt(hex.slice(1), 16); let r = n >> 16, g = (n >> 8) & 255, b = n & 255; if (amt < 0) { r *= 1 + amt; g *= 1 + amt; b *= 1 + amt; } else { r += (255 - r) * amt; g += (255 - g) * amt; b += (255 - b) * amt; } return '#' + [r, g, b].map(v => clamp(v).toString(16).padStart(2, '0')).join(''); }

function top({ halfW, len, shoulderY, sleeveEnd, cuffW = 74, neck = 62, neckDepth = 30, tip = 46, armpit = 150, flare = 0 }) {
  const sx = halfW + tip, sy = shoulderY + 22, ox = sx + 22, ix = ox - cuffW;
  return `M${-neck},${shoulderY} L${-sx},${sy} L${-ox},${sleeveEnd} L${-ix},${sleeveEnd + 4} L${-halfW},${shoulderY + armpit} L${-halfW - flare},${len} L${halfW + flare},${len} L${halfW},${shoulderY + armpit} L${ix},${sleeveEnd + 4} L${ox},${sleeveEnd} L${sx},${sy} L${neck},${shoulderY} Q0,${shoulderY + neckDepth} ${-neck},${shoulderY} Z`;
}
export function garment(type, color) {
  const id = 'g' + (++uid); const dk = shade(color, -0.22), lt = shade(color, 0.14), ink = '#111';
  const defs = `<defs><linearGradient id="${id}s" x1="0" x2="1"><stop offset="0" stop-color="#000" stop-opacity=".28"/><stop offset=".25" stop-color="#000" stop-opacity="0"/><stop offset=".75" stop-color="#fff" stop-opacity=".06"/><stop offset="1" stop-color="#000" stop-opacity=".3"/></linearGradient><pattern id="${id}t" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(35)"><line x1="0" y1="0" x2="0" y2="6" stroke="#000" stroke-opacity=".07" stroke-width="1.2"/></pattern></defs>`;
  const sh = (d, extra = '') => `<path d="${d}" fill="${color}" stroke="${ink}" stroke-opacity=".55" stroke-width="2.4" stroke-linejoin="round" ${extra}/><path d="${d}" fill="url(#${id}t)"/><path d="${d}" fill="url(#${id}s)"/>`;
  const ln = (d, w = 2, o = 0.5) => `<path d="${d}" fill="none" stroke="${ink}" stroke-opacity="${o}" stroke-width="${w}" stroke-linecap="round"/>`;
  let g = '';
  switch (type) {
    case 'coat': {
      const p = top({ halfW: 150, len: 390, shoulderY: -350, sleeveEnd: 190, tip: 50, neck: 56, neckDepth: 40, cuffW: 78, armpit: 160, flare: 14 });
      g = sh(p) + `<path d="M-56,-350 L0,-200 L-70,-120 L-90,-300 Z" fill="${dk}" opacity=".85"/><path d="M56,-350 L0,-200 L70,-120 L90,-300 Z" fill="${dk}" opacity=".85"/>` + ln('M0,-200 V390', 2) + `<circle cx="0" cy="-110" r="7" fill="${dk}" stroke="${ink}" stroke-opacity=".5"/>` + ln('M-110,60 h70 M40,60 h70', 3, 0.5) + ln('M-150,-190 q-30,200 -62,375', 2, 0.3) + ln('M150,-190 q30,200 62,375', 2, 0.3);
      break; }
    case 'jacket': {
      const p = top({ halfW: 140, len: 150, shoulderY: -190, sleeveEnd: 150, tip: 46, neck: 60, neckDepth: 28, cuffW: 82, armpit: 120, flare: 6 });
      g = sh(p) + `<path d="M-60,-190 L-18,-150 L0,-190 L18,-150 L60,-190 L40,-205 L0,-170 L-40,-205 Z" fill="${dk}" opacity=".9"/>` + ln('M0,-170 V150', 2) + [-100, -40, 20, 80].map(y => `<circle cx="0" cy="${y}" r="5" fill="${lt}" stroke="${ink}" stroke-opacity=".5"/>`).join('') + `<rect x="-112" y="-60" width="70" height="62" fill="none" stroke="${ink}" stroke-opacity=".45" stroke-width="2"/><rect x="42" y="-60" width="70" height="62" fill="none" stroke="${ink}" stroke-opacity=".45" stroke-width="2"/>`;
      break; }
    case 'knit': {
      const p = top({ halfW: 135, len: 210, shoulderY: -215, sleeveEnd: 195, tip: 44, neck: 54, neckDepth: 18, cuffW: 66, armpit: 140 });
      g = sh(p) + `<path d="M-54,-215 Q0,-170 54,-215 L54,-245 Q0,-205 -54,-245 Z" fill="${dk}" stroke="${ink}" stroke-opacity=".5" stroke-width="2"/>` + `<rect x="-136" y="180" width="272" height="30" fill="${dk}" opacity=".55"/>` + Array.from({ length: 28 }, (_, i) => `M${-134 + i * 9.6},182 v28`).map(d => ln(d, 1.5, 0.35)).join('') + Array.from({ length: 12 }, (_, i) => ln(`M${-135 + i * 22},-195 q-3,200 -2,380`, 1.2, 0.12)).join('');
      break; }
    case 'vest': {
      const d = 'M-56,-215 L-150,-190 Q-170,-60 -135,60 L-135,205 L135,205 L135,60 Q170,-60 150,-190 L56,-215 Q0,-170 -56,-215 Z';
      g = sh(d) + ln('M-135,170 h270', 2, 0.4) + Array.from({ length: 12 }, (_, i) => ln(`M${-125 + i * 22},-170 v320`, 1.2, 0.1)).join('');
      break; }
    case 'shirt': {
      const p = top({ halfW: 125, len: 230, shoulderY: -230, sleeveEnd: 210, tip: 50, neck: 50, neckDepth: 20, cuffW: 70, armpit: 150, flare: 8 });
      g = sh(p) + `<path d="M-50,-230 L-10,-190 L0,-228 L10,-190 L50,-230 L68,-205 L10,-165 L0,-185 L-10,-165 L-68,-205 Z" fill="${lt}" stroke="${ink}" stroke-opacity=".5" stroke-width="2"/>` + ln('M0,-170 V230', 2.2, 0.5) + [-120, -50, 20, 90, 160].map(y => `<circle cx="0" cy="${y}" r="4" fill="${shade(color, 0.4)}" stroke="${ink}" stroke-opacity=".5"/>`).join('') + `<rect x="-95" y="-110" width="52" height="46" fill="none" stroke="${ink}" stroke-opacity=".4" stroke-width="2"/>`;
      break; }
    case 'trouser': {
      const d = 'M-160,-300 L160,-300 L205,320 L28,320 L0,-10 L-28,320 L-205,320 Z';
      g = sh(d) + `<rect x="-160" y="-300" width="320" height="26" fill="${dk}" stroke="${ink}" stroke-opacity=".5" stroke-width="2"/>` + ln('M0,-274 V-10', 2) + ln('M-60,-274 L-72,-60 M60,-274 L72,-60', 2, 0.35) + ln('M-110,-60 L-130,320 M110,-60 L130,320', 1.6, 0.25) + `<path d="M-160,-250 q40,60 28,110" fill="none" stroke="${ink}" stroke-opacity=".4" stroke-width="2"/><path d="M160,-250 q-40,60 -28,110" fill="none" stroke="${ink}" stroke-opacity=".4" stroke-width="2"/>`;
      break; }
    case 'skirt': {
      const d = 'M-130,-280 L130,-280 L205,300 L-205,300 Z';
      g = sh(d) + `<rect x="-130" y="-280" width="260" height="24" fill="${dk}" stroke="${ink}" stroke-opacity=".5" stroke-width="2"/>` + Array.from({ length: 15 }, (_, i) => { const t = (i + 1) / 16; return ln(`M${-130 + 260 * t},-256 L${-205 + 410 * t},300`, 1.6, 0.28); }).join('');
      break; }
    case 'bag': {
      g = `<path d="M-70,-90 C-70,-200 70,-200 70,-90" fill="none" stroke="${dk}" stroke-width="12" stroke-linecap="round"/>` + sh('M-125,-90 L125,-90 L150,130 L-150,130 Z') + `<rect x="-125" y="-90" width="250" height="26" fill="${dk}" opacity=".6"/>` + ln('M-95,-10 h190', 2, 0.35) + `<circle cx="0" cy="-77" r="7" fill="${lt}" stroke="${ink}" stroke-opacity=".5"/>`;
      break; }
    case 'boot': {
      g = sh('M-60,-120 L50,-120 L52,10 Q60,40 110,60 L125,100 L-110,100 L-110,70 Q-80,40 -60,10 Z') + `<rect x="-112" y="100" width="240" height="22" fill="${dk}" stroke="${ink}" stroke-opacity=".6" stroke-width="2"/><rect x="-112" y="120" width="60" height="26" fill="${dk}" stroke="${ink}" stroke-opacity=".6" stroke-width="2"/>` + ln('M-60,-90 h110', 2, 0.35) + `<path d="M-60,-120 L50,-120" stroke="${lt}" stroke-width="6" opacity=".5"/>`;
      break; }
    case 'scarf': {
      g = sh('M0,-120 L120,0 L0,120 L-120,0 Z') + ln('M-60,-60 L60,60 M60,-60 L-60,60', 1.6, 0.25) + `<path d="M-120,0 L-150,70 M-120,0 L-100,80 M120,0 L150,70 M120,0 L100,80" stroke="${dk}" stroke-width="3" fill="none"/>`;
      break; }
    default: g = sh('M-100,-100 h200 v200 h-200 Z');
  }
  return defs + g;
}
export function garmentSVG(type, color, w = 400, h = 520, vb = '-260 -400 520 800') { return `<svg viewBox="${vb}" width="${w}" height="${h}" role="img" aria-label="${type}" xmlns="http://www.w3.org/2000/svg">${garment(type, color)}</svg>`; }
