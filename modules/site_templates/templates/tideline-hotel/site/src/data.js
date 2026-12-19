// One editable dataset: rooms, rates, availability, occupancy, inclusions, terms, extras and demo fees.
// All figures are fictional demonstration values (INR).
export const HOTEL = { name: 'TIDELINE', place: 'A sheltered courtyard above the sea', currency: 'INR', locale: 'en-IN' };

export const ROOMS = [
  {
    id: '101', number: '101', name: 'Garden Courtyard King', sizeM2: 38, maxGuests: 2, beds: 'One king bed', rate: 18000,
    bathroom: 'Rain shower', outdoor: 'Private garden patio',
    reveal: 'A timber screen slides aside to uncover a shaded courtyard and an outdoor reading chair.',
    view: 'Shaded courtyard garden',
    inclusions: ['Breakfast for two in the courtyard', 'Linen robes and slippers', 'Evening turn-down', 'Wi-Fi'],
    extrasNote: 'Late checkout and the airport car cost extra.',
    cancellation: 'Free cancellation up to 7 days before arrival. After that the first night is charged.',
    // dates this room is NOT available (ISO, inclusive start, exclusive end) — demo data
    blocked: [['2027-02-10', '2027-02-14']],
  },
  {
    id: '204', number: '204', name: 'Ocean Terrace Suite', sizeM2: 64, maxGuests: 2, beds: 'One king bed + separate lounge', rate: 29000,
    bathroom: 'Soaking tub', outdoor: '14 m² sea-facing terrace',
    reveal: 'The curtains open from the bed to an uninterrupted sea view.',
    view: 'Uninterrupted sea, east',
    inclusions: ['Breakfast for two on the terrace', 'Sunrise coffee tray', 'Linen robes and slippers', 'Evening turn-down', 'Wi-Fi'],
    extrasNote: 'Spa credit and private dining cost extra.',
    cancellation: 'Free cancellation up to 7 days before arrival. After that the first night is charged.',
    blocked: [['2027-02-12', '2027-02-16']],
  },
  {
    id: '301', number: '301', name: 'Horizon Pool Residence', sizeM2: 112, maxGuests: 4, beds: 'One king bedroom + one twin bedroom', rate: 52000,
    bathroom: 'Two bathrooms', outdoor: 'Private plunge pool and deck',
    reveal: 'The living room opens onto the pool deck, where the water appears to meet the horizon.',
    view: 'Plunge pool and horizon',
    inclusions: ['Breakfast for four', 'Dedicated host', 'Pool towels and robes', 'Evening turn-down', 'Wi-Fi'],
    extrasNote: 'Private chef and spa treatments cost extra.',
    cancellation: 'Free cancellation up to 14 days before arrival. After that 50% of the stay is charged.',
    blocked: [],
  },
];

export const EXTRAS = [
  { id: 'car', name: 'Airport car (one way)', price: 4500, per: 'stay', note: '75 minutes' },
  { id: 'late', name: 'Late checkout (until 4 pm)', price: 6000, per: 'stay' },
  { id: 'spa', name: 'Spa treatment (60 min, per guest)', price: 7500, per: 'guest' },
  { id: 'dine', name: 'Private terrace dinner (per guest)', price: 8500, per: 'guest' },
  { id: 'boat', name: 'Sunset boat (per guest)', price: 3800, per: 'guest' },
];

export const EXPERIENCES = [
  { id: 'beach', name: 'Beach path at low tide', where: 'beach', note: 'A ten-minute walk of tide pools and limestone steps.' },
  { id: 'rest', name: 'Courtyard restaurant', where: 'restaurant', note: 'Wood-fire cooking, one long table under the fig tree.' },
  { id: 'spa', name: 'Salt spa', where: 'spa', note: 'Two treatment rooms and a cold plunge, open at dawn.' },
  { id: 'pool', name: 'Infinity pool', where: 'pool', note: 'Open at sunrise, quiet until ten.' },
];

// Demo taxes and fees. Clearly labelled as demonstration values in the UI.
export const FEES = { gstPct: 18, serviceChargePct: 10 };
