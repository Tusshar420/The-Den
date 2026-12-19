// The instrument cluster is painted onto the model's own display texture (1024x256, same layout as the model's emissive map).
const rr = (g, x, y, w, h, r) => { g.beginPath(); g.roundRect(x, y, w, h, r); };

export function drawCluster(parts, state, time) {
  const { canvas, tex } = parts.cluster; const g = canvas.getContext('2d');
  const W = canvas.width, H = canvas.height, sport = state.mode === 'sport';
  const acc = sport ? '#ff3b1a' : '#9fd8ff';
  g.fillStyle = '#000'; g.fillRect(0, 0, W, H);
  // the display is a dark glass panel: nothing is lit until the car is woken
  if (!state.on) { tex.needsUpdate = true; return; }
  const live = state.live;
  const page = state.screen % 3;
  g.strokeStyle = acc; g.lineWidth = 6; g.fillStyle = acc; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.globalAlpha = 0.5; g.beginPath(); g.moveTo(150, 22); g.lineTo(880, 22); g.quadraticCurveTo(930, 28, 960, 90); g.lineTo(995, 190); g.quadraticCurveTo(1000, 232, 960, 234); g.lineTo(64, 234); g.quadraticCurveTo(24, 232, 30, 190); g.lineTo(64, 90); g.quadraticCurveTo(94, 28, 150, 22); g.stroke(); g.globalAlpha = 1;
  const bar = (x, w, v, n, label) => {
    g.font = '600 24px "Helvetica Neue",Arial'; g.fillStyle = '#fff'; g.fillText(label, x + w / 2, 226 - 4);
    for (let i = 0; i < n; i++) { const on = i / n < v; g.fillStyle = on ? acc : '#26303a'; rr(g, x, 40 + (n - 1 - i) * (150 / n), w, 150 / n - 5, 3); g.fill(); }
  };
  const rpm = live ? (sport ? 0.35 + 0.3 * (0.5 + 0.5 * Math.sin(time * 1.2)) : 0.16 + 0.08 * (0.5 + 0.5 * Math.sin(time * 0.8))) : 0.08;
  if (page === 0) {
    bar(176, 64, 0.82, 10, 'charge'); bar(262, 74, rpm, 10, 'power'); bar(356, 64, live ? (sport ? 0.55 : 0.3) : 0, 10, 'throttle'); bar(844, 56, 0.35, 10, 'temp');
    g.fillStyle = '#fff'; g.font = '700 150px "Helvetica Neue",Arial'; g.fillText('0', 600, 118);   // parked: speed is always zero
    g.font = '600 26px "Helvetica Neue",Arial'; g.fillText(sport ? 'SPORT  ·  P' : 'COMFORT  ·  P', 600, 214);
  } else if (page === 1) {
    g.fillStyle = '#fff'; g.font = '600 30px "Helvetica Neue",Arial'; g.fillText('RANGE', 300, 70); g.font = '700 96px "Helvetica Neue",Arial'; g.fillText('412', 300, 140); g.font = '600 26px "Helvetica Neue",Arial'; g.fillText('km', 300, 196);
    g.fillText('CABIN', 700, 70); g.font = '700 96px "Helvetica Neue",Arial'; g.fillText('21°', 700, 140); g.font = '600 26px "Helvetica Neue",Arial'; g.fillText(sport ? 'Sport mapping' : 'Comfort mapping', 700, 196);
  } else {
    g.fillStyle = acc; g.beginPath(); g.moveTo(330, 190); g.lineTo(330, 110); g.lineTo(290, 110); g.lineTo(360, 50); g.lineTo(430, 110); g.lineTo(390, 110); g.lineTo(390, 190); g.closePath(); g.fill();
    g.fillStyle = '#fff'; g.font = '700 64px "Helvetica Neue",Arial'; g.textAlign = 'left'; g.fillText('300 m', 500, 96); g.font = '600 28px "Helvetica Neue",Arial'; g.fillText('Harbour Road, then left', 500, 160); g.textAlign = 'center';
  }
  tex.needsUpdate = true;
}
