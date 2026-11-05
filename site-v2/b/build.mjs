// `node build.mjs` writes dist/. `node build.mjs --serve [port]` also serves it and rebuilds on request.
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { fileURLToPath } from 'node:url';
import { build } from 'esbuild';

const here = path.dirname(fileURLToPath(import.meta.url));
const kit = path.join(here, '..', '..', 'docs', 'brand', 'kit');
const dist = path.join(here, 'dist');

async function make() {
  fs.rmSync(dist, { recursive: true, force: true });
  fs.mkdirSync(path.join(dist, 'assets'), { recursive: true });
  await build({
    entryPoints: [path.join(here, 'src/main.js')],
    outdir: dist,
    bundle: true,
    splitting: true, // engine.js is a lazy chunk: the poster and the type do not wait for it
    format: 'esm',
    minify: true,
    chunkNames: '[name]',
    target: 'es2020',
    logLevel: 'warning',
  });
  fs.copyFileSync(path.join(here, 'index.html'), path.join(dist, 'index.html'));
  fs.copyFileSync(path.join(here, 'src/site.css'), path.join(dist, 'site.css'));
  fs.cpSync(path.join(here, 'public'), dist, { recursive: true });
  for (const f of ['logo/svg/sonobolt-wordmark-on-dark.svg', 'app/web/favicon.svg', 'app/web/apple-touch-icon-180.png', 'social/open-graph-1200x630.png'])
    fs.copyFileSync(path.join(kit, f), path.join(dist, 'assets', path.basename(f)));
}

await make();

if (process.argv.includes('--serve')) {
  const port = Number(process.argv[process.argv.indexOf('--serve') + 1]) || 4180;
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png', '.webp': 'image/webp', '.woff2': 'font/woff2', '.txt': 'text/plain' };
  http.createServer(async (req, res) => {
    let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    if (p.endsWith('/')) p += 'index.html';
    if (p === '/index.html') await make(); // edit, reload
    const file = path.join(dist, path.normalize(p));
    if (!file.startsWith(dist) || !fs.existsSync(file)) { res.writeHead(404); return res.end('Not found'); }
    res.writeHead(200, { 'content-type': types[path.extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' });
    fs.createReadStream(file).pipe(res);
  }).listen(port, () => console.log(`http://localhost:${port}/`));
}
