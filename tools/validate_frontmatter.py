#!/usr/bin/env python3
"""Validate IoT content frontmatter, prerequisite integrity, and layer index coverage."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker
from jsonschema.exceptions import SchemaError


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.iot_domain import LAYERS, LAYER_ID_BY_SLUG, ContentError, parse_document
from tools.iot_domain.content import parse_frontmatter_bytes
from tools.iot_domain.paths import ContentPathError, content_identity, iter_content_paths

SCHEMA_PATH = ROOT / "schemas/content-frontmatter.schema.json"
LAYER_BY_SLUG = LAYER_ID_BY_SLUG
INDEX_PAPER_LINK_RE = re.compile(r"\]\((papers/([a-z0-9-]+)\.md)(?:#[^)]+)?\)")


@dataclass(frozen=True)
class ValidationIssue:
    path: str
    location: str
    message: str
    code: str = ""

    def render(self) -> str:
        suffix = f"::{self.location}" if self.location else ""
        return f"{self.path}{suffix}: {self.message}"


def load_schema(path: Path = SCHEMA_PATH) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(payload)
    return payload


def parse_frontmatter(path: Path) -> tuple[dict[str, Any] | None, list[ValidationIssue]]:
    relative = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
    try:
        parts = parse_frontmatter_bytes(path.read_bytes(), path=relative)
    except ContentError as exc:
        issue = exc.issue
        return None, [ValidationIssue(relative, issue.location, issue.message, issue.code)]
    return parts.frontmatter, []


def _json_path(parts: list[Any]) -> str:
    return ".".join(str(part) for part in parts)


def validate_payload(
    payload: dict[str, Any],
    path: Path,
    schema: dict[str, Any],
    *,
    semantic_paths: bool,
) -> list[ValidationIssue]:
    relative = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    issues = [
        ValidationIssue(relative, _json_path(list(error.absolute_path)), error.message)
        for error in sorted(validator.iter_errors(payload), key=lambda item: list(item.absolute_path))
    ]
    if not semantic_paths:
        return issues

    try:
        layer, content_id = content_identity(path, repo_root=ROOT)
    except ContentPathError as exc:
        issues.append(ValidationIssue(relative, exc.location, exc.message, exc.code))
        return issues
    if payload.get("layer") != layer.id:
        issues.append(
            ValidationIssue(relative, "layer", f"expected layer {layer.id} from path, got {payload.get('layer')}")
        )
    if payload.get("id") != content_id:
        issues.append(ValidationIssue(relative, "id", f"expected id {content_id!r} from filename"))
    return issues


def validate_file(
    path: Path,
    schema: dict[str, Any],
    *,
    semantic_paths: bool = True,
) -> list[ValidationIssue]:
    relative = path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else path.as_posix()
    if semantic_paths:
        try:
            content_identity(path, repo_root=ROOT)
        except ContentPathError as exc:
            return [ValidationIssue(relative, exc.location, exc.message, exc.code)]
    payload, issues = parse_frontmatter(path)
    if payload is None:
        return issues
    issues.extend(validate_payload(payload, path, schema, semantic_paths=semantic_paths))
    if semantic_paths and not issues:
        try:
            parse_document(path, repo_root=ROOT)
        except ContentError as exc:
            issue = exc.issue
            issues.append(ValidationIssue(relative, issue.location, issue.message, issue.code))
    return issues


def validate_prerequisites(paths: list[Path], repo_root: Path = ROOT) -> list[ValidationIssue]:
    """Verify every prerequisite ID resolves to an existing document and is not self-referential."""

    known_ids: set[str] = set()
    parsed: list[tuple[str, str, list[str]]] = []
    for path in paths:
        try:
            _layer, content_id = content_identity(path, repo_root=repo_root)
        except ContentPathError:
            continue
        known_ids.add(content_id)
        payload, parse_issues = parse_frontmatter(path)
        if payload is None or parse_issues:
            continue
        prereqs = payload.get("prerequisites")
        if isinstance(prereqs, list):
            relative = path.relative_to(repo_root).as_posix()
            parsed.append((relative, content_id, [item for item in prereqs if isinstance(item, str)]))

    issues: list[ValidationIssue] = []
    for relative, content_id, prereqs in parsed:
        for ref in prereqs:
            if ref == content_id:
                issues.append(
                    ValidationIssue(
                        relative,
                        "prerequisites",
                        f"self-referential prerequisite {ref!r}",
                        "SELF_PREREQUISITE",
                    )
                )
            elif ref not in known_ids:
                issues.append(
                    ValidationIssue(
                        relative,
                        "prerequisites",
                        f"unknown prerequisite id {ref!r}",
                        "UNKNOWN_PREREQUISITE",
                    )
                )
    return issues


def validate_layer_indexes(repo_root: Path = ROOT) -> list[ValidationIssue]:
    """Verify every layer index.md links 100% of that layer's papers with zero phantom links."""

    issues: list[ValidationIssue] = []
    papers_by_slug: dict[str, set[str]] = {layer.slug: set() for layer in LAYERS}
    for path in iter_content_paths(repo_root=repo_root):
        try:
            layer, content_id = content_identity(path, repo_root=repo_root)
        except ContentPathError:
            continue
        papers_by_slug[layer.slug].add(content_id)

    for layer in LAYERS:
        index_path = repo_root / "docs" / layer.slug / "index.md"
        relative = index_path.relative_to(repo_root).as_posix()
        if not index_path.is_file():
            issues.append(ValidationIssue(relative, "", "missing layer index.md", "MISSING_LAYER_INDEX"))
            continue
        linked = {match.group(2) for match in INDEX_PAPER_LINK_RE.finditer(index_path.read_text(encoding="utf-8"))}
        actual = papers_by_slug[layer.slug]
        missing = sorted(actual - linked)
        phantom = sorted(linked - actual)
        if missing:
            issues.append(
                ValidationIssue(
                    relative,
                    "coverage",
                    f"layer index missing {len(missing)} paper link(s): {', '.join(missing[:10])}",
                    "INDEX_MISSING_PAPERS",
                )
            )
        if phantom:
            issues.append(
                ValidationIssue(
                    relative,
                    "coverage",
                    f"layer index has {len(phantom)} phantom paper link(s): {', '.join(phantom[:10])}",
                    "INDEX_PHANTOM_PAPERS",
                )
            )
    return issues


def validate_fixtures(directory: Path, schema: dict[str, Any]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    fixtures = sorted(directory.glob("*.md"))
    if not fixtures:
        return [ValidationIssue(directory.as_posix(), "", "no frontmatter fixtures found")]
    for fixture in fixtures:
        actual = validate_file(fixture, schema, semantic_paths=False)
        expects_valid = fixture.name.startswith("valid-")
        expects_invalid = fixture.name.startswith("invalid-")
        if not expects_valid and not expects_invalid:
            issues.append(ValidationIssue(fixture.as_posix(), "filename", "fixture must start with valid- or invalid-"))
        elif expects_valid and actual:
            issues.extend(actual)
        elif expects_invalid and not actual:
            issues.append(ValidationIssue(fixture.as_posix(), "fixture", "invalid fixture unexpectedly passed"))
    return issues


def _paper_paths() -> list[Path]:
    return list(iter_content_paths(repo_root=ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema-only", action="store_true", help="validate schema and optional fixtures")
    parser.add_argument(
        "--fixtures",
        nargs="?",
        const="tests/fixtures/frontmatter",
        help="validate valid-/invalid- Markdown fixtures (default: tests/fixtures/frontmatter)",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="validate all docs/*/papers/*.md, prerequisite integrity, and layer index coverage",
    )
    parser.add_argument("--path", action="append", default=[], help="validate one repository-relative Markdown file")
    args = parser.parse_args(argv)
    if not args.schema_only and not args.all and not args.path:
        parser.error("use --schema-only, --all, or --path")

    try:
        schema = load_schema()
    except (OSError, json.JSONDecodeError, SchemaError) as exc:
        print(f"FRONTMATTER_SCHEMA_ERROR: {exc}", file=sys.stderr)
        return 2

    issues: list[ValidationIssue] = []
    checked = 0
    if args.fixtures:
        fixture_dir = (ROOT / args.fixtures).resolve()
        issues.extend(validate_fixtures(fixture_dir, schema))
        checked += len(list(fixture_dir.glob("*.md")))
    paths = _paper_paths() if args.all else [(ROOT / item).absolute() for item in args.path]
    for path in paths:
        if not path.is_file():
            issues.append(ValidationIssue(path.as_posix(), "", "file not found"))
            continue
        issues.extend(validate_file(path, schema))
        checked += 1
    if args.all:
        issues.extend(validate_prerequisites(paths, repo_root=ROOT))
        issues.extend(validate_layer_indexes(repo_root=ROOT))

    if issues:
        print("FRONTMATTER_INVALID", file=sys.stderr)
        for issue in issues:
            print(f"ERROR: {issue.render()}", file=sys.stderr)
        return 1
    print(f"FRONTMATTER_SCHEMA_OK checked={checked} schema_version={schema['properties']['schema_version']['const']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
