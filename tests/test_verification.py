import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quantities import audit_claim, evaluate, measured
from output_audit import snapshot, audit, inspect_file


class VerificationTests(unittest.TestCase):
    def test_claim_rederivation(self):
        claim = {"id":"bearing", "source":"sheet A, load table",
                 "inputs":{"load":{"value":120,"unit":"kN"}, "area":{"value":2,"unit":"m**2"}},
                 "expression":"load / area", "value":60, "unit":"kPa"}
        self.assertTrue(audit_claim(claim)["ok"])
        self.assertFalse(audit_claim({**claim, "value":59})["ok"])
        self.assertFalse(audit_claim({**claim, "unit":"m"})["ok"])
        self.assertFalse(audit_claim({**claim, "expression":"__import__('os')"})["ok"])
        self.assertFalse(audit_claim({**claim, "source":""})["ok"])

    def test_dimension_addition(self):
        with self.assertRaises(ValueError):
            evaluate("a+b", {"a":measured(1,"m"), "b":measured(1,"kN")})

    def test_baseline_excludes_existing_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)/"project"; root.mkdir()
            (root/"old.json").write_text("{bad")
            files, limited = snapshot([root])
            baseline = Path(d)/"baseline.json"
            baseline.write_text(json.dumps({"files":files,"limited":limited}))
            (root/"new.json").write_text("{bad")
            report = audit(baseline, [root])
            self.assertEqual(report["changed_count"], 1)
            self.assertEqual(len(report["issues"]), 1)
            self.assertTrue(next(iter(report["issues"])).endswith("new.json"))

    def test_python_syntax(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.py"; p.write_text("def (")
            self.assertTrue(inspect_file(p))


if __name__ == "__main__":
    unittest.main()
