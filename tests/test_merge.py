import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("merge_data", ROOT / "scripts" / "merge-data.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)


def llm(*keys):
    """LiteLLM entries, parsed."""
    return md.parse_litellm({k: {"litellm_provider": k.split("/")[0], "mode": "chat",
                                 "input_cost_per_token": 1e-6} for k in keys})


def openrouter(slug, name, prompt="0.000001", free=False):
    return {"slug": slug, "name": name, "output_modalities": ["text"],
            "endpoint": {"is_free": free, "variant": "free" if free else "standard",
                         "pricing": {"prompt": prompt, "completion": prompt}}}


def fal(eid, name, category="text-to-video"):
    return {"endpoint_id": eid, "metadata": {"display_name": name, "category": category}}


def merged(litellm=(), ors=(), fals=(), hf=(), manual=()):
    result = md.merge(list(litellm), md.parse_openrouter({"data": list(ors)}), md.parse_fal({"models": list(fals)}),
                      md.parse_huggingface({"models": list(hf)}), list(manual))
    return {m["id"]: m for m in result}


def hand(mid, name, provider):
    return {"id": mid, "name": name, "category": "llm", "source": "manual",
            "providers": [{"provider_id": provider, "pricing": {}}]}


def providers(model):
    return {p["provider_id"] for p in model["providers"]}


class SameName(unittest.TestCase):
    def test_versions_with_swapped_digits_stay_apart(self):
        models = merged(ors=[openrouter("z-ai/glm-4.5", "Z.ai: GLM 4.5")],
                        manual=[hand("z-ai-glm-5-4", "GLM 5.4", "together")])
        self.assertEqual(providers(models["z-ai-glm-5-4"]), {"together"})
        self.assertEqual(providers(models["z-ai-glm-4-5"]), {"openrouter"})

    def test_word_order_does_not_matter(self):
        models = merged(ors=[openrouter("a/x", "Claude Haiku 4.5")],
                        manual=[hand("claude", "Claude 4.5 Haiku", "anthropic")])
        self.assertEqual(providers(models["claude"]), {"anthropic", "openrouter"})

    def test_dates_05_06_and_06_05_stay_apart(self):
        models = merged(llm("gemini/gemini-2.5-pro-preview-05-06", "gemini/gemini-2.5-pro-preview-06-05"))
        self.assertEqual(len(models), 2)


class Mappings(unittest.TestCase):
    def test_another_version_gets_its_own_entry(self):
        models = merged(
            ors=[openrouter("anthropic/claude-opus-4", "Anthropic: Claude Opus 4")],
            fals=[fal("fal-ai/minimax/video-01", "MiniMax Video 01")],
            hf=[{"id": "openai/whisper-large-v3", "pipeline_tag": "automatic-speech-recognition"}],
            manual=[hand("claude-opus-4-6", "Claude Opus 4.6", "anthropic"),
                    hand("hailuo-2-3", "Hailuo 2.3", "minimax"),
                    hand("whisper-large-v3-turbo", "Whisper Large v3 Turbo", "groq")])
        self.assertEqual(len(models), 6)
        self.assertIn("claude-opus-4", models)
        for mid in ("claude-opus-4-6", "hailuo-2-3", "whisper-large-v3-turbo"):
            self.assertEqual(len(models[mid]["providers"]), 1, mid)

    def test_one_deepseek_v3(self):
        models = merged(llm("deepseek/deepseek-chat"),
                        ors=[openrouter("deepseek/deepseek-chat", "DeepSeek: DeepSeek V3")],
                        manual=[hand("deepseek-chat", "DeepSeek V3", "deepseek")])
        self.assertEqual({m["name"] for m in models.values()}, {"DeepSeek V3", "Deepseek Chat"})
        self.assertIn("openrouter", providers(models["deepseek-chat"]))


class FreeAndPaid(unittest.TestCase):
    def test_price_is_ordinary_and_free_tier_is_kept_in_both_orders(self):
        paid = openrouter("z-ai/glm-5.3", "Z.ai: GLM 5.3")
        free = openrouter("z-ai/glm-5.3", "Z.ai: GLM 5.3 (free)", prompt="0", free=True)
        for order in ((paid, free), (free, paid)):
            provider, = merged(ors=order)["z-ai-glm-5-3"]["providers"]
            self.assertEqual(provider["pricing"]["input_per_1m"], 1.0)
            self.assertEqual((provider.get("free_api"), provider.get("free_type")), (True, "tier"))

    def test_free_only_model_stays_open(self):
        provider, = merged(ors=[openrouter("a/x", "X", prompt="0", free=True)])["a-x"]["providers"]
        self.assertEqual(provider["free_type"], "open")


class EmptyFalNames(unittest.TestCase):
    def test_name_comes_from_another_variant_or_the_id(self):
        models = merged(fals=[fal("fal-ai/veo3/image-to-video", "Veo3", "image-to-video"),
                              fal("fal-ai/veo3", "Veo 3"),
                              fal("fal-ai/phota/edit", "Phota", "image-to-image"),
                              fal("fal-ai/phota", "Phota Text to Image", "text-to-image"),
                              fal("fal-ai/image-editing/baby-version", "Image Editing", "image-to-image")],
                        manual=[hand("veo-3", "Veo 3", "google")])
        self.assertEqual(providers(models["veo-3"]), {"google", "fal"})
        self.assertEqual(models["phota"]["name"], "Phota")
        self.assertEqual(models["image-editing-baby-version"]["name"], "Image Editing Baby Version")


if __name__ == "__main__":
    unittest.main()
