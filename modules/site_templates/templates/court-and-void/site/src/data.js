// Editable content. All projects are fictional concept projects.
export const STUDIO = { name: 'COURT & VOID', line: 'Rooms are made of what we leave out.', city: 'Concept studio' };
export const TYPES = ['Housing', 'Cultural', 'Workplace', 'Landscape'];
export const PROJECTS = [
  { slug: 'lime-house', name: 'Lime House', year: 2026, type: 'Housing', place: 'Kutch coast', area: 310, palette: ['#e7dcc6', '#1b1a17', '#b5432a'], brief: 'A family house organised around one shaded court, built from local lime plaster and salvaged teak.',
    rooms: [
      { id: 'court', name: 'The Court', x: 2, y: 2, w: 4, h: 4, light: 'top', ceil: 9, mat: 'lime', notes: 'An open-to-sky square. It is the only room that needs no door: every other room borrows light and air from it.' },
      { id: 'living', name: 'Long Room', x: 6, y: 2, w: 6, h: 4, light: 'left', ceil: 4, mat: 'teak', notes: 'A single low ceiling beam runs the whole length. The window is a slot at seated eye height.' },
      { id: 'kitchen', name: 'Kitchen', x: 2, y: 6, w: 4, h: 3, light: 'right', ceil: 3, mat: 'tile', notes: 'North-lit and cool. Worktops are one piece of unsealed limestone.' },
      { id: 'bed', name: 'Parents', x: 6, y: 6, w: 3, h: 3, light: 'right', ceil: 3, mat: 'lime', notes: 'The bed faces a deep reveal that frames a single acacia.' },
      { id: 'study', name: 'Study', x: 9, y: 6, w: 3, h: 3, light: 'top', ceil: 5, mat: 'teak', notes: 'A tall, narrow room with a rooflight; the quietest corner of the plan.' } ] },
  { slug: 'tidal-archive', name: 'Tidal Archive', year: 2025, type: 'Cultural', place: 'Estuary town', area: 2400, palette: ['#d9d2c3', '#22262b', '#3f6f7a'], brief: 'A public archive raised on stilts so that the building floods without harm.',
    rooms: [
      { id: 'hall', name: 'Reading Hall', x: 2, y: 2, w: 7, h: 4, light: 'top', ceil: 8, mat: 'concrete', notes: 'Light enters through a sawtooth roof. Desks follow the daylight curve rather than a grid.' },
      { id: 'stack', name: 'The Stack', x: 9, y: 2, w: 3, h: 7, light: 'none', ceil: 6, mat: 'concrete', notes: 'Windowless, climate-held storage; the only room that is never visited by tide light.' },
      { id: 'cafe', name: 'Under-croft Café', x: 2, y: 6, w: 7, h: 3, light: 'left', ceil: 3, mat: 'timber', notes: 'The floor level that floods. Furniture is on rails and lifts to the ceiling.' } ] },
  { slug: 'fold-offices', name: 'Fold Offices', year: 2025, type: 'Workplace', place: 'Business park', area: 5200, palette: ['#e6e1d6', '#171a1c', '#b5432a'], brief: 'Floorplates folded into a ramp so that every desk is within 12 m of a garden.',
    rooms: [
      { id: 'atrium', name: 'Ramp Atrium', x: 2, y: 2, w: 4, h: 7, light: 'top', ceil: 12, mat: 'concrete', notes: 'The ramp is the circulation, the meeting place and the garden terrace.' },
      { id: 'open', name: 'Studio Floor', x: 6, y: 2, w: 6, h: 4, light: 'left', ceil: 4, mat: 'timber', notes: 'A 4 m ceiling with exposed ribs; desks sit on a raised floor with no cabling at ceiling level.' },
      { id: 'quiet', name: 'Quiet Rooms', x: 6, y: 6, w: 6, h: 3, light: 'right', ceil: 3, mat: 'lime', notes: 'Eight small rooms for calls, each with a window onto a different planted pocket.' } ] },
  { slug: 'sedge-pavilion', name: 'Sedge Pavilion', year: 2024, type: 'Landscape', place: 'Reed marsh', area: 180, palette: ['#e9e3d3', '#1e2420', '#6f8a52'], brief: 'A timber pavilion on a boardwalk, open on four sides to a working reed bed.',
    rooms: [
      { id: 'deck', name: 'Open Deck', x: 2, y: 2, w: 6, h: 4, light: 'top', ceil: 4, mat: 'timber', notes: 'No walls. Roof edges are cut so rain falls in a line the visitor can watch.' },
      { id: 'hide', name: 'The Hide', x: 8, y: 2, w: 4, h: 4, light: 'left', ceil: 3, mat: 'timber', notes: 'A bird hide with a single horizontal slot, 40 cm tall.' } ] },
  { slug: 'quarry-school', name: 'Quarry School', year: 2024, type: 'Cultural', place: 'Disused quarry', area: 1800, palette: ['#dcd5c4', '#1f2326', '#b5432a'], brief: 'Classrooms cut into the quarry wall, with the old cut face left as the main corridor.',
    rooms: [
      { id: 'face', name: 'The Cut Face', x: 2, y: 2, w: 3, h: 7, light: 'top', ceil: 10, mat: 'stone', notes: 'The corridor is the quarry itself: bare stone on one side, glass on the other.' },
      { id: 'class', name: 'Classrooms', x: 5, y: 2, w: 7, h: 4, light: 'right', ceil: 4, mat: 'timber', notes: 'Every classroom has the same section, so any can be used for any age.' },
      { id: 'hall', name: 'Assembly', x: 5, y: 6, w: 7, h: 3, light: 'top', ceil: 7, mat: 'stone', notes: 'A square room under a pyramidal rooflight, seated on stone steps.' } ] },
  { slug: 'void-gallery', name: 'Void Gallery', year: 2023, type: 'Cultural', place: 'Old town', area: 900, palette: ['#e8e2d6', '#15171a', '#b5432a'], brief: 'A small gallery made by removing a floor from an existing warehouse.',
    rooms: [
      { id: 'void', name: 'The Void', x: 2, y: 2, w: 5, h: 5, light: 'top', ceil: 11, mat: 'plaster', notes: 'The removed floor is the exhibit: a three-storey room with one hanging work.' },
      { id: 'side', name: 'Side Gallery', x: 7, y: 2, w: 5, h: 5, light: 'left', ceil: 4, mat: 'plaster', notes: 'Original brick left as found; works are hung on steel rails.' } ] },
  { slug: 'ash-terrace', name: 'Ash Terrace Housing', year: 2023, type: 'Housing', place: 'Hill town', area: 3200, palette: ['#e4ddcf', '#1c1d1a', '#8a5a38'], brief: 'Twelve homes stepped on a slope, each with a roof terrace that is the neighbour\'s front garden.',
    rooms: [
      { id: 'lane', name: 'Stair Lane', x: 2, y: 2, w: 2, h: 7, light: 'top', ceil: 8, mat: 'stone', notes: 'The public stair that stitches the terraces together.' },
      { id: 'home', name: 'Typical Home', x: 4, y: 2, w: 8, h: 4, light: 'right', ceil: 3, mat: 'lime', notes: 'Two rooms deep, cross-ventilated, with the kitchen on the terrace side.' },
      { id: 'terr', name: 'Roof Terrace', x: 4, y: 6, w: 8, h: 3, light: 'top', ceil: 12, mat: 'timber', notes: 'Planted trellis, 1.1 m parapet, shared outlook with the home above.' } ] },
  { slug: 'reed-library', name: 'Reed Library', year: 2022, type: 'Cultural', place: 'Village green', area: 420, palette: ['#e6dfcc', '#242820', '#6f8a52'], brief: 'A village library thatched in reed with a deep verandah on three sides.',
    rooms: [
      { id: 'read', name: 'Reading Room', x: 2, y: 2, w: 6, h: 5, light: 'left', ceil: 6, mat: 'timber', notes: 'The thatch is the ceiling. Shelves form the walls and the seating.' },
      { id: 'ver', name: 'Verandah', x: 8, y: 2, w: 4, h: 5, light: 'right', ceil: 3, mat: 'timber', notes: 'Children\'s reading shelf at the lowest, shadiest corner.' } ] },
  { slug: 'brick-works', name: 'Brick Works', year: 2022, type: 'Workplace', place: 'Industrial edge', area: 1500, palette: ['#e7ddca', '#1d1a17', '#b5432a'], brief: 'A makers\' workshop that re-uses a kiln hall; new work sits inside the old brick as furniture.',
    rooms: [
      { id: 'kiln', name: 'Kiln Hall', x: 2, y: 2, w: 6, h: 5, light: 'top', ceil: 9, mat: 'brick', notes: 'The old kiln arches are kept; new mezzanine pods hang from them.' },
      { id: 'shop', name: 'Workshop', x: 8, y: 2, w: 4, h: 5, light: 'left', ceil: 5, mat: 'concrete', notes: 'Machines sit on isolated plinths; sawtooth light for fine work.' } ] },
  { slug: 'moss-garden', name: 'Moss Garden', year: 2021, type: 'Landscape', place: 'Temple precinct', area: 600, palette: ['#e3e0d0', '#1b211c', '#5d7448'], brief: 'A walled garden where the only structure is a path that rises and falls through moss.',
    rooms: [
      { id: 'path', name: 'The Path', x: 2, y: 2, w: 10, h: 2, light: 'top', ceil: 5, mat: 'stone', notes: 'A path of 41 stones; each is set 2 cm lower than the last.' },
      { id: 'pool', name: 'Reflecting Pool', x: 2, y: 4, w: 5, h: 4, light: 'top', ceil: 8, mat: 'stone', notes: 'A black pool that doubles the canopy.' } ] },
];
export const MATS = {
  lime: ['#e4d9c2', '#cdbf9f'], teak: ['#a2764a', '#7b5632'], tile: ['#d9d3c4', '#bfb8a4'], concrete: ['#bdbab2', '#8f8d86'], timber: ['#c9a874', '#a58450'],
  stone: ['#cfc7b4', '#a39a85'], plaster: ['#ece6d9', '#d3ccba'], brick: ['#b0583d', '#8a3f2a'],
};
