// Die Stil Wagter — narration script with timing.
// `at` and `until` are seconds on the master timeline.
// Delivery: low male voice, unhurried, no performance. Let the gaps carry weight.

export interface NarrationLine {
  at: number;
  until: number;
  text: string;
  /** Direction for the voice actor. Not rendered. */
  delivery: string;
}

export const NARRATION: NarrationLine[] = [
  {
    at: 2.0,
    until: 4.6,
    text: 'Die bosveld vergeet niks.',
    delivery: 'Flat. A statement of fact, not a warning. Full stop after "niks".',
  },
  {
    at: 7.2,
    until: 13.2,
    text:
      'Elke voet wat op hierdie grond geloop het, elke naam wat die wind gedra het en nêrens laat val het nie — die aarde hou dit vas.',
    delivery: 'Slow build across the list. The dash is a real breath. "vas" lands heavy and stops.',
  },
  {
    at: 15.4,
    until: 17.8,
    text: 'Daar is mense wat leer deur te praat.',
    delivery: 'Almost dismissive. Nearly a shrug.',
  },
  {
    at: 19.0,
    until: 21.6,
    text: 'En daar is mense wat leer deur te kyk.',
    delivery: 'Slower than the line before it. Weight on "kyk".',
  },
  {
    at: 23.6,
    until: 28.4,
    text: 'Hy het nie gekies om hier te wees nie. Die veld het hom geroep toe hy nog jonk was.',
    delivery: 'The first mention of him. Do not lift the voice. He is not being introduced — he is being explained.',
  },
  {
    at: 30.2,
    until: 34.6,
    text: 'Later het hy geweet: roeping is nie iets wat jy hoor nie. Dit is iets wat jy word.',
    delivery: 'The colon is a pause. "word" is the quietest word in the line, and the most important.',
  },
  {
    at: 37.2,
    until: 40.0,
    text: 'Die stil mens is nie die swak mens nie.',
    delivery: 'No emphasis anywhere. The flatness is the argument.',
  },
  {
    at: 41.0,
    until: 45.0,
    text: 'Dit is die een wat genoeg gesien het om te weet wanneer woorde ’n vermorsing is.',
    delivery: 'Let the branch crack at 41.8 cut across this. Do not react to it. Keep going.',
  },
  {
    at: 46.2,
    until: 49.4,
    text: 'Die kudu weet wie hy is. Die water weet wie hy is.',
    delivery: 'Two sentences, identical rhythm. Liturgical. Do not vary them.',
  },
  {
    at: 50.0,
    until: 53.4,
    text: 'Hy staan waar die lig begin en die donker eindig. Nie vir roem nie. Omdat iemand moet staan.',
    delivery: 'Last words before the silence. "Omdat iemand moet staan" is spoken almost under the breath.',
  },
  {
    at: 56.0,
    until: 59.2,
    text: 'Die bosveld het altyd wagters gehad. Net nie altyd name nie.',
    delivery:
      'This lands into the silence, over the final wide. Quieter than everything before it. Then nothing.',
  },
];

/** Seconds of held silence — where the film says nothing on purpose. */
export const SILENCES: { from: number; to: number; why: string }[] = [
  { from: 0.0, to: 2.0, why: 'Ground the viewer in earth before any voice exists.' },
  { from: 4.6, to: 7.2, why: 'Let "vergeet niks" sit.' },
  { from: 13.2, to: 15.4, why: 'The tree needs the room.' },
  { from: 21.6, to: 23.6, why: 'The turn from the general to him.' },
  { from: 34.6, to: 37.2, why: 'The kudu is watching. Nobody talks over that.' },
  { from: 45.0, to: 46.2, why: 'After the crack.' },
  { from: 53.4, to: 56.0, why: 'The eyes. The hardest silence in the film. Do not shorten it.' },
  { from: 59.2, to: 60.0, why: 'Presence. Not noise, not fear.' },
];
