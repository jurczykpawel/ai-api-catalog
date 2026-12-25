import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { favicon, fontFile, readTheme, themeCss } from '../scripts/theme.mjs';

const read = (file) => fs.readFileSync(new URL(`../../${file}`, import.meta.url), 'utf8');
const styled = ['index.html', '404.html', 'blog/src/styles/blog.css', 'blog/src/components/Layout.astro', 'blog/src/catalog.ts', 'blog/src/pages/og/[...route].ts', 'blog/scripts/make-art.mjs'];
// Provider colors come from data/providers.json: they are the providers' brands, not ours.
const literal = /#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{3,4})(?![\w-])|%23[0-9a-f]{3,8}|\brgba?\(|\bhsla?\(|(?:color|background)\s*[:=]\s*['"]?(?:white|black)\b|\b(?:Syne|DM Sans|DMSans|JetBrains|Geologica|Source Sans|Source Code|fonts\.googleapis)/gi;

test('colors and fonts of the brand are written only in theme.css', () => {
  for (const file of styled) assert.deepEqual(read(file).match(literal) ?? [], [], file);
});

test('every theme variable a page uses is defined', () => {
  const theme = readTheme();
  for (const file of styled) {
    const own = new Set([...read(file).matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]));
    for (const [, name] of read(file).matchAll(/var\((--[\w-]+)\)/g)) assert.ok(own.has(name) || theme[name.slice(2)], `${file}: ${name}`);
  }
});

test('changing the accent in theme.css changes what is generated from it', () => {
  const changed = themeCss.replace(/--accent:\s*[^;]+;/, '--accent: #ff0080;');
  assert.notEqual(changed, themeCss);
  assert.equal(readTheme(changed).accent, '#ff0080');
  assert.equal(readTheme(changed)['cat-llm'], '#ff0080');
  assert.match(favicon(readTheme(changed)), /#ff0080/);
});

test('the pictures use font files that exist', () => {
  for (const role of ['font-display', 'font-text']) assert.ok(fs.existsSync(fontFile(role)), role);
});
