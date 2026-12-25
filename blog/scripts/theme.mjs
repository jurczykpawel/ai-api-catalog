/** Reads the brand from ../theme.css for what cannot use CSS variables: drawn pictures and the favicon. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// The bundled copy (Astro pages) moves import.meta.url, so the working directory (blog/) is tried too.
const root = [fileURLToPath(new URL('../..', import.meta.url)), path.resolve('..')].find((dir) => fs.existsSync(path.join(dir, 'theme.css')));
export const themeCss = fs.readFileSync(path.join(root, 'theme.css'), 'utf8');

/** { 'accent': '#…', … } with var() references followed. */
export function readTheme(css = themeCss) {
  const vars = Object.fromEntries([...css.matchAll(/^\s*--([\w-]+):\s*([^;]+);/gm)].map((m) => [m[1], m[2].trim()]));
  const value = (v) => v.replace(/^var\(--([\w-]+)\)$/, (_, name) => value(vars[name]));
  return Object.fromEntries(Object.entries(vars).map(([name, v]) => [name, value(v)]));
}

export const family = (role) => /"([^"]+)"/.exec(readTheme()[role])[1];

export function fontFile(role) {
  const face = themeCss.split('@font-face').find((block) => block.includes(`font-family: "${family(role)}";`));
  return path.join(root, /url\(\/([^)]+)\)/.exec(face)[1]);
}

export function favicon(theme = readTheme()) {
  const squares = [[6, 6, 0.9], [18, 6, 0.6], [6, 18, 0.6], [18, 18, 0.3]]
    .map(([x, y, a]) => `<rect x="${x}" y="${y}" width="8" height="8" rx="2" fill="${theme['on-accent']}" opacity="${a}"/>`)
    .join('');
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="8" fill="${theme.accent}"/>${squares}</svg>\n`;
}

// node theme.mjs <site directory>: writes favicon.svg there.
if (process.argv[1] === fileURLToPath(import.meta.url)) fs.writeFileSync(path.join(process.argv[2], 'favicon.svg'), favicon());
