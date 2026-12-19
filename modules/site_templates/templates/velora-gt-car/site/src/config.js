// Editable content and theme. Animation logic lives in main.js / path.js.
export const CONFIG = {
  name: 'VELORA GT',
  tagline: 'Four hundred horses. One quiet room.',
  accent: '#ff5a1f',
  paints: [
    { id: 'graphite', name: 'Ion Graphite', color: '#2a2d32', price: 0 },
    { id: 'ember', name: 'Signal Ember', color: '#a8301a', price: 4200 },
    { id: 'glacier', name: 'Glacier Silver', color: '#a9afb6', price: 2800 },
    { id: 'verdant', name: 'Deep Verdant', color: '#16382c', price: 3600 },
  ],
  // the licensed car model has one wheel design, so these are finishes (not different shapes)
  wheels: [
    { id: 'turbine', name: 'Gunmetal', color: '#3a3f45', dark: '#0b0c0e', metal: 1, rough: 0.28, price: 0 },
    { id: 'mesh', name: 'Machined silver', color: '#c9ced4', dark: '#16181b', metal: 1, rough: 0.16, price: 3400 },
    { id: 'aero', name: 'Gloss black', color: '#0d0e10', dark: '#050506', metal: 0.5, rough: 0.12, price: 2200 },
  ],
  trims: [
    { id: 'carbon', name: 'Satin Carbon', color: '#1c2024', metal: 0.5, rough: 0.35, price: 0 },
    { id: 'alu', name: 'Brushed Aluminium', color: '#9aa1a8', metal: 1, rough: 0.28, price: 1800 },
    { id: 'copper', name: 'Dark Copper', color: '#7a4a32', metal: 1, rough: 0.3, price: 2400 },
  ],
  upholstery: [
    { id: 'obsidian', name: 'Obsidian Nappa', base: '#16171a', stitch: '#ff5a1f', insert: '#202226', price: 0 },
    { id: 'saddle', name: 'Saddle Tan', base: '#8a5a38', stitch: '#1a1209', insert: '#a06c44', price: 2200 },
    { id: 'bone', name: 'Bone & Graphite', base: '#cfc8bb', stitch: '#2b2d31', insert: '#1d1f22', price: 2600 },
  ],
  ambients: [
    { id: 'ember', name: 'Ember', color: '#ff5a1f' },
    { id: 'ice', name: 'Ice', color: '#6fc3ff' },
    { id: 'lime', name: 'Lime', color: '#b6ff4a' },
    { id: 'white', name: 'Warm white', color: '#ffe9c8' },
  ],
  basePrice: 118500,
  currency: 'USD',
  chapters: [
    { id: 'reveal', n: '01', name: 'Reveal', p: 0.0 },
    { id: 'exterior', n: '02', name: 'Exterior', p: 0.13 },
    { id: 'enter', n: '03', name: 'Enter', p: 0.40 },
    { id: 'cockpit', n: '04', name: 'Cockpit', p: 0.545 },
    { id: 'seats', n: '05', name: 'Seats', p: 0.72 },
    { id: 'configure', n: '06', name: 'Configure', p: 0.97 },
  ],
};
