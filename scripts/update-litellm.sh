#!/bin/bash
# ─────────────────────────────────────────────────────────────────
# update-litellm.sh
# Pobiera aktualne dane ze wszystkich źródeł i generuje models.json.
# Uruchamiaj raz w tygodniu (np. przez cron lub n8n).
#
# Użycie:
#   cd projects/ai-api-catalog
#   bash scripts/update-litellm.sh
# ─────────────────────────────────────────────────────────────────

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(dirname "$SCRIPT_DIR")"
DATA_DIR="$ROOT_DIR/data"
LITELLM_URL="https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"

# Plik z nazwami źródeł których fetch całkiem padł (→ stale cache). Czytany przez CI → ntfy.
FAILURES_FILE="$DATA_DIR/_fetch-failures.txt"
rm -f "$FAILURES_FILE"

# fetch_with_retry <name> <command...>
# Runs command up to 3 times with 30s backoff. Falls back to cached file on all failures.
fetch_with_retry() {
  local name="$1"
  shift
  local attempt=1
  while [ $attempt -le 3 ]; do
    if "$@"; then
      return 0
    fi
    echo "  ⚠ $name: attempt $attempt/3 failed"
    if [ $attempt -lt 3 ]; then
      echo "  ↻ Retry za 30s..."
      sleep 30
    fi
    attempt=$((attempt + 1))
  done
  echo "  ✗ $name: wszystkie próby nieudane — używam istniejącego pliku cache"
  echo "$name" >> "$FAILURES_FILE"
  return 0
}

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  AI API Catalog — tygodniowy update"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

echo ""
echo "[1/10] Pobieranie LiteLLM..."
fetch_with_retry "LiteLLM" curl -s --fail "$LITELLM_URL" -o "$DATA_DIR/litellm-raw.json"
echo "✓ litellm-raw.json (lub cache, jeśli fetch zawiódł)"

echo ""
echo "[2/10] Pobieranie OpenRouter..."
fetch_with_retry "OpenRouter" python3 "$SCRIPT_DIR/fetch-openrouter.py" "$DATA_DIR/openrouter-raw.json"

echo ""
echo "[3/10] Pobieranie fal.ai..."
if [ -n "$FAL_PREFETCHED" ]; then
  echo "✓ fal.ai — pobrano wcześniej przez SSH, pomijam"
else
  fetch_with_retry "fal.ai" python3 "$SCRIPT_DIR/fetch-fal.py" "$DATA_DIR/fal-raw.json"
fi

echo ""
echo "[4/10] Pobieranie HuggingFace..."
fetch_with_retry "HuggingFace" python3 "$SCRIPT_DIR/fetch-huggingface.py" "$DATA_DIR/huggingface-raw.json"

echo ""
echo "[5/10] Pobieranie AIMLAPI..."
fetch_with_retry "AIMLAPI" python3 "$SCRIPT_DIR/fetch-aimlapi.py" "$DATA_DIR/aimlapi-raw.json"

echo ""
echo "[6/10] Pobieranie piapi.ai (curated)..."
python3 "$SCRIPT_DIR/fetch-piapi.py" "$DATA_DIR/piapi-raw.json"

echo ""
echo "[7/10] Pobieranie WaveSpeed (curated)..."
python3 "$SCRIPT_DIR/fetch-wavespeed.py" "$DATA_DIR/wavespeed-raw.json"

echo ""
echo "[8/10] Pobieranie kie.ai + Runway ML + Replicate + Fireworks + MiniMax + Bedrock + OpenCode (curated/API)..."
python3 "$SCRIPT_DIR/fetch-kie.py" "$DATA_DIR/kie-raw.json"
python3 "$SCRIPT_DIR/fetch-minimax.py" "$DATA_DIR/minimax-raw.json"
python3 "$SCRIPT_DIR/fetch-bedrock.py" "$DATA_DIR/bedrock-raw.json"
python3 "$SCRIPT_DIR/fetch-runway.py" "$DATA_DIR/runway-raw.json"
fetch_with_retry "OpenCode" python3 "$SCRIPT_DIR/fetch-opencode.py" "$DATA_DIR/opencode-raw.json"
if [ -n "$REPLICATE_API_TOKEN" ]; then
  python3 "$SCRIPT_DIR/fetch-replicate.py" "$DATA_DIR/replicate-raw.json"
else
  echo "  ⚠ Brak REPLICATE_API_TOKEN — pomijam Replicate"
fi
if [ -n "$FIREWORKS_API_KEY" ]; then
  python3 "$SCRIPT_DIR/fetch-fireworks.py" "$DATA_DIR/fireworks-raw.json"
else
  echo "  ⚠ Brak FIREWORKS_API_KEY — używam istniejącego fireworks-raw.json"
fi

echo ""
echo "[9/10] Pobieranie models.dev..."
fetch_with_retry "models.dev" python3 "$SCRIPT_DIR/fetch-models-dev.py" "$DATA_DIR/models-dev-raw.json"

echo ""
echo "[10/10] Merge + walidacja..."
python3 "$SCRIPT_DIR/merge-data.py" \
    --litellm     "$DATA_DIR/litellm-raw.json" \
    --openrouter  "$DATA_DIR/openrouter-raw.json" \
    --fal         "$DATA_DIR/fal-raw.json" \
    --huggingface "$DATA_DIR/huggingface-raw.json" \
    --aimlapi     "$DATA_DIR/aimlapi-raw.json" \
    --piapi       "$DATA_DIR/piapi-raw.json" \
    --wavespeed   "$DATA_DIR/wavespeed-raw.json" \
    --kie         "$DATA_DIR/kie-raw.json" \
    --runway      "$DATA_DIR/runway-raw.json" \
    --replicate   "$DATA_DIR/replicate-raw.json" \
    --fireworks   "$DATA_DIR/fireworks-raw.json" \
    --minimax     "$DATA_DIR/minimax-raw.json" \
    --bedrock     "$DATA_DIR/bedrock-raw.json" \
    --opencode    "$DATA_DIR/opencode-raw.json" \
    --models-dev  "$DATA_DIR/models-dev-raw.json" \
    --manual      "$DATA_DIR/models-manual.json" \
    --output      "$DATA_DIR/models.json"

python3 "$SCRIPT_DIR/validate-schema.py" "$DATA_DIR/models.json"

# Compare presets (data/rankings.json); on failure the last good lists stay
fetch_with_retry "Rankings" python3 "$SCRIPT_DIR/build-rankings.py" "$DATA_DIR/models.json" "$DATA_DIR/rankings.json"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✓ Gotowe! Katalog zaktualizowany."
echo "  Commit: git add data/ && git commit -m 'chore: update catalog $(date +%Y-%m-%d)'"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
