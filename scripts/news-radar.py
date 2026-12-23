#!/usr/bin/env python3
"""
news-radar.py
Zbiera artykuły o modelach AI (tytuł, link, źródło, data publikacji) do data/news.json.
Treści artykułów nie zapisujemy. Trzyma ostatnie 30 dni, bez powtórek.

Użycie:
  python3 scripts/news-radar.py [--output data/news.json] [--alert-file plik]
"""

import argparse
import html
import json
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

FEEDS = [
    ("The Decoder",      "https://the-decoder.com/feed/"),
    ("HuggingFace Blog", "https://huggingface.co/blog/feed.xml"),
    ("TechCrunch AI",    "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("The Verge AI",     "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ("OpenAI Blog",      "https://openai.com/news/rss.xml"),
    ("Google AI",        "https://blog.google/innovation-and-ai/technology/ai/rss/"),
    ("Google Gemini",    "https://blog.google/products-and-platforms/products/gemini/rss/"),
    ("Google DeepMind",  "https://deepmind.google/blog/rss.xml"),
    ("Mistral",          "https://mistral.ai/rss.xml"),
    ("Qwen",             "https://qwenlm.github.io/blog/index.xml"),
]

# Bez RSS: (nazwa, sitemapa lub strona z listą, początek adresu artykułu)
PAGES = [
    ("Anthropic", "https://www.anthropic.com/sitemap.xml",   "https://www.anthropic.com/news/"),
    ("DeepSeek",  "https://www.deepseek.com/sitemap.xml",    "https://www.deepseek.com/en/news/"),
    ("Kimi",      "https://www.kimi.com/en/blog/",           "https://www.kimi.com/en/blog/"),
]

DAYS = 30
ALERT_ON_DAY = 3
ATOM = "{http://www.w3.org/2005/Atom}"


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; ai-api-catalog/1.0)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def iso_day(value: str) -> str | None:
    """Data publikacji (RFC 822 z RSS albo ISO 8601) jako YYYY-MM-DD w UTC."""
    value = (value or "").strip()
    try:
        if re.match(r"\d{4}-\d\d-\d\d", value):
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            parsed = parsedate_to_datetime(value)
    except (ValueError, TypeError):
        return None
    return (parsed.astimezone(timezone.utc) if parsed.tzinfo else parsed).date().isoformat()


def read_feed(url: str) -> list[tuple]:
    root = ET.fromstring(get(url).strip())
    items = [(i.findtext("title"), i.findtext("link"), i.findtext("pubDate"))
             for i in root.iter("item")]
    for entry in root.iter(f"{ATOM}entry"):
        link = entry.find(f"{ATOM}link")
        items.append((entry.findtext(f"{ATOM}title"), None if link is None else link.get("href"),
                      entry.findtext(f"{ATOM}published") or entry.findtext(f"{ATOM}updated")))
    if not items:
        raise ValueError("brak wpisów w kanale")
    return [((title or "").strip(), (link or "").strip(), iso_day(published))
            for title, link, published in items]


def read_pages(listing: str, prefix: str, known: set, cutoff: str) -> list[tuple]:
    """Adresy z sitemapy (lastmod w oknie) albo z listy; tytuł i datę bierzemy ze strony artykułu."""
    body = get(listing).decode("utf-8", "replace")
    if "<urlset" in body:
        found = [(loc, lastmod) for loc, lastmod in re.findall(
            r"<loc>\s*(.*?)\s*</loc>(?:\s*<lastmod>\s*(.*?)\s*</lastmod>)?", body)]
    else:
        found = [(urllib.parse.urljoin(listing, href), "") for href in re.findall(r'href="([^"#?]+)"', body)]
    found = {url: lastmod for url, lastmod in found if url.startswith(prefix) and url != prefix}
    if not found:
        raise ValueError("brak linków do artykułów")

    items, tried = [], 0
    for url, lastmod in found.items():
        if url.rstrip("/") in known or (lastmod and lastmod[:10] < cutoff):
            continue
        tried += 1
        try:
            page = get(url).decode("utf-8", "replace")
        except Exception as e:
            print(f"  ⚠ {url}: {e}", file=sys.stderr)
            continue
        title = re.search(r'<meta property="og:title" content="([^"]*)"', page)
        published = re.search(r'(?:article:published_time" content=|"datePublished":)"([^"]+)"', page)
        if title and published:
            items.append((html.unescape(title[1]).strip(), url, iso_day(published[1])))
    if tried and not items:
        raise ValueError("żadna strona artykułu nie ma tytułu i daty")
    return items


def run(path: Path, today: date) -> list[str]:
    """Aktualizuje news.json i zwraca treści alertów do wysłania."""
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    cutoff = (today - timedelta(days=DAYS)).isoformat()
    articles = {a["url"].rstrip("/"): a for a in state.get("articles", []) if a["published"] >= cutoff}
    sources, alerts, succeeded = {}, [], 0

    readers = [(name, lambda url=url: read_feed(url)) for name, url in FEEDS]
    readers += [(name, lambda listing=listing, prefix=prefix: read_pages(listing, prefix, set(articles), cutoff))
                for name, listing, prefix in PAGES]

    for name, read in readers:
        previous = state.get("sources", {}).get(name, {})
        try:
            items = read()
        except Exception as e:
            since = previous.get("failing_since", today.isoformat())
            entry = {**previous, "failing_since": since}
            if (today - date.fromisoformat(since)).days >= ALERT_ON_DAY - 1 and not previous.get("alerted"):
                entry["alerted"] = True
                alerts.append(f"{name} milczy od {since} (ostatni sukces: {previous.get('last_success', 'nigdy')}): {e}")
            sources[name] = entry
            print(f"  ⚠ {name}: {e}", file=sys.stderr)
            continue
        succeeded += 1
        sources[name] = {"last_success": today.isoformat()}
        added = 0
        for title, url, published in items:
            key = url.rstrip("/")
            if title and url and published and published >= cutoff and key not in articles:
                articles[key] = {"title": title, "url": url, "source": name, "published": published}
                added += 1
        in_window = sum(a["source"] == name for a in articles.values())
        print(f"  {name}: {in_window} artykułów z {DAYS} dni (nowych: {added})")

    if not succeeded:
        sys.exit("✗ Żadne źródło nie odpowiedziało")

    dumps = lambda value: json.dumps(value, ensure_ascii=False)
    lines = ",\n".join("  " + dumps(a) for a in sorted(
        articles.values(), key=lambda a: (a["published"], a["url"]), reverse=True))
    source_lines = ",\n".join(f"  {dumps(name)}: {dumps(entry)}" for name, entry in sources.items())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'{{\n "sources": {{\n{source_lines}\n }},\n "articles": [\n{lines}\n ]\n}}\n', encoding="utf-8")
    print(f"✓ {path}: {len(articles)} artykułów")
    return alerts


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="data/news.json")
    parser.add_argument("--alert-file", help="tu trafia treść alertu, jeśli jest co zgłosić")
    args = parser.parse_args()

    alerts = run(Path(args.output), datetime.now(timezone.utc).date())
    if alerts and args.alert_file:
        Path(args.alert_file).write_text("\n".join(alerts), encoding="utf-8")


if __name__ == "__main__":
    main()
