/** The assembled site, built from temporary posts. */
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { tmp, pair } from './helpers.mjs';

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
  assert.match(site.read('en/blog.html'), /<html lang="en"/);
  assert.doesNotMatch(site.read('sitemap.xml'), /\/blog/);
  for (const name of ['index.html', '404.html', 'data/models.json', '_c/consent.js', 'robots.txt', 'llms.txt']) assert.ok(site.has(name), name);
  for (const name of ['blog/src', 'blog/package.json', 'blog/node_modules', 'data/litellm-raw.json', 'data/models-manual.json', '.github', '.git']) assert.ok(!site.has(name), name);
});

test('a published post: pages, sources, catalog models, structured data and feeds', () => {
  const content = tmp();
  pair(content, 'real-news', { models: [priced.id, 'gone-model'] });
  const site = build(content);
  assert.match(site.read('index.html'), BLOG_LINK);
  for (const [name, lang] of [['blog/real-news.html', 'pl'], ['en/blog/real-news.html', 'en']]) {
    const html = site.read(name);
    assert.match(html, new RegExp(`<html lang="${lang}"`));
    for (const part of ['"@type":"BlogPosting"', 'hreflang="pl"', 'hreflang="en"', 'hreflang="x-default"', 'rel="canonical"', '/_c/consent.js', 'visitor-prefs-styles', 'data-cc="show-preferences"', 'https://example.com/news', `href="/#${priced.id}"`, priced.name, '$', 'gone-model', `og/${lang === 'en' ? 'en/' : ''}blog/real-news.png`])
      assert.ok(html.includes(part), `${name} lacks ${part}`);
    assert.ok(!html.includes('href="/#gone-model"'));
    assert.doesNotMatch(html, /content="noindex/);
  }
  for (const name of ['og/blog/real-news.png', 'og/en/blog/real-news.png']) assert.ok(site.has(name), name);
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
