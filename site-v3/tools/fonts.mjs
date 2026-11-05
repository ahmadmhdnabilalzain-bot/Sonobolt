// Subsets the brand fonts into assets/fonts. Run once from site-v3.
import fs from 'node:fs';
import subsetFont from 'subset-font';
const kit = '../docs/brand/kit/fonts/';
const latin = Array.from({ length: 95 }, (_, i) => String.fromCharCode(32 + i)).join('') + '’‘“”–·×©…•≈';
const grotesk = await subsetFont(fs.readFileSync(kit + 'HostGrotesk-Variable.ttf'), latin, { targetFormat: 'woff2', variationAxes: { wght: { min: 400, max: 600 } } });
fs.writeFileSync('assets/fonts/host-grotesk.woff2', grotesk);
const mono = await subsetFont(fs.readFileSync(kit + 'MartianMono-Variable.ttf'), '0123456789:.,·–-% BPMEnergyAEDLockedpartofhminABCD', { targetFormat: 'woff2', variationAxes: { wght: 400, wdth: 100 } });
fs.writeFileSync('assets/fonts/martian-mono.woff2', mono);
console.log('grotesk', grotesk.length, 'mono', mono.length);
