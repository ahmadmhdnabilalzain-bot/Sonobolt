// Delivery pass for Instagram, run by `npm run render` after Remotion:
// - video: Remotion's JPEG frames come out full-range (yuvj420p); convert to limited-range BT.709 yuv420p,
//   the range phones and Instagram expect, so the blacks stay black.
// - audio: the bed and effects together peak above 0 dBFS; take 1.5 dB off and limit, so nothing clips.
// Usage: node tools/finish.mjs <in.mp4> <out.mp4>. Needs a full FFmpeg on PATH or in $FFMPEG.
import { execFileSync } from 'node:child_process';

const [input, output] = process.argv.slice(2);
if (!input || !output) throw new Error('Usage: node tools/finish.mjs <in.mp4> <out.mp4>');
const ffmpeg = process.env.FFMPEG || 'ffmpeg';
execFileSync(ffmpeg, [
  '-v', 'error', '-y', '-i', input,
  '-vf', 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
  '-c:v', 'libx264', '-preset', 'slow', '-crf', '12', '-profile:v', 'high', '-level', '4.2',
  '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
  '-af', 'volume=-1.5dB,alimiter=limit=0.82:attack=2:release=40:level=disabled',
  '-c:a', 'aac', '-b:a', '320k', '-ar', '48000',
  '-movflags', '+faststart', output,
], { stdio: 'inherit' });
