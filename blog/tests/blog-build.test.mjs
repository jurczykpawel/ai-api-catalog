/** The assembled site, built from temporary posts. */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { tmp, pair, write, picture } from './helpers.mjs';

const root = fileURLToPath(new URL('../../', import.meta.url));
const catalog = JSON.parse(fs.readFileSync(path.join(root, 'data/models.json'), 'utf8')).models;
const priced = catalog.find((m) => m.providers.some((p) => p.available && p.pricing?.input_per_1m > 0));

function build(content, env = {}) {
  const out = tmp();
  execFileSync('bash', ['scripts/build-site.sh', out], { cwd: root, stdio: 'pipe', env: { ...process.env, BLOG_CONTENT_DIR: content, BLOG_DRAFTS: '', ...env } });
  const read = (name) => fs.readFileSync(path.join(out, name), 'utf8');
  return { out, read, has: (name) => fs.existsSync(path.join(out, name)) };
}
const BLOG_LINK = /href="\/(en\/)?blog"/;

test('with drafts only: no page, no mention, no Blog link, empty lists stay out of search', () => {
  const content = tmp();
  pair(content, 'secret-draft', { draft: true });
  const site = build(content);
  for (const file of fs.readdirSync(site.out, { recursive: true }).map(String).filter((f) => /\.(html|xml|txt)$/.test(f)))
    assert.ok(!site.read(file).includes('secret-draft'), file);
  assert.doesNotMatch(site.read('index.html'), BLOG_LINK);
  for (const name of ['blog.html', 'en/blog.html']) assert.match(site.read(name), /<meta name="robots" content="noindex/);
  for (const rule of ['/blog / 302', '/blog/* / 302', '/en/blog / 302', '/en/blog/* / 302']) assert.ok(site.read('_redirects').split('\n').includes(rule), rule);
  assert.match(site.read('en/blog.html'), /<html lang="en"/);
  assert.doesNotMatch(site.read('sitemap.xml'), /\/blog/);
  for (const name of ['index.html', '404.html', 'data/models.json', '_c/consent.js', 'robots.txt', 'llms.txt']) assert.ok(site.has(name), name);
  for (const name of ['blog/src', 'blog/package.json', 'blog/node_modules', 'data/litellm-raw.json', 'data/models-manual.json', '.github', '.git']) assert.ok(!site.has(name), name);
});

test('a published post: pages, sources, catalog models, structured data and feeds', () => {
  const content = tmp();
  pair(content, 'real-news', { models: [priced.id, 'gone-model'] });
  const site = build(content);
  assert.ok(!site.has('_redirects'));
  assert.match(site.read('index.html'), BLOG_LINK);
  for (const [name, lang] of [['blog/real-news.html', 'pl'], ['en/blog/real-news.html', 'en']]) {
    const html = site.read(name);
    assert.match(html, new RegExp(`<html lang="${lang}"`));
    for (const part of ['"@type":"BlogPosting"', 'hreflang="pl"', 'hreflang="en"', 'hreflang="x-default"', 'rel="canonical"', '/_c/consent.js', 'visitor-prefs-styles', 'data-cc="show-preferences"', 'https://example.com/news', `href="/#${priced.id}"`, priced.name, '$', 'gone-model'])
      assert.ok(html.includes(part), `${name} lacks ${part}`);
    assert.ok(!html.includes('href="/#gone-model"'));
    assert.doesNotMatch(html, /content="noindex/);
  }
  for (const name of ['blog/rss.xml', 'en/blog/rss.xml', 'sitemap.xml', 'llms.txt']) assert.match(site.read(name), /blog\/real-news/);
  assert.match(site.read('robots.txt'), /Sitemap: https:\/\/aiapi\.techskills\.academy\/sitemap\.xml/);
});

test('BLOG_DRAFTS=true shows drafts, marked and not indexed', () => {
  const content = tmp();
  pair(content, 'preview-me', { draft: true });
  const site = build(content, { BLOG_DRAFTS: 'true' });
  assert.match(site.read('index.html'), BLOG_LINK);
  assert.match(site.read('blog/preview-me.html'), /content="noindex/);
  assert.match(site.read('blog.html'), /preview-me/);
});

const meta = (html, property) => new RegExp(`property="${property}" content="([^"]*)"`).exec(html)?.[1];
const local = (url) => url.replace('https://aiapi.techskills.academy/', '');
const jsonLd = (html) => JSON.parse(/<script type="application\/ld\+json">(.*?)<\/script>/.exec(html)[1]);
const pictures = (html) => /<main.*<\/main>/s.exec(html)[0].match(/<img\b[^>]*>/g) ?? [];

test('every post has a picture: the source one with its credit, or one drawn from the post', () => {
  const content = tmp();
  const image = picture(content);
  for (const code of ['pl', 'en']) write(content, code, 'with-source', { date: '2026-12-21', image: image(code) });
  pair(content, 'drawn-model', { models: [priced.id] });
  pair(content, 'drawn-plain', { models: [] });
  pair(content, 'hidden-draft', { draft: true });
  const site = build(content);

  const list = site.read('en/blog.html');
  const shown = pictures(list);
  assert.equal(shown.length, 3);
  for (const img of shown) assert.match(img, /(?=.*\balt\b)(?=.*\bwidth=)(?=.*\bheight=)/);
  assert.match(shown[0], /loading="eager"/);
  assert.match(shown[0], /Screenshot from the announcement/);
  for (const img of shown.slice(1)) assert.match(img, /loading="lazy"/);
  assert.match(list, /type="image\/avif"/);

  for (const [name, label] of [['blog/with-source.html', 'Źródło'], ['en/blog/with-source.html', 'Source']]) {
    const html = site.read(name);
    assert.match(html, new RegExp(`<figcaption[^>]*>${label}: <a href="https://example\\.com/news"[^>]*>Vendor Lab</a>`));
    // 16:9 does not fit a 1200×630 card, so sharing keeps the title card.
    assert.match(meta(html, 'og:image'), /\/og\/(en\/)?blog\/with-source\.png$/);
    assert.ok(site.has(local(jsonLd(html).image)), 'JSON-LD picture');
  }

  const cards = ['drawn-model', 'drawn-plain'].map((slug) => {
    const html = site.read(`en/blog/${slug}.html`);
    assert.doesNotMatch(html, /<figcaption/);
    assert.equal(pictures(html).length, 1);
    const url = meta(html, 'og:image');
    assert.equal(jsonLd(html).image, url);
    const png = fs.readFileSync(path.join(site.out, local(url)));
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [1200, 630]);
    return png;
  });
  assert.ok(!cards[0].equals(cards[1]), 'two posts, two pictures');

  const items = site.read('en/blog/rss.xml').match(/<media:content url="[^"]+" medium="image"\/>/g);
  assert.equal(items.length, 3);
  for (const item of items) assert.ok(site.has(local(/url="([^"]+)"/.exec(item)[1])), item);
  assert.deepEqual(fs.readdirSync(site.out, { recursive: true }).map(String).filter((f) => f.includes('hidden-draft')), []);
});

test('a source picture shaped like a share card is the share image', () => {
  const content = tmp();
  const image = picture(content, 'wide.png', 1200, 630);
  for (const code of ['pl', 'en']) write(content, code, 'wide', { image: image(code) });
  const site = build(content);
  const html = site.read('en/blog/wide.html');
  assert.match(meta(html, 'og:image'), /\/_astro\/.*\.png$/);
  assert.ok(site.has(local(meta(html, 'og:image'))));
  assert.equal(meta(html, 'og:image:alt'), 'Screenshot from the announcement');
});

test('a post written by AI says so under its text; a hand written one does not', () => {
  const content = tmp();
  pair(content, 'by-ai', { ai: true });
  pair(content, 'by-hand');
  const site = build(content);
  for (const [name, line] of [
    ['blog/by-ai.html', 'Wpis przygotowany przez AI na podstawie podanych źródeł. Może zawierać błędy, a aktualne ceny mogą się różnić.'],
    ['en/blog/by-ai.html', 'This post was prepared by AI from the sources listed. It may contain mistakes, and current prices may differ.'],
  ]) {
    assert.ok(site.read(name).includes(line), name);
    assert.ok(!site.read(name.replace('by-ai', 'by-hand')).includes(line), name);
  }
});

test('a post page tells search engines where it sits', () => {
  const content = tmp();
  pair(content, 'crumbs');
  const site = build(content);
  const data = [...site.read('en/blog/crumbs.html').matchAll(/<script type="application\/ld\+json">(.*?)<\/script>/g)].map((m) => JSON.parse(m[1]));
  const list = data.find((d) => d['@type'] === 'BreadcrumbList');
  assert.deepEqual(list.itemListElement.map((i) => [i.position, i.item]), [
    [1, 'https://aiapi.techskills.academy/'],
    [2, 'https://aiapi.techskills.academy/en/blog'],
    [3, 'https://aiapi.techskills.academy/en/blog/crumbs'],
  ]);
});
