/** Creates a post in both languages as drafts: npm run new:post -- <slug> */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { contentDir, locales, rules } from '../blog-validation.mjs';

const guide = `Title ${rules.title.join('–')} characters, description ${rules.description.join('–')}, about 80 words or more.
Fill sources (name and https url), list model ids from data/models.json, then set draft: false in BOTH files.
Optional picture from the model maker's announcement or press kit (otherwise one is drawn at build time):
image:
  file: ./images/name.png      # in en/: ../images/name.png; the file lives in src/content/blog/images/
  alt: "what the picture shows, in this language"
  source: { name: "Vendor", url: "https://… one of the sources above" }`;

export function newPost(dir, slug, today = new Date().toISOString().slice(0, 10)) {
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(slug)) throw new Error('The slug is the page address: lowercase letters, digits and hyphens, e.g. new-video-model');
  const files = locales.map((code) => path.join(dir, code === 'pl' ? '' : code, `${slug}.md`));
  const taken = files.find((file) => fs.existsSync(file));
  if (taken) throw new Error(`${taken} already exists`);
  for (const file of files) {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, `---\ntitle: ""\ndescription: ""\ndate: ${today}\nsources: []\nmodels: []\ndraft: true\n---\n\n<!-- ${guide} -->\n`);
  }
  return files;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const [slug] = process.argv.slice(2).filter((a) => a !== '--');
  try {
    for (const file of newPost(contentDir, slug ?? '')) console.log('Created', path.relative(process.cwd(), file));
  } catch (error) {
    console.error(`${error.message}\nUsage: npm run new:post -- <slug>`);
    process.exit(1);
  }
}
