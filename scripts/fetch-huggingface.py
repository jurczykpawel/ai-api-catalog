#!/usr/bin/env python3
"""
fetch-huggingface.py
Pobiera top modele open-source z HuggingFace Hub API.
Nie wymaga tokena (opcjonalnie HF_TOKEN dla wyższych limitów).

Filtruje do modeli z Inference API lub godnych local-run.
Radar dokłada świeże modele bazowe (znane laboratoria + trending) i trzyma je na stałe.
Zapisuje jako data/huggingface-raw.json.

Użycie:
  python3 scripts/fetch-huggingface.py [ścieżka-wyjściowa]
"""

import json, re, sys, os, urllib.error, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

HF_API = "https://huggingface.co/api/models"
OUTPUT_DEFAULT = "data/huggingface-raw.json"

# pipeline_tag → nasza kategoria
PIPELINE_MAP = {
    "text-to-image":               "image_generation",
    "text-to-video":               "video_generation",
    "image-to-video":              "video_generation",
    "text-to-speech":              "audio_tts",
    "automatic-speech-recognition":"audio_stt",
    "text-generation":             "llm",
    "text2text-generation":        "llm",
    "feature-extraction":          "embedding",
    "audio-generation":            "music_generation",
    # tylko radar (lista "najczęściej pobierane" o nie nie pyta)
    "image-text-to-text":          "llm",
    "image-to-image":              "image_generation",
}

# Ile top modeli brać z każdej kategorii
LIMITS = {
    "text-to-image":                30,
    "text-to-video":                15,
    "image-to-video":               10,
    "text-to-speech":               10,
    "automatic-speech-recognition": 10,
    "text-generation":              25,
    "feature-extraction":           10,
    "audio-generation":             5,
}

# Minimalny próg downloads
MIN_DOWNLOADS = 5_000

# Pomijamy modele-finetune/quantize (te nie mają własnej wartości w katalogu)
SKIP_TAGS = {"gguf", "ggml", "awq", "gptq", "mlx"}

# library_name które nas interesują (pomijamy np. peft, bnb)
GOOD_LIBRARIES = {"diffusers", "transformers", "sentence-transformers", "huggingface_hub", None}


# ── Radar nowych modeli ──
LAB_ORGS = [
    "mistralai", "deepseek-ai", "Qwen", "moonshotai", "zai-org", "meta-models", "meta-llama",
    "google", "nvidia", "microsoft", "black-forest-labs", "Lightricks", "ideogram-ai",
    "MiniMaxAI", "openai", "tencent", "stabilityai", "ibm-granite", "allenai", "CohereLabs",
]
RADAR_DAYS = 30
LAB_MIN_LIKES = 50        # odsiewa poboczne publikacje badawcze laboratoriów
TRENDING_MIN_LIKES = 200  # poniżej na liście trending są głównie eksperymenty
DERIVATIVE_TAG = re.compile(r"base_model:(quantized|finetune|adapter|merge|drafter):")
DERIVATIVE_NAME = re.compile(
    r"(?<![a-z0-9])(gguf|ggml|awq|gptq|mlx|onnx|comfy|executorch|bnb|nf4|nvfp4|fp4|fp8|int4|int8|bf16|\d+bit"
    r"|uncensored|abliterated|heretic)(?![a-z0-9])", re.IGNORECASE)


def get_json(url: str, token: str | None = None):
    headers = {"User-Agent": "ai-api-catalog/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as resp:
        return json.loads(resp.read())


def is_base_model(m: dict) -> bool:
    org = m["id"].split("/")[0]
    # wydanie dostrojone przez autora bazy to osobny, oficjalny model
    tags = [t for t in m.get("tags", []) if not t.startswith(f"base_model:finetune:{org}/")]
    return (
        m.get("pipeline_tag") in PIPELINE_MAP
        and not m.get("private")
        and m.get("gated") in (None, False, "auto")
        and not SKIP_TAGS & set(tags)
        and not any(DERIVATIVE_TAG.match(t) for t in tags)
        and not DERIVATIVE_NAME.search(m["id"].split("/")[-1])
        # przeróbki społeczności pod ComfyUI często nie mają tagu base_model
        and not ("comfyui" in tags and org not in LAB_ORGS)
    )


def radar(previous: list, token: str | None) -> list:
    """Nowe modele bazowe z ostatnich RADAR_DAYS dni + wszystkie znalezione wcześniej."""
    cutoff = (datetime.now(timezone.utc) - timedelta(days=RADAR_DAYS)).isoformat()
    queries = [({"author": org, "sort": "createdAt", "direction": "-1", "limit": 200}, LAB_MIN_LIKES)
               for org in LAB_ORGS]
    queries.append(({"sort": "trendingScore", "limit": 300}, TRENDING_MIN_LIKES))

    found, answered = {}, False
    for params, min_likes in queries:
        try:
            models = get_json(HF_API + "?" + urllib.parse.urlencode({**params, "full": "true"}), token)
        except Exception as e:
            print(f"  ✗ radar {params.get('author', 'trending')}: {e}", file=sys.stderr)
            continue
        answered = True
        for m in models:
            if m.get("createdAt", "") >= cutoff and m.get("likes", 0) >= min_likes and is_base_model(m):
                found[m["id"]] = m

    # Bez tokena HF odpowiada na skasowane repo 401, nie 404
    gone = (401, 404) if answered else (404,)
    for old in previous:
        if old["id"] in found:
            continue
        try:
            found[old["id"]] = get_json(f"{HF_API}/{old['id']}", token)
        except urllib.error.HTTPError as e:
            if e.code not in gone:
                found[old["id"]] = old
        except Exception:
            found[old["id"]] = old

    for m in found.values():
        m["_radar"] = True
        m["_our_category"] = PIPELINE_MAP.get(m.get("pipeline_tag"))
    return list(found.values())


def hf_fetch(pipeline_tag: str, limit: int, token: str | None) -> list:
    params = {
        "pipeline_tag": pipeline_tag,
        "sort": "downloads",
        "direction": "-1",
        "limit": min(limit * 3, 100),  # fetch more, filter later
    }
    url = HF_API + "?" + urllib.parse.urlencode(params)
    models = get_json(url, token)

    # Filter
    filtered = []
    for m in models:
        if m.get("private") or m.get("gated"):
            continue
        if m.get("downloads", 0) < MIN_DOWNLOADS:
            continue

        tags = set(m.get("tags", []))
        if tags & SKIP_TAGS:
            continue

        lib = m.get("library_name")
        if lib not in GOOD_LIBRARIES:
            continue

        filtered.append(m)
        if len(filtered) >= limit:
            break

    return filtered


def fetch(output_path: str):
    token = os.environ.get("HF_TOKEN")

    print("→ Pobieranie modeli z HuggingFace Hub API...")
    all_results = []

    for pipeline_tag, limit in LIMITS.items():
        try:
            models = hf_fetch(pipeline_tag, limit, token)
            for m in models:
                m["_our_category"] = PIPELINE_MAP[pipeline_tag]
            all_results.extend(models)
            print(f"  {pipeline_tag}: {len(models)} modeli")
        except Exception as e:
            print(f"  ✗ {pipeline_tag}: {e}", file=sys.stderr)

    out_path = Path(output_path)
    previous = []
    if out_path.exists():
        saved = json.loads(out_path.read_text(encoding="utf-8"))
        previous = [m for m in saved["models"] if m.get("_radar")]
    new = radar(previous, token)
    print(f"  radar: {len(new)} modeli")
    all_results = list({m["id"]: m for m in all_results + new}.values())

    print(f"✓ Razem: {len(all_results)} modeli z HuggingFace")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({"models": all_results}, f, ensure_ascii=False, indent=2)

    print(f"✓ Zapisano: {out_path}")
    return all_results


if __name__ == "__main__":
    output = sys.argv[1] if len(sys.argv) > 1 else OUTPUT_DEFAULT
    fetch(output)
