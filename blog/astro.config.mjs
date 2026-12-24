// @ts-check
import { defineConfig } from 'astro/config';
import { makeArt } from './scripts/make-art.mjs';

export default defineConfig({
  site: 'https://aiapi.techskills.academy',
  trailingSlash: 'never',
  integrations: [
    {
      name: 'post-art',
      hooks: { 'astro:config:setup': ({ command }) => makeArt({ drafts: command === 'dev' || process.env.BLOG_DRAFTS === 'true' }) },
    },
  ],
  build: { format: 'file', inlineStylesheets: 'always' },
});
