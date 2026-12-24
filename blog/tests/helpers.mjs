import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import zlib from 'node:zlib';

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

/** A flat colour PNG under images/, and the front matter value that points at it from one language. */
export function picture(dir, name = 'shot.png', width = 1600, height = 900) {
  const chunk = (type, data) => {
    const part = Buffer.concat([Buffer.from(type), data]);
    const out = Buffer.alloc(part.length + 8);
    out.writeUInt32BE(data.length);
    part.copy(out, 4);
    out.writeUInt32BE(zlib.crc32(part), part.length + 4);
    return out;
  };
  const head = Buffer.from([0, 0, 0, 0, 0, 0, 0, 0, 8, 2, 0, 0, 0]);
  head.writeUInt32BE(width);
  head.writeUInt32BE(height, 4);
  const row = Buffer.concat([Buffer.from([0]), Buffer.alloc(width * 3, 90)]);
  const png = [Buffer.from('\x89PNG\r\n\x1a\n', 'latin1'), chunk('IHDR', head), chunk('IDAT', zlib.deflateSync(Buffer.concat(Array(height).fill(row)))), chunk('IEND', Buffer.alloc(0))];
  fs.mkdirSync(path.join(dir, 'images'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'images', name), Buffer.concat(png));
  return (code, over = {}) => ({
    file: `${code === 'pl' ? '.' : '..'}/images/${name}`,
    alt: code === 'pl' ? 'Zrzut z ogłoszenia modelu' : 'Screenshot from the announcement',
    source: { name: 'Vendor Lab', url: 'https://example.com/news' },
    ...over,
  });
}
