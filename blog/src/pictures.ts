/** The picture of a post: the one from its source, or the drawing made by scripts/make-art.mjs. */
import { getImage } from 'astro:assets';
import type { ImageMetadata } from 'astro';
import type { Locale, Post } from './blog';

const art = import.meta.glob<ImageMetadata>('./generated/art/*.png', { eager: true, import: 'default' });
export const pictureFile = (post: Post, locale: Locale) => post.image?.file ?? art[`./generated/art/${locale}-${post.slug}.png`];

/** Addresses for JSON-LD and RSS (`cover`) and for link previews (`og`, always a 1200×630 PNG). */
export async function shareImage(post: Post, locale: Locale) {
  const file = pictureFile(post, locale);
  if (!post.image) return { cover: file.src, og: file.src, alt: post.title };
  const cover = (await getImage({ src: file, width: Math.min(file.width, 1200), format: 'webp' })).src;
  // A picture of another shape would be cut in a link preview, so the title card stays.
  if (file.width < 1200 || Math.abs(file.width / file.height / (1200 / 630) - 1) > 0.02)
    return { cover, og: `/og${post.url}.png`, alt: post.title };
  const og = (await getImage({ src: file, width: 1200, height: 630, format: 'png' })).src;
  return { cover, og, alt: post.image.alt };
}
