#!/usr/bin/env python3
"""Build data/rankings.json: the compare presets, ordered by the Arena leaderboard.

Sources: lmarena-ai/leaderboard-dataset on Hugging Face (CC BY 4.0) for the order,
models.dev for release dates and model families
(image and video fall back to the dates the merge took from fal.ai and OpenRouter).
Usage: build-rankings.py [models.json] [rankings.json]
Exits non-zero when a source fails or a list comes out too short, so the caller can alert.
"""
import http.client
import io
import json
import re
import sys
import urllib.request
from datetime import date
from functools import lru_cache
from pathlib import Path

ARENA_DATASET = "lmarena-ai/leaderboard-dataset"
ARENA_TREE = f"https://huggingface.co/api/datasets/{ARENA_DATASET}/tree/main/"
ARENA_FILES = f"https://huggingface.co/datasets/{ARENA_DATASET}/resolve/main/"
ARENA_COLUMNS = {"model_name", "organization", "rank", "category", "leaderboard_publish_date"}
MODELS_DEV = "https://models.dev/api.json"

# preset: (leaderboard config, leaderboard category, catalog category, reasoning models only)
PRESETS = {
    "flagship": ("text", "overall", "llm", False),
    "coding": ("webdev", "overall", "llm", False),
    "reasoning": ("text", "expert", "llm", True),
    "image": ("text_to_image", "overall", "image_generation", False),
    "video": ("text_to_video", "overall", "video_generation", False),
}
MAX_MODELS, MIN_MODELS, PER_ORGANIZATION, FRESH_DAYS = 8, 4, 2, 60
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")
FIRST_PARTY = ("openai", "anthropic", "google", "xai", "deepseek", "mistral", "moonshotai",
               "alibaba", "meta", "minimax", "zai")


def clean_name(name):
    """Drop variant markers: "(Max)", "(720p)", a snapshot date suffix."""
    name = re.sub(r"\([^)]*\)", "", name)
    return re.sub(r"[-\s]+(20\d{6}|[01]\d[0-3]\d)$", "", name.strip()).strip()


def effort(name):
    """Position of the reasoning mode in "(High)", "(xHigh, 32K)"; None when the name gives none."""
    modes = [m.strip().lower() for group in re.findall(r"\(([^)]*)\)", name) for m in group.split(",")]
    return next((EFFORTS.index(m) for m in modes if m in EFFORTS), None)


def model_key(name):
    """Comparable form of a model name: "Claude Opus 5 6" == "claude-opus-5.6"."""
    key = re.sub(r"[^a-z0-9]", "", clean_name(name).lower())
    # Product lines Arena prefixes with a brand the catalog leaves out.
    return re.sub(r"^(dreamina(?=seedance)|gemini(?=nanobanana))", "", key)


def dev_index(data):
    """models.dev payload -> {model key: {family, released}}, the maker's entry first."""
    index = {}
    for provider in sorted(data, key=lambda p: p not in FIRST_PARTY):
        for m in data[provider].get("models", {}).values():
            if m.get("family") and len(m.get("release_date", "")) == 10:
                index.setdefault(model_key(m.get("name", "")),
                                 {"family": m["family"], "released": date.fromisoformat(m["release_date"])})
    return index


def _has_price(provider):
    return any(isinstance(v, (int, float)) for v in (provider.get("pricing") or {}).values())


def _best_entry(entries, organization):
    """Of several catalog entries for one model: priced and available, then sold by its maker."""
    def score(model):
        live = [p for p in model["providers"] if p.get("available")]
        return (any(_has_price(p) for p in live),
                any(p["provider_id"] == organization for p in live),
                len(live), -len(model["id"]))
    return max(entries, key=score)


def build_preset(rows, models, info, category, today, require_reasoning=False):
    """Return (chosen entries, skipped leaderboard models with the reason)."""
    catalog, elsewhere = {}, {}
    for m in models:
        key = model_key(m["name"])
        if m["category"] != category:
            elsewhere.setdefault(key, m["category"])
        elif not require_reasoning or "reasoning" in m.get("capabilities", []):
            catalog.setdefault(key, []).append(m)

    rows = sorted(rows, key=lambda r: r["rank"])
    ratings = [(model_key(r["model_name"]), effort(r["model_name"])) for r in rows]
    chosen, skipped, seen, families, per_org = [], [], set(), set(), {}
    for r in rows:
        if len(chosen) >= MAX_MODELS:
            break
        key, organization = model_key(r["model_name"]), r["organization"]
        if key in seen:
            continue
        seen.add(key)
        known = info.get(key)
        family = known["family"] if known else re.split(r"\d", key)[0]
        if family in families or per_org.get(organization, 0) >= PER_ORGANIZATION:
            continue

        # A rating in a weaker mode than this row's says nothing about which model is better
        mode = effort(r["model_name"]) or 0
        rated = {k for k, e in ratings if e is None or e >= mode}
        if category == "llm":
            newer = _fresh_successor(r["model_name"], known, info, catalog, rated, today)
        else:
            newer = _fresh_media(r["model_name"], info, catalog, rated, today)
        entries = catalog.get(newer or key)
        if not entries:
            reason = f"in catalog as {elsewhere[key]}" if key in elsewhere else "not in catalog"
            if require_reasoning and any(model_key(m["name"]) == key and m["category"] == category for m in models):
                reason = "no reasoning capability in catalog"
            skipped.append({"name": clean_name(r["model_name"]), "rank": int(r["rank"]), "reason": reason})
            continue
        best = _best_entry(entries, organization)
        families.add(family)
        per_org[organization] = per_org.get(organization, 0) + 1
        chosen.append({"id": best["id"], "name": best["name"], "arena_name": r["model_name"],
                       "rank": int(r["rank"]), "awaiting_rank": bool(newer)})
    return chosen, skipped


def _fresh_successor(name, known, info, catalog, rated, today):
    """Key of a just released model of the same family and class, not yet rated in as strong a mode, if any."""
    if not known:
        return None
    shape = re.sub(r"\d", "", model_key(name))  # "mini", "healthcare", "flash" make a different shape
    newer = [(info[k]["released"], k) for k in catalog
             if k in info and k not in rated and re.sub(r"\d", "", k) == shape
             and info[k]["family"] == known["family"]
             and info[k]["released"] > known["released"]
             and _version(catalog[k][0]["name"]) >= _version(name)  # models.dev re-dates old models
             and (today - info[k]["released"]).days <= FRESH_DAYS]
    return max(newer)[1] if newer else None


def _shape(key):
    """A media model name without its version: "Preview" does not make another model."""
    return re.sub(r"\d", "", key.replace("preview", ""))


def _version(name):
    numbers = [int(n) for n in re.findall(r"\d+", clean_name(name))]
    while numbers and not numbers[-1]:  # "4.0" is "4"
        numbers.pop()
    return numbers


def _fresh_media(name, info, catalog, rated, today):
    """Image and video: key of a higher version of the same name, just released and sold through an API."""
    shape, old, newer = _shape(model_key(name)), _version(name), []
    for key, entries in catalog.items():
        live = [m for m in entries if any(p.get("available") for p in m["providers"])]
        if not live or _shape(key) != shape or key.replace("preview", "") in rated:
            continue
        released = info[key]["released"] if key in info else min(
            (date.fromisoformat(m["released"]) for m in live if m.get("released")), default=None)
        version = _version(live[0]["name"])
        if released and version > old and (today - released).days <= FRESH_DAYS:
            newer.append((version, "preview" not in key, released, key))
    return max(newer)[-1] if newer else None


def keep_good(fresh, previous):
    """Replace a suspiciously short list with the previous one; return (presets, short names)."""
    merged, short = {}, []
    for name, preset in fresh.items():
        if len(preset["models"]) >= MIN_MODELS:
            merged[name] = preset
            continue
        short.append(name)
        if name in previous:
            merged[name] = previous[name]
    return merged, short


def _get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "ai-api-catalog"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def _get_json(url):
    return json.loads(_get(url))


def _read_parquet(data):
    """Rows of one leaderboard file, dates as YYYY-MM-DD text."""
    import pyarrow.parquet as pq  # only the refresh needs it; tests and the site run without

    table = pq.read_table(io.BytesIO(data))
    if missing := ARENA_COLUMNS - set(table.column_names):
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")
    rows = table.to_pylist()
    for row in rows:
        if isinstance(day := row["leaderboard_publish_date"], date):
            row["leaderboard_publish_date"] = day.isoformat()[:10]
    return rows


@lru_cache(maxsize=None)
def _config_rows(config):
    """All rows of the latest split, downloaded once per config; any failure is an OSError."""
    try:
        paths = sorted(e["path"] for e in _get_json(ARENA_TREE + config)
                       if re.fullmatch(r"latest-.*\.parquet", e["path"].rsplit("/", 1)[-1]))
        if not paths:
            raise ValueError("no latest-*.parquet files")
        return [row for path in paths for row in _read_parquet(_get(ARENA_FILES + path))]
    except (ValueError, KeyError, TypeError, http.client.HTTPException) as e:
        raise OSError(f"unreadable leaderboard: {e}") from e


def fetch_rows(config, category):
    return [r for r in _config_rows(config) if r["category"] == category]


def main(argv):
    root = Path(__file__).resolve().parent.parent
    models_path = Path(argv[1]) if len(argv) > 1 else root / "data" / "models.json"
    out_path = Path(argv[2]) if len(argv) > 2 else root / "data" / "rankings.json"
    models = json.loads(models_path.read_text())["models"]
    previous = json.loads(out_path.read_text())["presets"] if out_path.exists() else {}
    info = dev_index(_get_json(MODELS_DEV))

    fresh, boards = {}, {}
    for name, (config, board, category, reasoning) in PRESETS.items():
        if (config, board) not in boards:
            try:
                boards[config, board] = fetch_rows(config, board)
            except OSError as e:  # one board down: its lists stay as they were, the others refresh
                print(f"  ⚠ {config}/{board}: {e}")
                boards[config, board] = []
        rows = boards[config, board]
        chosen, skipped = build_preset(rows, models, info, category, date.today(), reasoning)
        fresh[name] = {"date": max((r["leaderboard_publish_date"] for r in rows), default=None),
                       "models": chosen}
        print(f"  {name}: " + ", ".join(f"{e['id']} #{e['rank']}" for e in chosen))
        for s in skipped:
            if s["rank"] <= 10:
                print(f"    skipped #{s['rank']} {s['name']}: {s['reason']}")

    presets, short = keep_good(fresh, previous)
    out_path.write_text(json.dumps({"source": "Arena", "url": "https://lmarena.ai",
                                    "license": "CC BY 4.0", "presets": presets},
                                   ensure_ascii=False, indent=2) + "\n")
    if short:
        print(f"  ✗ lists shorter than {MIN_MODELS}, previous kept: {', '.join(short)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
