import React from 'react';
import { Audio, staticFile, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';

// Drop a recorded voice track at public/audio/narration.wav (or .mp3) and set
// `enabled`. Timing is in src/narration/script.ts — record to that sheet and the
// track lines up without editing. Absent the file, the film plays as designed:
// image and soundscape only.

export const Narration: React.FC<{ enabled?: boolean; src?: string }> = ({
  enabled = false,
  src = 'audio/narration.wav',
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!enabled) return null;

  // Ride the voice down under the hard silence at 55s so it never fights the cut.
  const volume = interpolate(
    frame,
    [0, fps * 0.5, fps * 54.6, fps * 55.2, fps * 55.9, fps * 59.4, fps * 60],
    [0, 1, 1, 0, 0, 1, 0],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }
  );

  return <Audio src={staticFile(src)} volume={volume} />;
};
