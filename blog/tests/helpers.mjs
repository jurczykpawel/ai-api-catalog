import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'aiapi-blog-'));
export const body = 'word '.repeat(90);

/** Writes one language of a post; `over` replaces fields, null removes one. */
export function write(dir, code, slug, over = {}, text = body) {
  const data = {
    title: code === 'pl' ? 'Nowy model trafia do katalogu' : 'A new model lands in the catalog',
    description: code === 'pl' ? 'Krótka wiadomość o nowym modelu: co potrafi, ile kosztuje i gdzie go sprawdzić.' : 'A short note on a new model: what it does, what it costs and where to check the details.',
    date: '2026-12-20',
    sources: [{ name: 'Vendor', url: 'https://example.com/news' }],
    models: ['known-model'],
    ...over,
  };
  for (const key of Object.keys(data)) if (data[key] === null) delete data[key];
  const file = path.join(dir, code === 'pl' ? '' : code, `${slug}.md`);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, `---\n${Object.entries(data).map(([k, v]) => `${k}: ${JSON.stringify(v)}`).join('\n')}\n---\n\n${text}\n`);
}
export const pair = (dir, slug, over = {}) => ['pl', 'en'].forEach((code) => write(dir, code, slug, over));
