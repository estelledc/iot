from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from overrides.hooks import mathjax
from tools import check_markdown_fences, check_markdown_links, validate_site
from tools.iot_domain.paths import REPO_ROOT


FORBIDDEN_PORTAL_JARGON = (
    "HUMAN_APPROVED",
    "SOURCE VERIFIED",
    "UNVERIFIED",
    "UNREVIEWED",
    "NOT_TRACKED",
    "TRUTH MODE",
    "Project proof",
    "PARKED_HUMAN_EVIDENCE",
    "M1 治理基线",
    "STRUCTURAL",
    "Product Systems Builder",
)


class HomepageCleanCraftTests(unittest.TestCase):
    def test_editable_home_content_lives_in_markdown(self) -> None:
        template = (REPO_ROOT / "overrides/home.html").read_text(encoding="utf-8")
        markdown = (REPO_ROOT / "docs/index.md").read_text(encoding="utf-8")
        self.assertIn("{{ page.content }}", template)
        self.assertNotIn("物联网全栈技术学习站", template)
        self.assertIn("物联网全栈技术学习站", markdown)

    def test_portal_and_readme_contain_no_governance_or_portfolio_jargon(self) -> None:
        for relative in (
            "README.md",
            "docs/index.md",
            "docs/roadmap.md",
            "docs/tags.md",
            "mkdocs.yml",
            "overrides/home.html",
            "overrides/main.html",
            "overrides/404.html",
            "overrides/partials/footer.html",
        ):
            text = (REPO_ROOT / relative).read_text(encoding="utf-8")
            for forbidden in FORBIDDEN_PORTAL_JARGON:
                self.assertNotIn(
                    forbidden,
                    text,
                    f"{relative} still contains governance/portfolio jargon: {forbidden!r}",
                )

    def test_homepage_links_all_eight_layers_and_roadmap(self) -> None:
        markdown = (REPO_ROOT / "docs/index.md").read_text(encoding="utf-8")
        for href in (
            "roadmap/",
            "foundation/",
            "connectivity/",
            "network/",
            "computing/",
            "intelligence/",
            "security/",
            "applications/",
            "frontier/",
        ):
            self.assertIn(f'href="{href}"', markdown)

    def test_mkdocs_loads_design_tokens_without_governance_tabs(self) -> None:
        config = (REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
        self.assertIn("assets/css/jx/tokens.css", config)
        self.assertIn("assets/css/jx/components.css", config)
        self.assertNotIn("维护与质量", config)
        self.assertNotIn("progress.md", config)
        self.assertNotIn("content-schema.md", config)
        self.assertNotIn("catalog.md", config)

    def test_mkdocs_nav_mounts_every_canonical_paper(self) -> None:
        import re
        config = (REPO_ROOT / "mkdocs.yml").read_text(encoding="utf-8")
        nav_papers = set(re.findall(r"[a-z]+/papers/[a-z0-9-]+\.md", config))
        disk_papers = {
            path.relative_to(REPO_ROOT / "docs").as_posix()
            for path in (REPO_ROOT / "docs").glob("*/papers/*.md")
        }
        self.assertEqual(disk_papers, nav_papers)

    def test_home_interactions_are_pointer_safe_and_motion_reduced(self) -> None:
        template = (REPO_ROOT / "overrides/home.html").read_text(encoding="utf-8")
        override = (REPO_ROOT / "docs/assets/css/jx-override.css").read_text(encoding="utf-8")
        for marker in (
            "@media (hover: hover) and (pointer: fine)",
            ".iot-stack-map a:focus-visible",
            ".iot-stack-map a:active",
            ".iot-layer-card:focus-visible",
            ".iot-layer-card:active",
            "@media (prefers-reduced-motion: reduce)",
        ):
            self.assertIn(marker, template)
        self.assertNotIn("transition: all", template)
        self.assertNotIn("animation-duration: 0.01ms", override)
        self.assertNotIn("--jx-line", override)
        self.assertNotIn(".iot-pill", override)

    def test_home_keeps_material_mobile_drawer_available(self) -> None:
        template = (REPO_ROOT / "overrides/home.html").read_text(encoding="utf-8")
        self.assertNotIn(".md-sidebar { display: none !important; }", template)
        self.assertIn(".md-sidebar--secondary { display: none !important; }", template)
        self.assertIn("@media screen and (min-width: 76.25em)", template)
        self.assertIn(".md-sidebar--primary { display: none !important; }", template)
        self.assertIn("@media (max-width: 700px)", template)
        self.assertIn(".iot-stack-map a", template)
        self.assertIn("grid-template-columns: 34px minmax(0, 1fr) auto", template)

    def test_mathjax_is_injected_only_for_formula_pages(self) -> None:
        ordinary = "<html><body><main>No formula</main></body></html>"
        formula = '<html><body><span class="arithmatex">\\(x\\)</span></body></html>'
        self.assertEqual(ordinary, mathjax.on_post_page(ordinary))
        rendered = mathjax.on_post_page(formula)
        self.assertIn("mathjax@3.2.2", rendered)
        self.assertIn("window.MathJax", rendered)


class MarkdownQualityToolTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.old_link_root = check_markdown_links.ROOT
        self.old_docs_root = check_markdown_links.DOCS_ROOT
        self.old_fence_root = check_markdown_fences.ROOT
        check_markdown_links.ROOT = self.root
        check_markdown_links.DOCS_ROOT = self.root / "docs"
        check_markdown_fences.ROOT = self.root

    def tearDown(self) -> None:
        check_markdown_links.ROOT = self.old_link_root
        check_markdown_links.DOCS_ROOT = self.old_docs_root
        check_markdown_fences.ROOT = self.old_fence_root
        self.tempdir.cleanup()

    def test_missing_relative_link_fails(self) -> None:
        source = self.root / "docs" / "index.md"
        source.parent.mkdir(parents=True)
        source.write_text("[missing](missing.md)\n", encoding="utf-8")
        errors = check_markdown_links.check_file(source, check_anchors=True)
        self.assertEqual(1, len(errors))
        self.assertIn("missing link target", errors[0])

    def test_existing_link_and_anchor_pass(self) -> None:
        source = self.root / "docs" / "index.md"
        target = self.root / "docs" / "guide.md"
        source.parent.mkdir(parents=True)
        source.write_text("[guide](guide.md#开始)\n", encoding="utf-8")
        target.write_text("# 开始\n", encoding="utf-8")
        self.assertEqual([], check_markdown_links.check_file(source, check_anchors=True))

    def test_published_doc_link_outside_docs_dir_fails(self) -> None:
        source = self.root / "docs" / "plans" / "review.md"
        target = self.root / "data" / "progress.yml"
        source.parent.mkdir(parents=True)
        target.parent.mkdir(parents=True)
        target.write_text("status: done\n", encoding="utf-8")
        source.write_text("[progress](../../data/progress.yml)\n", encoding="utf-8")
        errors = check_markdown_links.check_file(
            source,
            check_anchors=True,
            published=True,
        )
        self.assertEqual(1, len(errors))
        self.assertIn("published link target outside docs_dir", errors[0])
        self.assertIn("docs/plans/review.md", errors[0])

    def test_published_reference_link_outside_docs_dir_fails(self) -> None:
        source = self.root / "docs" / "plans" / "review.md"
        target = self.root / "data" / "progress.yml"
        source.parent.mkdir(parents=True)
        target.parent.mkdir(parents=True)
        target.write_text("status: done\n", encoding="utf-8")
        source.write_text(
            "[progress][state]\n\n[state]: ../../data/progress.yml\n",
            encoding="utf-8",
        )
        errors = check_markdown_links.check_file(
            source,
            check_anchors=True,
            published=True,
        )
        self.assertEqual(1, len(errors))
        self.assertIn("published link target outside docs_dir", errors[0])

    def test_published_shortcut_reference_outside_docs_dir_fails(self) -> None:
        source = self.root / "docs" / "plans" / "review.md"
        target = self.root / "data" / "progress.yml"
        source.parent.mkdir(parents=True)
        target.parent.mkdir(parents=True)
        target.write_text("status: done\n", encoding="utf-8")
        source.write_text(
            "[progress]\n\n[progress]: ../../data/progress.yml\n",
            encoding="utf-8",
        )
        errors = check_markdown_links.check_file(
            source,
            check_anchors=True,
            published=True,
        )
        self.assertEqual(1, len(errors))
        self.assertIn("published link target outside docs_dir", errors[0])

    def test_inline_code_is_not_treated_as_shortcut_reference(self) -> None:
        source = self.root / "docs" / "plans" / "review.md"
        target = self.root / "data" / "progress.yml"
        source.parent.mkdir(parents=True)
        target.parent.mkdir(parents=True)
        target.write_text("status: done\n", encoding="utf-8")
        source.write_text(
            "Use `[progress]` as a literal.\n"
            "Use `a multiline literal\n[progress]\nthat stays code`.\n"
            "Python-Markdown also treats ````[progress]` as code.\n\n"
            "[progress]: ../../data/progress.yml\n",
            encoding="utf-8",
        )
        self.assertEqual(
            [],
            check_markdown_links.check_file(
                source,
                check_anchors=True,
                published=True,
            ),
        )

    def test_published_link_outside_repository_reports_boundary(self) -> None:
        source = self.root / "docs" / "plans" / "review.md"
        source.parent.mkdir(parents=True)
        source.write_text("[outside](../../../outside.md)\n", encoding="utf-8")
        errors = check_markdown_links.check_file(
            source,
            check_anchors=True,
            published=True,
        )
        self.assertEqual(1, len(errors))
        self.assertIn("published link target outside docs_dir", errors[0])
        self.assertIn("<outside repository>", errors[0])

    def test_nonclosing_fence_info_cannot_hide_published_link(self) -> None:
        source = self.root / "docs" / "plans" / "review.md"
        guide = self.root / "docs" / "guide.md"
        target = self.root / "data" / "progress.yml"
        source.parent.mkdir(parents=True)
        target.parent.mkdir(parents=True)
        guide.write_text("# Guide\n", encoding="utf-8")
        target.write_text("status: done\n", encoding="utf-8")
        source.write_text(
            "```markdown\n"
            "```not-a-closing-fence\n"
            "[example](../guide.md)\n"
            "```\n"
            "[progress](../../data/progress.yml)\n",
            encoding="utf-8",
        )
        errors = check_markdown_links.check_file(
            source,
            check_anchors=True,
            published=True,
        )
        self.assertEqual(1, len(errors))
        self.assertIn("published link target outside docs_dir", errors[0])

    def test_published_symlink_source_cannot_escape_docs_dir(self) -> None:
        source = self.root / "docs" / "linked.md"
        outside_source = self.root / "data" / "source.md"
        target = self.root / "data" / "target.yml"
        source.parent.mkdir(parents=True)
        outside_source.parent.mkdir(parents=True)
        outside_source.write_text("[target](../data/target.yml)\n", encoding="utf-8")
        target.write_text("status: done\n", encoding="utf-8")
        source.symlink_to(outside_source)
        errors = check_markdown_links.check_file(
            source,
            check_anchors=True,
            published=True,
        )
        self.assertEqual(1, len(errors))
        self.assertIn("published link target outside docs_dir", errors[0])

    def test_repository_markdown_can_link_to_repository_data(self) -> None:
        source = self.root / "README.md"
        target = self.root / "docs" / "roadmap.md"
        target.parent.mkdir(parents=True)
        target.write_text("# Roadmap\n", encoding="utf-8")
        source.write_text("[roadmap](docs/roadmap.md)\n", encoding="utf-8")
        self.assertEqual(
            [],
            check_markdown_links.check_file(
                source,
                check_anchors=True,
                published=True,
            ),
        )

    def test_published_iot_absolute_directory_and_anchor_pass(self) -> None:
        source = self.root / "docs" / "index.md"
        guide = self.root / "docs" / "guide" / "index.md"
        source.parent.mkdir(parents=True)
        guide.parent.mkdir(parents=True)
        source.write_text("[guide](/iot/guide/#开始)\n", encoding="utf-8")
        guide.write_text("# 开始\n", encoding="utf-8")
        self.assertEqual(
            [],
            check_markdown_links.check_file(
                source,
                check_anchors=True,
                published=True,
            ),
        )

    def test_heading_swallowed_by_bare_fence_fails(self) -> None:
        source = self.root / "broken.md"
        source.write_text("```\nnot code\n## swallowed\n```\n", encoding="utf-8")
        errors = check_markdown_fences.check_file(source)
        self.assertTrue(any("swallowed" in error for error in errors))


class SiteValidationTests(unittest.TestCase):
    def test_duplicate_landmarks_and_unsafe_blank_link_fail(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(
                "<main><h1>Home</h1></main><main></main>"
                "<footer></footer><footer></footer>"
                '<a href="https://example.com" target="_blank">x</a>',
                encoding="utf-8",
            )
            errors = validate_site.validate_page(
                page,
                single_main=True,
                single_footer=True,
                single_h1=True,
                external_link_rel=True,
            )
            self.assertEqual(3, len(errors))

    def test_expected_structure_text_and_link_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(
                "<main><h1>物联网全栈技术学习站</h1>"
                '<a href="foundation/">Layer 1</a></main>'
                "<footer></footer>",
                encoding="utf-8",
            )
            self.assertEqual(
                [],
                validate_site.validate_page(
                    page,
                    single_main=True,
                    single_footer=True,
                    single_h1=True,
                    expected_text=["物联网全栈技术学习站"],
                    expected_links=["foundation/"],
                ),
            )

    def test_canonical_social_metadata_and_json_ld_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(
                '<link rel="canonical" href="https://example.com/iot/">'
                '<meta property="og:title" content="IoT">'
                '<meta name="twitter:card" content="summary">'
                '<script type="application/ld+json">'
                '{"@context":"https://schema.org","@type":"WebSite"}'
                "</script><main><h1>IoT</h1></main><footer></footer>",
                encoding="utf-8",
            )
            self.assertEqual(
                [],
                validate_site.validate_page(
                    page,
                    expected_canonical="https://example.com/iot/",
                    expected_meta=["og:title", "twitter:card"],
                    expected_json_ld_types=["WebSite"],
                ),
            )

    def test_404_contract_requires_noindex_and_no_json_ld(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "404.html"
            page.write_text(
                '<link rel="canonical" href="https://example.com/iot/404.html">'
                '<meta name="robots" content="noindex,follow">'
                '<main><h1>Not found</h1></main><footer>Exit</footer>',
                encoding="utf-8",
            )
            self.assertEqual(
                [],
                validate_site.validate_page(
                    page,
                    single_main=True,
                    single_footer=True,
                    single_h1=True,
                    expected_canonical="https://example.com/iot/404.html",
                    expected_robots="noindex,follow",
                    forbid_json_ld=True,
                ),
            )

    def test_missing_or_invalid_discovery_metadata_fails(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            page = Path(directory) / "index.html"
            page.write_text(
                '<meta property="og:title" content="">'
                '<script type="application/ld+json">{invalid}</script>',
                encoding="utf-8",
            )
            errors = validate_site.validate_page(
                page,
                expected_canonical="https://example.com/iot/",
                expected_meta=["og:title"],
                expected_json_ld_types=["WebSite"],
            )
            self.assertEqual(4, len(errors))


if __name__ == "__main__":
    unittest.main()
