"""Tests for bibliography reference commands (`cor ref`)."""

import pytest
from click.testing import CliRunner

from cor.cli import cli
from cor.commands.refs import _search_references


BIB = """@article{vaswani2017,
  title = {Attention Is All You Need},
  author = {Vaswani, Ashish and Shazeer, Noam},
  year = {2017},
}
@article{smith2020,
  title = {Sourdough Fermentation Dynamics},
  author = {Smith, Jane},
  year = {2020},
}
"""


def test_search_references_ranks_substring():
    entries = [
        {"ID": "vaswani2017", "author": "Vaswani, Ashish", "title": "Attention Is All You Need", "year": "2017"},
        {"ID": "smith2020", "author": "Smith, Jane", "title": "Sourdough Fermentation", "year": "2020"},
    ]
    results = _search_references(entries, "attention")
    assert results, "expected at least one match"
    top_entry, top_score = results[0]
    assert top_entry["ID"] == "vaswani2017"
    assert isinstance(top_score, (int, float))
    # An unrelated query should not match anything.
    assert _search_references(entries, "quantum chromodynamics") == []


def test_search_references_empty_query():
    assert _search_references([{"ID": "x", "title": "y"}], "   ") == []


def test_ref_search_cli_runs_and_matches(temp_vault, runner):
    """Regression: `cor ref search` previously crashed (returned a
    NotImplementedError instance that was then sliced)."""
    (temp_vault / "backlog.md").write_text("---\ntype: backlog\n---\n## Inbox\n")
    ref_dir = temp_vault / "ref"
    ref_dir.mkdir()
    (ref_dir / "references.bib").write_text(BIB)

    result = runner.invoke(cli, ["ref", "search", "attention"])
    assert result.exit_code == 0, result.output
    assert "vaswani2017" in result.output
    assert "smith2020" not in result.output


def test_ref_search_cli_no_refs(temp_vault, runner):
    (temp_vault / "backlog.md").write_text("---\ntype: backlog\n---\n## Inbox\n")
    result = runner.invoke(cli, ["ref", "search", "anything"])
    assert result.exit_code == 0, result.output
    assert "No references" in result.output


def _seed_refs(temp_vault):
    (temp_vault / "backlog.md").write_text("---\ntype: backlog\n---\n## Inbox\n")
    ref_dir = temp_vault / "ref"
    ref_dir.mkdir()
    (ref_dir / "references.bib").write_text(BIB)
    (ref_dir / "vaswani2017.md").write_text("---\ntype: note\ntags: []\n---\n# Attention\n")
    return ref_dir


def test_ref_del_removes_markdown_and_bib_entry(temp_vault, runner):
    """Regression: del must also remove the .bib entry (was leaving it dangling)."""
    ref_dir = _seed_refs(temp_vault)
    result = runner.invoke(cli, ["ref", "del", "-f", "vaswani2017"])
    assert result.exit_code == 0, result.output
    assert not (ref_dir / "vaswani2017.md").exists()
    bib = (ref_dir / "references.bib").read_text()
    assert "vaswani2017" not in bib
    assert "smith2020" in bib  # unrelated entry untouched


def test_ref_del_confirmation_shows_title_from_bib(temp_vault, runner):
    """Regression: confirmation showed a blank title (read from frontmatter that
    never held it); it must now read the title from the .bib."""
    ref_dir = _seed_refs(temp_vault)
    result = runner.invoke(cli, ["ref", "del", "vaswani2017"], input="n\n")
    assert "Attention Is All You Need" in result.output
    assert (ref_dir / "vaswani2017.md").exists()  # cancelled, nothing removed


@pytest.mark.parametrize(
    "identifier, expected",
    [
        # bioRxiv/medRxiv page decorations must not leak into the DOI
        ("https://www.biorxiv.org/content/10.64898/2026.12.02.770943v1.full.pdf",
         "10.64898/2026.12.02.770943"),
        ("https://www.biorxiv.org/content/10.64898/2026.12.02.770943v1.full",
         "10.64898/2026.12.02.770943"),
        ("https://www.biorxiv.org/content/10.1101/2025.07.24.666581v1",
         "10.1101/2025.07.24.666581"),
        ("https://www.biorxiv.org/content/10.1101/2025.07.24.666581v12.full.pdf+html",
         "10.1101/2025.07.24.666581"),
        ("https://www.biorxiv.org/content/10.1101/2025.07.24.666581.full.pdf",
         "10.1101/2025.07.24.666581"),
        ("https://www.biorxiv.org/content/10.1101/2025.07.24.666581v2.full.pdf?download=true#page=3",
         "10.1101/2025.07.24.666581"),
        ("https://www.medrxiv.org/content/10.1101/2023.01.01.23284000v1.abstract",
         "10.1101/2023.01.01.23284000"),
        ("https://www.biorxiv.org/content/biorxiv/early/2023/01/02/2023.01.01.522000.full.pdf",
         "10.1101/2023.01.01.522000"),
        ("https://www.biorxiv.org/content/10.1101/123456v1.full.pdf",
         "10.1101/123456"),
        # Unchanged behaviour
        ("https://doi.org/10.1101/2025.07.24.666581", "10.1101/2025.07.24.666581"),
        ("10.1234/example.2024", "10.1234/example.2024"),
        ("https://arxiv.org/abs/1706.03762", "10.48550/arXiv.1706.03762"),
    ],
)
def test_extract_doi_from_url(identifier, expected):
    from cor.crossref import extract_doi_from_url

    doi, _ = extract_doi_from_url(identifier)
    assert doi == expected
