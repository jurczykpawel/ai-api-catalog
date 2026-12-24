import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("merge_data", ROOT / "scripts" / "merge-data.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)


def fal(eid, category="text-to-video", released=None):
    meta = {"display_name": "Alpha 1", "category": category}
    if released:
        meta["date"] = released + "T10:00:00.000Z"
    return {"endpoint_id": eid, "metadata": meta}


def price(costs, *endpoints):
    """Pricing of the fal offer; costs: {endpoint_id: LiteLLM cost fields}."""
    endpoints = endpoints or [fal(eid) for eid in costs]
    litellm = {f"fal_ai/{eid}": {"litellm_provider": "fal_ai", **c} for eid, c in costs.items()}
    [model] = md.parse_fal({"models": list(endpoints)}, litellm)
    return model["providers"][0]["pricing"]


NO_PRICE = {"notes": "Check fal.ai for current pricing"}


class FalPrices(unittest.TestCase):
    def test_cheapest_resolution_is_the_price_and_the_dearest_is_noted(self):
        costs = {"output_cost_per_second": 0.11, "output_cost_per_second_480p": 0.05,
                 "output_cost_per_second_720p": 0.11, "output_cost_per_second_1080p": 0.246}
        self.assertEqual(price({"a/text-to-video": costs}), {"per_second": 0.05, "notes": "480p; 1080p: $0.246"})

    def test_default_rate_below_the_listed_resolutions_counts(self):
        costs = {"output_cost_per_second": 0.03, "output_cost_per_second_1080p": 0.24}
        self.assertEqual(price({"a/text-to-video": costs}), {"per_second": 0.03, "notes": "default; 1080p: $0.24"})

    def test_pixel_price_becomes_megapixel_price(self):
        self.assertEqual(price({"a": {"output_cost_per_pixel": 3e-08}}), {"per_megapixel": 0.03})

    def test_image_video_and_clip_prices(self):
        self.assertEqual(price({"a": {"output_cost_per_image": 0.08, "output_cost_per_pixel": 1e-08}}),
                         {"per_image": 0.08})
        self.assertEqual(price({"a": {"output_cost_per_video": 0.4}}), {"per_video": 0.4})
        clips = {"5s": {"360p": 0.15, "1080p": 0.4}, "8s": {"360p": 0.3}}
        self.assertEqual(price({"a": {"output_cost_per_video_clip": clips}}),
                         {"per_video": 0.15, "notes": "5s 360p; 5s 1080p: $0.4"})

    def test_creation_from_scratch_wins_then_image_to_video(self):
        ends = [fal("a/video-to-video", "video-to-video"), fal("a/image-to-video", "image-to-video"), fal("a/text-to-video")]
        costs = {e["endpoint_id"]: {"output_cost_per_second": p} for e, p in zip(ends, (0.1, 0.2, 0.3))}
        self.assertEqual(price(costs, *ends), {"per_second": 0.3})
        del costs["a/text-to-video"]
        self.assertEqual(price(costs, *ends), {"per_second": 0.2})

    def test_no_match_or_no_usable_price_keeps_the_text(self):
        self.assertEqual(price({"other": {"output_cost_per_second": 1}}, fal("a")), NO_PRICE)
        self.assertEqual(price({"a": {"output_cost_per_billable_unit": 1.0}}), NO_PRICE)
        self.assertEqual(price({"a": {"input_cost_per_token": 1e-6}}), NO_PRICE)

    def test_hand_written_price_comes_first(self):
        hand = {"id": "a", "name": "Alpha 1", "category": "video_generation", "source": "manual",
                "providers": [{"provider_id": "fal", "pricing": {"per_second": 9}, "available": True}]}
        fals = md.parse_fal({"models": [fal("a")]}, {"fal_ai/a": {"output_cost_per_second": 1}})
        [model] = md.merge([], [], fals, [], [hand])
        self.assertEqual([p["pricing"] for p in model["providers"]], [{"per_second": 9}])


def openrouter(slug, name, created="2026-11-09"):
    return {"slug": slug, "name": name, "output_modalities": ["video"], "created_at": created + "T00:00:00Z"}


def merged(ors, fals):
    out = md.merge([], md.parse_openrouter({"data": ors}), md.parse_fal({"models": fals}), [], [])
    return {m["id"]: m for m in out}


class NamesAndDates(unittest.TestCase):
    def test_name_that_says_nothing_keeps_the_brand(self):
        ors = [openrouter("kwaivgi/kling-v4.0", "Kling: Video 4.0"),
               openrouter("kwaivgi/kling-video-o1", "Kling: Video O1"),
               openrouter("minimax/hailuo-3", "MiniMax: H3"),
               openrouter("minimax/hailuo-3-max", "MiniMax: H3 Max"),
               openrouter("alibaba/wan-3.0", "Alibaba: Wan 3.0")]
        names = sorted(m["name"] for m in merged(ors, []).values())
        self.assertEqual(names, ["H3 Max", "Kling 4.0", "Kling O1", "MiniMax H3", "Wan 3.0"])

    def test_openrouter_kling_joins_the_existing_entry_with_the_earlier_date(self):
        out = merged([openrouter("kwaivgi/kling-v4.0", "Kling: Video 4.0")],
                     [{"endpoint_id": "kling/v4/text-to-video", "metadata": {
                         "display_name": "Kling 4.0 Text to Video", "category": "text-to-video",
                         "date": "2026-10-16T15:18:34Z"}}])
        self.assertEqual(list(out), ["kling-v4"])
        self.assertEqual(out["kling-v4"]["released"], "2026-10-16")


if __name__ == "__main__":
    unittest.main()
