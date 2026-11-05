// Bundles src/ to dist/. With --serve PORT, also serves this folder.
import { build } from 'esbuild';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

// Nothing in square brackets ever reaches a visitor: see Before launch in the README.
const brackets = fs.readFileSync('index.html', 'utf8').replace(/<!--[\s\S]*?-->/g, '').match(/\[[A-Z][A-Z :]+\]/g);
if (brackets) throw new Error('placeholder in index.html: ' + brackets.join(' '));

fs.rmSync('dist', { recursive: true, force: true });
await build({
  entryPoints: ['src/main.js'],
  bundle: true,
  splitting: true,
  format: 'esm',
  minify: true,
  outdir: 'dist',
  chunkNames: '[name]-[hash]',
  target: 'es2021',
  legalComments: 'none',
  logLevel: 'info',
});

const i = process.argv.indexOf('--serve');
if (i > 0) {
  const port = +process.argv[i + 1] || 4311;
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.png': 'image/png', '.mp4': 'video/mp4' };
  http.createServer((req, res) => {
    let p = decodeURIComponent(req.url.split('?')[0]);
    if (p.endsWith('/')) p += 'index.html';
    const f = path.join('.', path.normalize(p));
    fs.readFile(f, (e, d) => {
      if (e) { res.writeHead(404); res.end('not found'); return; }
      res.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream', 'cache-control': 'no-store' });
      res.end(d);
    });
  }).listen(port, () => console.log(`http://localhost:${port}/`));
}
