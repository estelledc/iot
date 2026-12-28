#!/usr/bin/env python3
"""Run the full deterministic quality, test, strict build, and HTML validation pipeline."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _run(cmd: list[str]) -> None:
    print(f"$ {' '.join(cmd)}", flush=True)
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        raise SystemExit(result.returncode)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--site-dir",
        help="Output directory for mkdocs build --strict (uses a temporary directory when omitted).",
    )
    args = parser.parse_args(argv)

    py = sys.executable

    _run([py, "tools/validate_frontmatter.py", "--schema-only", "--fixtures"])
    _run([py, "tools/validate_frontmatter.py", "--all"])
    _run([py, "tools/check_markdown_fences.py", "--all"])
    _run([py, "tools/check_markdown_links.py", "--all", "--anchors", "--strict"])
    _run([py, "-m", "unittest", "discover", "-s", "tests", "-v"])

    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    try:
        if args.site_dir:
            site_dir = args.site_dir
        else:
            temp_dir = tempfile.TemporaryDirectory(prefix="iot-site-")
            site_dir = temp_dir.name

        _run([py, "-m", "mkdocs", "build", "--strict", "--site-dir", site_dir])
        _run(
            [
                py,
                "tools/validate_site.py",
                "--site-dir",
                site_dir,
                "--page",
                "index.html",
                "--assert-single-main",
                "--assert-single-footer",
                "--assert-single-h1",
                "--assert-text",
                "从物理信号到端边智能",
                "--assert-link",
                "foundation/",
                "--assert-link",
                "connectivity/",
                "--assert-link",
                "network/",
                "--assert-link",
                "computing/",
                "--assert-link",
                "intelligence/",
                "--assert-link",
                "security/",
                "--assert-link",
                "applications/",
                "--assert-link",
                "frontier/",
                "--assert-link",
                "roadmap/",
                "--assert-link",
                "https://github.com/estelledc/iot",
                "--assert-canonical",
                "https://estelledc.github.io/iot/",
                "--assert-meta",
                "og:title",
                "--assert-meta",
                "og:description",
                "--assert-meta",
                "og:url",
                "--assert-meta",
                "twitter:card",
                "--assert-meta",
                "twitter:title",
                "--assert-json-ld-type",
                "WebSite",
                "--assert-json-ld-type",
                "CollectionPage",
                "--external-link-rel",
            ]
        )
        _run(
            [
                py,
                "tools/validate_site.py",
                "--site-dir",
                site_dir,
                "--page",
                "foundation/index.html",
                "--assert-single-main",
                "--assert-single-footer",
                "--assert-single-h1",
                "--external-link-rel",
            ]
        )
        _run(
            [
                py,
                "tools/validate_site.py",
                "--site-dir",
                site_dir,
                "--page",
                "404.html",
                "--assert-single-main",
                "--assert-single-footer",
                "--assert-single-h1",
                "--assert-text",
                "未找到对应的物联网技术页面",
                "--assert-canonical",
                "https://estelledc.github.io/iot/404.html",
                "--assert-robots",
                "noindex,follow",
                "--forbid-json-ld",
                "--external-link-rel",
            ]
        )
    finally:
        if temp_dir is not None:
            temp_dir.cleanup()

    print("ALL_SITE_CHECKS_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
