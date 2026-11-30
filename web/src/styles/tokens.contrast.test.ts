// @vitest-environment node
/// <reference types="node" />
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

const tokens = readFileSync(fileURLToPath(new URL('./tokens.css', import.meta.url)), 'utf8');

type Rgb = [number, number, number];

function token(name: string): string {
  const m = new RegExp(`--${name}:\\s*([^;]+);`).exec(tokens);
  if (!m) throw new Error(`token --${name} missing`);
  return m[1]!.trim();
}

function parse(c: string): { rgb: Rgb; a: number } {
  const hex = /^#([0-9a-f]{6})$/i.exec(c);
  if (hex) {
    const n = parseInt(hex[1]!, 16);
    return { rgb: [(n >> 16) & 255, (n >> 8) & 255, n & 255], a: 1 };
  }
  const rgba = /^rgba?\(([^)]+)\)$/.exec(c);
  if (rgba) {
    const [r, g, b, a = '1'] = rgba[1]!.split(',').map((x) => x.trim());
    return { rgb: [Number(r), Number(g), Number(b)], a: Number(a) };
  }
  throw new Error(`cannot parse ${c}`);
}

const over = (top: string, under: Rgb): Rgb => {
  const { rgb, a } = parse(top);
  return rgb.map((v, i) => v * a + under[i]! * (1 - a)) as Rgb;
};

function luminance([r, g, b]: Rgb): number {
  const ch = (v: number) => {
    const s = v / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b);
}

const ratio = (a: Rgb, b: Rgb) => {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
};

describe('Text contrast on its real surface (WCAG AA 4.5:1)', () => {
  const darkestGround = parse(token('bg-3')).rgb;
  const glass = over(token('glass'), darkestGround);

  it.each(['ink', 'ink-2', 'ink-3', 'ink-4', 'accent', 'accent-strong'])(
    '--%s on glass over the darkest part of the background',
    (name) => {
      expect(ratio(parse(token(name)).rgb, glass)).toBeGreaterThanOrEqual(4.5);
    },
  );

  it('--ink-4 directly on the darkest background (page meta outside cards)', () => {
    expect(ratio(parse(token('ink-4')).rgb, darkestGround)).toBeGreaterThanOrEqual(4.5);
  });

  it.each(['primary-a', 'primary-b'])('button text on both ends of the terracotta gradient (--%s)', (end) => {
    expect(ratio(parse(token('primary-text')).rgb, parse(token(end)).rgb)).toBeGreaterThanOrEqual(4.5);
  });

  it.each([
    ['ok-text', 'ok-weak'],
    ['warn-text', 'warn-weak'],
    ['bad-text', 'bad-weak'],
  ])('status text --%s on --%s', (fg, bg) => {
    expect(ratio(parse(token(fg)).rgb, over(token(bg), glass))).toBeGreaterThanOrEqual(4.5);
  });

  it('cream text on the dark contrast card', () => {
    const card = over(token('dark-card'), darkestGround);
    expect(ratio(parse(token('cream-2')).rgb, card)).toBeGreaterThanOrEqual(4.5);
  });
});
