#!/usr/bin/env python3
"""
build-index.py
Writes models/{id}.json and models-index.json from models.json.

Usage: python3 scripts/build-index.py <models.json> <output directory>
"""
import json
import re
import sys
from pathlib import Path

SAFE_ID = re.compile(r"[A-Za-z0-9._~-]+")


def main(source: str, target: str):
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    merged = data["models"]
    output_dir = Path(target)
    models_dir = output_dir / "models"
    models_dir.mkdir(parents=True, exist_ok=True)

    skipped = []
    for model in merged:
        # ids come from outside: only a plain file name is written
        if not SAFE_ID.fullmatch(model["id"]) or not model["id"].strip("."):
            skipped.append(model["id"])
            continue
        model_path = models_dir / f"{model['id']}.json"
        with open(model_path, "w", encoding="utf-8") as f:
            json.dump(model, f, ensure_ascii=False, indent=2)

    print(f"✓ Individual files: {len(merged) - len(skipped)} plików w {models_dir}/")
    if skipped:
        print(f"⚠ Bez osobnego pliku (id): {', '.join(map(repr, skipped))}")

    # Lekki indeks do discovery: tylko pola potrzebne do wyszukania modelu
    index = []
    for m in merged:
        best_price = None
        has_free_api = False
        for p in m.get("providers", []):
            if not p.get("available"):
                continue
            if p.get("free_api"):
                has_free_api = True
            pricing = p.get("pricing") or {}
            for key in ("input_per_1m", "per_image", "per_second", "per_video",
                        "per_video_5s", "per_video_6s", "per_minute", "per_song", "per_megapixel", "per_1m_chars"):
                if key in pricing:
                    v = pricing[key]
                    if best_price is None or v < best_price:
                        best_price = v
                    break

        index.append({
            "id":              m["id"],
            "name":            m["name"],
            "category":        m.get("category"),
            "capabilities":    m.get("capabilities", []),
            "open_source":     m.get("open_source", False),
            "local_available": m.get("local_available", False),
            "free_api":        has_free_api,
            "providers":       [p["provider_id"] for p in m.get("providers", []) if p.get("available")],
            "best_price":      best_price,
            "tags":            m.get("tags", []),
        })

    index_output = {
        "updated_at": data["updated_at"],
        "count": len(index),
        "models": index,
    }
    index_path = output_dir / "models-index.json"
    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(index_output, f, ensure_ascii=False, indent=2)

    index_kb = index_path.stat().st_size // 1024
    print(f"✓ Search index:     {index_path} ({index_kb} KB)")


if __name__ == "__main__":
    main(*sys.argv[1:])
