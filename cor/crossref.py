"""Crossref API integration for bibliography references.

Uses habanero library to fetch paper metadata from DOIs.
"""

import re
from dataclasses import dataclass
from typing import Optional

# NOTE: habanero and arxiv are imported lazily inside lookup_doi() and
# lookup_arxiv(). Together they cost ~210ms and are only needed when actually
# hitting the network from `cor ref`.


@dataclass
class CrossrefResult:
    """Structured result from Crossref lookup."""

    title: str
    authors: list[str]  # "Last, First" format
    year: Optional[int]
    doi: str
    journal: Optional[str]
    volume: Optional[str]
    pages: Optional[str]
    publisher: Optional[str]
    abstract: Optional[str]
    entry_type: str  # BibLaTeX type: article, book, etc.
    url: Optional[str]


# Mapping from Crossref types to BibLaTeX entry types
CROSSREF_TYPE_MAP = {
    "journal-article": "article",
    "proceedings-article": "inproceedings",
    "book": "book",
    "book-chapter": "incollection",
    "monograph": "book",
    "report": "techreport",
    "dissertation": "phdthesis",
    "dataset": "misc",
    "posted-content": "unpublished",  # preprints
    "peer-review": "misc",
}


def _format_author(author: dict) -> str:
    """Format author dict to 'Last, First' string."""
    family = author.get("family", "")
    given = author.get("given", "")
    if family and given:
        return f"{family}, {given}"
    return family or given or "Unknown"


def _format_author_from_string(name: str) -> str:
    """Convert name string 'First Last' to 'Last, First' format."""
    if not name:
        return "Unknown"
    name = name.strip()
    parts = name.rsplit(" ", 1)
    if len(parts) == 2:
        return f"{parts[1]}, {parts[0]}"
    return name


def _extract_year(item: dict) -> Optional[int]:
    """Extract publication year from Crossref item."""
    # Try different date fields
    for field in ["published-print", "published-online", "created", "issued"]:
        if field in item:
            date_parts = item[field].get("date-parts", [[]])
            if date_parts and date_parts[0]:
                return date_parts[0][0]
    return None


def _clean_abstract(abstract: Optional[str]) -> Optional[str]:
    """Clean HTML tags from abstract."""
    if not abstract:
        return None
    # Remove JATS XML tags
    clean = re.sub(r"<[^>]+>", "", abstract)
    # Normalize whitespace
    clean = " ".join(clean.split())
    return clean if clean else None


def _extract_arxiv_id(url: str) -> Optional[str]:
    """Extract arXiv ID from various formats.
    
    Handles:
    - 10.48550/arXiv.1706.03762 -> 1706.03762
    - https://arxiv.org/abs/1706.03762 -> 1706.03762
    - 1706.03762 -> 1706.03762 (if valid format)
    """
    if not url:
        return None
    # From DOI format
    m = re.search(r"arXiv\.(\d{4}\.\d{4,5})", url)
    if m:
        return m.group(1)
    # From arXiv URL
    m = re.search(r"arxiv\.org/(abs|pdf)/(\d{4}\.\d{4,5})", url)
    if m:
        return m.group(2)
    # Plain arXiv ID format (YYMM.NNNNN or YYMM.NNNN)
    m = re.match(r"(\d{4}\.\d{4,5})(?:v\d+)?$", url)
    if m:
        return m.group(1)
    return None


_RXIV_URL = re.compile(
    r"(?:bio|med)rxiv\.org/content/(?:\w+/)?"  # optional "biorxiv/" segment
    r"(?:early/\d{4}/\d{2}/\d{2}/)?"
    r"(10\.\d{4,}/[^\s/?#]+)",
    re.IGNORECASE,
)
# Version marker and everything after it: v1, v1.full, v2.full.pdf, v1.full.pdf+html
_RXIV_VERSION_TAIL = re.compile(r"v\d+(?:\.[A-Za-z][\w+-]*)*$")
# Page suffixes that can appear without a version marker
_RXIV_PAGE_TAIL = re.compile(
    r"(?:\.(?:full|abstract|short|long|pdf|pdf\+html|full-text|figures-only|"
    r"supplementary-material|article-info|article-metrics|external-links))+$",
    re.IGNORECASE,
)


def _extract_rxiv_doi(url: str) -> Optional[str]:
    """Extract the DOI from a bioRxiv/medRxiv content URL.

    Handles:
    - https://www.biorxiv.org/content/10.1101/2023.01.01.522000v1
    - https://www.biorxiv.org/content/10.64898/2026.12.02.770943v1.full.pdf
    - https://www.biorxiv.org/content/10.1101/2023.01.01.522000v2.full.pdf+html
    - https://www.medrxiv.org/content/10.1101/2023.01.01.23284000v1.abstract
    - https://www.biorxiv.org/content/biorxiv/early/2023/01/02/2023.01.01.522000.full.pdf

    Args:
        url: URL to inspect

    Returns:
        The bare DOI (no version or page suffix), or None if not an rxiv URL
    """
    m = _RXIV_URL.search(url)
    if m:
        doi = m.group(1).rstrip(".,;")
        doi = _RXIV_VERSION_TAIL.sub("", doi)
        doi = _RXIV_PAGE_TAIL.sub("", doi)
        return doi or None

    # Older "early" URLs omit the DOI prefix; all of those predate the
    # openRxiv prefix change, so they belong to 10.1101.
    m = re.search(
        r"(?:bio|med)rxiv\.org/content/(?:\w+/)?early/\d{4}/\d{2}/\d{2}/([^\s/?#]+)",
        url,
        re.IGNORECASE,
    )
    if m:
        suffix = _RXIV_PAGE_TAIL.sub("", _RXIV_VERSION_TAIL.sub("", m.group(1)))
        if suffix:
            return f"10.1101/{suffix}"
    return None


def lookup_arxiv(doi: str) -> Optional[CrossrefResult]:
    """Lookup metadata using the python-arxiv library."""
    import arxiv

    arxiv_id = _extract_arxiv_id(doi)
    try:
        # Client.results() is the supported API; Search.results() was
        # deprecated in arxiv 2.0 and removed later.
        search = arxiv.Search(id_list=[arxiv_id])
        results = list(arxiv.Client().results(search))
        if not results:
            return None
        r = results[0]

        # Title
        title = (r.title or "Untitled").strip()

        # Authors -> format "Last, First"
        authors: list[str] = []
        for a in getattr(r, "authors", []):
            name = getattr(a, "name", "").strip()
            if not name:
                continue
            authors.append(_format_author_from_string(name))
        if not authors:
            authors = ["Unknown"]

        # Year
        year = None
        if getattr(r, "published", None):
            try:
                year = int(r.published.year)
            except Exception:
                year = None

        # Abstract
        abstract = None
        if getattr(r, "summary", None):
            abstract = " ".join(r.summary.split())

        # URL
        url = getattr(r, "entry_id", None) or f"https://arxiv.org/abs/{arxiv_id}"

        return CrossrefResult(
            title=title,
            authors=authors,
            year=year,
            doi=f"10.48550/arXiv.{arxiv_id}",
            journal="arXiv preprint",
            publisher="arXiv",
            abstract=abstract,
            entry_type="unpublished",
            url=url,
            volume=None,
            pages=None,
        )
    except Exception as e:
        print(f"arXiv lookup failed: {e}")
        return None


def lookup_doi(doi: str) -> Optional[CrossrefResult]:
    """Fetch metadata from Crossref for a DOI.

    Args:
        doi: Digital Object Identifier (with or without prefix)

    Returns:
        CrossrefResult with paper metadata, or None if not found
    """
    # Clean DOI - remove URL prefixes
    doi, publisher = extract_doi_from_url(doi)
    if not doi:
        return None
    doi = doi.strip()

    # Handle arXiv DOIs via arxiv API
    if publisher == "arXiv":
        return lookup_arxiv(doi)

    try:
        from habanero import Crossref

        cr = Crossref()
        result = cr.works(ids=doi)

        if not result or "message" not in result:
            return None

        item = result["message"]

        # Extract title
        titles = item.get("title", [])
        title = titles[0] if titles else "Untitled"

        # Extract authors
        authors = [_format_author(a) for a in item.get("author", [])]
        if not authors:
            authors = ["Unknown"]

        # Extract year
        year = _extract_year(item)

        # Extract journal/container
        containers = item.get("container-title", [])
        journal = containers[0] if containers else None

        # Map type
        cr_type = item.get("type", "misc")
        entry_type = CROSSREF_TYPE_MAP.get(cr_type, "misc")

        # Extract other fields
        volume = item.get("volume")
        pages = item.get("page")
        publisher = item.get("publisher")
        abstract = _clean_abstract(item.get("abstract"))
        url = item.get("URL")

        return CrossrefResult(
            title=title,
            authors=authors,
            year=year,
            doi=item.get("DOI", doi),
            journal=journal,
            volume=volume,
            pages=pages,
            publisher=publisher,
            abstract=abstract,
            entry_type=entry_type,
            url=url,
        )

    except Exception as e:
        # API errors, network issues, etc.
        print(f"Crossref lookup failed: {e}")
        return None


def extract_doi_from_url(url: str) -> Optional[str]:
    """Extract DOI or identifier from various URL/identifier formats.

    Handles:
    - https://doi.org/10.1234/example
    - https://dx.doi.org/10.1234/example
    - https://arxiv.org/abs/1706.03762
    - 1706.03762 (arXiv ID)
    - 10.1234/example (plain DOI)

    Returns:
        Extracted DOI, arXiv ID, or None if not recognized, and publisher type
    """
    if not url:
        return None, None

    url = url.strip()

    # Check for arXiv URL or ID first
    arxiv_id = _extract_arxiv_id(url)
    if arxiv_id:
        # Return full arXiv DOI for consistency
        return f"10.48550/arXiv.{arxiv_id}", "arXiv"

    # bioRxiv / medRxiv content URLs carry the DOI plus page decorations
    rxiv_doi = _extract_rxiv_doi(url)
    if rxiv_doi:
        return rxiv_doi, "publisher"

    # Plain DOI pattern (10.xxxx/...)
    # Match DOI with any non-whitespace characters after the slash
    doi_pattern = r"(10\.\d{4,}/\S+)"

    # Try standard DOI extraction
    match = re.search(doi_pattern, url)
    if match:
        doi = match.group(1)
        # Clean trailing punctuation
        doi = doi.rstrip(".,;")
        # remove version suffix if present (only vN where N is a single digit)
        doi = re.sub(r"(v\d)$", "", doi)
        return doi, "publisher"
    # Standard doi subpatter: /doi/10.xxxx/...
    m = re.search(r"/doi/(10\.\d+/\S+)", url)
    if m:
        doi = m.group(1).rstrip(".,;")
        return doi, "publisher"
    return None, None


_PDF_USER_AGENT = "cortex-pkm (reference manager)"


def find_pdf_url(doi: str) -> Optional[str]:
    """Find a freely downloadable PDF URL for a DOI.

    - arXiv DOIs map directly to ``https://arxiv.org/pdf/<id>``.
    - Other DOIs are looked up on Unpaywall, which requires a contact email.
      It is only queried when ``UNPAYWALL_EMAIL`` (env) or ``unpaywall_email``
      (config) is set, so no personal data is sent unless opted in.

    Returns:
        A URL, or None if no open-access PDF is known.
    """
    import json
    import os
    import urllib.parse
    import urllib.request

    arxiv_id = _extract_arxiv_id(doi)
    if arxiv_id:
        return f"https://arxiv.org/pdf/{arxiv_id}"

    from .config import load_config

    email = os.environ.get("UNPAYWALL_EMAIL") or load_config().get("unpaywall_email")
    if not email:
        return None

    api = (
        "https://api.unpaywall.org/v2/"
        f"{urllib.parse.quote(doi, safe='/')}?email={urllib.parse.quote(email)}"
    )
    try:
        req = urllib.request.Request(api, headers={"User-Agent": _PDF_USER_AGENT})
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.load(resp)
    except Exception:
        return None

    locations = [data.get("best_oa_location")] + list(data.get("oa_locations") or [])
    for loc in locations:
        if loc and loc.get("url_for_pdf"):
            return loc["url_for_pdf"]
    return None


def download_pdf(url: str, dest) -> bool:
    """Download a PDF to ``dest``, refusing anything that is not a PDF.

    Publishers often answer PDF links with an HTML landing or login page; the
    ``%PDF`` magic bytes are checked so such pages are never saved as PDFs.
    The file is written to a temporary sibling and renamed, so an interrupted
    download never leaves a truncated PDF behind.

    Returns:
        True if a PDF was saved.
    """
    import urllib.request
    from pathlib import Path

    dest = Path(dest)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": _PDF_USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = resp.read()
    except Exception:
        return False
    if not data.startswith(b"%PDF"):
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f".{dest.name}.part")
    tmp.write_bytes(data)
    tmp.replace(dest)
    return True
