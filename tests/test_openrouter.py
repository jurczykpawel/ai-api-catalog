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
