import { postsFor, SITE, type Locale } from '../blog';

export async function GET() {
  const section = async (locale: Locale, heading: string) => {
    const posts = await postsFor(locale);
    return posts.length ? `\n## ${heading}\n\n${posts.map((p) => `- [${p.title}](${SITE + p.url}): ${p.description}`).join('\n')}\n` : '';
  };
  return new Response(`# AI API Catalog

> Prices, providers and capabilities of AI models available through an API, for people choosing where to call a model from. Maintained by TechSkills Academy.

## Catalog

- [Catalog](${SITE}/): search and compare models
- [All models (JSON)](${SITE}/data/models.json): models with providers and pricing
- [Providers (JSON)](${SITE}/data/providers.json)
${await section('en', 'News on new models')}${await section('pl', 'Wiadomości o nowych modelach (po polsku)')}`);
}
