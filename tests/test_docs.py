"""Structural gates on the documentation inventory in docs/patterns/.

The README asserts a pattern count in three independent places: a prose
numeral, the rows of the Core Patterns table, and one link per pattern. Disk
is the only authority. Before these tests existed the three claims were gated
by nothing in-repo -- a weekly maintenance agent was the sole check, which is
exactly the replicated-count failure docs/patterns/cross-surface-reconciliation.md
describes.

Rules enforced:
- Every docs/patterns/*.md is linked from the README's Core Patterns table
- Every docs/patterns/*.md is linked from ARCHITECTURE.md's deep-dive list
- The README repository-layout tree comment states the disk count
- Every table link resolves to a file that exists
- The prose numeral agrees with the file count on disk
- Each pattern doc has an H1 and a one-line descriptor beneath it
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PATTERNS_DIR = REPO_ROOT / "docs" / "patterns"
README = REPO_ROOT / "README.md"
ARCHITECTURE = REPO_ROOT / "ARCHITECTURE.md"

NUMERALS = {
    "Ten": 10, "Eleven": 11, "Twelve": 12, "Thirteen": 13, "Fourteen": 14,
    "Fifteen": 15, "Sixteen": 16, "Seventeen": 17, "Eighteen": 18,
    "Nineteen": 19, "Twenty": 20,
}


def _pattern_files() -> set[str]:
    return {p.name for p in PATTERNS_DIR.glob("*.md") if p.name != "README.md"}


def _links(path: Path) -> set[str]:
    return set(re.findall(r"docs/patterns/([a-z0-9-]+\.md)", path.read_text(encoding="utf-8")))


def _readme_links() -> set[str]:
    return _links(README)


def test_patterns_dir_is_populated():
    assert len(_pattern_files()) >= 14


def test_every_pattern_doc_is_linked_from_readme():
    unlinked = _pattern_files() - _readme_links()
    assert not unlinked, f"pattern docs on disk but absent from README: {sorted(unlinked)}"


def test_every_readme_pattern_link_resolves():
    missing = {name for name in _readme_links() if not (PATTERNS_DIR / name).is_file()}
    assert not missing, f"README links to nonexistent pattern docs: {sorted(missing)}"


def test_prose_numeral_matches_disk():
    text = README.read_text(encoding="utf-8")
    match = re.search(r"\b([A-Z][a-z]+) architectural patterns form the foundation", text)
    assert match, "README is missing the 'N architectural patterns form the foundation' claim"
    word = match.group(1)
    assert word in NUMERALS, f"unrecognized numeral in README pattern claim: {word!r}"
    assert NUMERALS[word] == len(_pattern_files()), (
        f"README prose claims {word} ({NUMERALS[word]}) patterns, "
        f"disk holds {len(_pattern_files())}"
    )


def test_every_pattern_doc_is_linked_from_architecture():
    unlinked = _pattern_files() - _links(ARCHITECTURE)
    assert not unlinked, f"pattern docs on disk but absent from ARCHITECTURE.md: {sorted(unlinked)}"


def test_layout_tree_count_matches_disk():
    match = re.search(r"#\s+(\d+) deep-dive pattern docs", README.read_text(encoding="utf-8"))
    assert match, "README layout tree is missing the 'N deep-dive pattern docs' comment"
    assert int(match.group(1)) == len(_pattern_files()), (
        f"README layout tree claims {match.group(1)} pattern docs, disk holds {len(_pattern_files())}"
    )


def _prose_lines(path: Path) -> list[str]:
    """Document lines with fenced code blocks removed.

    A ``# comment`` on the first column of a shell or Python block is not a
    heading, and counting it as one is how a structural linter manufactures
    findings about correct documents.
    """
    out: list[str] = []
    fenced = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if not fenced:
            out.append(line.rstrip())
    return out


def test_every_pattern_doc_has_h1_and_descriptor():
    for path in sorted(PATTERNS_DIR.glob("*.md")):
        lines = _prose_lines(path)
        h1 = [i for i, line in enumerate(lines) if line.startswith("# ")]
        assert h1, f"{path.name}: no H1"
        assert len(h1) == 1, f"{path.name}: {len(h1)} H1 headings, expected exactly 1"
        after = [line for line in lines[h1[0] + 1:] if line.strip()]
        assert after, f"{path.name}: H1 with no body"
        assert not after[0].startswith("#"), (
            f"{path.name}: H1 is followed directly by a heading, expected a descriptor line"
        )
