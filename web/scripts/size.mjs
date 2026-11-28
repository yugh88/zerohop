// Prints the gzip size of the built JS/CSS (docs/09: < 200 kB gzip).
import { readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { gzipSync } from 'node:zlib';

const dir = 'dist/assets';
let total = 0;
for (const f of readdirSync(dir)) {
  if (!/\.(js|css)$/.test(f)) continue;
  const gz = gzipSync(readFileSync(join(dir, f))).length;
  total += gz;
  console.log(`${f.padEnd(40)} ${(gz / 1024).toFixed(1)} kB gzip`);
}
console.log(`${'TOTAL'.padEnd(40)} ${(total / 1024).toFixed(1)} kB gzip`);
if (total > 200 * 1024) {
  console.error('Bundle exceeds 200 kB gzip');
  process.exit(1);
}
