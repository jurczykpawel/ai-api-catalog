/** Title cards for link previews: the lists, and posts whose source picture may not fit one. */
import { OGImageRoute } from 'astro-og-canvas';
import { blogCopy, formatDate, postsFor } from '../../blog';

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
    bgGradient: [[9, 9, 15]],
    border: { color: [0, 138, 255], width: 16, side: 'inline-start' },
    padding: 80,
    fonts: ['./fonts/Syne-700.ttf', './fonts/DMSans-400.ttf'],
    font: {
      title: { families: ['Syne'], weight: 'Bold', size: 68, lineHeight: 1.15, color: [238, 240, 248] },
      description: { families: ['DM Sans'], size: 30, color: [138, 143, 158] },
    },
  }),
});
