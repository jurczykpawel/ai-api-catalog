import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
import urllib.error
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
NOW = datetime.now(timezone.utc)


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"), SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hf = load("fetch-huggingface")
merge = load("merge-data")
news = load("news-radar")


@contextlib.contextmanager
def quiet():
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        yield


def model(hf_id, days=5, likes=500, pipeline="text-generation", tags=(), **extra):
    created = (NOW - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return {"id": hf_id, "createdAt": created, "likes": likes, "downloads": 10,
            "pipeline_tag": pipeline, "tags": list(tags), **extra}


class HuggingFaceRadar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "hf.json"
        self.lab, self.trending, self.single = [], [], {}

    def fake(self, url, token=None):
        if "author=mistralai" in url:
            return self.lab
        if "sort=trendingScore" in url:
            return self.trending
        if "?" in url:
            return []
        hf_id = url.split("/api/models/")[1]
        if hf_id in self.single:
            return self.single[hf_id]
        raise urllib.error.HTTPError(url, 404, "not found", {}, None)

    def run_fetch(self):
        with mock.patch.object(hf, "get_json", self.fake), quiet():
            hf.fetch(str(self.out))
        return [m["id"] for m in json.loads(self.out.read_text())["models"]]

    def test_new_lab_model_enters_even_with_no_downloads(self):
        self.lab = [model("mistralai/NemoChonk-Nano", pipeline="image-text-to-text")]
        self.assertEqual(self.run_fetch(), ["mistralai/NemoChonk-Nano"])
        parsed = merge.parse_huggingface(json.loads(self.out.read_text()))
        self.assertEqual(parsed[0]["category"], "llm")

    def test_derivatives_are_left_out(self):
        base = "base_model:mistralai/X"
        self.lab = [
            model("mistralai/X-GGUF"),
            model("mistralai/X-NVFP4"),
            model("mistralai/X-BF16"),
            model("mistralai/X-AWQ"),
            model("mistralai/X-Comfy"),
            model("mistralai/X-Uncensored"),
            model("mistralai/X-abliterated"),
            model("mistralai/Y", tags=[base, "base_model:quantized:mistralai/X"]),
            model("mistralai/Z", tags=["base_model:finetune:someone/X"]),
            model("mistralai/A", tags=[base, "base_model:adapter:mistralai/X"]),
            model("mistralai/M", tags=[base, "base_model:merge:mistralai/X"]),
            model("mistralai/Old", days=45),
            model("mistralai/NoCategory", pipeline="robotics"),
        ]
        self.assertEqual(self.run_fetch(), [])

    def test_lab_finetune_of_its_own_base_enters(self):
        self.lab = [model("nvidia/Cascade", tags=["base_model:nvidia/Base", "base_model:finetune:nvidia/Base"])]
        self.assertEqual(self.run_fetch(), ["nvidia/Cascade"])

    def test_trending_needs_enough_likes(self):
        self.trending = [model("someone/Hit", likes=5000), model("someone/Meh", likes=10)]
        self.assertEqual(self.run_fetch(), ["someone/Hit"])

    def test_trending_comfyui_repack_from_outside_the_labs_is_left_out(self):
        self.trending = [model("someone/H3_Singularity", likes=5000, tags=["comfyui"])]
        self.assertEqual(self.run_fetch(), [])

    def test_found_model_stays_after_the_window_until_deleted(self):
        kept = model("mistralai/Kept", days=60)
        gone = model("mistralai/Gone", days=60)
        self.out.write_text(json.dumps({"models": [
            {**kept, "_radar": True, "_our_category": "llm"},
            {**gone, "_radar": True, "_our_category": "llm"},
        ]}))
        self.single = {"mistralai/Kept": kept}
        self.assertEqual(self.run_fetch(), ["mistralai/Kept"])
        self.assertEqual(self.run_fetch(), ["mistralai/Kept"])

    def test_found_model_stays_when_hugging_face_is_down(self):
        self.out.write_text(json.dumps({"models": [
            {**model("mistralai/Kept", days=60), "_radar": True}]}))

        def down(url, token=None):
            raise urllib.error.URLError("down")

        with mock.patch.object(hf, "get_json", down), quiet():
            hf.fetch(str(self.out))
        self.assertEqual(json.loads(self.out.read_text())["models"][0]["id"], "mistralai/Kept")


def rss(*links):
    items = "".join(
        f"<item><title>T {link}</title><link>{link}</link>"
        f"<description>body text</description><pubDate>{format_datetime(NOW)}</pubDate></item>"
        for link in links)
    return f"<rss><channel>{items}</channel></rss>".encode()


class NewsRadar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = Path(self.tmp.name) / "news.json"
        self.day = date.today()

    def collect(self, pages, feeds=("A", "B"), page_sources=(), day=0):
        def fake(url):
            if url not in pages:
                raise OSError("boom")
            return pages[url]

        with mock.patch.object(news, "FEEDS", [(n, f"https://{n}/feed") for n in feeds]), \
                mock.patch.object(news, "PAGES", list(page_sources)), \
                mock.patch.object(news, "get", fake), quiet():
            alerts = news.run(self.out, self.day + timedelta(days=day))
        return alerts, json.loads(self.out.read_text())

    def test_same_article_twice_is_one_entry_without_its_text(self):
        pages = {"https://A/feed": rss("https://x/1", "https://x/1"), "https://B/feed": rss("https://x/1")}
        self.collect(pages)
        _, data = self.collect(pages, day=1)
        self.assertEqual(len(data["articles"]), 1)
        self.assertEqual(set(data["articles"][0]), {"title", "url", "source", "published"})
        self.assertIn('{"title": "T https://x/1"', self.out.read_text().splitlines()[-3])

    def test_articles_older_than_30_days_drop_out(self):
        self.collect({"https://A/feed": rss("https://x/1")}, feeds=("A",))
        _, data = self.collect({"https://A/feed": rss("https://x/2")}, feeds=("A",), day=40)
        self.assertEqual(data["articles"], [])

    def test_dead_source_does_not_stop_the_run_and_alerts_once_on_third_day(self):
        both = {"https://A/feed": rss("https://x/1"), "https://B/feed": rss("https://x/2")}
        only_a = {"https://A/feed": rss("https://x/1")}
        self.collect(both)
        alerts = [self.collect(only_a, day=d)[0] for d in (1, 2, 3, 4)]
        self.assertEqual([len(a) for a in alerts], [0, 0, 1, 0])
        self.assertIn("B", alerts[2][0])
        _, data = self.collect(only_a, day=5)
        self.assertEqual(data["sources"]["B"]["last_success"], self.day.isoformat())
        self.assertEqual(len(data["articles"]), 2)

    def test_run_with_every_source_dead_fails(self):
        with self.assertRaises(SystemExit):
            self.collect({})

    def test_sources_without_rss_are_read_from_sitemap_and_article_page(self):
        sitemap = (f"<urlset><url><loc>https://s/news/new</loc><lastmod>{NOW.date()}</lastmod></url>"
                   "<url><loc>https://s/news/old</loc><lastmod>2020-01-01</lastmod></url>"
                   f"<url><loc>https://s/careers</loc><lastmod>{NOW.date()}</lastmod></url></urlset>")
        listing = '<a href="/blog/post">x</a>'
        page = ('<meta property="og:title" content="Claude&#x27;s day"/>'
                f'<script>{{"datePublished":"{NOW.date()}"}}</script>')
        _, data = self.collect(
            {"https://s/sitemap.xml": sitemap.encode(), "https://s/news/new": page.encode(),
             "https://k/blog/": listing.encode(), "https://k/blog/post": page.encode()},
            feeds=(), page_sources=[("S", "https://s/sitemap.xml", "https://s/news/"),
                                    ("K", "https://k/blog/", "https://k/blog/")])
        self.assertEqual(sorted(a["url"] for a in data["articles"]), ["https://k/blog/post", "https://s/news/new"])
        self.assertEqual(data["articles"][0]["title"], "Claude's day")


if __name__ == "__main__":
    unittest.main()
