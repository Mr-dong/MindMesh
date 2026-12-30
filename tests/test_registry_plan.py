"""Check local publication plans without contacting any registry."""
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.check_registry_plan import check


SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check_registry_plan.py"


class RegistryPlanTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def spec(self, filename, *, name="io.github.example/demo", version="99.0.0", packages=None):
        path = self.root / filename
        path.write_text(json.dumps({
            "name": name, "version": version, "packages": packages or [{"registryType": "pypi"}],
        }), encoding="utf-8")
        return path

    def test_distinct_versions_and_names_pass(self):
        pypi = self.spec("pypi.json")
        bundle = self.spec("bundle.json", version="99.0.1", packages=[{"registryType": "mcpb"}])
        other = self.spec("other.json", name="io.github.example/other")
        self.assertEqual(check([pypi, bundle, other]), 3)

    def test_same_identity_conflicts_even_with_different_or_identical_packages(self):
        pypi = self.spec("pypi.json")
        bundle = self.spec("bundle.json", packages=[{"registryType": "mcpb"}])
        same = self.spec("same.json")
        for path in (bundle, same):
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "Duplicate registry publication"):
                check([pypi, path])

    def test_combined_document_is_one_publication(self):
        combined = self.spec("combined.json", packages=[{"registryType": "pypi"}, {"registryType": "mcpb"}])
        self.assertEqual(check([combined]), 1)

    def test_cli_failure_and_success(self):
        pypi, duplicate = self.spec("pypi.json"), self.spec("bundle.json")
        result = subprocess.run([sys.executable, str(SCRIPT), str(pypi), str(duplicate)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("Duplicate registry publication", result.stderr)
        result = subprocess.run([sys.executable, str(SCRIPT), str(pypi)],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0)
        self.assertIn("offline only", result.stdout)

    def test_bad_metadata(self):
        missing = self.root / "missing.json"
        missing.write_text('{"name": "io.github.example/demo"}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "name and version"):
            check([missing])
