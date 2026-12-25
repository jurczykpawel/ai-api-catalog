#!/usr/bin/env bash
# Assembles the whole site (catalog + blog) into an empty directory. BLOG_DRAFTS=true includes drafts.
set -euo pipefail

ROOT=$(cd "$(dirname "$0")/.." && pwd)
[ $# -eq 1 ] || { echo "usage: $0 <output directory>" >&2; exit 1; }
mkdir -p "$1"
OUT=$(cd "$1" && pwd)
[ -z "$(ls -A "$OUT")" ] || { echo "$OUT is not empty" >&2; exit 1; }

BLOG=$(mktemp -d)
trap 'rm -rf "$BLOG"' EXIT
export ASTRO_TELEMETRY_DISABLED=1
(cd "$ROOT/blog" && { [ -d node_modules ] || npm ci; } && npm run build -- --outDir "$BLOG")

# Raw scrape files are intermediate data and exceed the Pages 25 MiB file limit.
EXCLUDE=(.git .github .pre-commit-config.yaml __pycache__ '*.pyc' 'data/*-raw.json' data/models-snapshot.json
  data/models/ data/models-index.json data/models-manual.json /blog /dist /priv '.env*' .wrangler .DS_Store)
case "$OUT/" in "$ROOT"/*) EXCLUDE+=("/${OUT#"$ROOT"/}") ;; esac
rsync -a "${EXCLUDE[@]/#/--exclude=}" "$ROOT/" "$OUT/"
rsync -a "$BLOG/" "$OUT/"
python3 "$ROOT/scripts/build-index.py" "$ROOT/data/models.json" "$OUT/data"
node "$ROOT/blog/scripts/theme.mjs" "$OUT"  # favicon.svg in the colors of theme.css

# Cache-bust the data files the catalog fetches.
V=$(date -u +%Y%m%d%H%M) perl -pi -e "s/fetch\('(data\/[^']*)'\)/fetch('\$1?v=\$ENV{V}')/g" "$OUT/index.html"

# The catalog links the blog only when there is something to read.
if compgen -G "$BLOG/blog/*.html" >/dev/null; then
  perl -pi -e 's|<!-- BLOG-LINK -->|<a href="/en/blog" class="nav-link nav-blog" id="nav-blog">Blog</a>|' "$OUT/index.html"
  grep -q 'id="nav-blog"' "$OUT/index.html" || { echo "index.html lost its BLOG-LINK marker" >&2; exit 1; }
else  # Pages keeps serving a removed page from its cache for a week; a redirect wins over that copy
  printf '%s / 302\n' /blog '/blog/*' /en/blog '/en/blog/*' > "$OUT/_redirects"
fi
echo "Site assembled in $OUT"
