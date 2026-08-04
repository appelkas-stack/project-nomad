// Procedural bosveld soundscape synthesis for "Die Stil Wagter".
// Writes 48kHz mono 16-bit WAV stems to public/audio/.
// Run: node scripts/generate-audio.mjs

import { writeFileSync, mkdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const SR = 48000;
const DURATION = 60;
const N = SR * DURATION;
const OUT_DIR = join(dirname(fileURLToPath(import.meta.url)), '..', 'public', 'audio');

// Deterministic PRNG so every render produces identical stems.
function makeRng(seed) {
  let s = seed >>> 0;
  return () => {
    s ^= s << 13; s >>>= 0;
    s ^= s >> 17;
    s ^= s << 5; s >>>= 0;
    return s / 4294967296;
  };
}

function writeWav(path, samples) {
  const dataBytes = samples.length * 2;
  const buf = Buffer.alloc(44 + dataBytes);
  buf.write('RIFF', 0);
  buf.writeUInt32LE(36 + dataBytes, 4);
  buf.write('WAVE', 8);
  buf.write('fmt ', 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20);
  buf.writeUInt16LE(1, 22);
  buf.writeUInt32LE(SR, 24);
  buf.writeUInt32LE(SR * 2, 28);
  buf.writeUInt16LE(2, 32);
  buf.writeUInt16LE(16, 34);
  buf.write('data', 36);
  for (let i = 0; i < samples.length; i++) {
    const v = Math.max(-1, Math.min(1, samples[i]));
    buf.writeInt16LE(Math.round(v * 32767), 44 + i * 2);
  }
  writeFileSync(path, buf);
  const kb = (buf.length / 1024).toFixed(0);
  console.log(`  ${path.split('/').pop().padEnd(26)} ${kb} KB`);
}

// One-pole lowpass. cutoff in Hz.
function lowpass(input, cutoff) {
  const out = new Float32Array(input.length);
  const dt = 1 / SR;
  const rc = 1 / (2 * Math.PI * cutoff);
  const a = dt / (rc + dt);
  let prev = 0;
  for (let i = 0; i < input.length; i++) {
    prev = prev + a * (input[i] - prev);
    out[i] = prev;
  }
  return out;
}

function highpass(input, cutoff) {
  const out = new Float32Array(input.length);
  const dt = 1 / SR;
  const rc = 1 / (2 * Math.PI * cutoff);
  const a = rc / (rc + dt);
  let prevIn = 0;
  let prevOut = 0;
  for (let i = 0; i < input.length; i++) {
    prevOut = a * (prevOut + input[i] - prevIn);
    prevIn = input[i];
    out[i] = prevOut;
  }
  return out;
}

// ---------------------------------------------------------------- DRONE
// Low sustained tone. The spine under the whole minute. Grows 5% -> 40%.
function buildDrone() {
  const rng = makeRng(0x5741475445);
  const out = new Float32Array(N);
  const root = 43.65; // F1 — deep, close to a bowed double bass
  const partials = [
    { mult: 1.0, amp: 1.0, detune: 0.0 },
    { mult: 1.005, amp: 0.6, detune: 0.3 },
    { mult: 2.0, amp: 0.28, detune: 0.1 },
    { mult: 2.99, amp: 0.14, detune: 0.2 },
    { mult: 4.02, amp: 0.07, detune: 0.4 },
    { mult: 5.98, amp: 0.035, detune: 0.15 },
  ];
  const phases = partials.map(() => rng() * Math.PI * 2);

  for (let i = 0; i < N; i++) {
    const t = i / SR;
    // Very slow breathing of the drone body
    const wobble = 1 + Math.sin(2 * Math.PI * 0.07 * t) * 0.012 + Math.sin(2 * Math.PI * 0.019 * t) * 0.008;
    let s = 0;
    for (let p = 0; p < partials.length; p++) {
      const { mult, amp, detune } = partials[p];
      const f = root * mult * wobble + detune;
      s += Math.sin(2 * Math.PI * f * t + phases[p]) * amp;
    }
    s /= 2.1;

    // Envelope: 0.05 at t=0, rising to 0.40 by t=45, holding, gentle release
    let env;
    if (t < 45) env = 0.05 + (0.40 - 0.05) * Math.pow(t / 45, 1.35);
    else if (t < 55) env = 0.40;
    else env = 0.40 * (1 - (t - 55) / 5) + 0.06;

    out[i] = s * env;
  }
  return lowpass(out, 320);
}

// ---------------------------------------------------------------- WIND
// Filtered noise through dry grass. Gusts in slow rolling waves.
function buildWind() {
  const rng = makeRng(0x57494e44);
  const noise = new Float32Array(N);
  for (let i = 0; i < N; i++) noise[i] = rng() * 2 - 1;

  const body = lowpass(noise, 900);
  const hiss = highpass(lowpass(noise, 5200), 1800);
  const out = new Float32Array(N);

  for (let i = 0; i < N; i++) {
    const t = i / SR;
    // Layered gust envelope — never fully still, never steady
    const gust =
      0.55 +
      Math.sin(2 * Math.PI * 0.055 * t) * 0.22 +
      Math.sin(2 * Math.PI * 0.13 * t + 1.1) * 0.14 +
      Math.sin(2 * Math.PI * 0.31 * t + 2.3) * 0.07;

    // Scene weighting: grass scene (14-20s) and final wide (55-60s) push wind forward.
    let scene = 0.5;
    if (t >= 6 && t < 14) scene = 0.72;
    if (t >= 14 && t < 20) scene = 1.0;
    if (t >= 20 && t < 27) scene = 0.62;
    if (t >= 27 && t < 36) scene = 0.34;
    if (t >= 36 && t < 45) scene = 0.4;
    if (t >= 45 && t < 51) scene = 0.24;
    if (t >= 51 && t < 55) scene = 0.05; // eyes — near silence
    if (t >= 55) scene = 0.66;

    const fadeIn = Math.min(1, t / 1.5);
    const fadeOut = t > 58.5 ? Math.max(0, 1 - (t - 58.5) / 1.5) : 1;

    out[i] = (body[i] * 0.75 + hiss[i] * 0.42 * gust) * gust * scene * 0.30 * fadeIn * fadeOut;
  }
  return out;
}

// ---------------------------------------------------------------- INSECTS
// Cricket/cicada bed. Present by day, silenced as the Watcher nears.
function buildInsects() {
  const rng = makeRng(0x494e5345);
  const out = new Float32Array(N);

  // Each cricket: a chirp train at its own rate and carrier frequency.
  const crickets = Array.from({ length: 14 }, () => ({
    carrier: 3400 + rng() * 2600,
    rate: 2.4 + rng() * 3.2,
    offset: rng(),
    pan: 0.35 + rng() * 0.65,
    pulseLen: 0.018 + rng() * 0.022,
  }));

  for (let i = 0; i < N; i++) {
    const t = i / SR;

    // Scene gate — insects go quiet when tension rises. This is the tell.
    let gate = 0;
    if (t >= 1.2 && t < 6) gate = (t - 1.2) / 4.8 * 0.5;      // first cricket alone
    else if (t >= 6 && t < 14) gate = 0.55;
    else if (t >= 14 && t < 20) gate = 0.85;                   // fullest
    else if (t >= 20 && t < 27) gate = 0.7;
    else if (t >= 27 && t < 31) gate = 0.5;
    else if (t >= 31 && t < 36) gate = Math.max(0, 0.5 * (1 - (t - 31) / 5)); // kudu: they stop
    else if (t >= 36 && t < 45) gate = 0.06;                   // the Watcher: almost nothing
    else if (t >= 45 && t < 51) gate = 0.14;
    else if (t >= 51 && t < 55) gate = 0;                      // eyes: absolute
    else if (t >= 55) gate = 0.22;

    if (gate <= 0) continue;

    let s = 0;
    for (const c of crickets) {
      const cyc = (t * c.rate + c.offset) % 1;
      if (cyc < c.pulseLen * c.rate) {
        const inPulse = cyc / (c.pulseLen * c.rate);
        const env = Math.sin(Math.PI * inPulse) ** 2;
        s += Math.sin(2 * Math.PI * c.carrier * t) * env * c.pan;
      }
    }
    out[i] = s * gate * 0.045;
  }
  return highpass(out, 2200);
}

// ---------------------------------------------------------------- BIRDS
// Two calls only. A korhaan at 8s. A nightjar/bushbaby cry at 48s. Nothing else.
function buildBirds() {
  const out = new Float32Array(N);

  // Korhaan — harsh, rasping, three descending barks at t=8
  const korhaanAt = 8.0;
  for (let k = 0; k < 3; k++) {
    const start = korhaanAt + k * 0.34;
    const len = 0.20;
    const f0 = 780 - k * 60;
    for (let i = Math.floor(start * SR); i < Math.floor((start + len) * SR) && i < N; i++) {
      const lt = (i - start * SR) / SR;
      const p = lt / len;
      const env = Math.sin(Math.PI * p) ** 1.6;
      const f = f0 * (1 - p * 0.25);
      // Rasp: square-ish with harmonic grit
      const s =
        Math.sign(Math.sin(2 * Math.PI * f * lt)) * 0.35 +
        Math.sin(2 * Math.PI * f * 2 * lt) * 0.25 +
        Math.sin(2 * Math.PI * f * 3.1 * lt) * 0.12;
      out[i] += s * env * 0.16 * (1 - k * 0.18);
    }
  }

  // Bushbaby / nightjar — a single rising-falling cry, far off, at t=48
  const cryAt = 48.0;
  const cryLen = 0.9;
  for (let i = Math.floor(cryAt * SR); i < Math.floor((cryAt + cryLen) * SR) && i < N; i++) {
    const lt = (i - cryAt * SR) / SR;
    const p = lt / cryLen;
    const env = Math.sin(Math.PI * p) ** 2;
    const f = 620 + Math.sin(Math.PI * p) * 340;
    const s = Math.sin(2 * Math.PI * f * lt) * 0.7 + Math.sin(2 * Math.PI * f * 2 * lt) * 0.2;
    out[i] += s * env * 0.075;
  }

  return lowpass(out, 4200);
}

// ---------------------------------------------------------------- BREATH
// Kudu exhale (27-36s) and the Watcher's own breathing (36-45s).
function buildBreath() {
  const rng = makeRng(0x42524541);
  const noise = new Float32Array(N);
  for (let i = 0; i < N; i++) noise[i] = rng() * 2 - 1;
  const shaped = lowpass(highpass(noise, 260), 1500);
  const out = new Float32Array(N);

  // Kudu: slow heavy exhale every 2.5s, cold-air mist
  for (let i = 0; i < N; i++) {
    const t = i / SR;
    if (t >= 27.5 && t < 36) {
      const cyc = (t - 27.5) % 2.5;
      if (cyc < 0.85) {
        const p = cyc / 0.85;
        const env = Math.sin(Math.PI * p) ** 1.8;
        out[i] += shaped[i] * env * 0.10;
      }
    }
    // Watcher: measured, controlled, ~4.4s cycle. Audible but never dramatic.
    if (t >= 36.5 && t < 45) {
      const cyc = (t - 36.5) % 4.4;
      if (cyc < 1.5) {
        const p = cyc / 1.5;
        out[i] += shaped[i] * Math.sin(Math.PI * p) ** 2 * 0.075;       // inhale
      } else if (cyc >= 1.9 && cyc < 3.6) {
        const p = (cyc - 1.9) / 1.7;
        out[i] += shaped[i] * Math.sin(Math.PI * p) ** 1.5 * 0.055;     // exhale
      }
    }
    // One last breath under the final wide
    if (t >= 55.5 && t < 58) {
      const p = (t - 55.5) / 2.5;
      out[i] += shaped[i] * Math.sin(Math.PI * p) ** 2 * 0.035;
    }
  }
  return out;
}

// ---------------------------------------------------------------- EARTH
// Dust, a stick cracking, a ripple on black water. Sparse, physical.
function buildEarth() {
  const rng = makeRng(0x44555354);
  const noise = new Float32Array(N);
  for (let i = 0; i < N; i++) noise[i] = rng() * 2 - 1;
  const out = new Float32Array(N);

  // Footfall impressions in dust under the tracking shot (20-27s)
  for (let step = 0; step < 7; step++) {
    const at = 20.6 + step * 0.92;
    const len = 0.16;
    for (let i = Math.floor(at * SR); i < Math.floor((at + len) * SR) && i < N; i++) {
      const lt = (i - at * SR) / SR;
      const env = Math.exp(-lt * 26);
      const thud = Math.sin(2 * Math.PI * 68 * lt) * 0.5;
      out[i] += (thud + noise[i] * 0.5) * env * 0.085;
    }
  }

  // Branch crack near the Watcher — the only sharp sound in the film (41.8s)
  const crackAt = 41.8;
  for (let i = Math.floor(crackAt * SR); i < Math.floor((crackAt + 0.32) * SR) && i < N; i++) {
    const lt = (i - crackAt * SR) / SR;
    const env = Math.exp(-lt * 34);
    const body = Math.sin(2 * Math.PI * 210 * lt) * 0.4 + Math.sin(2 * Math.PI * 430 * lt) * 0.2;
    out[i] += (body + noise[i] * 0.85) * env * 0.13;
  }

  // Water — a single ripple spreading (46.5s), then stillness
  const rippleAt = 46.5;
  for (let i = Math.floor(rippleAt * SR); i < Math.floor((rippleAt + 2.4) * SR) && i < N; i++) {
    const lt = (i - rippleAt * SR) / SR;
    const env = Math.exp(-lt * 1.9);
    const f = 340 - lt * 90;
    out[i] += (Math.sin(2 * Math.PI * f * lt) * 0.35 + noise[i] * 0.3) * env * 0.055;
  }

  // Deep sub pulse under the footprints — the heartbeat of the veld
  for (let i = 0; i < N; i++) {
    const t = i / SR;
    if (t >= 22 && t < 36) {
      const cyc = (t - 22) % 1.45;
      const env = Math.exp(-cyc * 5.5);
      const ramp = Math.min(1, (t - 22) / 6);
      out[i] += Math.sin(2 * Math.PI * 41 * t) * env * 0.10 * ramp;
    }
  }

  return lowpass(out, 6000);
}

// ---------------------------------------------------------------- STRING
// A single cello phrase. Eight notes. Enters at 45s. Never repeats.
function buildString() {
  const out = new Float32Array(N);
  // D minor, low register — a question, not an answer
  const phrase = [
    { f: 146.83, at: 45.0, len: 2.4 },  // D3
    { f: 174.61, at: 47.0, len: 1.8 },  // F3
    { f: 164.81, at: 48.6, len: 2.2 },  // E3
    { f: 146.83, at: 50.6, len: 2.6 },  // D3
    { f: 110.00, at: 53.0, len: 3.0 },  // A2
    { f: 130.81, at: 55.4, len: 2.2 },  // C3
    { f: 146.83, at: 57.0, len: 2.6 },  // D3
    { f: 73.42,  at: 57.4, len: 2.6 },  // D2 — the floor drops out under it
  ];

  for (const note of phrase) {
    const startI = Math.floor(note.at * SR);
    const endI = Math.min(N, Math.floor((note.at + note.len) * SR));
    for (let i = startI; i < endI; i++) {
      const lt = (i - startI) / SR;
      const p = lt / note.len;
      // Bowed envelope — slow attack, long tail
      const env = Math.min(1, lt / 0.45) * Math.pow(1 - p, 1.6);
      // Slight bow pressure vibrato, late-entering
      const vib = 1 + Math.sin(2 * Math.PI * 4.6 * lt) * 0.0035 * Math.min(1, lt / 0.9);
      const f = note.f * vib;
      const s =
        Math.sin(2 * Math.PI * f * lt) * 1.0 +
        Math.sin(2 * Math.PI * f * 2 * lt) * 0.42 +
        Math.sin(2 * Math.PI * f * 3 * lt) * 0.22 +
        Math.sin(2 * Math.PI * f * 4 * lt) * 0.11 +
        Math.sin(2 * Math.PI * f * 5 * lt) * 0.05;
      out[i] += (s / 1.8) * env * 0.14;
    }
  }
  return lowpass(out, 2600);
}

// ---------------------------------------------------------------- RUN
mkdirSync(OUT_DIR, { recursive: true });
console.log('Synthesising bosveld soundscape — 48kHz mono, 60s stems:\n');

writeWav(join(OUT_DIR, 'drone.wav'), buildDrone());
writeWav(join(OUT_DIR, 'wind.wav'), buildWind());
writeWav(join(OUT_DIR, 'insects.wav'), buildInsects());
writeWav(join(OUT_DIR, 'birds.wav'), buildBirds());
writeWav(join(OUT_DIR, 'breath.wav'), buildBreath());
writeWav(join(OUT_DIR, 'earth.wav'), buildEarth());
writeWav(join(OUT_DIR, 'string.wav'), buildString());

console.log('\nDone. 7 stems written to public/audio/');
