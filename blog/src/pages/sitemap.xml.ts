import { postsFor, SITE, blogHome } from '../blog';
import { dataUpdated } from '../catalog';

export async function GET() {
  const urls: [string, string][] = [['/', dataUpdated]];
  for (const locale of ['pl', 'en'] as const) {
    const posts = await postsFor(locale);
    if (!posts.length) continue;
    urls.push([blogHome(locale), posts.map((p) => p.updated.toISOString().slice(0, 10)).sort().at(-1)!]);
    urls.push(...posts.map((p): [string, string] => [p.url, p.updated.toISOString().slice(0, 10)]));
  }
  const body = urls.map(([url, day]) => `<url><loc>${SITE + url}</loc><lastmod>${day}</lastmod></url>`).join('\n');
  return new Response(`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${body}\n</urlset>\n`);
}
