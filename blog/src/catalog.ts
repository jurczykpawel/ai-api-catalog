/** What the blog takes from the catalog next door: its look, its consent banner and its model data. */
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(process.cwd(), '..');
const read = (file: string) => fs.readFileSync(path.join(root, file), 'utf8');
const index = read('index.html');
const cut = (pattern: RegExp) => {
  const found = pattern.exec(index);
  if (!found) throw new Error(`index.html: nothing matches ${pattern}`);
  return found[0];
};
export const theme = cut(/:root\s*\{[^}]*\}/);
export const favicon = cut(/<link rel="icon".*">/);
export const fonts = cut(/https:\/\/fonts\.googleapis\.com\/css2[^"]*/);
export const consentStyles = cut(/<script type="application\/json" id="visitor-prefs-styles">.*<\/script>/);

interface Model {
  id: string;
  name: string;
  providers: { provider_id: string; available: boolean; pricing?: Record<string, number | string> }[];
}
const data = JSON.parse(read('data/models.json')) as { updated_at: string; models: Model[] };
const models = new Map(data.models.map((m) => [m.id, m]));
const providers = new Map<string, string>(JSON.parse(read('data/providers.json')).providers.map((p: { id: string; name: string }) => [p.id, p.name]));
export const dataUpdated = data.updated_at;

// Same precedence as the catalog's price column.
const units = {
  per_image: ['za obraz', 'per image'],
  per_second: ['za sekundę', 'per second'],
  per_video_5s: ['za film 5 s', 'per 5 s video'],
  per_video_6s: ['za film 6 s', 'per 6 s video'],
  per_video: ['za film', 'per video'],
  per_song: ['za utwór', 'per song'],
  per_megapixel: ['za megapiksel', 'per megapixel'],
  input_per_1m: ['za 1 mln tokenów (wejście / wyjście)', 'per 1M tokens (input / output)'],
  per_1m_chars: ['za 1 mln znaków', 'per 1M characters'],
  per_minute: ['za minutę', 'per minute'],
};
const usd = (value: number) => '$' + value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 4 });

/** A zero in the data means "unknown", so it is not shown as a price. */
function priceOf(pricing: Record<string, number | string> | undefined, locale: 'pl' | 'en') {
  for (const [key, label] of Object.entries(units)) {
    const value = pricing?.[key];
    if (typeof value !== 'number' || value <= 0) continue;
    const out = key === 'input_per_1m' ? pricing?.output_per_1m : undefined;
    return { value, text: typeof out === 'number' ? `${usd(value)} / ${usd(out)}` : usd(value), unit: label[locale === 'pl' ? 0 : 1] };
  }
}

/** A model missing from today's data is shown by its id, without a link. */
export function modelCard(id: string, locale: 'pl' | 'en') {
  const model = models.get(id);
  if (!model) return { name: id, offers: [] };
  const offers = new Map<string, { name: string; price?: ReturnType<typeof priceOf> }>();
  for (const p of model.providers.filter((p) => p.available)) {
    const price = priceOf(p.pricing, locale);
    const known = offers.get(p.provider_id)?.price;
    if (!known || (price && price.value < known.value)) offers.set(p.provider_id, { name: providers.get(p.provider_id) ?? p.provider_id, price });
  }
  // Priced providers first, in the catalog's own order.
  return { name: model.name, href: `/#${model.id}`, offers: [...offers.values()].sort((a, b) => Number(!a.price) - Number(!b.price)) };
}
