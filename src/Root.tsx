import React from 'react';
import { Composition } from 'remotion';
import { StilWagter } from './StilWagter';
import { DURATION_FRAMES, FPS } from './palette';

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="StilWagter"
        component={StilWagter}
        durationInFrames={DURATION_FRAMES}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{ narrationEnabled: false }}
      />
      <Composition
        id="StilWagter-Narrated"
        component={StilWagter}
        durationInFrames={DURATION_FRAMES}
        fps={FPS}
        width={1920}
        height={1080}
        defaultProps={{ narrationEnabled: true }}
      />
    </>
  );
};
