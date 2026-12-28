from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools import validate_frontmatter
from tools.iot_domain import LAYERS


class FrontmatterSchemaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.schema = validate_frontmatter.load_schema()
        cls.fixtures = validate_frontmatter.ROOT / "tests/fixtures/frontmatter"

    def test_fixture_contract(self) -> None:
        self.assertEqual([], validate_frontmatter.validate_fixtures(self.fixtures, self.schema))

    def test_semantic_path_checks_id_and_layer(self) -> None:
        fixture = self.fixtures / "valid-technical-analysis.md"
        payload, parse_issues = validate_frontmatter.parse_frontmatter(fixture)
        self.assertEqual([], parse_issues)
        assert payload is not None
        issues = validate_frontmatter.validate_payload(
            payload,
            validate_frontmatter.ROOT / "docs/network/papers/wrong-filename.md",
            self.schema,
            semantic_paths=True,
        )
        self.assertTrue(any(issue.location == "id" for issue in issues))

    def test_prerequisite_integrity_detects_missing_and_self_refs(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            papers = root / "docs" / "network" / "papers"
            papers.mkdir(parents=True)
            a = papers / "alpha.md"
            b = papers / "beta.md"
            a.write_text(
                "---\n"
                "schema_version: '1.0'\n"
                "id: alpha\n"
                "title: Alpha\n"
                "layer: 3\n"
                "content_type: tutorial\n"
                "difficulty: beginner\n"
                "reading_time: 10\n"
                "prerequisites:\n"
                "  - alpha\n"
                "  - ghost-id\n"
                "tags:\n"
                "  - MQTT\n"
                "---\n# Alpha\n",
                encoding="utf-8",
            )
            b.write_text(
                "---\n"
                "schema_version: '1.0'\n"
                "id: beta\n"
                "title: Beta\n"
                "layer: 3\n"
                "content_type: tutorial\n"
                "difficulty: beginner\n"
                "reading_time: 10\n"
                "prerequisites:\n"
                "  - alpha\n"
                "tags:\n"
                "  - MQTT\n"
                "---\n# Beta\n",
                encoding="utf-8",
            )
            issues = validate_frontmatter.validate_prerequisites([a, b], repo_root=root)
            codes = {issue.code for issue in issues}
            self.assertEqual({"SELF_PREREQUISITE", "UNKNOWN_PREREQUISITE"}, codes)

    def test_layer_index_coverage_detects_missing_and_phantom_links(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for layer in LAYERS:
                layer_dir = root / "docs" / layer.slug
                (layer_dir / "papers").mkdir(parents=True)
                (layer_dir / "index.md").write_text(f"# {layer.name}\n", encoding="utf-8")
            (root / "docs/network/papers/real-doc.md").write_text("# Real\n", encoding="utf-8")
            (root / "docs/network/index.md").write_text(
                "# Network\n- [Ghost](papers/ghost-doc.md)\n",
                encoding="utf-8",
            )
            issues = validate_frontmatter.validate_layer_indexes(repo_root=root)
            codes = {issue.code for issue in issues}
            self.assertEqual({"INDEX_MISSING_PAPERS", "INDEX_PHANTOM_PAPERS"}, codes)


if __name__ == "__main__":
    unittest.main()
