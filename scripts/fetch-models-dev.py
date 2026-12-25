#!/usr/bin/env python3
"""
fetch-models-dev.py
Token prices per provider from models.dev (MIT), trimmed to the providers and fields the merge reads.
Exits non-zero without writing when the source fails, so the previous file stays.

Usage: python3 scripts/fetch-models-dev.py [data/models-dev-raw.json]
"""
import json
import sys
import urllib.request
from pathlib import Path

URL = "https://models.dev/api.json"
MAX_BYTES = 30 * 1024 * 1024
PROVIDERS = (
    "openai", "anthropic", "google", "xai", "mistral", "deepseek", "cohere", "minimax", "moonshotai", "zai",
    "alibaba", "amazon-bedrock", "azure", "google-vertex", "google-vertex-anthropic", "cloudflare-workers-ai",
    "databricks", "digitalocean", "nebius", "scaleway", "ovhcloud", "groq", "huggingface", "togetherai",
    "fireworks-ai", "cerebras", "deepinfra", "baseten", "novita-ai", "siliconflow", "opencode",
)


def _model(entry: dict) -> dict:
    cost = entry.get("cost") or {}
    out = {"name": entry.get("name", ""), "cost": {k: cost[k] for k in ("input", "output") if k in cost},
           "output": (entry.get("modalities") or {}).get("output", [])}
    if entry.get("status"):
        out["status"] = entry["status"]
    return out


def trim(data: dict) -> dict:
    missing = [p for p in PROVIDERS if not (data.get(p) or {}).get("models")]
    for provider in missing:
        print(f"  ⚠ models.dev: no provider '{provider}'")
    if len(missing) > len(PROVIDERS) / 2:
        raise ValueError(f"{len(missing)} of {len(PROVIDERS)} providers missing")
    return {"providers": {
        p: {"doc": data[p].get("doc", ""), "models": {i: _model(m) for i, m in sorted(data[p]["models"].items())}}
        for p in sorted(set(PROVIDERS) - set(missing))}}


def fetch(output_path: str):
    request = urllib.request.Request(URL, headers={"User-Agent": "ai-api-catalog"})
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("response over 30 MB")
    result = trim(json.loads(body))
    Path(output_path).write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"✓ models.dev: {sum(len(p['models']) for p in result['providers'].values())} offers → {output_path}")


if __name__ == "__main__":
    fetch(sys.argv[1] if len(sys.argv) > 1 else "data/models-dev-raw.json")
