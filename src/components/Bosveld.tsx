// Shared bosveld silhouette primitives.
// Everything here draws in solid dark against a lit sky — the composition
// language of the whole film. No detail, only shape, weight and negative space.
import React from 'react';
import { PALETTE } from '../palette';

// Deterministic noise so silhouettes are stable across frames.
const rnd = (i: number, salt = 0) => {
  const x = Math.sin(i * 127.1 + salt * 311.7) * 43758.5453;
  return x - Math.floor(x);
};

/**
 * Irregular distant treeline. Builds one continuous path with lumpy canopies
 * and gaps rather than a row of ellipses.
 */
export const Treeline: React.FC<{
  y: number;
  height?: number;
  count?: number;
  salt?: number;
  fill?: string;
  opacity?: number;
  width?: number;
}> = ({ y, height = 70, count = 26, salt = 0, fill = PALETTE.ink, opacity = 1, width = 1920 }) => {
  const step = (width + 80) / count;
  let d = `M -40,${y + height + 260} L -40,${y}`;
  for (let i = 0; i < count; i++) {
    const x0 = -40 + step * i;
    const h = height * (0.4 + rnd(i, salt) * 0.9);
    const lean = (rnd(i, salt + 7) - 0.5) * step * 0.3;
    const cx = x0 + step / 2 + lean;
    // Canopy: flat-topped and wider than tall, the way thorn trees actually sit.
    // Rise, spread across the crown, then fall back to the gap between trees.
    d += ` C ${x0 + step * 0.1},${y - h * 0.55} ${cx - step * 0.42},${y - h} ${cx},${y - h}`;
    d += ` C ${cx + step * 0.42},${y - h} ${x0 + step * 0.9},${y - h * 0.55} ${x0 + step},${y - rnd(i, salt + 3) * height * 0.2}`;
  }
  d += ` L ${width + 40},${y + height + 260} Z`;
  return <path d={d} fill={fill} opacity={opacity} />;
};

/**
 * Field of wind-bent grass. Blades are tapered paths, not strokes, so they
 * read as mass rather than scattered lines.
 */
export const GrassField: React.FC<{
  baseY: number;
  count?: number;
  minH?: number;
  maxH?: number;
  windPhase: number;
  amplitude?: number;
  salt?: number;
  colors?: readonly string[];
  opacity?: number;
  width?: number;
}> = ({
  baseY,
  count = 190,
  minH = 90,
  maxH = 260,
  windPhase,
  amplitude = 26,
  salt = 0,
  colors = [PALETTE.smokeBrown, PALETTE.rawUmber, PALETTE.burntSienna],
  opacity = 1,
  width = 1920,
}) => (
  <g opacity={opacity}>
    {Array.from({ length: count }, (_, i) => {
      const x = -30 + ((width + 60) / count) * i + (rnd(i, salt) - 0.5) * 14;
      const y = baseY + rnd(i, salt + 1) * 46;
      const h = minH + rnd(i, salt + 2) * (maxH - minH);
      const phase = rnd(i, salt + 3) * Math.PI * 2;
      const bend = Math.sin(windPhase + phase) * amplitude + Math.sin(windPhase * 1.7 + phase) * amplitude * 0.4;
      const w = 2.2 + rnd(i, salt + 4) * 2.6;
      const tipX = x + bend;
      const tipY = y - h;
      // Tapered blade: up one side, back down the other
      const d =
        `M ${x - w},${y} ` +
        `Q ${x + bend * 0.35 - w * 0.5},${y - h * 0.55} ${tipX},${tipY} ` +
        `Q ${x + bend * 0.35 + w * 0.5},${y - h * 0.55} ${x + w},${y} Z`;
      return <path key={i} d={d} fill={colors[i % colors.length]} />;
    })}
  </g>
);

/**
 * Big foreground tree in silhouette. Recursive branching keeps it organic
 * instead of a stick figure of straight lines.
 */
export const AcaciaSilhouette: React.FC<{
  x: number;
  groundY: number;
  scale?: number;
  sway?: number;
  salt?: number;
  fill?: string;
}> = ({ x, groundY, scale = 1, sway = 0, salt = 0, fill = PALETTE.ink }) => {
  const branches: React.ReactElement[] = [];
  let key = 0;

  const grow = (bx: number, by: number, angle: number, len: number, w: number, depth: number) => {
    if (depth > 5 || len < 8) return;
    // Wind influence grows toward the tips
    const flex = sway * (6 - depth) * 0.16;
    const a = angle + flex * (Math.PI / 180);
    const ex = bx + Math.cos(a) * len;
    const ey = by + Math.sin(a) * len;
    const w2 = w * 0.62;
    // Tapered limb as a filled quad
    const nx = -Math.sin(a);
    const ny = Math.cos(a);
    branches.push(
      <path
        key={key++}
        d={`M ${bx + nx * w},${by + ny * w} L ${ex + nx * w2},${ey + ny * w2} L ${ex - nx * w2},${ey - ny * w2} L ${bx - nx * w},${by - ny * w} Z`}
        fill={fill}
      />
    );
    const n = depth < 2 ? 3 : 2;
    for (let i = 0; i < n; i++) {
      const r = rnd(key * 3 + i, salt);
      const spread = (0.42 + r * 0.5) * (i % 2 === 0 ? -1 : 1);
      grow(ex, ey, a + spread, len * (0.62 + r * 0.2), w2, depth + 1);
    }
  };

  // Trunk — slightly flared base
  const trunkH = 300 * scale;
  const trunkW = 26 * scale;
  grow(0, 0, -Math.PI / 2, trunkH, trunkW, 0);

  return (
    <g transform={`translate(${x}, ${groundY})`}>
      <path
        d={`M ${-trunkW * 2.1},6 Q ${-trunkW * 1.1},${-trunkH * 0.22} ${-trunkW * 0.85},${-trunkH * 0.5} L ${trunkW * 0.85},${-trunkH * 0.5} Q ${trunkW * 1.1},${-trunkH * 0.22} ${trunkW * 2.1},6 Z`}
        fill={fill}
      />
      {branches}
    </g>
  );
};

/** Soft haze band that lifts the horizon and separates depth planes. */
export const HorizonHaze: React.FC<{ y: number; color?: string; opacity?: number; height?: number }> = ({
  y,
  color = PALETTE.dawnHaze,
  opacity = 0.28,
  height = 190,
}) => {
  const id = `haze-${Math.round(y)}-${Math.round(opacity * 100)}`;
  return (
    <>
      <defs>
        <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0" />
          <stop offset="55%" stopColor={color} stopOpacity={opacity} />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <rect x="0" y={y - height / 2} width="1920" height={height} fill={`url(#${id})`} />
    </>
  );
};

/** Restrained corner vignette. Deliberately weak — the old one ate the frame. */
export const Vignette: React.FC<{ id: string; strength?: number; cx?: string; cy?: string }> = ({
  id,
  strength = 0.5,
  cx = '50%',
  cy = '50%',
}) => (
  <>
    <defs>
      <radialGradient id={id} cx={cx} cy={cy} r="72%">
        <stop offset="45%" stopColor={PALETTE.ink} stopOpacity="0" />
        <stop offset="100%" stopColor={PALETTE.ink} stopOpacity={strength} />
      </radialGradient>
    </defs>
    <rect width="1920" height="1080" fill={`url(#${id})`} />
  </>
);
