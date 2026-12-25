# AI API Catalog

> Compare prices, providers, and capabilities for 2,000+ AI models available via API — from LLMs to video generation.

**[Live Catalog](https://aiapi.techskills.academy)** · [Report an Issue](https://github.com/jurczykpawel/ai-api-catalog/issues) · [Add a Model](#contributing)

![License](https://img.shields.io/badge/License-MIT-green)
![Models](https://img.shields.io/badge/Models-2000%2B-blue)
![Providers](https://img.shields.io/badge/Providers-25%2B-blue)
![Updated](https://img.shields.io/badge/Updated-daily-brightgreen)
![Open Source](https://img.shields.io/badge/Open%20Source-100%25-brightgreen)

---

## Why AI API Catalog?

- **One place, all providers** — LiteLLM, OpenRouter, fal.ai, Replicate, Fireworks, Runway, kie.ai, piapi.ai, and 17 more aggregated into a single searchable catalog
- **Real pricing** — per-token, per-second, per-image, per-video with best-price highlighting across providers
- **Beyond LLMs** — video generation, image generation, TTS, STT, music generation, embeddings all in one place
- **Weekly auto-updates** — scripts pull fresh data from provider APIs every Monday
- **Community-maintained** — missing a model or wrong price? Open a PR

---

## What's in the catalog

| Category | Examples | Models |
|---|---|---|
| 💬 LLM / Chat | GPT-4o, Claude 4, Gemini 2.5 Pro, DeepSeek R1 | 800+ |
| 🎨 Image generation | FLUX.1, Stable Diffusion, DALL-E 3, Midjourney | 500+ |
| 🎬 Video generation | Veo 3.1, Kling 2.1, Sora 2, WAN 2.1, Seedance | 200+ |
| 🔊 TTS | ElevenLabs, OpenAI TTS, Kokoro, Cartesia | 100+ |
| 🎤 STT | Whisper, Deepgram, AssemblyAI | 30+ |
| 🎵 Music | Suno, Udio, MusicGen | 20+ |
| 📊 Embeddings | text-embedding-3, Voyage-4, Cohere Embed | 50+ |

**25+ providers** including: OpenAI, Anthropic, Google, Mistral, Groq, DeepSeek, OpenRouter, Together AI, Fireworks AI, Replicate, fal.ai, HuggingFace, Runway, Stability AI, ElevenLabs, Deepgram, piapi.ai, wavespeed.ai, kie.ai, aimlapi.com

---

## Quick Start

No build step. No dependencies. Open directly in browser:

```bash
git clone https://github.com/jurczykpawel/ai-api-catalog.git
cd ai-api-catalog
python3 -m http.server 8080
# Open http://localhost:8080
```

> **Note:** Must be served via HTTP, not opened as `file://` (fetch() calls won't work).

---

## Updating data

Run daily to pull fresh pricing from all provider APIs:

```bash
bash scripts/update-litellm.sh
```

This runs 10 steps: fetches LiteLLM pricing, OpenRouter (640+ models via frontend API), fal.ai (700+ models), HuggingFace, AIMLAPI, piapi.ai, WaveSpeed, kie.ai, Runway, models.dev (token prices from 29 more providers) — then merges and validates.

**Optional env vars:**

```bash
export HF_TOKEN=hf_xxx              # Higher HuggingFace rate limits
export REPLICATE_API_TOKEN=r8_xxx   # Enable Replicate fetch (450+ models)
export FIREWORKS_API_KEY=fw_xxx     # Enable Fireworks fetch (250 models)
export RUNWAY_API_KEY=key_xxx       # Enable Runway fetch
export OR_NOTIFY_WEBHOOK=https://...  # Discord/Slack alert if OpenRouter API changes
```

**New model radar:** besides the most downloaded models, `fetch-huggingface.py` adds base models created in the last 30 days by known AI labs or trending on HuggingFace (no quantizations, fine-tunes or adapters). A found model stays in the catalog until it is removed from HuggingFace.

**News radar:** `python3 scripts/news-radar.py` collects article titles and links (never article text) from lab and tech-media feeds. It runs daily in GitHub Actions and needs no API keys.

After updating:

```bash
git add data/ && git commit -m "chore: update catalog $(date +%Y-%m-%d)"
```

---

## Project structure

```
ai-api-catalog/
├── index.html                  # Single-file frontend (Tailwind CDN + vanilla JS)
├── data/
│   ├── models.json             # Generated — 2000+ models with pricing (do not edit)
│   ├── models-manual.json      # Hand-curated models: video, image, audio, niche LLMs
│   ├── providers.json          # Provider metadata: name, logo color, type
│   ├── categories.json         # Categories with icons and EN/PL translations
│   ├── news.json               # Generated — model news from the last 30 days
│   ├── provider-patches.json   # Manual provider additions for specific model IDs
│   └── *-raw.json              # Raw API responses (auto-fetched, do not edit)
├── scripts/
│   ├── update-litellm.sh       # Main update script — run this daily
│   ├── merge-data.py           # Merges all sources into models.json
│   ├── validate-schema.py      # JSON schema validation before deploy
│   ├── model-radar.py          # Detects new models vs last snapshot
│   ├── news-radar.py           # Collects model news (title, link, source, date) into data/news.json
│   ├── fetch-openrouter.py     # OpenRouter (640+ models, frontend + v1 fallback)
│   ├── fetch-fal.py            # fal.ai (700+ models)
│   ├── fetch-huggingface.py    # HuggingFace: most downloaded + new open-source model radar
│   ├── fetch-aimlapi.py        # AIMLAPI
│   ├── fetch-replicate.py      # Replicate (requires token)
│   ├── fetch-fireworks.py      # Fireworks AI (requires key)
│   ├── fetch-piapi.py          # piapi.ai curated pricing
│   ├── fetch-wavespeed.py      # WaveSpeed AI curated pricing
│   ├── fetch-kie.py            # kie.ai curated pricing
│   └── fetch-runway.py         # Runway ML curated pricing
└── n8n/
    ├── model-radar-workflow.json   # Weekly update + change detection
    └── news-radar-workflow.json    # Daily AI news → extract new models → Discord
```

---

## Data schema

### Model entry (`data/models-manual.json` — source of truth for manual entries)

```json
{
  "id": "veo-3-1",
  "name": "Veo 3.1",
  "category": "video_generation",
  "description": "Google video model with synchronized native audio.",
  "tags": ["text-to-video", "google", "audio-sync"],
  "capabilities": ["text_to_video", "audio_generation"],
  "open_source": false,
  "local_available": false,
  "providers": [
    {
      "provider_id": "google",
      "pricing": { "per_second": 0.40, "notes": "720p/1080p via Gemini API" },
      "url": "https://ai.google.dev/gemini-api/docs/video",
      "affiliate_url": null,
      "available": true
    }
  ],
  "updated_at": "2026-03-10",
  "source": "manual"
}
```

**Categories:** `llm` · `image_generation` · `video_generation` · `audio_tts` · `audio_stt` · `music_generation` · `embedding` · `moderation`

**Capabilities:** `vision` · `reasoning` · `function_calling` · `web_search` · `prompt_caching` · `text_to_video` · `image_to_video` · `image_editing` · `audio_generation` · `json_mode`

**Pricing units:** `input_per_1m` · `output_per_1m` · `per_image` · `per_second` · `per_video` · `per_minute` · `per_song` · `notes`

---

## Blog

Short news on new models live in `blog/` (Astro), served at `/blog` and `/en/blog`. Node 22.23.4 or newer.

```bash
cd blog && npm ci
npm run new:post -- new-video-model   # drafts: src/content/blog/new-video-model.md (PL) and en/ (EN)
```

In both files fill `title` (20-60 characters), `description` (70-160), `date`, `sources` (at least one `name` + https `url`), `models` (ids from `data/models.json`, or `[]`) and the text, then set `draft: false`. `date`, `models` and the source addresses must be identical in both languages. `npm run check:blog` explains what is missing; the build runs it first.

Every post has a picture. Without an `image` field the build draws one from the post (model name and category motif, or the title when it lists no models). A picture from a source goes into `src/content/blog/images/` and into both files:

```yaml
image:
  file: ./images/new-video-model.png   # in en/: ../images/new-video-model.png
  alt: "What the picture shows, in the language of the file"
  source:
    name: "Vendor"
    url: https://vendor.example/announcement   # must be one of `sources`
```

Take it from the model maker's announcement or press kit. For a newsroom article keep the drawn picture: newsroom photos have their own licences. The post shows the source under the picture. A 1200x630-shaped picture (at least 1200 px wide) is also the share image; other shapes keep the title card.

Preview the whole site, drafts included:

```bash
rm -rf dist && BLOG_DRAFTS=true bash scripts/build-site.sh dist   # from the repository root
npx wrangler pages dev dist                                       # serves addresses like Cloudflare Pages
```

`npm test` in `blog/` covers the rules and the assembled site.

### Daily post

`scripts/write-post.py` writes about newly released models from the articles in `data/news.json`: it picks up to three releases a day and gives each its own post, addressed by the model name and written for search (the name and the price up front, headings phrased as readers ask). It reads the source pages, writes Polish and English, and checks every quote and number against them before saving. A release that fails the check is left out; an address that already exists is skipped; a day without a release produces no file. Each post is marked `ai: true`, and its page says so under the text (wording in `blog/src/blog.ts`). `.github/workflows/daily-post.yml` runs it after the news radar and needs the `CLAUDE_CODE_OAUTH_TOKEN` secret (`claude setup-token`). The prompts are in `scripts/write-post-prompts/`.

Locally, with [Claude Code](https://code.claude.com) installed and signed in:

```bash
python3 scripts/write-post.py --draft                                    # today (UTC), saved as a draft
python3 scripts/write-post.py --date 2026-12-18 --content /tmp/posts     # another day, another folder
python3 -m unittest tests.test_write_post                                # no network, no model
```

---

## Contributing

Contributions are welcome — especially pricing corrections and missing models.

### Fix a price or add a provider to an existing model

Edit `data/models-manual.json`. Find the model by `id` and add/update the provider entry. Then validate:

```bash
python3 scripts/validate-schema.py data/models.json
```

### Add a new model (video, image, audio, niche LLM)

1. Add an entry to `data/models-manual.json` following the schema above
2. Run `bash scripts/update-litellm.sh` to regenerate `models.json`
3. Run `python3 scripts/validate-schema.py data/models.json` — must return zero errors
4. Open a PR with a brief description of the model and source for the pricing

### Add a new provider (automated fetch)

1. Add provider metadata to `data/providers.json`
2. Create `scripts/fetch-PROVIDER.py` (use `fetch-piapi.py` as a template for curated providers, or `fetch-fal.py` for API-based fetch)
3. Add a step to `scripts/update-litellm.sh`
4. Add `--provider` argument and parser in `scripts/merge-data.py` (use `parse_curated()`)

### Provider patches (manual additions without a full fetch script)

For models that exist in LiteLLM but are missing a provider entry, use `data/provider-patches.json`:

```json
{
  "patches": [
    {
      "model_id": "some-model",
      "provider": {
        "provider_id": "fireworks",
        "pricing": { "per_second": 0.05 },
        "url": "https://fireworks.ai/models/fireworks/some-model",
        "available": true
      }
    }
  ]
}
```

---

## Tech stack

- **Frontend:** vanilla JavaScript, [Tailwind CSS](https://tailwindcss.com/) (CDN), [Syne](https://fonts.google.com/specimen/Syne) + [DM Sans](https://fonts.google.com/specimen/DM+Sans) + [JetBrains Mono](https://fonts.google.com/specimen/JetBrains+Mono)
- **Data pipeline:** Python 3 scripts (stdlib only; the Arena rankings also need `pip install pyarrow==27.0.0`)
- **Primary data sources:** [LiteLLM model prices](https://github.com/BerriAI/litellm), [OpenRouter API](https://openrouter.ai/api/frontend/models), [fal.ai API](https://fal.ai)
- **Automation:** GitHub Actions for daily updates and news radar pipeline
- **Hosting:** nginx static file serving

---

## Roadmap

- [x] 2000+ models across 8 categories
- [x] 25+ providers with live pricing
- [x] Weekly automated updates via shell scripts
- [x] OpenRouter frontend API (640 models including image gen)
- [x] Fireworks AI as full data source
- [x] Free API detection (`free_type: open` vs `tier`)
- [x] OSS/local availability auto-detection
- [x] Model Radar — weekly diff and change detection
- [x] AI News Radar — daily collection of model news (no LLM, no API keys)
- [ ] Price change history (track over time)
- [ ] Affiliate links (OpenRouter, Replicate, fal.ai, ElevenLabs, piapi.ai)
- [ ] Email alerts for price changes
- [ ] B2B catalog API (programmatic access)

---

## Deployment

```bash
rsync -avz --exclude='.git' . mikrus:~/sites/ai-api-catalog/
```

nginx config:
```nginx
server {
    root /home/ubuntu/sites/ai-api-catalog;
    index index.html;
    location / { try_files $uri $uri/ =404; }
}
```

---

## Acknowledgments

- [LiteLLM](https://github.com/BerriAI/litellm) — the primary source for LLM pricing data
- [OpenRouter](https://openrouter.ai) — 640+ models including multimodal
- [TechSkills Academy](https://techskills.academy) — maintainer

---

## Support

The catalog is free and open source, but model prices change weekly and the crawler
doesn't run on air. You can top up the tank:

[![⚡ Top up the tank](https://img.shields.io/badge/⚡_Top_up_the_tank-FFDD00)](https://sellf.techskills.academy/checkout/tip-ai-api-catalog?utm_source=github&utm_medium=readme&utm_campaign=tip-jar)

## License

MIT — see [LICENSE](LICENSE)

![](https://stats.techskills.academy/pixels/github?url=/readme/ai-api-catalog)
