// Static server for site-v3 (the concepts reach the fonts one level up). node tools/serve.mjs [port], from site-v3/concepts.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const root = path.resolve('..'), types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.jpg': 'image/jpeg', '.mp4': 'video/mp4', '.png': 'image/png' };
http.createServer((q, s) => { let p = decodeURIComponent(q.url.split('?')[0]); if (p.endsWith('/')) p += 'index.html'; const f = path.join(root, path.normalize(p));
  fs.readFile(f, (e, d) => { if (e) { s.writeHead(404); return s.end(); } s.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream', 'cache-control': 'no-store' }); s.end(d); }); }).listen(+process.argv[2] || 4331);
