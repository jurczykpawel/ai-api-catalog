// @ts-check
import { defineConfig } from 'astro/config';

export default defineConfig({
  site: 'https://aiapi.techskills.academy',
  trailingSlash: 'never',
  build: { format: 'file', inlineStylesheets: 'always' },
});
