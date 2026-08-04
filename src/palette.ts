// Bosveld palette. Values are tuned for silhouette-against-sky composition:
// the sky carries the light, the land and everything on it goes dark.
export const PALETTE = {
  // Darks — land, trees, figures
  ink: '#12100D',
  nearBlack: '#1A1712',
  smokeBrown: '#3E332A',
  rawUmber: '#5A4630',

  // Mids — lit earth, hide, grass
  burntSienna: '#8A5A32',
  ochre: '#C2913F',
  deadGrass: '#D8B863',

  // Sky and light
  duskBlue: '#4A5A6B',
  paleSky: '#9FB0BC',
  dawnHaze: '#C9C3B4',
  moonSilver: '#D6DEE4',
  dustWhite: '#F0E9DA',
  goldHorizon: '#E0913A',

  // Water
  darkWater: '#1C2830',
} as const;

export const FPS = 30;
export const DURATION_FRAMES = 1800;
