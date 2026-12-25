/** Posts of one language. Drafts show only in dev and with BLOG_DRAFTS=true. */
import { getCollection, type CollectionEntry } from 'astro:content';
import { shareImage } from './pictures';

export type Locale = 'pl' | 'en';
export const SITE = 'https://aiapi.techskills.academy';
export const blogHome = (locale: Locale) => (locale === 'pl' ? '/blog' : '/en/blog');
export const feedPath = (locale: Locale) => `${blogHome(locale)}/rss.xml`;

const showDrafts = import.meta.env.DEV || process.env.BLOG_DRAFTS === 'true';

export async function postsFor(locale: Locale) {
  const entries = await getCollection('blog', ({ id, data }) => id.startsWith('en/') === (locale === 'en') && (showDrafts || !data.draft));
  return entries
    .map((entry: CollectionEntry<'blog'>) => {
      const slug = entry.id.replace(/^en\//, '');
      return { ...entry.data, entry, slug, url: `${blogHome(locale)}/${slug}`, updated: entry.data.updated ?? entry.data.date };
    })
    .sort((a, b) => b.date.valueOf() - a.date.valueOf() || a.slug.localeCompare(b.slug));
}
export type Post = Awaited<ReturnType<typeof postsFor>>[number];

export const isoDay = (date: Date) => date.toISOString().slice(0, 10);
export const formatDate = (date: Date, locale: Locale) =>
  date.toLocaleDateString(locale === 'pl' ? 'pl-PL' : 'en-GB', { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' });

export const blogCopy = {
  pl: {
    title: 'Nowe modele AI',
    lead: 'Krótkie wiadomości o modelach, które właśnie się pojawiły, ze źródłami i cenami u dostawców API.',
    description: 'Wiadomości o nowych modelach AI: co potrafią, ile kosztują przez API i u których dostawców je znajdziesz. Każdy wpis ze źródłami.',
    empty: 'Pierwsze wpisy są w przygotowaniu',
    emptyText: 'Ceny i dostawców modeli sprawdzisz już teraz w katalogu.',
    catalog: 'Katalog',
    openCatalog: 'Otwórz katalog modeli',
    all: 'Wszystkie wpisy',
    models: 'Modele z tego wpisu w katalogu',
    noPrice: 'cena na stronie dostawcy',
    missing: 'Tego modelu nie ma teraz w katalogu.',
    prices: 'Ceny z danych katalogu, stan na dzień',
    sources: 'Źródła',
    source: 'Źródło',
    home: 'Katalog modeli AI',
    ai: 'Wpis przygotowany przez AI na podstawie podanych źródeł. Może zawierać błędy, a aktualne ceny mogą się różnić.',
    draft: 'Szkic, niewidoczny na stronie',
    skip: 'Przejdź do treści',
    language: 'Język',
    footer: 'Katalog utrzymywany przez',
    note: 'Ceny są orientacyjne — weryfikuj na stronie dostawcy przed użyciem.',
    report: 'Zgłoś błąd',
  },
  en: {
    title: 'New AI models',
    lead: 'Short news on models that have just arrived, with sources and prices across API providers.',
    description: 'News on new AI models: what they do, what they cost through an API and which providers offer them. Every post links its sources.',
    empty: 'The first posts are on the way',
    emptyText: 'Model prices and providers are already in the catalog.',
    catalog: 'Catalog',
    openCatalog: 'Open the model catalog',
    all: 'All posts',
    models: 'Models from this post in the catalog',
    noPrice: 'price on the provider’s site',
    missing: 'This model is not in the catalog right now.',
    prices: 'Prices from catalog data as of',
    sources: 'Sources',
    source: 'Source',
    home: 'AI model catalog',
    ai: 'This post was prepared by AI from the sources listed. It may contain mistakes, and current prices may differ.',
    draft: 'Draft, not on the live site',
    skip: 'Skip to content',
    language: 'Language',
    footer: 'Catalog maintained by',
    note: 'Prices are approximate — verify on provider’s website before use.',
    report: 'Report error',
  },
};

const xml = (value: string) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

export async function rssResponse(locale: Locale) {
  const c = blogCopy[locale];
  const items = (await postsFor(locale)).map(async (post) => {
    const url = SITE + post.url;
    const { cover } = await shareImage(post, locale);
    return `<item><media:content url="${SITE + cover}" medium="image"/><title>${xml(post.title)}</title><link>${url}</link><guid>${url}</guid><description>${xml(post.description)}</description><pubDate>${post.date.toUTCString()}</pubDate></item>`;
  });
  return new Response(
    `<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/"><channel><title>${xml(c.title)} · AI API</title><link>${SITE + blogHome(locale)}</link><description>${xml(c.description)}</description><language>${locale}</language><atom:link href="${SITE + feedPath(locale)}" rel="self" type="application/rss+xml"/>${(await Promise.all(items)).join('')}</channel></rss>
`,
    { headers: { 'Content-Type': 'application/rss+xml; charset=utf-8' } },
  );
}
