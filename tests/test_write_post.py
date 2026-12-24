import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("write_post", ROOT / "scripts" / "write-post.py")
wp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wp)

DAY = date(2026, 12, 18)
URL = "https://vendor.example/helium"
URL2 = "https://vendor.example/live"
PAGE = """<html><head><script>var x = 999;</script></head><body><nav>Menu 777</nav><article>
<h1>Introducing Helium</h1>
<p>Helium costs $2.00 per million input tokens and has a   1M token context window.</p>
<p>Developers can use it through the &ldquo;Helium API&rdquo; from today. It replaces Claude Sonnet 5.6.</p>
<p>""" + "It is a general model for everyday work with text and code. " * 8 + """</p>
</article><footer>Footer 555</footer></body></html>"""

QUOTE = "Helium costs $2.00 per million input tokens"
PL = ("Vendor wydał model Helium, który kosztuje 2 dolary za 1 mln tokenów na wejściu. "
      + "To model ogólny do codziennej pracy z tekstem i kodem. " * 7)
EN = ("Vendor released Helium, which costs $2 per 1M input tokens. "
      + "It is a general model for everyday work with text and code. " * 7)


def topic(url=URL, pl=PL, en=EN, quote=QUOTE):
    return {"paragraphs_pl": [pl], "paragraphs_en": [en], "model_names": ["Claude Sonnet 5.6"],
            "facts": [{"fact": "price", "quote": quote, "url": url}]}


def draft(*topics, **extra):
    return {"title_pl": "Helium: nowy model od Vendora", "title_en": "Helium: a new model from Vendor",
            "description_pl": "Vendor wydał model Helium. Sprawdź cenę, okno kontekstu i miejsce, w którym go użyjesz od dziś.",
            "description_en": "Vendor released Helium. See the price, the context window and where you can use it from today.",
            "question_pl": "Do czego go użyjesz?", "question_en": "What will you use it for?",
            "topics": list(topics) or [topic()], **extra}


class WritePost(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.content = self.tmp / "blog"
        self.news = self.tmp / "news.json"
        self.articles([("Introducing Helium", URL, "2026-12-18")])
        self.pages = {URL: PAGE, URL2: PAGE}
        self.topics = [{"urls": [URL]}]
        self.drafts = [draft()]
        self.verdicts = []
        self.asked = []

    def articles(self, rows):
        self.news.write_text(json.dumps({"articles": [
            {"title": t, "url": u, "source": "Vendor", "published": p} for t, u, p in rows]}))

    def ask(self, role, user, schema):
        self.asked.append((role, user))
        if role == "choose":
            return {"topics": self.topics}
        if role == "write":
            return self.drafts.pop(0) if len(self.drafts) > 1 else self.drafts[0]
        return {"issues": self.verdicts.pop(0) if self.verdicts else []}

    def get(self, url):
        if url not in self.pages:
            raise OSError("boom")
        return self.pages[url].encode()

    def run_day(self, is_draft=False):
        with mock.patch.object(wp, "ask", self.ask), mock.patch.object(wp, "get", self.get), \
                contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(out):
            code = wp.run(DAY, self.news, self.content, is_draft)
        self.output = out.getvalue()
        return code

    def files(self):
        return sorted(str(p.relative_to(self.content)) for p in self.content.rglob("*.md"))

    def roles(self):
        return [role for role, _ in self.asked]

    def test_no_candidates_means_no_model_call_and_no_file(self):
        self.articles([("Old", URL, "2026-12-16"), ("Later", URL2, "2026-12-19")])
        self.assertEqual(self.run_day(), 0)
        self.assertEqual((self.roles(), self.files()), ([], []))

    def test_only_https_articles_are_candidates(self):
        self.articles([("Local", "file:///tmp/x", "2026-12-18"), ("Plain", "http://x.example/a", "2026-12-18")])
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.roles(), [])

    def test_empty_topic_list_is_a_quiet_day(self):
        self.topics = []
        self.assertEqual(self.run_day(), 0)
        self.assertEqual((self.roles(), self.files()), (["choose"], []))
        self.assertIn("no new models", self.output)

    def test_url_already_in_a_draft_is_not_a_candidate_again(self):
        self.assertEqual(self.run_day(is_draft=True), 0)
        self.asked.clear()
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.roles(), [])

    def test_recent_post_titles_reach_the_choice(self):
        self.content.mkdir()
        (self.content / "old.md").write_text('---\ntitle: "Old Helium news"\ndate: 2026-12-10\nsources: []\n---\n')
        self.run_day()
        self.assertIn("Old Helium news", self.asked[0][1])

    def test_writer_and_checker_know_the_post_date(self):
        self.run_day()
        self.assertEqual([("The post is dated 2026-12-18." in u) for r, u in self.asked if r != "choose"], [True, True])

    def test_pair_of_files_passes_the_blog_rules(self):
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.files(), ["en/helium-a-new-model-from-vendor.md", "helium-a-new-model-from-vendor.md"])
        post = (self.content / "helium-a-new-model-from-vendor.md").read_text()
        self.assertIn(f"url: {URL}", post)
        self.assertIn('models: ["claude-sonnet-5-6"]', post)
        self.assertNotIn("draft:", post)
        self.assertIn('name: "Vendor: Introducing Helium"', post)
        self.assertNotIn(f"]({URL})", post)
        self.assertNotIn("999", self.asked[1][1])
        self.assertNotIn("Menu 777", self.asked[1][1])
        if shutil.which("node") and (ROOT / "blog" / "node_modules").exists():
            check = subprocess.run(["node", "scripts/check-blog.mjs"], cwd=ROOT / "blog", capture_output=True,
                                   text=True, env={**os.environ, "BLOG_CONTENT_DIR": f"{self.content}/"})
            self.assertEqual(check.returncode, 0, check.stderr)

    def test_two_topics_get_a_link_under_each(self):
        self.articles([("Helium", URL, "2026-12-18"), ("Live", URL2, "2026-12-17")])
        self.topics = [{"urls": [URL]}, {"urls": [URL2]}]
        self.drafts = [draft(topic(), topic(url=URL2))]
        self.assertEqual(self.run_day(), 0)
        post = (self.content / "helium-a-new-model-from-vendor.md").read_text()
        self.assertIn(f"Źródło: [Vendor]({URL})", post)
        self.assertIn(f"Źródło: [Vendor]({URL2})", post)
        self.assertEqual(post.count("\n## "), 2)

    def assert_repaired(self, bad, expected):
        self.drafts = [bad, draft()]
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.roles().count("write"), 2)
        self.assertIn(expected, [u for r, u in self.asked if r == "write"][1])
        self.assertEqual(len(self.files()), 2)

    def assert_rejected(self, bad):
        self.drafts = [bad]
        self.assertEqual(self.run_day(), 1)
        self.assertEqual(self.roles().count("write"), 3)
        self.assertEqual(self.files(), [])

    def test_quote_outside_the_source_goes_back_to_the_writer(self):
        self.assert_repaired(draft(topic(quote="Helium is the best model in the world")), "best model in the world")

    def test_number_outside_the_source_goes_back_to_the_writer(self):
        self.assert_repaired(draft(topic(pl=PL + " Kontekst to 128 tys. tokenów.")), "128 tys.")

    def test_number_in_the_title_is_checked(self):
        self.assert_repaired(draft(title_en="Helium is 40% cheaper now"), "40%")

    def test_number_spellings_of_the_same_value_match(self):
        self.drafts = [draft(topic(pl=PL + " Kontekst: 1 000 000 tokenów, czyli milion, od 18 grudnia 2026. Cena 2,00 dol.",
                                   en=EN + " Context: 1,000,000 tokens, from 18 December 2026."))]
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.roles().count("write"), 1)

    def test_quote_matches_across_spacing_and_quote_marks(self):
        self.drafts = [draft(topic(quote='has a 1M token context window. Developers can use it through the "Helium API"'))]
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.roles().count("write"), 1)

    def test_model_name_becomes_a_heading_so_it_is_checked(self):
        self.assert_repaired(draft({**topic(), "model_names": ["[Helium](x)"]}), "plain text")

    def test_verifier_remark_is_repaired(self):
        self.verdicts = [[{"topic": 1, "sentence": "Vendor wydał model", "problem": "not in the source"}]]
        self.assert_repaired(draft(), "not in the source")

    def test_html_links_and_addresses_go_back(self):
        for text in ("<b>bold</b>", "[here](x)", "see https://evil.example", "www.evil.example", "x@evil.example"):
            with self.subTest(text):
                self.asked = []
                shutil.rmtree(self.content, ignore_errors=True)
                self.assert_repaired(draft(topic(en=f"{EN} {text}")), "plain text")

    def test_still_wrong_after_two_rounds_means_no_post(self):
        self.assert_rejected(draft(topic(en=EN + " It has 9000 layers.")))

    def test_length_rules_are_part_of_the_loop(self):
        self.assert_rejected(draft(title_pl="Helium"))

    def test_only_the_failing_topic_drops(self):
        self.articles([("Helium", URL, "2026-12-18"), ("Live", URL2, "2026-12-17")])
        self.topics = [{"urls": [URL]}, {"urls": [URL2]}]
        bad = draft(topic(), topic(url=URL2, en=EN + " It has 9000 layers."))
        self.drafts = [bad, bad, bad, draft()]
        self.assertEqual(self.run_day(), 0)
        self.assertNotIn(URL2, (self.content / "helium-a-new-model-from-vendor.md").read_text())

    def test_every_topic_without_a_page_is_a_failure(self):
        self.pages = {}
        self.assertEqual(self.run_day(), 1)
        self.assertEqual((self.roles(), self.files()), (["choose"], []))

    def test_addresses_outside_the_radar_are_never_fetched(self):
        self.topics = [{"urls": ["https://evil.example/x"]}]
        self.pages["https://evil.example/x"] = PAGE
        self.assertEqual(self.run_day(), 1)
        self.assertEqual(self.roles(), ["choose"])


if __name__ == "__main__":
    unittest.main()
