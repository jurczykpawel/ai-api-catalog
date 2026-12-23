import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("validate_schema", ROOT / "scripts" / "validate-schema.py")
vs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vs)


class HasPrice(unittest.TestCase):
    def test_another_unit_is_still_a_price(self):
        for pricing in ({"per_minute": 0.006}, {"per_1m_chars": 30.0}, {"input_per_1m": 2.0}):
            self.assertTrue(vs.has_price(pricing), pricing)

    def test_missing_or_zero_price_is_a_loss(self):
        for pricing in ({}, {"input_per_1m": 0}, {"input_per_1m": None, "per_image": 0.1},
                        {"output_per_1m": 5.0}, {"notes": "Check openrouter.ai for pricing"}):
            self.assertFalse(vs.has_price(pricing), pricing)


if __name__ == "__main__":
    unittest.main()
