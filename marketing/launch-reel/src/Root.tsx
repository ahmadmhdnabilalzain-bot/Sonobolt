import { Composition } from 'remotion';
import './brand';
import { Reel } from './Reel';
import { BEAT, TOTAL_BEATS } from './timing';

const FPS = 30; // Instagram delivery rate (owner, 14 Nov 2026: 30 fps only)

export const RemotionRoot: React.FC = () => (
  <Composition id="SonoboltLaunch" component={Reel} width={1080} height={1920} fps={FPS} durationInFrames={Math.round(TOTAL_BEATS * BEAT * FPS)} />
);
