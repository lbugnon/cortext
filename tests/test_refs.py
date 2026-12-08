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


# --- ACL Anthology ---------------------------------------------------------

ACL_MODS = b"""<modsCollection xmlns="http://www.loc.gov/mods/v3">
<mods ID="jiang-etal-2026-utilizing">
  <titleInfo><title>Utilizing Geometric Structural Features for Functional RNA Design</title></titleInfo>
  <name type="personal">
    <namePart type="given">Jiyue</namePart><namePart type="family">Jiang</namePart>
    <role><roleTerm authority="marcrelator" type="text">author</roleTerm></role>
  </name>
  <name type="personal">
    <namePart type="given">Yu</namePart><namePart type="family">Li</namePart>
    <role><roleTerm authority="marcrelator" type="text">author</roleTerm></role>
  </name>
  <originInfo><dateIssued>2026-10</dateIssued></originInfo>
  <relatedItem type="host">
    <titleInfo><title>Findings of the Association for Computational Linguistics: EMNLP 2026</title></titleInfo>
    <name type="personal">
      <namePart type="given">Hung-Yi</namePart><namePart type="family">Lee</namePart>
      <role><roleTerm authority="marcrelator" type="text">editor</roleTerm></role>
    </name>
    <originInfo><publisher>Association for Computational Linguistics</publisher></originInfo>
    <genre authority="marcgt">conference publication</genre>
  </relatedItem>
  <identifier type="doi">10.18653/2026.findings-emnlp.141</identifier>
  <location><url>https://aclanthology.org/2026.findings-emnlp.141/</url></location>
  <part><extent unit="page"><start>2913</start><end>2923</end></extent></part>
</mods>
</modsCollection>"""

ACL_PAGE = (b'<div class="card-body acl-abstract"><h5 class=card-title>Abstract</h5>'
            b'<div class=acl-markup-paragraphs><p>RNA&#8217;s flexibility  matters.</p>'
            b'</div></div></div><dl><dt>Anthology ID:</dt>')


@pytest.mark.parametrize("identifier, expected", [
    ("https://aclanthology.org/2026.findings-emnlp.141.pdf", "2026.findings-emnlp.141"),
    ("https://aclanthology.org/2026.findings-emnlp.141/", "2026.findings-emnlp.141"),
    ("https://aclanthology.org/P19-1001.pdf", "P19-1001"),
    ("https://www.aclweb.org/anthology/P19-1001", "P19-1001"),
    ("10.18653/v1/2020.acl-main.1", "2020.acl-main.1"),
    ("https://doi.org/10.18653/2026.findings-emnlp.141", "2026.findings-emnlp.141"),
    ("2020.tacl-1.1", "2020.tacl-1.1"),
    ("P19-1001", "P19-1001"),
])
def test_extract_acl_identifiers(identifier, expected):
    from cor.crossref import extract_doi_from_url

    assert extract_doi_from_url(identifier) == (expected, "ACL")


def test_acl_does_not_shadow_arxiv_or_dois():
    from cor.crossref import extract_doi_from_url

    assert extract_doi_from_url("1706.03762") == ("10.48550/arXiv.1706.03762", "arXiv")
    assert extract_doi_from_url("10.1038/nature14539") == ("10.1038/nature14539", "publisher")


@pytest.fixture
def fake_anthology(monkeypatch):
    """Serve the MODS export and landing page for one paper; record URLs."""
    import io
    import urllib.request

    fetched = []

    def fake_urlopen(req, timeout=None):
        url = req.full_url
        fetched.append(url)
        if url == "https://aclanthology.org/2026.findings-emnlp.141.xml":
            return io.BytesIO(ACL_MODS)
        if url == "https://aclanthology.org/2026.findings-emnlp.141/":
            return io.BytesIO(ACL_PAGE)
        raise OSError(f"unexpected fetch {url}")

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    return fetched


def test_lookup_acl_parses_mods(fake_anthology):
    from cor.bibtex import result_to_bib_entry
    from cor.crossref import lookup_doi

    r = lookup_doi("https://aclanthology.org/2026.findings-emnlp.141.pdf")
    assert r.title == "Utilizing Geometric Structural Features for Functional RNA Design"
    assert r.authors == ["Jiang, Jiyue", "Li, Yu"]  # host editors excluded
    assert r.year == 2026 and r.pages == "2913--2923"
    assert r.entry_type == "inproceedings"
    assert r.journal.startswith("Findings of the Association")
    assert r.doi == "10.18653/2026.findings-emnlp.141"
    assert r.abstract == "RNA’s flexibility matters."  # from the landing page

    entry = result_to_bib_entry("jiang2026", r)
    assert "booktitle" in entry and "journal" not in entry


def test_ref_add_acl_downloads_anthology_pdf(temp_vault, runner, fake_anthology, monkeypatch):
    (temp_vault / "backlog.md").write_text("---\ntype: backlog\n---\n## Inbox\n")
    downloads = []

    def fake_download(url, dest):
        downloads.append(url)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(FAKE_PDF)
        return True

    monkeypatch.setattr(refs_mod, "download_pdf", fake_download)
    url = "https://aclanthology.org/2026.findings-emnlp.141.pdf"
    result = runner.invoke(cli, ["ref", "add", "--no-edit", url])
    assert result.exit_code == 0, result.output
    assert downloads == [url]
    bib = (temp_vault / "ref" / "references.bib").read_text()
    assert "10.18653/2026.findings-emnlp.141" in bib and "booktitle" in bib

    # Same paper by DOI is recognised as a duplicate
    again = runner.invoke(cli, ["ref", "add", "--no-edit", "10.18653/2026.findings-emnlp.141"])
    assert again.exit_code != 0 and "already exists" in again.output


# --- bioRxiv / medRxiv PDFs ------------------------------------------------

@pytest.fixture
def fake_rxiv_api(monkeypatch):
    """bioRxiv API knowing one preprint (two versions) on one server."""
    import io
    import json
    import urllib.request

    def fake_urlopen(req, timeout=None):
        url = req.full_url
        hit = url == "https://api.biorxiv.org/details/medrxiv/10.64898/2026.11.18.767577"
        versions = [{"doi": "10.64898/2026.11.18.767577", "version": v} for v in ("1", "2")]
        return io.BytesIO(json.dumps({"collection": versions if hit else []}).encode())

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)


def test_find_pdf_url_rxiv_latest_version_without_unpaywall(fake_rxiv_api, monkeypatch):
    """Regression: bioRxiv PDFs were only found through Unpaywall, which
    needs a configured email and has not indexed fresh preprints."""
    import cor.crossref as crossref

    monkeypatch.setattr(crossref, "unpaywall_email", lambda: None)
    assert crossref.find_pdf_url("10.64898/2026.11.18.767577") == (
        "https://www.medrxiv.org/content/10.64898/2026.11.18.767577v2.full.pdf"
    )
    # Unknown to the API and no Unpaywall email: nothing found
    assert crossref.find_pdf_url("10.1101/gr.123456.111") is None


# --- URL / DOI extraction --------------------------------------------------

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
