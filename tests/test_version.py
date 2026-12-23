"""The version in package/metadata.json must match the first release entry of CHANGELOG.md."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


class VersionTest(unittest.TestCase):
    def test_metadata_matches_first_changelog_entry(self):
        version = json.loads((ROOT / "package/metadata.json").read_text(encoding="utf-8"))["KPlugin"]["Version"]
        match = re.search(r"^## \[(\d+\.\d+\.\d+)\]", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"),
                          re.MULTILINE)
        self.assertIsNotNone(match, "CHANGELOG.md has no '## [X.Y.Z]' entry")
        self.assertEqual(version, match.group(1))


if __name__ == "__main__":
    unittest.main()
