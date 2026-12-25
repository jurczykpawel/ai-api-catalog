import { defineCollection } from 'astro:content';
import { z } from 'astro/zod';
import { glob } from 'astro/loaders';
import { contentDir } from '../blog-validation.mjs';

// One Markdown file per language: <slug>.md (PL) and en/<slug>.md. Publishing rules: blog-validation.mjs.
const blog = defineCollection({
  loader: glob({ pattern: ['*.md', 'en/*.md'], base: contentDir }),
  schema: ({ image }) => z.strictObject({
    title: z.string(),
    description: z.string(),
    date: z.coerce.date(),
    updated: z.coerce.date().optional(),
    draft: z.boolean().optional(),
    sources: z.array(z.strictObject({ name: z.string(), url: z.url() })).default([]),
    models: z.array(z.string()).default([]),
    // Written by scripts/write-post.py; the page then says so under the text.
    ai: z.boolean().optional(),
    // A picture from a source; a post without one gets a drawing (scripts/make-art.mjs).
    image: z.strictObject({ file: image(), alt: z.string(), source: z.strictObject({ name: z.string(), url: z.url() }) }).optional(),
  }),
});

export const collections = { blog };
