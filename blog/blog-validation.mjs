/** Blog rules: every post goes out in Polish and English together, with its sources. Run alone: npm run check:blog. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parse } from 'yaml';

export const locales = ['pl', 'en'];
export const rules = {
  title: [20, 60], // characters
  description: [70, 160],
  minWords: 60, // a short news item runs from about 80
};
export const contentDir = process.env.BLOG_CONTENT_DIR || fileURLToPath(new URL('./src/content/blog/', import.meta.url));

const FRONT = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/;
const fileOf = (code, slug) => `src/content/blog/${code === 'pl' ? '' : `${code}/`}${slug}.md`;
const isDay = (value) => /^\d{4}-\d{2}-\d{2}$/.test(value ?? '') && !Number.isNaN(Date.parse(value));
const isHttps = (url) => typeof url === 'string' && url.startsWith('https://') && URL.canParse(url);

function readPost(file) {
  const [, head, body] = FRONT.exec(fs.readFileSync(file, 'utf8')) ?? [];
  if (head === undefined) return { data: {}, body: '', error: 'no front matter between two `---` lines' };
  try {
    return { data: parse(head) ?? {}, body };
  } catch (error) {
    return { data: {}, body, error: `front matter is not valid YAML: ${error.message.split('\n')[0]}` };
  }
}

/** { slug: { pl?: post, en?: post } } */
export function readPosts(dir) {
  const posts = {};
  for (const code of locales) {
    const folder = code === 'pl' ? dir : path.join(dir, code);
    for (const name of fs.existsSync(folder) ? fs.readdirSync(folder).filter((f) => f.endsWith('.md')) : [])
      (posts[name.slice(0, -3)] ??= {})[code] = readPost(path.join(folder, name));
  }
  return posts;
}

const ready = (post) => post && post.data.draft !== true;
/** Slugs that are out in every language. */
export const publishedSlugs = (dir) => Object.entries(readPosts(dir)).filter(([, by]) => locales.every((code) => ready(by[code]))).map(([slug]) => slug);

function fieldProblems({ data, body }) {
  const out = [];
  for (const field of ['title', 'description']) {
    const length = typeof data[field] === 'string' ? data[field].trim().length : 0;
    const [min, max] = rules[field];
    if (length < min || length > max) out.push(`\`${field}\` has ${length} characters, write ${min}–${max}`);
  }
  if (!isDay(data.date)) out.push('`date`: add the publication day as YYYY-MM-DD');
  if (data.updated !== undefined && !isDay(data.updated)) out.push('`updated` must be YYYY-MM-DD');
  const sources = Array.isArray(data.sources) ? data.sources : [];
  if (!sources.length || !sources.every((s) => s?.name && isHttps(s.url)))
    out.push('`sources`: list at least one page you read, each with `name` and an https `url`');
  if (data.models !== undefined && !(Array.isArray(data.models) && data.models.every((id) => typeof id === 'string')))
    out.push('`models` must be a list of ids from data/models.json (or [])');
  const words = body.replace(/<!--[\s\S]*?-->/g, ' ').replace(/\]\([^)]*\)/g, ']').match(/[\p{L}\p{N}]+/gu)?.length ?? 0;
  if (words < rules.minWords) out.push(`${words} words of text, write at least ${rules.minWords}`);
  return out;
}

function imageProblems({ data }, file, dir) {
  if (data.image === undefined) return [];
  const { file: picture, alt, source } = data.image ?? {};
  const out = [];
  const full = typeof picture === 'string' ? path.resolve(dir, path.dirname(file), picture) : '';
  if (!full.startsWith(path.resolve(dir, 'images') + path.sep) || !/\.(png|jpe?g|webp|avif)$/i.test(full) || !fs.existsSync(full))
    out.push('`image.file`: point at a png, jpg, webp or avif file that exists in src/content/blog/images/');
  if (!alt?.trim?.()) out.push('`image.alt`: describe the picture in the language of this file');
  if (!source?.name?.trim?.()) out.push('`image.source`: add `name` and `url` of the page the picture comes from');
  else if (![data.sources].flat().some((s) => s?.url === source.url))
    out.push('`image.source.url` is not among `sources`; add the page there or use the page the picture comes from');
  return out;
}

const shared = {
  date: (d) => d.date,
  ai: (d) => d.ai === true,
  models: (d) => JSON.stringify(d.models ?? []),
  sources: (d) => JSON.stringify((Array.isArray(d.sources) ? d.sources : []).map((s) => s?.url).sort()),
  // The same file seen from the two folders, and the same page.
  image: (d) => JSON.stringify([d.image?.file?.replace?.(/^(\.\.?\/)+/, ''), d.image?.source?.url]),
};

/** Every problem of the blog in `dir`, one line each, starting with the file to open. */
export function blogProblems(dir) {
  const out = [];
  for (const [slug, by] of Object.entries(readPosts(dir)).sort()) {
    const report = (code, message) => out.push(`${fileOf(code, slug)}: ${message}`);
    if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(slug)) report(by.pl ? 'pl' : 'en', 'the file name is the page address: lowercase letters, digits and hyphens only');
    for (const code of locales) {
      if (!by[code]) report(code, 'missing; every post goes out in Polish and English together');
      else if (by[code].error) report(code, by[code].error);
    }
    if (!locales.every((code) => by[code] && !by[code].error)) continue;
    const waiting = locales.filter((code) => !ready(by[code]));
    if (waiting.length === locales.length) continue; // a draft everywhere is work in progress
    for (const code of waiting) report(code, 'still `draft: true` while the other language is ready; publish both together');
    if (waiting.length) continue;
    for (const code of locales) for (const message of [...fieldProblems(by[code]), ...imageProblems(by[code], path.relative('src/content/blog', fileOf(code, slug)), dir)]) report(code, message);
    for (const [field, pick] of Object.entries(shared))
      if (pick(by.pl.data) !== pick(by.en.data)) report('en', `\`${field}\` differs from the Polish file; make them the same`);
  }
  return out;
}

export const catalogModels = () => JSON.parse(fs.readFileSync(new URL('../data/models.json', import.meta.url), 'utf8')).models;
export const catalogIds = () => new Set(catalogModels().map((m) => m.id));

/** Catalog data changes every night, so a model that left it never stops a build. */
export function blogWarnings(dir, ids = catalogIds()) {
  return Object.entries(readPosts(dir)).flatMap(([slug, by]) =>
    locales.flatMap((code) =>
      [by[code]?.data.models ?? []].flat()
        .filter((id) => !ids.has(id))
        .map((id) => `${fileOf(code, slug)}: model \`${id}\` is not in data/models.json; the page shows its id without a link`),
    ),
  );
}
