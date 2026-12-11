import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from check import compare

ROOT = Path(__file__).resolve().parent


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "demo.json").read_text(encoding="utf-8"))

    def cli(self, raw):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "input.json"
            path.write_text(raw, encoding="utf-8")
            return subprocess.run([sys.executable, str(ROOT / "check.py"), str(path)],
                                  capture_output=True, text=True, check=False)

    def fix(self):
        self.data["candidate"] = [dict(row, result="PASS") for row in self.data["baseline"]]

    def test_demo_cli(self):
        proc = self.cli(json.dumps(self.data))
        self.assertEqual(proc.returncode, 1)
        report = json.loads(proc.stdout)
        self.assertEqual((report["matched"], report["expected"]), (3, 5))
        self.assertEqual(report["counts"], {"FIXED": 1, "PRESERVED": 1, "REGRESSION": 1,
                         "ABSENT_EVIDENCE": 2, "BASELINE_CONTRADICTION": 0, "UNFIXED": 0})

    def test_ready_cli(self):
        self.fix()
        proc = self.cli(json.dumps(self.data))
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout)["decision"], "READY")

    def test_wrong_revision_disregards_score(self):
        case = next(x for x in compare(self.data)["cases"] if x["id"] == "quiet-hour")
        self.assertEqual(case["state"], "ABSENT_EVIDENCE")
        self.assertIsNone(case["candidate"])
        self.assertEqual(case["evidence_issues"], ["candidate_revision_mismatch"])

    def test_checks_absent_baseline(self):
        self.data["baseline"] = []
        self.assertEqual(compare(self.data)["matched"], 0)

    def test_rejects_empty_manifest(self):
        self.data["manifest"] = []
        with self.assertRaisesRegex(ValueError, "at least one"):
            compare(self.data)

    def test_unexpected_id_holds(self):
        self.fix()
        self.data["candidate"].append({"id": "unlisted", "revision": "r3", "result": "PASS"})
        report = compare(self.data)
        self.assertEqual(report["decision"], "HOLD")
        self.assertEqual(report["unexpected_cases"]["candidate"], ["unlisted"])

    def test_contradictory_baseline_holds(self):
        self.fix()
        self.data["baseline"][0]["result"] = "FAIL"
        self.assertEqual(compare(self.data)["counts"]["BASELINE_CONTRADICTION"], 1)

    def test_unfixed_case_holds(self):
        self.fix()
        self.data["candidate"][1]["result"] = "FAIL"
        self.assertEqual(compare(self.data)["counts"]["UNFIXED"], 1)

    def test_rejects_duplicate_id_in_any_list(self):
        for key in self.data:
            with self.subTest(key=key):
                fixture = copy.deepcopy(self.data)
                fixture[key].append(copy.deepcopy(fixture[key][0]))
                with self.assertRaisesRegex(ValueError, "duplicate case"):
                    compare(fixture)

    def test_rejects_bad_result_or_revision(self):
        for key, value in (("result", True), ("revision", " r3"), ("result", [])):
            with self.subTest(key=key, value=value):
                fixture = copy.deepcopy(self.data)
                fixture["candidate"][0][key] = value
                with self.assertRaises(ValueError):
                    compare(fixture)

    def test_order_invariance(self):
        shuffled = {k: list(reversed(v)) for k, v in self.data.items()}
        self.assertEqual(compare(self.data), compare(shuffled))

    def test_invalid_cli_reports_stderr(self):
        for raw in ('[', '{"manifest":[],"manifest":[]}', '{"manifest":["bad"]}'):
            with self.subTest(raw=raw):
                proc = self.cli(raw)
                self.assertEqual(proc.returncode, 2)
                self.assertFalse(proc.stdout)
                self.assertIn("invalid input:", proc.stderr)


if __name__ == "__main__":
    unittest.main()
