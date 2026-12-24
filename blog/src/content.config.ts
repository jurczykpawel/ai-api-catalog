import { defineCollection } from 'astro:content';
import { z } from 'astro/zod';
import { glob } from 'astro/loaders';
import { contentDir } from '../blog-validation.mjs';

// One Markdown file per language: <slug>.md (PL) and en/<slug>.md. Publishing rules: blog-validation.mjs.
const blog = defineCollection({
  loader: glob({ pattern: ['*.md', 'en/*.md'], base: contentDir }),
  schema: z.strictObject({
    title: z.string(),
    description: z.string(),
    date: z.coerce.date(),
    updated: z.coerce.date().optional(),
    draft: z.boolean().optional(),
    sources: z.array(z.strictObject({ name: z.string(), url: z.url() })).default([]),
    models: z.array(z.string()).default([]),
  }),
});

export const collections = { blog };
