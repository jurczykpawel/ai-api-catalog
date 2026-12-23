import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { blogProblems, publishedSlugs } from '../blog-validation.mjs';
import { newPost } from '../scripts/new-post.mjs';
import { tmp, pair } from './helpers.mjs';

test('new:post makes a pair of drafts that passes, and fails once published unfilled', () => {
  const dir = tmp();
  const files = newPost(dir, 'new-model', '2026-12-23');
  assert.deepEqual(files.map((f) => path.relative(dir, f)), ['new-model.md', 'en/new-model.md']);
  assert.deepEqual(blogProblems(dir), []);
  for (const f of files) fs.writeFileSync(f, fs.readFileSync(f, 'utf8').replace('draft: true', 'draft: false'));
  const found = blogProblems(dir).join('\n');
  for (const field of ['title', 'description', 'sources']) assert.ok(found.includes(`\`${field}\``), field);
  assert.throws(() => newPost(dir, 'new-model'), /exists/);
  assert.throws(() => newPost(dir, 'Bad Slug'), /lowercase/);
});

test('published means ready in every language', () => {
  const dir = tmp();
  pair(dir, 'out');
  pair(dir, 'wip', { draft: true });
  assert.deepEqual(publishedSlugs(dir), ['out']);
});
