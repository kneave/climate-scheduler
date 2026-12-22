// Static-server route shim: maps integration URLs used by the built card
// onto the repository frontend directory so the local harness and Playwright
// CI serve the artifacts from one process.
//
// Usage with http-server is not multi-root, so CI and local runs use this
// tiny Node server instead (see playwright.config.mjs webServer command).
import { createServer } from 'node:http';
import { createReadStream, existsSync, statSync } from 'node:fs';
import { extname, join, normalize, resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
// tests/ui/server.mjs -> repo root is two levels up
const root = resolve(__dirname, '..', '..');
const port = Number(process.env.PORT || 8123);

// URL prefix the built card hard-codes -> real files in the repo
const ALIASES = [
  {
    prefix: '/climate_scheduler/static/',
    dir: join(root, 'custom_components', 'climate_scheduler', 'frontend'),
  },
];

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.json': 'application/json',
  '.css': 'text/css',
  '.map': 'application/json',
  '.png': 'image/png',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
};

function resolveFile(urlPath) {
  let pathname;
  try {
    pathname = decodeURIComponent(new URL(urlPath, 'http://x').pathname);
  } catch {
    return null;
  }
  for (const alias of ALIASES) {
    if (pathname.startsWith(alias.prefix)) {
      const rest = pathname.slice(alias.prefix.length);
      const candidate = normalize(join(alias.dir, rest));
      if (candidate.startsWith(alias.dir) && existsSync(candidate) && statSync(candidate).isFile()) {
        return candidate;
      }
      return null;
    }
  }
  const candidate = normalize(join(root, pathname.replace(/^\//, '')));
  if (candidate.startsWith(root) && existsSync(candidate) && statSync(candidate).isFile()) {
    return candidate;
  }
  return null;
}

createServer((req, res) => {
  const file = resolveFile(req.url);
  if (!file) {
    res.writeHead(404, { 'Content-Type': 'text/plain' });
    res.end('Not found: ' + req.url);
    return;
  }
  const type = MIME[extname(file)] || 'application/octet-stream';
  res.writeHead(200, { 'Content-Type': type, 'Cache-Control': 'no-store' });
  createReadStream(file).pipe(res);
}).listen(port, '127.0.0.1', () => {
  console.log(`climate-scheduler test server on http://127.0.0.1:${port}`);
});
