import json
import unittest
from hashlib import sha256
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "arf-handoff"


class ArfHandoffFixturePairChecks(unittest.TestCase):
    """Tamper evidence for the cross-repo arf! handoff fixture pair.

    These files are byte-identical copies of the arf! repository's golden
    fixtures, retained per arf-integration-protocol-v1 before any live import.
    This repository's selector does not consume them; arf!'s
    scripts/audit_upstream_pins.py verifies byte identity across repositories.
    """

    def test_every_fixture_matches_the_manifest_digest(self):
        manifest = json.loads((FIXTURES / "manifest.json").read_text())
        for name, digest in manifest["fixture_sha256"].items():
            with self.subTest(fixture=name):
                self.assertEqual(sha256((FIXTURES / name).read_bytes()).hexdigest(), digest)

    def test_manifest_lists_the_declared_positive_and_negative_set(self):
        manifest = json.loads((FIXTURES / "manifest.json").read_text())
        self.assertEqual(len(manifest["fixture_sha256"]), 8)
        self.assertIn("proposed-valid.json", manifest["fixture_sha256"])
        self.assertIn("receipt.json", manifest["fixture_sha256"])
        for name in manifest["negative"]:
            self.assertIn(name + ".json", manifest["fixture_sha256"])

    def test_every_fixture_is_valid_json(self):
        for path in sorted(FIXTURES.glob("*.json")):
            if path.name == "manifest.json":
                continue
            with self.subTest(fixture=path.name):
                self.assertIsInstance(json.loads(path.read_text()), dict)

    def test_no_extra_unlisted_files(self):
        manifest = json.loads((FIXTURES / "manifest.json").read_text())
        listed = set(manifest["fixture_sha256"]) | {"manifest.json"}
        self.assertEqual({p.name for p in FIXTURES.glob("*.json")}, listed)


if __name__ == "__main__":
    unittest.main()
