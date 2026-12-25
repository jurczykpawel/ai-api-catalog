import { test } from 'node:test';
import assert from 'node:assert/strict';
import { blogProblems, blogWarnings } from '../blog-validation.mjs';
import { tmp, write, pair, picture } from './helpers.mjs';

const problems = (setup) => {
  const dir = tmp();
  setup(dir);
  return blogProblems(dir).join('\n');
};

test('a complete pair passes, and so does an empty blog', () => {
  assert.equal(problems((dir) => pair(dir, 'news')), '');
  assert.equal(problems(() => {}), '');
});

test('a missing language names the file to create, also for a draft', () => {
  assert.match(problems((d) => write(d, 'pl', 'news')), /^src\/content\/blog\/en\/news\.md: missing; every post goes out in Polish and English together$/);
  assert.match(problems((d) => write(d, 'en', 'news', { draft: true })), /^src\/content\/blog\/news\.md: missing/);
});

test('one ready language and one draft stops the build', () => {
  assert.match(problems((d) => { write(d, 'pl', 'news'); write(d, 'en', 'news', { draft: true }); }), /en\/news\.md: still `draft: true`/);
});

test('a post that is a draft in both languages is work in progress', () => {
  assert.equal(problems((d) => pair(d, 'news', { draft: true, sources: [], title: 'x' })), '');
});

test('date, models and source addresses match between languages', () => {
  for (const [field, value] of [['date', '2026-12-21'], ['models', []], ['sources', [{ name: 'Vendor', url: 'https://example.com/other' }]]])
    assert.match(problems((d) => { write(d, 'pl', 'news'); write(d, 'en', 'news', { [field]: value }); }), new RegExp(`en/news\\.md: \`${field}\` differs`));
  assert.equal(problems((d) => { write(d, 'pl', 'news'); write(d, 'en', 'news', { sources: [{ name: 'Producent', url: 'https://example.com/news' }] }); }), '');
});

test('sources are required, named and https', () => {
  for (const sources of [null, [], [{ name: 'V', url: 'http://example.com' }], [{ url: 'https://example.com' }]])
    assert.match(problems((d) => pair(d, 'news', { sources })), /news\.md: `sources`/);
});

test('title, description, date and body are checked, each with advice', () => {
  for (const [field, value] of [['title', null], ['title', 'Short'], ['title', 'x'.repeat(61)], ['description', null], ['description', 'Too short'], ['description', 'x'.repeat(161)], ['date', null], ['date', '20.12.2026'], ['updated', 'soon']])
    assert.match(problems((d) => pair(d, 'news', { [field]: value })), new RegExp(`news\\.md: \`${field}\``), `${field}=${value}`);
  assert.match(problems((d) => ['pl', 'en'].forEach((c) => write(d, c, 'news', {}, 'Too short.'))), /words/);
});

test('file names are addresses, and broken front matter is reported with its file', () => {
  assert.match(problems((d) => pair(d, 'Zła_Nazwa')), /lowercase/);
  assert.match(problems((d) => { pair(d, 'news'); write(d, 'en', 'news', {}); return d; }), /^$/);
  assert.match(problems((d) => pair(d, 'news', { models: 'known-model' })), /`models`/);
});

test('a model that left the catalog is a warning, not a problem', () => {
  const dir = tmp();
  pair(dir, 'news', { models: ['known-model', 'gone-model'] });
  assert.deepEqual(blogProblems(dir), []);
  const warnings = blogWarnings(dir, new Set(['known-model']));
  assert.equal(warnings.length, 2);
  assert.match(warnings[0], /news\.md: model `gone-model` is not in data\/models\.json/);
});

const withPicture = (pl = {}, en = pl) => (dir) => {
  const image = picture(dir);
  write(dir, 'pl', 'news', { image: image('pl', pl) });
  write(dir, 'en', 'news', { image: image('en', en) });
};

test('a picture with alt, file and a source from the post passes', () => {
  assert.equal(problems(withPicture()), '');
});

test('the picture source must be one of the sources of the post', () => {
  assert.equal(
    problems(withPicture({ source: { name: 'Vendor', url: 'https://example.com/elsewhere' } })).split('\n')[0],
    'src/content/blog/news.md: `image.source.url` is not among `sources`; add the page there or use the page the picture comes from',
  );
});

test('picture alt, source name and file are required, each with advice', () => {
  for (const [over, field] of [[{ alt: ' ' }, 'alt'], [{ alt: null }, 'alt'], [{ source: null }, 'source'], [{ source: { url: 'https://example.com/news' } }, 'source'], [{ file: './images/gone.png' }, 'file'], [{ file: null }, 'file'], [{ file: './shot.png' }, 'file']])
    assert.match(problems(withPicture(over)), new RegExp(`news\\.md: \`image\\.${field}`), JSON.stringify(over));
});

test('both languages show the same picture from the same source', () => {
  for (const setup of [
    (d) => { const image = picture(d); write(d, 'pl', 'news', { image: image('pl') }); write(d, 'en', 'news'); },
    (d) => { picture(d, 'other.png'); withPicture({}, { file: '../images/other.png' })(d); },
    (d) => { const image = picture(d); const sources = [{ name: 'A', url: 'https://example.com/news' }, { name: 'B', url: 'https://example.com/b' }]; write(d, 'pl', 'news', { sources, image: image('pl') }); write(d, 'en', 'news', { sources, image: image('en', { source: { name: 'B', url: 'https://example.com/b' } }) }); },
  ]) assert.match(problems(setup), /en\/news\.md: `image` differs/);
});

test('the AI mark matches between languages', () => {
  assert.match(problems((d) => { write(d, 'pl', 'news', { ai: true }); write(d, 'en', 'news'); }), /en\/news\.md: `ai` differs/);
});
