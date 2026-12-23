import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("merge_data", ROOT / "scripts" / "merge-data.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)


def item(sku, price, unit, multiplier=1, tiers=None):
    """One display_pricing entry, shaped as in openrouter-raw.json."""
    out = {"kind": "unit", "sku_label": sku, "price": price, "unitLabel": unit, "displayMultiplier": multiplier}
    if tiers:
        out["tiers"] = [{"sku_label": label, "price": p} for label, p in tiers]
    return out


def raw(slug, out, items=(), prompt="0", is_free=False, inp=("text",), name=None, **extra):
    return {"slug": slug, "name": name or slug, "input_modalities": list(inp), "output_modalities": list(out),
            "endpoint": {"is_free": is_free, "pricing": {"prompt": prompt, "completion": "0",
                                                         "display_pricing": list(items)}}, **extra}


def parse(*entries):
    return md.parse_openrouter({"data": list(entries)})


def priced(out, *items, **kw):
    return parse(raw("a/model", out, items, **kw))[0]["providers"][0]


class Categories(unittest.TestCase):
    def test_category_follows_the_output(self):
        expected = {("video",): "video_generation", ("speech",): "audio_tts",
                    ("transcription",): "audio_stt", ("embeddings",): "embedding",
                    ("rerank",): "embedding", ("decisions",): "llm", ("text",): "llm",
                    ("text", "video"): "llm", ("image",): "image_generation",
                    ("image", "text"): "image_generation"}
        for out, category in expected.items():
            self.assertEqual(parse(raw("a/model", out))[0]["category"], category, out)

    def test_video_capabilities_follow_the_input(self):
        model = parse(raw("meta/muse-video-2", ["video"], inp=("text", "image")))[0]
        md._infer_capabilities([model])
        self.assertLessEqual({"text_to_video", "image_to_video"}, set(model["capabilities"]))


class Prices(unittest.TestCase):
    def test_video_price_per_second_of_output(self):
        provider = priced(["video"], item("Video Output (720p)", "0.08", "/second"),
                          item("Video Input", "0.01", "/second"))
        self.assertEqual(provider["pricing"], {"per_second": 0.08, "notes": "720p"})
        self.assertNotIn("free_api", provider)

    def test_video_takes_the_cheapest_output_tier(self):
        provider = priced(
            ["video"],
            item("Video (with audio)", "0.40", "/second", tiers=[("1080p", "0.40"), ("4K", "0.60")]),
            item("Video (no audio)", "0.20", "/second", tiers=[("1080p", "0.20"), ("4K", "0.40")]),
            item("Video (with video input)", "0.10", "/second"),
            item("Video Tokens (no audio)", "0.0000047", "/M tokens", 1000000))
        self.assertEqual(provider["pricing"], {"per_second": 0.2, "notes": "1080p"})

    def test_other_units(self):
        cases = [
            (["image"], item("Image Output", "0.035", "/image"), {"per_image": 0.035}),
            (["image"], item("Image Output", "0.07", "/megapixel"), {"per_megapixel": 0.07}),
            (["speech"], item("Characters", "0.000015", "/M characters", 1000000), {"per_1m_chars": 15.0}),
            (["speech"], item("Audio Output", "0.0025", "/minute", 60), {"per_minute": 0.15}),
            (["transcription"], item("Audio Seconds", "0.0001", "/second"), {"per_minute": 0.006}),
            (["transcription"], item("Audio Hours", "0.36", "/hour"), {"per_minute": 0.006}),
            (["text", "audio"], item("Song Generation", "0.1", "/song"), {"per_song": 0.1}),
        ]
        for out, entry, expected in cases:
            self.assertEqual(priced(out, entry)["pricing"], expected, entry["unitLabel"])

    def test_unclear_unit_is_a_note_not_free(self):
        for out, entry in ((["rerank"], item("Search units", "0.001", "/search")),
                           (["video"], item("Video Tokens (no audio)", "0.0000047", "/M tokens", 1000000)),
                           (["video"], item("Video Upscale Output", "0.035", "/megapixel-second"))):
            provider = priced(out, entry)
            self.assertEqual(provider["pricing"], {"notes": "Check openrouter.ai for pricing"})
            self.assertNotIn("free_api", provider)

    def test_speech_token_price_is_not_read_from_a_per_unit_price(self):
        hour = item("Audio Hours", "0.36", "/hour")
        self.assertEqual(priced(["transcription"], hour, prompt="0.36")["pricing"], {"per_minute": 0.006})
        bytes_ = {**item("UTF-8 Bytes", "0.000015", "/M UTF-8 bytes", 1000000), "kind": "unit"}
        self.assertEqual(priced(["speech"], bytes_, prompt="0.000015")["pricing"],
                         {"notes": "Check openrouter.ai for pricing"})
        tokens = {**item("Input Price", "0.000001", "/M tokens", 1000000), "kind": "token"}
        self.assertEqual(priced(["speech"], tokens, prompt="0.000001")["pricing"], {"input_per_1m": 1.0})

    def test_free_model_stays_free(self):
        for is_free, price in ((True, "0.000001"), (False, "0")):
            provider = priced(["text"], item("Input Price", price, "/M tokens", 1000000), is_free=is_free)
            self.assertEqual(provider["pricing"], {"input_per_1m": 0, "output_per_1m": 0})
            self.assertTrue(provider["free_api"])


class Variants(unittest.TestCase):
    def entry(self, variant=None, price="0.000002", name="Anthropic: Claude Sonnet 5.6"):
        """One entry of a slug; variant and name suffix as in openrouter-raw.json."""
        entry = raw("anthropic/claude-sonnet-5.6", ["text"], prompt=price,
                    name=f"{name} ({variant})" if variant else name)
        entry["endpoint"]["variant"] = variant.lower() if variant else "standard"
        return entry

    def test_standard_entry_wins_in_any_order(self):
        standard = self.entry()
        for other in (self.entry("batch", "0.000001"), self.entry("TEE", "0.000009")):
            for entries in ((standard, other), (other, standard)):
                model, = md.merge([], parse(*entries), [], [], [])
                self.assertEqual(model["providers"][0]["pricing"], {"input_per_1m": 2.0})
                self.assertEqual(model["name"], "Claude Sonnet 5.6")

    def test_batch_only_model_stays_and_says_so(self):
        model, = md.merge([], parse(self.entry("batch", "0.000001")), [], [], [])
        self.assertEqual(model["providers"][0]["pricing"], {"input_per_1m": 1.0, "notes": "batch"})
        self.assertEqual(model["name"], "Claude Sonnet 5.6")


class Names(unittest.TestCase):
    def listed(self, mid, name, source="litellm"):
        return {"id": mid, "name": name, "category": "llm", "source": source,
                "providers": [{"provider_id": "anthropic", "pricing": {}}]}

    def names(self, listed, openrouter=(), manual=()):
        return sorted(m["name"] for m in md.merge(listed, list(openrouter), [], [], list(manual)))

    def test_openrouter_name_is_used(self):
        for mid in ("anthropic-claude-opus-5-6", "claude-opus-5-6"):  # joined by id, by name
            other = parse(raw("anthropic/claude-opus-5.6", ["text"], name="Anthropic: Claude Opus 5.6"))
            self.assertEqual(self.names([self.listed(mid, "Claude Opus 5 6")], other), ["Claude Opus 5.6"], mid)

    def test_version_dot_comes_from_the_id(self):
        cases = {"claude-fable-5-1": ("Claude Fable 5 1", "Claude Fable 5.1"),
                 "kimi-k2-5": ("Kimi K2 5", "Kimi K2.5"),
                 "llama-3-2-11b": ("Llama 3 2 11B", "Llama 3.2 11B"),
                 "gpt-4o-2024-08-06": ("Gpt 4O 08 06", "Gpt 4O 08 06"),  # a date
                 "model-1-2-3": ("Model 1 2 3", "Model 1 2 3"),           # unclear
                 "sdxl-1024-v1-0": ("Sdxl 1024 V1 0", "Sdxl 1024 V1.0"),
                 "veo": ("Take 1 2", "Take 1 2")}                         # not in the id
        for mid, (name, expected) in cases.items():
            self.assertEqual(self.names([self.listed(mid, name)]), [expected], mid)

    def test_name_of_a_loosely_matched_model_is_not_taken(self):
        for slug, name in (("openai/gpt-4.5", "OpenAI: GPT 4.5"), ("openai/gpt-5.4-0314", "OpenAI: GPT 5.4 (older)")):
            other = parse(raw(slug, ["text"], name=name))
            self.assertEqual(self.names([self.listed("gpt-5-4", "Gpt 5.4")], other),
                             ["GPT 4.5", "Gpt 5.4"] if "4.5" in name else ["GPT 5.4"], name)

    def test_hand_written_name_comes_first(self):
        other = parse(raw("anthropic/claude-opus-5.6", ["text"], name="Anthropic: Claude Opus 5.6"))
        manual = self.listed("claude-opus-5-6", "Claude Opus 5 6 (hand)", "manual")
        for source in ("manual", "news-radar"):
            manual["source"] = source
            self.assertEqual(self.names([], [dict(m) for m in other], [dict(manual)]),
                             ["Claude Opus 5 6 (hand)"], source)


class Capabilities(unittest.TestCase):
    def litellm(self, mid, caps):
        return {"id": mid, "name": "Gemini 4 Carbon", "category": "llm", "source": "litellm",
                "capabilities": caps, "providers": [{"provider_id": "google", "pricing": {}}]}

    def test_second_source_adds_capabilities(self):
        for mid in ("google-gemini-4-carbon", "perplexity-google-gemini-4-carbon"):  # by id, by name
            other = parse(raw("google/gemini-4-carbon", ["text"], name="Google: Gemini 4 Carbon",
                              supports_reasoning=True))
            merged = md.merge([self.litellm(mid, ["function_calling"])], other, [], [], [])
            self.assertEqual([m["capabilities"] for m in merged], [["function_calling", "reasoning"]], mid)

    def test_other_category_keeps_its_capabilities(self):
        other = parse(raw("a/gemini-4-carbon", ["video"], name="Gemini 4 Carbon"))
        merged = md.merge([self.litellm("x", [])], other, [], [], [])
        self.assertEqual(merged[0]["capabilities"], [])


if __name__ == "__main__":
    unittest.main()
