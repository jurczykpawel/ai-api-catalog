import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { makeArt } from '../scripts/make-art.mjs';
import { tmp, pair, picture, write } from './helpers.mjs';

const models = [
  { id: 'clip', name: 'Clip 2', category: 'video_generation' },
  { id: 'voice', name: 'Głos Łódź', category: 'audio_tts' },
];
const draw = async (content) => {
  const out = tmp();
  await makeArt({ content, out, models });
  return Object.fromEntries(fs.readdirSync(out).sort().map((name) => [name, fs.readFileSync(path.join(out, name))]));
};

test('the same post always gets the same picture, different posts and categories differ', async () => {
  const content = tmp();
  pair(content, 'video', { models: ['clip'] });
  pair(content, 'video-again', { models: ['clip'] });
  pair(content, 'speech', { models: ['voice'] });
  const first = await draw(content);
  assert.deepEqual(Object.keys(first), ['en-speech.png', 'en-video-again.png', 'en-video.png', 'pl-speech.png', 'pl-video-again.png', 'pl-video.png']);
  assert.deepEqual(await draw(content), first);
  assert.ok(!first['en-video.png'].equals(first['en-video-again.png']));
  assert.ok(!first['en-video.png'].equals(first['en-speech.png']));
});

test('no drawing for a post with its own picture, and none for a draft unless asked', async () => {
  const content = tmp();
  const image = picture(content);
  for (const code of ['pl', 'en']) write(content, code, 'sourced', { image: image(code) });
  pair(content, 'later', { draft: true });
  assert.deepEqual(Object.keys(await draw(content)), []);
  const out = tmp();
  await makeArt({ content, out, models, drafts: true });
  assert.deepEqual(fs.readdirSync(out).sort(), ['en-later.png', 'pl-later.png']);
});
