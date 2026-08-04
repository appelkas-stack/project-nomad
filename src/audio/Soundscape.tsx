import React from 'react';
import { Audio, staticFile, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';

// Each stem is already time-shaped by the synthesiser (scene gating, gusts,
// call placement). These envelopes are the final mix pass on top of that —
// they carry the tension arc across the whole minute.

type Envelope = { at: number; vol: number }[];

const at = (frame: number, fps: number, env: Envelope) => {
  const times = env.map((p) => p.at * fps);
  const vols = env.map((p) => p.vol);
  return interpolate(frame, times, vols, { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
};

const MIX: Record<string, Envelope> = {
  // The spine. Never absent. Loudest right before the silence.
  drone: [
    { at: 0, vol: 0.30 },
    { at: 20, vol: 0.55 },
    { at: 36, vol: 0.80 },
    { at: 51, vol: 1.0 },
    { at: 55, vol: 0.85 },
    { at: 58, vol: 0.35 },
    { at: 60, vol: 0.0 },
  ],
  // Wind owns the grass scene, then retreats and returns at dawn.
  wind: [
    { at: 0, vol: 0.45 },
    { at: 8, vol: 0.7 },
    { at: 17, vol: 1.0 },
    { at: 27, vol: 0.55 },
    { at: 45, vol: 0.35 },
    { at: 51, vol: 0.06 },
    { at: 55, vol: 0.75 },
    { at: 59, vol: 0.2 },
    { at: 60, vol: 0.0 },
  ],
  // Insects tell the truth: they stop when something arrives.
  insects: [
    { at: 0, vol: 0.6 },
    { at: 16, vol: 1.0 },
    { at: 29, vol: 0.7 },
    { at: 34, vol: 0.15 },
    { at: 40, vol: 0.05 },
    { at: 51, vol: 0.0 },
    { at: 56, vol: 0.4 },
    { at: 60, vol: 0.0 },
  ],
  birds: [{ at: 0, vol: 0.9 }, { at: 60, vol: 0.9 }],
  breath: [{ at: 0, vol: 1.0 }, { at: 60, vol: 1.0 }],
  earth: [
    { at: 0, vol: 0.8 },
    { at: 22, vol: 1.0 },
    { at: 45, vol: 0.7 },
    { at: 51, vol: 0.5 },
    { at: 60, vol: 0.4 },
  ],
  // The cello enters late and is never allowed to resolve.
  string: [
    { at: 0, vol: 0.0 },
    { at: 44, vol: 0.0 },
    { at: 46, vol: 0.85 },
    { at: 55, vol: 1.0 },
    { at: 58.5, vol: 0.5 },
    { at: 60, vol: 0.0 },
  ],
};

// 00:55.0–00:55.8 — everything drops out before the title. The hard cut to nothing.
const SILENCE_IN = 55.0;
const SILENCE_OUT = 55.8;

const Stem: React.FC<{ name: keyof typeof MIX; gain: number }> = ({ name, gain }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const env = at(frame, fps, MIX[name]);
  // The silence is punched through every layer except the cello tail.
  const duck =
    name === 'string'
      ? 1
      : interpolate(
          frame,
          [SILENCE_IN * fps, (SILENCE_IN + 0.25) * fps, SILENCE_OUT * fps, (SILENCE_OUT + 0.6) * fps],
          [1, 0.04, 0.04, 1],
          { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }
        );

  return <Audio src={staticFile(`audio/${name}.wav`)} volume={env * duck * gain} />;
};

export const Soundscape: React.FC = () => (
  <>
    <Stem name="drone" gain={0.95} />
    <Stem name="wind" gain={0.85} />
    <Stem name="insects" gain={0.7} />
    <Stem name="birds" gain={0.65} />
    <Stem name="breath" gain={0.9} />
    <Stem name="earth" gain={0.8} />
    <Stem name="string" gain={0.75} />
  </>
);
