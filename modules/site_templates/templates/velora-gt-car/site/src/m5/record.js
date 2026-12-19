// One editable record of the vehicle facts, options and sources. The UI reads from here; nothing is copied into the markup by hand.
// Manufacturer figures come from the reference pages below and are kept separate from the illustrative driving simulation.
export const SOURCES = {
  1: { label: 'BMW India: G90 design, wheels, cockpit, performance', url: 'https://www.bmw.in/en/all-models/m-series/m5-series/2024/m5-series-sedan-2024-g90.html' },
  2: { label: 'BMW Group India newsroom: "Duality Untamed", 21 Nov 2024', url: 'https://newsroom.bmwgroup.com/apac/en-in/duality-untamed-the-all-new-bmw-m5-launched-in-india' },
  3: { label: 'BMW M: M5 Sedan', url: 'https://www.bmw-m.com/en/all-models/overview-m-and-m-performance/bmw-m5-sedan/2024/bmw-m5-sedan.html' },
  4: { label: 'BMW UK: G90 technical data (dimensions)', url: 'https://www.bmw.co.uk/en/all-models/m-models/m5-series/bmw-m5-saloon-technical-data.html/bmw-m5-saloon.bmw' },
  5: { label: 'BMW Group Americas newsroom: Integral Active Steering', url: 'https://newsroom.bmwgroup.com/americas/the-all-new-2025-bmw-m5' },
};
export const FACTS = {
  name: 'BMW M5 Sedan', generation: 'G90', variant: 'M HYBRID', drive: 'Right-hand drive, four doors, five seats',
  engine: '4.4-litre M TwinPower Turbo V8 petrol engine plus electric motor (plug-in hybrid)',
  output: { kw: 535, hp: 727, note: 'Combined system output' }, torque: { nm: 1000, note: 'Combined system torque' },
  transmission: 'Eight-speed M Steptronic with Drivelogic, M xDrive', chassis: 'Adaptive M suspension, Integral Active Steering',
  accel: { to100: 3.5, to200: 10.9 }, topSpeed: { standard: 250, withDriversPackage: 305, note: '305 km/h only with the optional M Driver’s Package' },
  dims: { length: 5096, width: 1970, height: 1510, wheelbase: 3006 },
  wheels: { front: '20-inch, 285/40 ZR20', rear: '21-inch, 295/35 ZR21', design: 'Double-spoke 951 M, Black', brakes: 'Optional M Carbon ceramic brakes' },
  refs: [1, 2, 3, 4, 5],
};
export const FOOTER = 'Independent interactive concept by Kodeaura7. Not affiliated with or endorsed by BMW AG.';
export const PAINTS = [
  { id: 'iom', name: 'Isle of Man Green metallic', hex: 0x0d5046, standard: false, note: 'Hero build' },
  { id: 'sapph', name: 'Black Sapphire', hex: 0x0a0c12 }, { id: 'brook', name: 'Brooklyn Grey', hex: 0x6d747c },
  { id: 'alpine', name: 'Alpine White', hex: 0xe9ebed }, { id: 'marina', name: 'Marina Bay Blue', hex: 0x16385f },
];
export const LEATHERS = [
  { id: 'black', name: 'Black Merino', seat: 0x141414, insert: 0x1b1b1c },
  { id: 'silver', name: 'Silverstone / Black Merino', seat: 0x1a1a1b, insert: 0x9a9c9e },
  { id: 'red', name: 'Red / Black Merino', seat: 0x1a1111, insert: 0x8a1a1c },
];
export const WHEELS = [
  { id: 'h951', name: '951 M double-spoke, Black', finish: 'gunmetal', hero: true },
  { id: 'alt', name: 'Alternative finish (rig preview only)', finish: 'machined', hero: false, unverified: true },
];
export const AMBIENTS = [{ id: 'blue', name: 'M Blue', hex: 0x2f6bff }, { id: 'white', name: 'White', hex: 0xdfe8ff }, { id: 'red', name: 'M Red', hex: 0xd2262e }];
export const DEFAULT_BUILD = { paint: 'iom', wheels: 'h951', leather: 'black', amb: 'blue' };
export const BUILD_VERSION = 2;
// version 1 of the old VELORA page used {paint:graphite|ember|glacier|verdant, wheels:turbine|mesh|aero, ...}: map what we can, say what we could not
export const LEGACY_PAINT = { verdant: 'iom', graphite: 'sapph', glacier: 'brook', ember: null };
export function encodeBuild(b) { return `v${BUILD_VERSION}.${b.paint}.${b.wheels}.${b.leather}.${b.amb}`; }
export function decodeBuild(str) {
  const notes = []; const out = { ...DEFAULT_BUILD };
  if (!str) return { build: out, notes };
  const parts = String(str).split('.');
  const ok = (list, id) => list.some((x) => x.id === id);
  if (/^v2$/.test(parts[0]) && parts.length === 5) {
    const [, p, w, l, a] = parts;
    if (ok(PAINTS, p)) out.paint = p; else notes.push('Unknown paint in the link. Using the default.');
    if (ok(WHEELS, w)) out.wheels = w; else notes.push('Unknown wheel in the link. Using the default.');
    if (ok(LEATHERS, l)) out.leather = l; else notes.push('Unknown leather in the link. Using the default.');
    if (ok(AMBIENTS, a)) out.amb = a; else notes.push('Unknown ambient colour in the link. Using the default.');
    return { build: out, notes };
  }
  if (parts.length === 5 && /^(graphite|ember|glacier|verdant)$/.test(parts[0])) {      // an old VELORA GT build
    const mapped = LEGACY_PAINT[parts[0]]; if (mapped) out.paint = mapped; else notes.push(`The old paint "${parts[0]}" is not an M5 colour here. Using the default.`);
    notes.push('This is an older VELORA GT build. Wheels, trim and seats from the old concept car are not BMW parts and were not carried over.');
    return { build: out, notes };
  }
  notes.push('That build link was not recognised. Showing the default build.');
  return { build: out, notes };
}
