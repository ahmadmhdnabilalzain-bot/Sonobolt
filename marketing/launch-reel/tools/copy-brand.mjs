// Copies the brand fonts and the site's licensed photos into public/, so the reel has one source for each.
// Called by `npm run assets` (and so by `dev` and `render`). The copies are gitignored.
import { cpSync, mkdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const repo = join(root, '..', '..');
const copies = [
  ['docs/brand/kit/fonts/MartianMono-Variable.ttf', 'fonts/MartianMono-Variable.ttf'],
  ['docs/brand/kit/fonts/HostGrotesk-Variable.ttf', 'fonts/HostGrotesk-Variable.ttf'],
  ...['speakers', 'crowd', 'vinyl', 'console'].map((n) => [`site-v3/assets/photos/${n}-2400.webp`, `photos/${n}.webp`]),
];
for (const [from, to] of copies) {
  mkdirSync(dirname(join(root, 'public', to)), { recursive: true });
  cpSync(join(repo, from), join(root, 'public', to));
}
console.log(`copied ${copies.length} brand files into public/`);
