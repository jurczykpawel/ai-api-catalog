import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("build_rankings", ROOT / "scripts" / "build-rankings.py")
br = importlib.util.module_from_spec(spec)
spec.loader.exec_module(br)

TODAY = date(2026, 12, 23)


def row(rank, name, org):
    return {"rank": rank, "model_name": name, "organization": org}


def model(mid, name, category="llm", provider="openrouter", price=1.0, caps=()):
    return {"id": mid, "name": name, "category": category, "capabilities": list(caps),
            "providers": [{"provider_id": provider, "available": True,
                           "pricing": {"input_per_1m": price} if price is not None else {}}]}


def dev(*entries):
    return br.dev_index({"anthropic": {"models": {
        n: {"name": n, "family": f, "release_date": d} for n, f, d in entries}}})


def pick(rows, models, info=None, category="llm", **kw):
    return br.build_preset(rows, models, info or {}, category, TODAY, **kw)[0]


def ids(entries):
    return [e["id"] for e in entries]


OPUS = [model("claude-opus-5-5", "Claude Opus 5 5"), model("claude-opus-5-6", "Claude Opus 5 6")]
OPUS_DEV = dev(("Claude Opus 5.5", "claude-opus", "2026-09-22"),
               ("Claude Opus 5.6", "claude-opus", "2026-12-21"))


class Rankings(unittest.TestCase):
    def test_stronger_new_model_replaces_old_one(self):
        models = [model("old", "Claude Opus 5"), model("new", "Claude Opus 6")]
        rows = [row(2, "Claude Opus 5", "anthropic"), row(1, "Claude Opus 6", "anthropic")]
        self.assertEqual(ids(pick(rows, models)), ["new"])

    def test_variants_count_once_at_best_rank(self):
        rows = [row(3, "Claude Opus 5.5", "anthropic"), row(1, "Claude Opus 5.5 (Max)", "anthropic")]
        out = pick(rows, OPUS)
        self.assertEqual([(e["id"], e["rank"]) for e in out], [("claude-opus-5-5", 1)])

    def test_unrated_fresh_release_takes_predecessor_place(self):
        out = pick([row(6, "Claude Opus 5.5 (High)", "anthropic")], OPUS, OPUS_DEV)
        self.assertEqual(ids(out), ["claude-opus-5-6"])
        self.assertTrue(out[0]["awaiting_rank"])
        self.assertEqual(out[0]["rank"], 6)

    def test_rated_newer_model_keeps_its_own_rank(self):
        rows = [row(1, "Claude Opus 5.5", "anthropic"), row(9, "Claude Opus 5.6", "anthropic")]
        out = pick(rows, OPUS, OPUS_DEV)
        self.assertEqual(ids(out), ["claude-opus-5-5"])
        self.assertFalse(out[0]["awaiting_rank"])

    def test_newer_model_rated_only_in_a_weaker_mode_still_awaits(self):
        def out(old, *newer):
            rows = [row(6, f"Claude Opus 5.5{old}", "anthropic")]
            rows += [row(40 + i, f"Claude Opus 5.6{mode}", "anthropic") for i, mode in enumerate(newer)]
            return [(e["id"], e["rank"], e["awaiting_rank"]) for e in pick(rows, OPUS, OPUS_DEV)]

        waiting, rated = [("claude-opus-5-6", 6, True)], [("claude-opus-5-5", 6, False)]
        self.assertEqual(out(" (High)", " (Medium)"), waiting)
        self.assertEqual(out(" (Max)", " (Medium)", " (xHigh)"), waiting)
        self.assertEqual(out(" (High)", " (Medium)", " (High)"), rated)
        self.assertEqual(out(" (High, 32K)", " (max)"), rated)
        self.assertEqual(out(" (High)", ""), rated)  # no mode given: the rating counts
        self.assertEqual(out("", " (Medium)"), rated)

    def test_lower_version_listed_with_a_later_date_does_not_replace(self):
        info = dev(("DeepSeek V4.1 Flash", "deepseek-flash", "2026-10-17"),
                   ("DeepSeek V4 Flash", "deepseek-flash", "2026-12-14"))
        models = [model("new", "DeepSeek V4.1 Flash"), model("old", "DeepSeek V4 Flash 0423")]
        rows = [row(20, "DeepSeek V4.1 Flash (Max)", "deepseek"), row(50, "DeepSeek V4 Flash (High)", "deepseek")]
        self.assertEqual(ids(pick(rows, models, info)), ["new"])

    def test_release_older_than_60_days_does_not_replace(self):
        info = dev(("Claude Opus 5.5", "claude-opus", "2026-07-01"),
                   ("Claude Opus 5.6", "claude-opus", "2026-10-01"))
        self.assertEqual(ids(pick([row(1, "Claude Opus 5.5", "anthropic")], OPUS, info)), ["claude-opus-5-5"])

    def test_special_variant_does_not_replace_main_model(self):
        models = [model("astra", "GPT 6.3 Astra"), model("astra-hc", "GPT 6.4 Astra Healthcare")]
        info = dev(("GPT-6.3 Astra", "gpt-astra", "2026-12-11"),
                   ("GPT-6.4 Astra Healthcare", "gpt-astra", "2026-12-20"))
        self.assertEqual(ids(pick([row(1, "GPT-6.3 Astra (Max)", "openai")], models, info)), ["astra"])

    def test_two_per_organization_one_per_family_eight_in_total(self):
        names = ["Claude Opus 5", "Claude Opus 4", "Claude Fable 5", "Claude Sonnet 5"]
        models = [model(n, n) for n in names]
        rows = [row(i, n, "anthropic") for i, n in enumerate(names)]
        self.assertEqual(ids(pick(rows, models)), ["Claude Opus 5", "Claude Fable 5"])
        many = [f"Model{c} 1" for c in "abcdefghij"]
        out = pick([row(i, n, n) for i, n in enumerate(many)], [model(n, n) for n in many])
        self.assertEqual(len(out), 8)

    def test_no_confident_match_is_skipped(self):
        models = [model("k", "Kimi K3.2"), model("v", "Wan 3.0", category="llm")]
        out, skipped = br.build_preset([row(1, "Kimi K3.2 Flash (Max)", "moonshot")], models, {}, "llm", TODAY)
        self.assertEqual(out, [])
        self.assertEqual(skipped[0]["name"], "Kimi K3.2 Flash")
        self.assertEqual(pick([row(1, "Wan 3.0", "alibaba")], models, category="video_generation"), [])

    def test_vendor_prefix_and_date_suffix_still_match(self):
        models = [model("seedance", "Seedance 2.6", "video_generation"),
                  model("kling-v4", "Kling 4.0", "video_generation")]
        rows = [row(1, "Dreamina Seedance 2.6 (720p)", "bytedance"), row(2, "kling-4.0-20261103", "kling")]
        self.assertEqual(ids(pick(rows, models, category="video_generation")), ["seedance", "kling-v4"])

    def test_dated_snapshot_is_the_same_model_not_a_successor(self):
        models = [model("snap", "DeepSeek V4.1 Flash 1214")]
        info = dev(("DeepSeek V4.1 Flash", "deepseek-flash", "2026-10-17"),
                   ("DeepSeek V4.1 Flash 1214", "deepseek-flash", "2026-12-14"))
        out = pick([row(1, "DeepSeek-V4.1-Flash-20261214 (Max)", "deepseek")], models, info)
        self.assertEqual([(e["id"], e["awaiting_rank"]) for e in out], [("snap", False)])

    def test_prefers_priced_entry_from_the_maker(self):
        models = [model("a", "GPT 6", price=None, provider="openai"), model("b", "GPT 6"),
                  model("c", "GPT 6", provider="openai")]
        self.assertEqual(ids(pick([row(1, "GPT-6", "openai")], models)), ["c"])

    def test_reasoning_needs_the_capability(self):
        models = [model("plain", "Alpha 1"), model("think", "Beta 1", caps=["reasoning"])]
        rows = [row(1, "Alpha 1", "a"), row(2, "Beta 1", "b")]
        self.assertEqual(ids(pick(rows, models, require_reasoning=True)), ["think"])

    def test_short_list_keeps_previous_one(self):
        def preset(n):
            return {"date": "2026-12-22", "models": [{"id": str(i)} for i in range(n)]}
        merged, short = br.keep_good({"image": preset(3), "video": preset(4)}, {"image": preset(6)})
        self.assertEqual(len(merged["image"]["models"]), 6)
        self.assertEqual(len(merged["video"]["models"]), 4)
        self.assertEqual(short, ["image"])
        self.assertNotIn("image", br.keep_good({"image": preset(1)}, {})[0])

    def test_page_has_no_hand_written_lists(self):
        html = (ROOT / "index.html").read_text()
        for name in ("FLAGSHIP_MODELS", "CODING_MODELS", "REASONING_MODELS", "IMAGE_MODELS", "VIDEO_MODELS"):
            self.assertNotIn(name, html)
        self.assertIn("fetch('data/rankings.json')", html)


def video(name, released=None, available=True):
    return {**model(name, name, "video_generation"), **({"released": released} if released else {}),
            "providers": [{"provider_id": "fal", "available": available, "pricing": {}}]}


class FreshMedia(unittest.TestCase):
    """models.dev does not know these: the date comes from the catalog, the family from the name."""

    def chosen(self, rated, *models):
        out = pick([row(1, rated, "kling")], list(models), category="video_generation")
        return [(e["id"], e["awaiting_rank"]) for e in out]

    def test_fresh_preview_takes_the_place_of_the_rated_version(self):
        self.assertEqual(self.chosen("kling-4.0-20261103", video("Kling 4.0", "2026-10-16"),
                                     video("Kling 4.5 Preview", "2026-12-14")), [("Kling 4.5 Preview", True)])

    def test_older_version_added_later_does_not_replace(self):
        self.assertEqual(self.chosen("Kling 4.0", video("Kling 4.0", "2026-10-16"),
                                     video("Kling 3.5", "2026-12-20"), video("Kling 4", "2026-12-20")),
                         [("Kling 4.0", False)])

    def test_flash_does_not_replace_the_main_model(self):
        self.assertEqual(self.chosen("Kling 4.0", video("Kling 4.0"), video("Kling 4.5 Flash", "2026-12-14")),
                         [("Kling 4.0", False)])

    def test_needs_a_recent_date_and_an_api_offer(self):
        self.assertEqual(self.chosen("Kling 4.0", video("Kling 4.0"), video("Kling 4.5", "2026-10-01"),
                                     video("Kling 4.6", "2026-12-14", available=False), video("Kling 4.7")),
                         [("Kling 4.0", False)])

    def test_highest_version_and_the_final_release_over_its_preview(self):
        models = [video("Kling 4.0"), video("Kling 4.5", "2026-12-01"),
                  video("Kling 4.5 Preview", "2026-12-14"), video("Kling 4.2", "2026-12-20")]
        self.assertEqual(self.chosen("Kling 4.0", *models), [("Kling 4.5", True)])

    def test_language_models_ignore_the_catalog_date(self):
        models = [model("a", "Alpha 1"), {**model("b", "Alpha 2"), "released": "2026-12-20"}]
        self.assertEqual(ids(pick([row(1, "Alpha 1", "a")], models)), ["a"])


class BoardDown(unittest.TestCase):
    def test_other_lists_refresh_and_the_run_reports_failure(self):
        entry = [{"id": "x", "rank": 1}] * br.MIN_MODELS
        old = {name: {"date": "old", "models": entry} for name in br.PRESETS}

        def rows(config, board):
            if board == "expert":
                raise TimeoutError("timed out")
            return [{"leaderboard_publish_date": "new"}]

        with tempfile.TemporaryDirectory() as tmp:
            models, out = Path(tmp, "models.json"), Path(tmp, "rankings.json")
            models.write_text('{"models": []}')
            out.write_text(json.dumps({"presets": old}))
            with mock.patch.multiple(br, _get_json=lambda url: {}, fetch_rows=rows,
                                     build_preset=lambda rows, *_: (entry if rows else [], [])), \
                    contextlib.redirect_stdout(io.StringIO()):
                code = br.main(["", str(models), str(out)])
            presets = json.loads(out.read_text())["presets"]
        self.assertEqual(code, 1)
        self.assertEqual({n: p["date"] for n, p in presets.items()},
                         {n: "old" if n == "reasoning" else "new" for n in br.PRESETS})


class ParquetBoards(unittest.TestCase):
    """The network is faked at urlopen; a "parquet" file is JSON unless a test uses pyarrow."""

    def setUp(self):
        if hasattr(br, "_config_rows"):
            br._config_rows.cache_clear()
        self.urls = []

    def net(self, files):
        def urlopen(request, timeout):
            self.urls.append(url := request.full_url)
            if "/tree/main/" in url:
                folder = url.rsplit("/", 1)[1]
                names = ["full-0.parquet", *reversed(files)]
                return io.BytesIO(json.dumps([{"path": f"{folder}/{n}"} for n in names]).encode())
            return io.BytesIO(files.get(url.rsplit("/", 1)[1], b"{}"))
        return mock.patch.object(br.urllib.request, "urlopen", urlopen)

    def test_category_rows_of_all_latest_files_from_one_download(self):
        files = {f"latest-{i}.parquet": json.dumps([{"category": c, "rank": i} for c in ("overall", "expert")]).encode()
                 for i in (0, 1)}
        with self.net(files), mock.patch.object(br, "_read_parquet", json.loads, create=True):
            self.assertEqual([r["rank"] for r in br.fetch_rows("text", "overall")], [0, 1])
            self.assertEqual(br.fetch_rows("text", "expert"), [{"category": "expert", "rank": i} for i in (0, 1)])
        self.assertEqual(len(self.urls), 3)  # the listing and two files, once for both categories

    def test_damaged_file_keeps_the_previous_list(self):
        def broken(data):
            raise ValueError("not a parquet file")

        old = {name: {"date": "old", "models": [{"id": "x", "rank": 1}] * br.MIN_MODELS} for name in br.PRESETS}
        with tempfile.TemporaryDirectory() as tmp:
            models, out = Path(tmp, "models.json"), Path(tmp, "rankings.json")
            models.write_text('{"models": []}')
            out.write_text(json.dumps({"presets": old}))
            with self.net({"latest-0.parquet": b"junk"}), contextlib.redirect_stdout(io.StringIO()), \
                    mock.patch.multiple(br, create=True, _read_parquet=broken, _get_json=br._get_json), \
                    mock.patch.object(br, "dev_index", lambda data: {}):
                self.assertEqual(br.main(["", str(models), str(out)]), 1)
            self.assertEqual(json.loads(out.read_text())["presets"], old)

    @unittest.skipUnless(importlib.util.find_spec("pyarrow"), "pyarrow not installed")
    def test_reads_parquet_with_text_dates_and_rejects_bad_files(self):
        import pyarrow as pa
        import pyarrow.parquet as pq

        def parquet(table):
            sink = io.BytesIO()
            pq.write_table(pa.table(table), sink)
            return sink.getvalue()

        table = {"model_name": ["A"], "organization": ["a"], "rank": [1], "category": ["overall"],
                 "leaderboard_publish_date": [date(2026, 12, 23)]}
        self.assertEqual(br._read_parquet(parquet(table))[0]["leaderboard_publish_date"], "2026-12-23")
        del table["rank"]
        for data in (b"junk", parquet(table)):
            br._config_rows.cache_clear()
            with self.net({"latest-0.parquet": data}), self.assertRaises(OSError):
                br.fetch_rows("text", "overall")


if __name__ == "__main__":
    unittest.main()
