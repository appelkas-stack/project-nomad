// Scene 5 — 00:27–00:36 — Kudu bull stopped between thorntrees, watching.
// Drawn as a true silhouette against a lit gap in the bush. Anatomy carried by
// outline only: deep chest, high withers, dipped neck, long legs, spiral horns.
import React from 'react';
import { interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { PALETTE } from '../palette';
import { GrainOverlay } from '../components/GrainOverlay';
import { Treeline, GrassField, HorizonHaze, Vignette } from '../components/Bosveld';

export const Scene5Kudu: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const fadeIn = interpolate(frame, [0, fps * 0.6], [0, 1], { extrapolateRight: 'clamp' });
  const fadeOut = interpolate(frame, [fps * 8, fps * 9], [1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });

  // He does not move. Only the ear, and the breath.
  const earAngle = Math.sin(frame / (fps * 1.15)) * 7 + Math.sin(frame / (fps * 0.37)) * 2.5;
  const cycle = frame % (fps * 2.5);
  const breathOpacity = interpolate(cycle, [0, fps * 0.28, fps * 1.3, fps * 2.5], [0, 0.42, 0.06, 0], {
    extrapolateLeft: 'clamp',
    extrapolateRight: 'clamp',
  });
  const breathDrift = interpolate(cycle, [0, fps * 1.3], [0, 34], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const breathSize = interpolate(cycle, [0, fps * 1.3], [0.8, 2.3], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const windPhase = frame / (fps * 1.6);

  return (
    <div style={{ width: '100%', height: '100%', position: 'relative', opacity: fadeIn * fadeOut, background: PALETTE.ink, overflow: 'hidden' }}>
      <svg viewBox="0 0 1920 1080" style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }} preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="sky5" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={PALETTE.duskBlue} />
            <stop offset="52%" stopColor={PALETTE.paleSky} />
            <stop offset="100%" stopColor={PALETTE.dawnHaze} />
          </linearGradient>
          <radialGradient id="clearing5" cx="50%" cy="62%" r="46%">
            <stop offset="0%" stopColor={PALETTE.dustWhite} stopOpacity="0.5" />
            <stop offset="100%" stopColor={PALETTE.dustWhite} stopOpacity="0" />
          </radialGradient>
        </defs>

        <rect width="1920" height="1080" fill="url(#sky5)" />
        <rect width="1920" height="1080" fill="url(#clearing5)" />

        <Treeline y={690} height={130} count={22} salt={11} fill={PALETTE.smokeBrown} opacity={0.55} />
        <HorizonHaze y={700} opacity={0.4} />
        <Treeline y={770} height={95} count={16} salt={4} fill={PALETTE.ink} opacity={0.9} />

        {/* Flanking thorntrees frame the animal like a doorway */}
        <g fill={PALETTE.ink}>
          <path d="M 210,1080 L 236,420 L 268,420 L 300,1080 Z" />
          <path d="M 252,470 Q 150,400 60,330 L 74,312 Q 176,378 262,442 Z" />
          <path d="M 254,560 Q 360,500 452,430 L 462,450 Q 372,522 262,584 Z" />
          <path d="M 60,330 Q 20,300 -10,258 L 6,244 Q 38,286 76,316 Z" />
          <path d="M 1690,1080 L 1664,400 L 1700,400 L 1740,1080 Z" />
          <path d="M 1678,450 Q 1790,376 1880,300 L 1892,318 Q 1800,398 1690,470 Z" />
          <path d="M 1680,548 Q 1580,486 1490,420 L 1500,400 Q 1594,468 1692,528 Z" />
        </g>

        {/* KUDU — silhouette. Standing square, head up, facing camera-left-of-lens. */}
        <g transform="translate(880, 300) scale(1.02)">
          {/* Breath mist from the nostrils, drifting on cold air */}
          <ellipse
            cx={196 + breathDrift}
            cy={128 - breathDrift * 0.28}
            rx={26 * breathSize}
            ry={13 * breathSize}
            fill={PALETTE.dustWhite}
            opacity={breathOpacity}
          />

          <g fill={PALETTE.ink}>
            {/* Body: deep brisket, high withers, sloping rump */}
            <path
              d="M -8,300 C -16,238 4,196 52,182 C 104,166 176,168 224,182 C 268,196 288,232 286,286
                 C 284,338 268,376 236,392 C 190,414 74,414 34,392 C 2,374 -6,340 -8,300 Z"
            />
            {/* Neck rising from the withers */}
            <path d="M 236,206 C 250,160 262,116 268,72 L 322,66 C 320,120 310,170 296,222 Z" />
            {/* Head — long muzzle, held level */}
            <path
              d="M 268,74 C 264,46 274,26 296,16 C 322,4 352,8 368,26 C 380,40 384,58 380,74
                 C 396,78 410,86 416,98 C 420,108 414,120 402,124 C 388,128 372,124 362,114
                 C 344,120 316,120 296,110 C 276,100 268,88 268,74 Z"
            />
            {/* Horns — two open spirals, the shape that names the animal */}
            <path
              d="M 300,20 C 288,-34 268,-72 274,-118 C 280,-160 314,-182 348,-172 C 380,-162 392,-128 380,-92
                 C 368,-54 344,-30 342,4 L 330,4 C 332,-34 356,-60 366,-96 C 376,-126 366,-152 344,-159
                 C 320,-166 296,-150 292,-118 C 286,-76 304,-38 314,18 Z"
            />
            <path
              d="M 348,24 C 342,-30 330,-70 340,-114 C 350,-154 386,-172 418,-158 C 448,-144 456,-108 440,-74
                 C 424,-38 398,-18 394,16 L 382,14 C 388,-24 414,-46 428,-80 C 442,-110 434,-136 412,-145
                 C 388,-154 364,-136 362,-104 C 358,-62 380,-26 386,26 Z"
            />
            {/* Legs — long, fine, planted */}
            <path d="M 44,392 L 60,392 L 66,556 L 74,608 L 52,610 L 42,556 Z" />
            <path d="M 106,398 L 122,398 L 124,560 L 132,612 L 110,614 L 102,560 Z" />
            <path d="M 202,396 L 218,396 L 222,558 L 230,610 L 208,612 L 200,558 Z" />
            <path d="M 250,388 L 266,388 L 272,552 L 280,604 L 258,606 L 248,552 Z" />
            {/* Tail */}
            <path d="M -8,286 C -34,296 -46,322 -42,350 L -30,350 C -34,326 -24,306 -4,300 Z" />
          </g>

          {/* Ear — the one moving thing in the frame */}
          <g transform={`translate(272,58) rotate(${earAngle})`}>
            <path d="M 0,0 C -22,-14 -46,-16 -60,-6 C -70,2 -66,16 -52,24 C -34,34 -10,30 2,18 Z" fill={PALETTE.ink} />
          </g>
          <g transform={`translate(352,10) rotate(${-earAngle * 0.55})`}>
            <path d="M 0,0 C 18,-18 42,-24 58,-16 C 70,-10 70,4 58,14 C 42,28 16,26 2,14 Z" fill={PALETTE.ink} />
          </g>

          {/* Eye — a bare notch of light in the dark mass. He is looking at you. */}
          <ellipse cx="322" cy="58" rx="7.5" ry="6" fill={PALETTE.dawnHaze} opacity="0.5" />
          <circle cx="320" cy="56" r="2.6" fill={PALETTE.dustWhite} opacity="0.85" />
        </g>

        <GrassField baseY={912} count={150} minH={80} maxH={210} windPhase={windPhase} amplitude={12} salt={5} colors={[PALETTE.ink, PALETTE.smokeBrown]} />
        <Vignette id="vig5" strength={0.6} cy="52%" />
      </svg>
      <GrainOverlay opacity={0.17} />
    </div>
  );
};
