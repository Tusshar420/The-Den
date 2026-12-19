// Editable musical content. Patterns are 16 steps; notes are semitones above the root.
const N = null;
export const LAYERS = [
  { id: 'bass', name: 'Bass', color: '#6a5cff', hint: 'Sub and growl' },
  { id: 'rhythm', name: 'Rhythm', color: '#ffb02e', hint: 'Kick, snare, hats' },
  { id: 'melody', name: 'Melody', color: '#35e0d0', hint: 'Plucked line' },
  { id: 'voice', name: 'Voice', color: '#ff5fa2', hint: 'Formant pad' },
];
export const PRESETS = {
  'Night Drive': {
    bpm: 108, root: 55, swing: 0.0, filter: 0.7, space: 0.35, levels: { bass: 0.8, rhythm: 0.75, melody: 0.6, voice: 0.5 },
    kick: [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 1], snare: [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], hat: [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 1],
    bass: [0, N, N, 0, N, N, 7, N, 5, N, N, 5, N, 3, N, N], melody: [N, 12, N, 15, N, 19, N, 15, N, 12, N, 10, N, 12, 15, N], voice: [[0, 7, 15], [-2, 5, 12], [-4, 3, 10], [-5, 2, 7]],
  },
  'Low Tide': {
    bpm: 84, root: 49, swing: 0.12, filter: 0.45, space: 0.6, levels: { bass: 0.9, rhythm: 0.5, melody: 0.55, voice: 0.75 },
    kick: [1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0], snare: [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0], hat: [1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0],
    bass: [0, N, N, N, N, N, 0, N, 3, N, N, N, 5, N, N, N], melody: [N, N, 12, N, N, 7, N, N, N, 10, N, N, 14, N, 12, N], voice: [[0, 3, 10], [0, 5, 12], [-2, 3, 10], [-4, 3, 7]],
  },
  'Glass Room': {
    bpm: 126, root: 58.27, swing: 0.0, filter: 0.9, space: 0.5, levels: { bass: 0.6, rhythm: 0.85, melody: 0.8, voice: 0.4 },
    kick: [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0], snare: [0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 1], hat: [0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1, 0, 1],
    bass: [N, 0, N, 0, N, 0, N, 12, N, 0, N, 0, N, 7, N, 5], melody: [24, N, 19, 24, N, 22, 19, N, 24, N, 19, 24, N, 26, 22, N], voice: [[0, 4, 7], [-3, 4, 9], [-5, 2, 7], [-7, 0, 5]],
  },
};
export const DEFAULT_PRESET = 'Night Drive';
export const semi = (root, s) => root * Math.pow(2, s / 12);
