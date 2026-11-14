import { Composition } from "remotion";
import "./brand";
import { Reel } from "./Reel";
import { DURATION_B, ReelB } from "./b/Reel";
import { DURATION_C, ReelC } from "./c/Reel";
import { BEAT, TOTAL_BEATS } from "./timing";

const FPS = 30; // Instagram delivery rate (owner, 14 Nov 2026: 30 fps only)
const SIZE = { width: 1080, height: 1920, fps: FPS };

// A: the first cut. B and C: two different directions in the same identity (owner, 14 Nov 2026).
export const RemotionRoot: React.FC = () => (
  <>
    <Composition
      id="SonoboltLaunch"
      component={Reel}
      {...SIZE}
      durationInFrames={Math.round(TOTAL_BEATS * BEAT * FPS)}
    />
    <Composition
      id="SonoboltLaunchB"
      component={ReelB}
      {...SIZE}
      durationInFrames={DURATION_B}
    />
    <Composition
      id="SonoboltLaunchC"
      component={ReelC}
      {...SIZE}
      durationInFrames={DURATION_C}
    />
  </>
);
