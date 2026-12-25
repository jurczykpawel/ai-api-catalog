/** Draws a 1200×630 picture for every post without its own: a motif of the model's category and its name. */
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import CanvasKitInit from 'canvaskit-wasm';
import { catalogModels, contentDir, readPosts } from '../blog-validation.mjs';
import { fontFile, readTheme } from './theme.mjs';

const W = 1200;
const H = 630;
const here = (file) => fileURLToPath(new URL(file, import.meta.url));
const theme = readTheme();
const categories = JSON.parse(fs.readFileSync(here('../../data/categories.json'), 'utf8')).categories;

/** Numbers that look random but follow from the post's address. */
function seeded(text) {
  let a = [...text].reduce((h, ch) => Math.imul(h ^ ch.codePointAt(0), 16777619), 2166136261);
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Each motif fills the field x 80–1120, y 70–380. `pen` draws in the category's colour at a given strength.
const motifs = {
  llm: (pen, rnd) => {
    for (let y = 80; y < 380; y += 64)
      for (let x = 80; x < 1000; ) {
        const w = Math.min(50 + rnd() * 190, 1120 - x);
        pen.box(x, y, w, 40, rnd() < 0.15 ? 1 : 0.14 + rnd() * 0.3);
        x += w + 16;
      }
  },
  image_generation: (pen, rnd) => {
    for (let x = 80; x < 1120; x += 104) for (let y = 70; y < 380; y += 104) pen.box(x, y, 96, 96, 0.06 + rnd() ** 2 * 0.6);
    pen.dot(250 + rnd() * 700, 170 + rnd() * 110, 70 + rnd() * 40, 1);
  },
  video_generation: (pen, rnd) => {
    const playing = Math.floor(rnd() * 4);
    for (let i = 0; i < 4; i++) {
      const x = 80 + i * 264;
      pen.box(x, 130, 248, 190, i === playing ? 1 : 0.12 + rnd() * 0.3);
      if (i === playing) pen.shape([[x + 96, 180], [x + 172, 225], [x + 96, 270]], theme.bg);
    }
    for (let x = 86; x < 1120; x += 66) for (const y of [84, 340]) pen.box(x, y, 36, 26, 0.35);
  },
  audio_tts: (pen, rnd) => {
    for (let i = 0; i < 40; i++) {
      const h = 24 + rnd() * 280 * Math.sin((Math.PI * (i + 1)) / 41);
      pen.box(84 + i * 26, 225 - h / 2, 14, h, 0.35 + rnd() * 0.65);
    }
  },
  audio_stt: (pen, rnd) => {
    for (let i = 0; i < 18; i++) {
      const h = 30 + rnd() * 260;
      pen.box(84 + i * 26, 225 - h / 2, 14, h, 1 - i * 0.03);
    }
    for (let y = 100; y < 360; y += 60) pen.box(600, y, 220 + rnd() * 300, 28, 0.3 + rnd() * 0.3);
  },
  music_generation: (pen, rnd) => {
    for (let y = 130; y <= 330; y += 50) pen.box(80, y, 1040, 4, 0.35);
    for (let x = 150; x < 1060; x += 130) {
      const y = 132 + Math.floor(rnd() * 9) * 25;
      pen.dot(x, y, 28, 1);
      pen.box(x + 20, y - 120, 9, 120, 1);
    }
  },
  embedding: (pen, rnd) => {
    for (let c = 0; c < 3; c++) {
      const cx = 240 + c * 360;
      const cy = 150 + rnd() * 150;
      for (let i = 0; i < 9; i++) {
        const [x, y] = [cx + (rnd() - 0.5) * 300, cy + (rnd() - 0.5) * 190];
        pen.line(cx, cy, x, y, 0.3);
        pen.dot(x, y, 8 + rnd() * 12, 0.5 + rnd() * 0.5);
      }
      pen.dot(cx, cy, 30, 1);
    }
  },
  other: (pen, rnd) => {
    const x = 250 + rnd() * 700;
    for (let r = 48; r < 190; r += 34) pen.ring(x, 225, r, 0.8 - r / 300);
    pen.dot(x, 225, 24, 1);
  },
};

function draw(CanvasKit, fonts, { seed, category, label, name }) {
  const surface = CanvasKit.MakeSurface(W, H);
  const canvas = surface.getCanvas();
  const kind = category in motifs ? category : 'other';
  const hex = theme[`cat-${kind}`];
  const motif = motifs[kind];
  const paint = (color, alpha = 1, stroke = 0) => {
    const p = new CanvasKit.Paint();
    const [r, g, b] = CanvasKit.parseColorString(color);
    p.setColor(CanvasKit.Color4f(r, g, b, alpha));
    p.setAntiAlias(true);
    if (stroke) {
      p.setStyle(CanvasKit.PaintStyle.Stroke);
      p.setStrokeWidth(stroke);
    }
    return p;
  };
  const rect = (x, y, w, h, r, p) => canvas.drawRRect(CanvasKit.RRectXY(CanvasKit.XYWHRect(x, y, w, h), r, r), p);

  canvas.clear(CanvasKit.parseColorString(theme.bg));
  rect(0, 0, W, H, 0, paint(hex, 0.07));
  motif(
    {
      box: (x, y, w, h, a) => rect(x, y, w, h, Math.min(12, w / 2, h / 2), paint(hex, a)),
      dot: (x, y, r, a) => canvas.drawCircle(x, y, r, paint(hex, a)),
      ring: (x, y, r, a) => canvas.drawCircle(x, y, r, paint(hex, a, 5)),
      line: (x1, y1, x2, y2, a) => canvas.drawLine(x1, y1, x2, y2, paint(hex, a, 4)),
      shape: (points, color) => {
        const builder = new CanvasKit.PathBuilder();
        builder.addPolygon(points.flat(), true);
        canvas.drawPath(builder.detach(), paint(color));
      },
    },
    seeded(seed),
  );

  const text = (value, face, size, y, color) => {
    const font = new CanvasKit.Font(face, size);
    const width = (s) => font.getGlyphWidths(font.getGlyphIDs(s)).reduce((sum, w) => sum + w, 0);
    // Long names shrink first, then lose their end.
    while (size > 64 && width(value) > W - 160) font.setSize((size -= 4));
    let shown = value;
    while (width(shown) > W - 160) shown = `${shown.slice(0, -2).trimEnd()}…`;
    canvas.drawText(shown, 80, y, paint(color), font);
  };
  if (label) text(label, fonts.body, 40, 456, hex);
  text(name, fonts.head, 108, 560, theme['text-1']);

  const image = surface.makeImageSnapshot();
  const png = image.encodeToBytes();
  image.delete();
  surface.delete();
  return png;
}

/** The part of a title before its colon, or its first words. */
const short = (title) => {
  const lead = title.split(':')[0].trim();
  return lead.length <= 28 ? lead : `${lead.slice(0, 28).replace(/\s+\S*$/, '')}…`;
};

export async function makeArt({ content = contentDir, out = here('../src/generated/art'), models = catalogModels(), drafts = false } = {}) {
  fs.rmSync(out, { recursive: true, force: true });
  fs.mkdirSync(out, { recursive: true });
  const CanvasKit = await CanvasKitInit();
  const face = (role) => CanvasKit.Typeface.MakeTypefaceFromData(new Uint8Array(fs.readFileSync(fontFile(role))).buffer);
  const fonts = { head: face('font-display'), body: face('font-text') };
  const byId = new Map(models.map((m) => [m.id, m]));
  for (const [slug, languages] of Object.entries(readPosts(content)))
    for (const [locale, { data }] of Object.entries(languages)) {
      if (data.image || (data.draft && !drafts)) continue;
      const ids = [data.models ?? []].flat();
      const model = byId.get(ids[0]);
      const category = categories.find((c) => c.id === model?.category);
      const name = ids.length ? `${model?.name ?? ids[0]}${ids.length > 1 ? ` +${ids.length - 1}` : ''}` : short(String(data.title || slug));
      fs.writeFileSync(path.join(out, `${locale}-${slug}.png`), draw(CanvasKit, fonts, { seed: slug, category: category?.id, label: category?.[`name_${locale}`], name }));
    }
}
