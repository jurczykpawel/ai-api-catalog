import importlib.util
import json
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


class Parentheses(unittest.TestCase):
    def names(self, *names):
        return sorted(m["name"] for m in merged(manual=[hand(f"m{i}", n, f"p{i}") for i, n in enumerate(names)]).values())

    def test_another_release_or_price_gets_its_own_entry(self):
        for a, b in [("Qwen3.8 Max (0803)", "Qwen3.8 Max (0902)"), ("Claude Opus 5 (Fast)", "Claude Opus 5"),
                     ("GPT-4o (2024-08-06)", "GPT-4o"), ("Command R (08-2024)", "Command R"),
                     ("GPT-4 (older v0314)", "GPT-4"), ("DeepSeek R1 (Basic)", "DeepSeek R1"),
                     ("Llama 3 8B (Base)", "Llama 3 8B"), ("Recraft V4 (Vector)", "Recraft V4")]:
            self.assertEqual(self.names(a, b), sorted([a, b]))

    def test_other_suffixes_still_join(self):
        for suffix in ["free", "batch", "TEE", "EU", "latest", "HF version", "Gemini 2.5 Flash Image", "Preview"]:
            self.assertEqual(len(self.names("X 1", f"X 1 ({suffix})")), 1, suffix)

    def test_the_old_id_stays_with_the_plain_version(self):
        models = merged(llm("cohere_chat/command-r"),
                        [openrouter("cohere/command-r-08-2024", "Cohere: Command R (08-2024)"),
                         openrouter("anthropic/claude-opus-5-fast", "Anthropic: Claude Opus 5 (Fast)", "0.00001"),
                         openrouter("anthropic/claude-opus-5", "Anthropic: Claude Opus 5")])
        self.assertEqual(sorted(models), ["anthropic-claude-opus-5", "anthropic-claude-opus-5-fast",
                                          "cohere-command-r-08-2024", "cohere_chat-command-r"])
        self.assertEqual(models["anthropic-claude-opus-5-fast"]["providers"][0]["pricing"]["input_per_1m"], 10)

    def test_the_plain_opencode_qwen_joins_the_plain_entry_not_a_dated_one(self):
        raw = {"models": [{"id": "qwen3-8-max", "name": "Qwen3.8 Max", "category": "llm", "_api_id": "qwen3.8-max"}]}
        got = md.merge([], [], [], [], [hand("qwen-0902", "Qwen3.8 Max (0902)", "openrouter"),
                                        hand("fireworks-qwen3p8-max", "Qwen 3.8 Max", "fireworks")],
                       opencode_models=md.parse_curated(raw, "opencode"))
        self.assertEqual({m["id"]: providers(m) for m in got},
                         {"qwen-0902": {"openrouter"}, "fireworks-qwen3p8-max": {"fireworks", "opencode"}})

    def test_two_sources_of_one_release_keep_its_mark_in_the_name(self):
        other = {**hand("b", "X 1 (Fast)", "kie"), "_or_name": "X 1 (Fast)"}
        models = md.merge([], [other], [], [], [hand("a", "x 1 (fast)", "fal")])
        self.assertEqual([m["name"] for m in models], ["X 1 (Fast)"])


class HandPrices(unittest.TestCase):
    def test_deepseek_v3_takes_its_openrouter_price_from_openrouter(self):
        manual = [m for m in json.loads((ROOT / "data" / "models-manual.json").read_text())["models"]
                  if m["id"] == "deepseek-chat"]
        models = merged(ors=[openrouter("deepseek/deepseek-chat", "DeepSeek: DeepSeek V3", "0.000002")], manual=manual)
        offers = [p for p in models["deepseek-chat"]["providers"] if p["provider_id"] == "openrouter"]
        self.assertEqual([p["pricing"] for p in offers], [{"input_per_1m": 2, "output_per_1m": 2}])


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
