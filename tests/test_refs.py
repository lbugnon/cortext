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


# --- PDFs ---------------------------------------------------------------

from cor.crossref import CrossrefResult
from cor.core.refs import ensure_pdf_gitignored
import cor.commands.refs as refs_mod

FAKE_PDF = b"%PDF-1.4 fake\n"


def _fake_result(doi="10.48550/arXiv.1706.03762"):
    return CrossrefResult(
        title="Attention Is All You Need", authors=["Vaswani, Ashish"], year=2017,
        doi=doi, journal="arXiv preprint", volume=None, pages=None,
        publisher="arXiv", abstract="We propose the Transformer.",
        entry_type="unpublished", url=None,
    )


@pytest.fixture
def offline_add(temp_vault, monkeypatch):
    """Stub out the network: metadata lookup and PDF download."""
    (temp_vault / "backlog.md").write_text("---\ntype: backlog\n---\n## Inbox\n")
    monkeypatch.setattr(refs_mod, "lookup_doi", lambda doi: _fake_result())
    calls = []

    def fake_download(url, dest):
        calls.append(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(FAKE_PDF)
        return True

    monkeypatch.setattr(refs_mod, "download_pdf", fake_download)
    return calls


def test_ensure_pdf_gitignored_is_idempotent(tmp_path):
    (tmp_path / ".gitignore").write_text(".*")  # no trailing newline
    assert ensure_pdf_gitignored(tmp_path) is True
    assert ensure_pdf_gitignored(tmp_path) is False
    lines = (tmp_path / ".gitignore").read_text().splitlines()
    assert ".*" in lines and lines.count("ref/pdf/") == 1


def test_ref_add_downloads_pdf_and_gitignores_it(temp_vault, runner, offline_add):
    result = runner.invoke(cli, ["ref", "add", "--no-edit", "1706.03762"])
    assert result.exit_code == 0, result.output
    assert offline_add == ["https://arxiv.org/pdf/1706.03762"]
    pdfs = list((temp_vault / "ref" / "pdf").glob("*.pdf"))
    assert len(pdfs) == 1 and pdfs[0].read_bytes() == FAKE_PDF
    assert "ref/pdf/" in (temp_vault / ".gitignore").read_text().splitlines()


def test_ref_add_no_pdf_skips_download(temp_vault, runner, offline_add):
    result = runner.invoke(cli, ["ref", "add", "--no-edit", "--no-pdf", "1706.03762"])
    assert result.exit_code == 0, result.output
    assert offline_add == []
    assert not (temp_vault / "ref" / "pdf").exists()


def test_ref_add_attaches_local_pdf(temp_vault, runner, offline_add, tmp_path):
    local = tmp_path / "paper.pdf"
    local.write_bytes(b"%PDF-local")
    result = runner.invoke(cli, ["ref", "add", "--no-edit", "--pdf", str(local), "1706.03762"])
    assert result.exit_code == 0, result.output
    assert offline_add == []
    (pdf,) = (temp_vault / "ref" / "pdf").glob("*.pdf")
    assert pdf.read_bytes() == b"%PDF-local"


def test_ref_add_writes_tags(temp_vault, runner, offline_add):
    """Regression: --tags was accepted but never written to the note."""
    result = runner.invoke(cli, ["ref", "add", "--no-edit", "--no-pdf",
                                 "-t", "nlp", "-t", "transformers", "1706.03762"])
    assert result.exit_code == 0, result.output
    (note,) = (temp_vault / "ref").glob("*.md")
    assert get_frontmatter_tags(note) == ["nlp", "transformers"]


def get_frontmatter_tags(path):
    import frontmatter
    return frontmatter.load(path).get("tags")


def test_ref_pdf_attach_and_del_removes_it(temp_vault, runner, tmp_path):
    ref_dir = _seed_refs(temp_vault)
    local = tmp_path / "x.pdf"
    local.write_bytes(FAKE_PDF)
    result = runner.invoke(cli, ["ref", "pdf", "vaswani2017", str(local)])
    assert result.exit_code == 0, result.output
    assert (ref_dir / "pdf" / "vaswani2017.pdf").exists()

    result = runner.invoke(cli, ["ref", "del", "-f", "vaswani2017"])
    assert result.exit_code == 0, result.output
    assert not (ref_dir / "pdf" / "vaswani2017.pdf").exists()


def test_ref_pdf_missing_reports_how_to_get_it(temp_vault, runner):
    _seed_refs(temp_vault)
    result = runner.invoke(cli, ["ref", "pdf", "vaswani2017"])
    assert result.exit_code != 0
    assert "--fetch" in result.output


def test_lookup_arxiv_uses_client_api(monkeypatch):
    """Regression: arxiv>=2 removed Search.results(); the lookup silently
    returned None for every arXiv identifier, including /pdf/ URLs."""
    import sys
    import types
    from datetime import datetime
    from cor.crossref import lookup_doi

    paper = types.SimpleNamespace(
        title="LinearKnot", authors=[types.SimpleNamespace(name="Ada Lovelace")],
        published=datetime(2026, 11, 1), summary="An  abstract.",
        entry_id="https://arxiv.org/abs/2611.17602",
    )
    fake = types.ModuleType("arxiv")

    class Search:  # deliberately has no .results()
        def __init__(self, id_list):
            self.id_list = id_list

    class Client:
        def results(self, search):
            assert search.id_list == ["2611.17602"]
            return iter([paper])

    fake.Search, fake.Client = Search, Client
    monkeypatch.setitem(sys.modules, "arxiv", fake)

    r = lookup_doi("https://arxiv.org/pdf/2611.17602")
    assert r is not None
    assert r.title == "LinearKnot" and r.year == 2026
    assert r.authors == ["Lovelace, Ada"] and r.abstract == "An abstract."
