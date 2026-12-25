/** Title cards for link previews: the lists, and posts whose source picture may not fit one. */
import { OGImageRoute } from 'astro-og-canvas';
import { blogCopy, formatDate, postsFor } from '../../blog';
import { family, fontFile, readTheme } from '../../../scripts/theme.mjs';

const theme = readTheme();
const channels = (name: string) => theme[name].match(/\w\w/g)!.map((h) => parseInt(h, 16)) as [number, number, number];

const pages: Record<string, { title: string; description: string }> = {
  default: { title: blogCopy.en.title, description: 'AI API Catalog · aiapi.techskills.academy' },
};
for (const locale of ['pl', 'en'] as const)
  for (const post of (await postsFor(locale)).filter((p) => p.image))
    pages[post.url.slice(1)] = { title: post.title, description: `${formatDate(post.date, locale)} · aiapi.techskills.academy` };

export const { getStaticPaths, GET } = await OGImageRoute({
  param: 'route',
  pages,
  getImageOptions: (_path, page: (typeof pages)[string]) => ({
    title: page.title,
    description: page.description,
    bgGradient: [channels('bg')],
    border: { color: channels('accent'), width: 16, side: 'inline-start' },
    padding: 80,
    fonts: [fontFile('font-display'), fontFile('font-text')],
    font: {
      title: { families: [family('font-display')], weight: 'Bold', size: 68, lineHeight: 1.15, color: channels('text-1') },
      description: { families: [family('font-text')], size: 30, color: channels('text-2') },
    },
  }),
});
