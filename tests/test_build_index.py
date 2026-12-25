import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "build-index.py"


def model(mid):
    return {"id": mid, "name": mid.upper(), "category": "llm", "providers": [
        {"provider_id": "openai", "available": True, "pricing": {"input_per_1m": 2}},
        {"provider_id": "kie", "available": False, "pricing": {"input_per_1m": 1}}]}


class BuildIndex(unittest.TestCase):
    def build(self, *ids):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name) / "out"
        src = Path(tmp.name) / "models.json"
        src.write_text(json.dumps({"updated_at": "2026-01-02", "models": [model(i) for i in ids]}))
        run = subprocess.run([sys.executable, str(SCRIPT), str(src), str(out)], capture_output=True, text=True, check=True)
        return out, run.stdout

    def test_one_file_per_model_and_an_index_with_the_cheapest_available_price(self):
        out, _ = self.build("gpt-6", "~glm-latest")
        self.assertEqual(json.loads((out / "models" / "gpt-6.json").read_text()), model("gpt-6"))
        self.assertTrue((out / "models" / "~glm-latest.json").is_file())
        index = json.loads((out / "models-index.json").read_text())
        self.assertEqual((index["updated_at"], index["count"]), ("2026-01-02", 2))
        self.assertEqual(index["models"][0]["best_price"], 2)
        self.assertEqual(index["models"][0]["providers"], ["openai"])

    def test_ids_that_are_not_plain_file_names_are_named_and_not_written(self):
        out, log = self.build("ok", "../escape", "a/b", "..", "mistral-(le-chonk)", "a b", "x\n")
        self.assertEqual([p.name for p in (out / "models").iterdir()], ["ok.json"])
        self.assertEqual(sorted(p.name for p in out.parent.iterdir()), ["models.json", "out"])
        for mid in ("../escape", "a/b", "mistral-(le-chonk)"):
            self.assertIn(mid, log)


if __name__ == "__main__":
    unittest.main()
