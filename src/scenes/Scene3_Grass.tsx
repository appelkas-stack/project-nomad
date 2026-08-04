// Scene 3 — 00:14–00:20 — Wind cutting through dead winter grass
import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { PALETTE } from '../palette';
import { GrainOverlay } from '../components/GrainOverlay';

const BLADES = Array.from({ length: 120 }, (_, i) => ({
  x: (i / 120) * 1980 - 30,
  y: 680 + ((i * 37) % 120),
  h: 180 + ((i * 53) % 200),
  phase: (i * 0.42) % (Math.PI * 2),
  thick: 1.2 + (i % 5) * 0.4,
  color: [PALETTE.deadGrass, PALETTE.ochre, PALETTE.smokeBrown, PALETTE.dustWhite][i % 4],
}));

export const Scene3Grass: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const fadeIn = interpolate(frame, [0, fps * 0.5], [0, 1], { extrapolateRight: 'clamp' });
  const fadeOut = interpolate(frame, [fps * 5, fps * 6], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const windPhase = frame / (fps * 0.9);

  const bend = (phase: number) => Math.sin(windPhase + phase) * 28 + Math.sin(windPhase * 1.7 + phase) * 12;

  const blade = (x: number, yBase: number, height: number, phase: number, thickness: number, color: string, key: string) => {
    const b = bend(phase);
    return (
      <path
        key={key}
        d={`M ${x},${yBase} Q ${x + b * 0.4},${yBase - height * 0.5} ${x + b},${yBase - height}`}
        fill="none"
        stroke={color}
        strokeWidth={thickness}
        strokeLinecap="round"
        opacity="0.85"
      />
    );
  };

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative', opacity: fadeIn * fadeOut, background: PALETTE.nearBlack, overflow: 'hidden' }}>
      <svg viewBox="0 0 1920 1080" style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }} preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="sky3" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={PALETTE.duskBlue} stopOpacity="0.9" />
            <stop offset="60%" stopColor={PALETTE.paleSky} stopOpacity="0.4" />
            <stop offset="100%" stopColor={PALETTE.rawUmber} stopOpacity="0.8" />
          </linearGradient>
          <radialGradient id="vig3" cx="50%" cy="50%" r="65%">
            <stop offset="0%" stopColor={PALETTE.nearBlack} stopOpacity="0" />
            <stop offset="100%" stopColor={PALETTE.nearBlack} stopOpacity="0.75" />
          </radialGradient>
        </defs>

        <rect width="1920" height="1080" fill={PALETTE.nearBlack} />
        <rect width="1920" height="1080" fill="url(#sky3)" />
        <rect x="0" y="680" width="1920" height="400" fill={PALETTE.rawUmber} opacity="0.4" />
        <rect x="0" y="780" width="1920" height="300" fill={PALETTE.nearBlack} opacity="0.6" />

        {BLADES.slice(0, 60).map((b, i) => blade(b.x, b.y - 30, b.h * 0.65, b.phase + 1, b.thick * 0.7, PALETTE.smokeBrown, `back-${i}`))}
        {BLADES.map((b, i) => blade(b.x, b.y, b.h, b.phase, b.thick, b.color, `front-${i}`))}

        {BLADES.filter((_, i) => i % 4 === 0).map((b, i) => (
          <circle key={`tip-${i}`} cx={b.x + bend(b.phase)} cy={b.y - b.h} r="1.8" fill={PALETTE.moonSilver} opacity="0.5" />
        ))}

        <rect width="1920" height="1080" fill="url(#vig3)" />
      </svg>
      <GrainOverlay opacity={0.2} />
    </div>
  );
};
