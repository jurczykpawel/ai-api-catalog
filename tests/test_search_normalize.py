"""GitHub #35: a space inside a model name is not part of the name.

The page's own `normalize`/`squash` pair is lifted out of index.html and run through node, so the search
behaviour is tested where it lives rather than against a copy.
"""

import re
import shutil
import subprocess
import unittest
from pathlib import Path

PAGE = Path(__file__).resolve().parent.parent / "index.html"
HELPER = re.compile(r"const normalize = s => .*?;\s*(?://[^\n]*\n\s*)?const squash = s => normalize\(s\)\.replace\(/ /g, ''\);", re.S)


class SearchNormalize(unittest.TestCase):
    def squash(self, text):
        helper = HELPER.search(PAGE.read_text()).group(0)
        js = helper + "\nprocess.stdout.write(squash(process.argv[1]));"
        return subprocess.run(["node", "-e", js, text], capture_output=True, text=True, check=True).stdout

    @unittest.skipIf(shutil.which("node") is None, "node is needed to run the page's helper")
    def test_a_space_does_not_change_the_match(self):
        self.assertEqual(self.squash("Qwen3.8 Max"), self.squash("Qwen 3.8 Max"))
        self.assertEqual(self.squash("Lyria2"), self.squash("Lyria 2"))

    @unittest.skipIf(shutil.which("node") is None, "node is needed to run the page's helper")
    def test_a_separator_still_matches_both_spellings(self):
        for written in ("qwen-3.8-max", "Qwen_3.8_Max"):
            self.assertEqual(self.squash(written), self.squash("Qwen 3.8 Max"))

    @unittest.skipIf(shutil.which("node") is None, "node is needed to run the page's helper")
    def test_squash_is_used_by_both_searches(self):
        page = PAGE.read_text()
        self.assertEqual(page.count("const q = squash("), 2)
