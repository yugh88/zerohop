// @vitest-environment node
/// <reference types="node" />
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const SRC = fileURLToPath(new URL('..', import.meta.url));

// Every stylesheet and component under src/ as text (tests and the token definition excluded).
function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    return statSync(p).isDirectory() ? walk(p) : [p];
  });
}
const files = Object.fromEntries(
  walk(SRC)
    .filter((p) => /\.(css|ts|tsx)$/.test(p) && !/\.test\.tsx?$/.test(p) && !p.endsWith('tokens.css'))
    .map((p) => [relative(SRC, p), readFileSync(p, 'utf8')]),
);

describe('Instrument Serif italic', () => {
  it('is used in at most two places (Get help subtitle, self-resolved success line)', () => {
    const uses = Object.entries(files).flatMap(([path, text]) =>
      [...text.matchAll(/var\(--font-accent\)|['"]Instrument Serif['"]/g)].map(() => path),
    );
    expect(Object.keys(files).length).toBeGreaterThan(20); // the glob really saw the source tree
    expect(uses.length, `uses: ${uses.join(', ')}`).toBeLessThanOrEqual(2);
  });
});
