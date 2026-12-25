import contextlib
import importlib.util
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


md = _load("merge_data", "merge-data.py")
fetch = _load("fetch_models_dev", "fetch-models-dev.py")


def model(mid, name, providers=(), category="llm"):
    return {"id": mid, "name": name, "category": category, "providers": list(providers)}


def offer(name, inp=5, out=25, **extra):
    return {"name": name, "cost": {"input": inp, "output": out}, "output": ["text"], **extra}


def add(models, provider, offers):
    md.add_models_dev(models, {"providers": {provider: {"doc": "https://docs.example/p", "models": offers}}})
    return [p for m in models for p in m["providers"]]


class Matching(unittest.TestCase):
    def test_regional_variants_give_one_offer_with_the_global_price(self):
        got = add([model("claude-opus-5-6", "Claude Opus 5.6")], "amazon-bedrock", {
            "us.anthropic.claude-opus-5-6": offer("Claude Opus 5.6 (US)", 4.4, 22),
            "global.anthropic.claude-opus-5-6": offer("Claude Opus 5.6 (Global)", 4, 20)})
        self.assertEqual(got, [{"provider_id": "bedrock", "pricing": {"input_per_1m": 4, "output_per_1m": 20},
                                "url": "https://docs.example/p", "available": True,
                                "notes": "global.anthropic.claude-opus-5-6"}])

    def test_a_longer_name_is_another_model(self):
        models = [model("glm-5-3", "GLM 5.3"), model("glm-5-3-flash", "GLM 5.3 Flash")]
        add(models, "zai", {"glm-5.3-flash": offer("GLM-5.3-Flash")})
        self.assertEqual([len(m["providers"]) for m in models], [0, 1])

    def test_variants_with_their_own_price_stay_out(self):
        for mid, name in [("claude-opus-5-fast", "Claude Opus 5 Fast"), ("claude-opus-5", "Claude Opus 5 (Fast)"),
                          ("claude-opus-5-batch", "Claude Opus 5"), ("claude-opus-5-preview", "Claude Opus 5 Preview"),
                          ("claude-opus-5-20260101", "Claude Opus 5 (2026-01-01)")]:
            self.assertEqual(add([model("claude-opus-5", "Claude Opus 5")], "azure", {mid: offer(name)}), [], mid)

    def test_a_moving_alias_stays_out(self):
        self.assertEqual(add([model("~glm-latest", "GLM Latest")], "fireworks-ai",
                             {"accounts/fireworks/routers/glm-latest": offer("GLM Latest")}), [])

    def test_the_name_overrules_a_shorter_id(self):
        got = add([model("kimi-k3-1", "Kimi K3.1")], "amazon-bedrock",
                      {"us.moonshotai.kimi-k3.1": offer("Kimi K3.1 Pro Highspeed (US)")})
        self.assertEqual(got, [])

    def test_a_dated_entry_is_not_found_by_its_undated_id(self):
        models = [model("qwen-qwen3-8-max", "Qwen3.8 Max (0803)"), model("fireworks-qwen3p8-max", "Qwen 3.8 Max")]
        add(models, "alibaba", {"qwen3.8-max": offer("Qwen3.8 Max")})
        self.assertEqual([len(m["providers"]) for m in models], [0, 1])

    def test_two_possible_models_are_skipped(self):
        models = [model("a-glm-5", "GLM 5"), model("glm-5", "Glm-5")]
        self.assertEqual(add(models, "zai", {"glm-5": offer("GLM 5")}), [])

    def test_provider_spellings(self):
        for provider, mid in [("fireworks-ai", "accounts/fireworks/models/glm-5p3"), ("databricks", "databricks-glm-5-3"),
                              ("google-vertex-anthropic", "glm-5.3@default"), ("amazon-bedrock", "zai.glm-5.3-v1:0")]:
            self.assertEqual(len(add([model("z-ai-glm-5-3", "GLM 5.3")], provider, {mid: offer("x")})), 1, mid)


class Offers(unittest.TestCase):
    def one(self, providers):
        return add([model("gpt-6", "GPT-6", providers)], "openai", {"gpt-6": offer("GPT-6", 2, 8)})

    def test_provider_without_a_number_gets_one_and_keeps_the_rest(self):
        got = self.one([{"provider_id": "openai", "pricing": {"notes": "see site"}, "url": "u", "available": False}])
        self.assertEqual(got, [{"provider_id": "openai", "url": "u", "available": False,
                                "pricing": {"notes": "see site", "input_per_1m": 2, "output_per_1m": 8}}])

    def test_priced_provider_is_untouched(self):
        old = {"provider_id": "openai", "pricing": {"input_per_1m": 9}, "url": "u", "available": True}
        self.assertEqual(self.one([dict(old)]), [old])

    def test_unusable_offers_and_unknown_models_are_skipped(self):
        for bad in [offer("GPT-6", status="deprecated"), offer("GPT-6", 0, 8), offer("GPT-6", 2, 0),
                    offer("GPT-6", cost={}), offer("GPT-6", output=["image"])]:
            self.assertEqual(add([model("gpt-6", "GPT-6")], "openai", {"gpt-6": bad}), [], bad)
        self.assertEqual(add([model("gpt-6", "GPT-6", category="embedding")], "openai",
                                 {"gpt-6": offer("GPT-6")}), [])
        models = [model("gpt-6", "GPT-6")]
        add(models, "openai", {"gpt-7": offer("GPT-7")})
        self.assertEqual(len(models), 1)


class OpenCode(unittest.TestCase):
    UNKNOWN = {"notes": "pricing unknown — update PRICING dict"}

    def priced(self, api_id, offers, pricing=None):
        raw = {"models": [{"id": api_id.replace(".", "-"), "name": "N", "category": "llm", "_api_id": api_id,
                           "pricing": pricing or dict(self.UNKNOWN)}]}
        models = md.parse_curated(raw, "opencode")
        md.price_opencode(models, {"providers": {"opencode": {"models": offers}}})
        self.assertEqual(models[0]["pricing"], models[0]["providers"][0]["pricing"])  # both are published
        return models[0]["providers"][0]["pricing"]

    def test_the_exact_api_id_gives_the_price_and_drops_the_note(self):
        self.assertEqual(self.priced("glm-5.3", {"glm-5.3": offer("GLM", 1, 4)}), {"input_per_1m": 1, "output_per_1m": 4})

    def test_without_a_usable_price_the_visitor_gets_a_neutral_text(self):
        for offers in [{}, {"glm-5-3": offer("GLM")}, {"glm-5.3-fast": offer("GLM")}, {"glm-5.3": offer("GLM", 0, 0)},
                       {"glm-5.3": offer("GLM", status="deprecated")}]:
            self.assertEqual(self.priced("glm-5.3", offers), {"notes": "See price on opencode.ai"}, offers)
        self.assertEqual(self.priced("glm-5.3", {}, {"input_per_1m": 2}), {"input_per_1m": 2})

    def test_opencode_prices_never_reach_other_offers_or_models_by_name(self):
        models = [model("glm-5-3", "GLM 5.3", [{"provider_id": "zai", "pricing": {}}])]
        self.assertEqual(add(models, "opencode", {"glm-5.3": offer("GLM 5.3")}), [{"provider_id": "zai", "pricing": {}}])

    def test_the_fetched_file_carries_the_neutral_text(self):
        source = _load("fetch_opencode", "fetch-opencode.py")
        api = io.BytesIO(b'{"data": [{"id": "brand-new-model"}]}')
        with tempfile.TemporaryDirectory() as tmp, mock.patch("urllib.request.urlopen", return_value=api), \
                contextlib.redirect_stdout(io.StringIO()):
            got = source.fetch(f"{tmp}/raw.json")
        self.assertEqual(got[0]["pricing"], {"notes": "See price on opencode.ai"})

    def test_the_source_is_fetched(self):
        self.assertIn("opencode", fetch.PROVIDERS)


class Fetch(unittest.TestCase):
    def run(self, result=None):
        with contextlib.redirect_stdout(io.StringIO()):
            return super().run(result)

    def payload(self, ids):
        entry = {"name": "M", "cost": {"input": 1, "output": 2, "cache_read": 3},
                 "modalities": {"output": ["text"]}, "extra": 1}
        return {i: {"doc": "https://d", "env": [], "models": {"b": entry, "a": entry}} for i in ids}

    def test_keeps_only_listed_providers_and_needed_fields_in_stable_order(self):
        got = fetch.trim(self.payload([*fetch.PROVIDERS, "other"]))["providers"]
        self.assertEqual(list(got), sorted(fetch.PROVIDERS))
        self.assertEqual(list(got["openai"]["models"]), ["a", "b"])
        self.assertEqual(got["openai"]["models"]["a"], {"name": "M", "cost": {"input": 1, "output": 2}, "output": ["text"]})

    def test_more_than_half_missing_is_an_error(self):
        half = len(fetch.PROVIDERS) // 2
        self.assertTrue(fetch.trim(self.payload(fetch.PROVIDERS[half:])))
        with self.assertRaises(ValueError):
            fetch.trim(self.payload(fetch.PROVIDERS[half + 1:]))


if __name__ == "__main__":
    unittest.main()
