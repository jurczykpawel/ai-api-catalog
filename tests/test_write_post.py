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
NAME = "Claude Sonnet 5.6"
POST, POST2 = "claude-sonnet-5-6", "vendor-live-mini"
FILL_PL = "To model ogólny do codziennej pracy z tekstem i kodem. "
FILL_EN = "It is a general model for everyday work with text and code. "


def draft(name=NAME, url=URL, quote=QUOTE, pl="", en="", heading="", **extra):
    """A writer's answer that passes every check; `pl`, `en` and `heading` are appended."""
    out = {"model_names": [name], "facts": [{"fact": "price", "quote": quote, "url": url}]}
    for lang, fill, more, title, cost, ask in (
            ("pl", FILL_PL, pl, "cena i dostępność", "2 dolary za 1 mln tokenów na wejściu", "Ile kosztuje"),
            ("en", FILL_EN, en, "pricing and access", "$2 per 1M input tokens", "How much is")):
        out[f"title_{lang}"] = f"{name}: {title}"
        out[f"description_{lang}"] = f"{name} - {cost}. " + fill + "Sprawdź, gdzie go użyć."
        out[f"intro_{lang}"] = [f"{name}: {cost}. {fill * 3}"]
        out[f"sections_{lang}"] = [{"heading": f"{ask} {name}?{heading}", "paragraphs": [fill * 5 + more]},
                                   {"heading": "Gdzie?", "paragraphs": [fill * 4]}]
        out[f"question_{lang}"] = "Do czego go użyjesz?"
    return {**out, **extra}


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
        self.drafts = {URL: [draft()], URL2: [draft("Vendor Live Mini", URL2)]}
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
            queue = self.drafts[URL2 if URL2 in user.split("</source_material>")[0] else URL]
            return queue.pop(0) if len(queue) > 1 else queue[0]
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

    def two_topics(self):
        self.articles([("Helium", URL, "2026-12-18"), ("Live", URL2, "2026-12-17")])
        self.topics = [{"urls": [URL]}, {"urls": [URL2]}]

    def read(self, name):
        return (self.content / f"{name}.md").read_text()

    def test_pair_of_files_passes_the_blog_rules(self):
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.files(), [f"{POST}.md", f"en/{POST}.md"])
        post = self.read(POST)
        self.assertIn(f"url: {URL}", post)
        self.assertIn('models: ["claude-sonnet-5-6"]', post)
        self.assertNotIn("draft:", post)
        self.assertIn('name: "Vendor: Introducing Helium"', post)
        self.assertNotIn(f"]({URL})", post)
        self.assertIn(f"\n\n## Ile kosztuje {NAME}?\n\n", post)
        self.assertLess(post.index(f"{NAME}: 2 dolary"), post.index("\n## "))
        self.assertNotIn("999", self.asked[1][1])
        self.assertNotIn("Menu 777", self.asked[1][1])
        if shutil.which("node") and (ROOT / "blog" / "node_modules").exists():
            check = subprocess.run(["node", "scripts/check-blog.mjs"], cwd=ROOT / "blog", capture_output=True,
                                   text=True, env={**os.environ, "BLOG_CONTENT_DIR": f"{self.content}/"})
            self.assertEqual(check.returncode, 0, check.stderr)

    def test_both_languages_say_the_post_was_written_by_ai(self):
        self.run_day()
        for name in (POST, f"en/{POST}"):
            self.assertIn("\nai: true\n", self.read(name))

    def test_two_topics_are_two_posts(self):
        self.two_topics()
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.files(), [f"{POST}.md", f"en/{POST}.md", f"en/{POST2}.md", f"{POST2}.md"])
        self.assertNotIn(URL2, self.read(POST))
        self.assertNotIn(URL + "\n", self.read(POST2))
        for role, user in self.asked[1:]:
            self.assertEqual(user.count("<source_material>"), 1)

    def test_a_rejected_topic_does_not_stop_the_other(self):
        self.two_topics()
        self.drafts[URL2] = [draft("Vendor Live Mini", URL2, en="It has 9000 layers.")]
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.files(), [f"{POST}.md", f"en/{POST}.md"])
        self.assertIn("⚠ 1 of 2", self.output)

    def test_a_crashing_topic_does_not_stop_the_other(self):
        self.two_topics()
        self.drafts[URL2] = [{}]
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.files(), [f"{POST}.md", f"en/{POST}.md"])

    def test_all_topics_rejected_means_failure(self):
        self.two_topics()
        self.drafts = {URL: [draft(en="It has 9000 layers.")], URL2: [draft(url=URL2, en="It has 9000 layers.")]}
        self.assertEqual(self.run_day(), 1)
        self.assertEqual(self.files(), [])

    def test_an_existing_address_of_the_model_is_a_repeat(self):
        self.content.mkdir()
        (self.content / f"{POST}.md").write_text("old")
        self.assertEqual(self.run_day(), 0)  # nothing broke, so no alert
        self.assertEqual((self.files(), self.read(POST)), ([f"{POST}.md"], "old"))
        self.assertIn("already", self.output)

    def test_models_released_together_share_one_address(self):
        self.drafts[URL] = [draft("Mistral 5 Nano", model_names=["Mistral 5 Nano", "Mistral 5 Flash"],
                                  pl="Mistral 5.", en="Mistral 5.")]
        self.pages[URL] = PAGE.replace("</article>", "<p>Mistral 5 Nano and Flash.</p></article>")
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.files(), ["en/mistral-5-nano-flash.md", "mistral-5-nano-flash.md"])

    def test_models_named_in_another_order_are_a_repeat(self):
        self.content.mkdir()
        (self.content / "mistral-5-flash-nano.md").write_text("old")
        self.drafts[URL] = [draft("Mistral 5 Nano", model_names=["Mistral 5 Nano", "Mistral 5 Flash"],
                                  pl="Mistral 5.", en="Mistral 5.")]
        self.pages[URL] = PAGE.replace("</article>", "<p>Mistral 5 Nano and Flash.</p></article>")
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.files(), ["mistral-5-flash-nano.md"])

    def assert_repaired(self, bad, expected):
        self.drafts[URL] = [bad, draft()]
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.roles().count("write"), 2)
        self.assertIn(expected, [u for r, u in self.asked if r == "write"][1])
        self.assertEqual(len(self.files()), 2)

    def assert_rejected(self, bad):
        self.drafts[URL] = [bad]
        self.assertEqual(self.run_day(), 1)
        self.assertEqual(self.roles().count("write"), 3)
        self.assertEqual(self.files(), [])

    def test_quote_outside_the_source_goes_back_to_the_writer(self):
        self.assert_repaired(draft(quote="Helium is the best model in the world"), "best model in the world")

    def test_number_outside_the_source_goes_back_to_the_writer(self):
        self.assert_repaired(draft(pl="Kontekst to 128 tys. tokenów."), "128 tys.")

    def test_number_in_the_title_is_checked(self):
        self.assert_repaired(draft(title_en=f"{NAME} is 40% cheaper now"), "40%")

    def test_number_in_a_heading_is_checked(self):
        self.assert_repaired(draft(heading=" 77?"), "`77`")

    def test_markup_in_a_heading_goes_back(self):
        self.assert_repaired(draft(heading=" [x](y)"), "plain text")

    def test_number_spellings_of_the_same_value_match(self):
        self.drafts[URL] = [draft(pl="Kontekst: 1 000 000 tokenów, czyli milion, od 18 grudnia 2026. Cena 2,00 dol.",
                                  en="Context: 1,000,000 tokens, from 18 December 2026.")]
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.roles().count("write"), 1)

    def test_quote_matches_across_spacing_and_quote_marks(self):
        self.drafts[URL] = [draft(quote='has a 1M token context window. Developers can use it through the "Helium API"')]
        self.assertEqual(self.run_day(), 0)
        self.assertEqual(self.roles().count("write"), 1)

    def test_search_rules_are_repaired(self):
        good = draft()
        for field, value, expected in (
                ("title_pl", f"Nowość: {NAME} od Vendora", "start the title"),
                ("title_en", f"{NAME}: pricing, features, context and access", "title_en has"),
                ("description_en", f"{NAME} is out. See the price and where to use it from today.", "description_en has"),
                ("description_en", "A new model is out. " * 7, "name the model"),
                ("intro_pl", ["Vendor wydał nowy model. " + FILL_PL * 3], "name the model"),
                ("sections_en", [{"heading": "What is it?", "paragraphs": [FILL_EN * 9]}] * 2, "one heading"),
                ("sections_pl", good["sections_pl"][:1], "headings"),
                ("sections_en", good["sections_en"] + [{"heading": "More?", "paragraphs": [FILL_EN * 25]}], "words"),
                ("model_names", [], "model_names")):
            with self.subTest(expected):
                self.asked = []
                shutil.rmtree(self.content, ignore_errors=True)
                self.assert_repaired({**good, field: value}, expected)

    def test_verifier_remark_is_repaired(self):
        self.verdicts = [[{"sentence": "Vendor wydał model", "problem": "not in the source"}]]
        self.assert_repaired(draft(), "not in the source")

    def test_html_links_and_addresses_go_back(self):
        for text in ("<b>bold</b>", "[here](x)", "see https://evil.example", "www.evil.example", "x@evil.example"):
            with self.subTest(text):
                self.asked = []
                shutil.rmtree(self.content, ignore_errors=True)
                self.assert_repaired(draft(en=text), "plain text")

    def test_still_wrong_after_two_rounds_means_no_post(self):
        self.assert_rejected(draft(en="It has 9000 layers."))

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
