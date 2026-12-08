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


# ACL Anthology IDs: new style "2026.findings-emnlp.141", old style "P19-1001".
_ACL_ID = r"(\d{4}\.[a-z][a-z0-9-]*\.\d+|[A-Z]\d{2}-\d{4})"
_MODS_NS = "{http://www.loc.gov/mods/v3}"


def _extract_acl_id(text: str) -> Optional[str]:
    """Extract an ACL Anthology ID from a URL, DOI or bare ID.

    Handles:
    - https://aclanthology.org/2026.findings-emnlp.141.pdf -> 2026.findings-emnlp.141
    - https://aclanthology.org/P19-1001/ -> P19-1001
    - https://www.aclweb.org/anthology/P19-1001 -> P19-1001
    - 10.18653/v1/P19-1001 or 10.18653/2026.findings-emnlp.141 (ACL DOIs)
    - 2026.findings-emnlp.141 or P19-1001 (bare IDs)
    """
    if not text:
        return None
    text = text.strip()
    for prefix in (r"aclanthology\.org/(?:anthology/)?", r"aclweb\.org/anthology/",
                   r"10\.18653/(?:v1/)?"):
        m = re.search(prefix + _ACL_ID, text)
        if m:
            return m.group(1)
    m = re.fullmatch(_ACL_ID + r"(?:\.pdf)?", text)
    return m.group(1) if m else None


def _fetch_acl_abstract(acl_id: str) -> Optional[str]:
    """Read a paper's abstract from its ACL Anthology landing page.

    The MODS export omits many abstracts that the HTML page shows.
    """
    import html
    import urllib.request

    try:
        req = urllib.request.Request(
            f"https://aclanthology.org/{acl_id}/",
            headers={"User-Agent": _PDF_USER_AGENT},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            page = resp.read().decode("utf-8", errors="replace")
    except Exception:
        return None
    m = re.search(r'class="?card-body acl-abstract"?>(.*?)</div>\s*</div>', page, re.S)
    if not m:
        return None
    block = re.sub(r"<h5[^>]*>.*?</h5>", "", m.group(1), flags=re.S)
    return _clean_abstract(html.unescape(block))


def lookup_acl(acl_id: str) -> Optional[CrossrefResult]:
    """Fetch metadata from the ACL Anthology's MODS XML export.

    The Anthology is used instead of Crossref because it covers every paper
    (workshop papers often have no DOI) and includes abstracts.
    """
    import urllib.request
    import xml.etree.ElementTree as ET

    acl_id = _extract_acl_id(acl_id) or acl_id
    ns = _MODS_NS
    try:
        req = urllib.request.Request(
            f"https://aclanthology.org/{acl_id}.xml",
            headers={"User-Agent": _PDF_USER_AGENT},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            root = ET.fromstring(resp.read())

        mods = root if root.tag == f"{ns}mods" else root.find(f"{ns}mods")
        if mods is None:
            return None

        def text(el, path):
            node = el.find(path) if el is not None else None
            return " ".join(node.text.split()) if node is not None and node.text else None

        title = text(mods, f"{ns}titleInfo/{ns}title") or "Untitled"

        # Direct-child <name>s only: the host <relatedItem> lists editors.
        authors: list[str] = []
        for name in mods.findall(f"{ns}name"):
            if text(name, f"{ns}role/{ns}roleTerm") not in (None, "author"):
                continue
            family = text(name, f"{ns}namePart[@type='family']") or ""
            given = text(name, f"{ns}namePart[@type='given']") or ""
            authors.append(_format_author({"family": family, "given": given}))
        if not authors:
            authors = ["Unknown"]

        date = text(mods, f"{ns}originInfo/{ns}dateIssued") or ""
        year = int(date[:4]) if date[:4].isdigit() else None

        host = mods.find(f"{ns}relatedItem[@type='host']")
        venue = text(host, f"{ns}titleInfo/{ns}title")
        publisher = text(host, f"{ns}originInfo/{ns}publisher")
        genres = {(g.text or "").strip() for g in host.findall(f"{ns}genre")} if host is not None else set()
        entry_type = "article" if genres & {"periodical", "academic journal"} else "inproceedings"

        volume = None
        for detail in mods.iter(f"{ns}detail"):
            if detail.get("type") == "volume":
                volume = text(detail, f"{ns}number")
                break

        pages = None
        start = text(mods, f"{ns}part/{ns}extent[@unit='page']/{ns}start")
        end = text(mods, f"{ns}part/{ns}extent[@unit='page']/{ns}end")
        if start:
            pages = f"{start}--{end}" if end else start

        return CrossrefResult(
            title=title,
            authors=authors,
            year=year,
            doi=text(mods, f"{ns}identifier[@type='doi']") or "",
            journal=venue,
            volume=volume,
            pages=pages,
            publisher=publisher,
            abstract=text(mods, f"{ns}abstract") or _fetch_acl_abstract(acl_id),
            entry_type=entry_type,
            url=text(mods, f"{ns}location/{ns}url") or f"https://aclanthology.org/{acl_id}/",
        )
    except Exception as e:
        print(f"ACL Anthology lookup failed: {e}")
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
    if publisher == "ACL":
        return lookup_acl(doi)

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
    - https://aclanthology.org/2026.findings-emnlp.141.pdf (ACL Anthology)
    - https://www.biorxiv.org/content/10.1101/2025.07.24.666581v1.full.pdf (bioRxiv/medRxiv)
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

    # ACL Anthology URL, ACL DOI (10.18653/...) or bare Anthology ID
    acl_id = _extract_acl_id(url)
    if acl_id:
        return acl_id, "ACL"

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

# DOI prefixes used by bioRxiv/medRxiv (10.1101 is shared with CSHL journals).
_RXIV_DOI_PREFIXES = ("10.1101/", "10.64898/")


def _find_rxiv_pdf(doi: str) -> Optional[str]:
    """Find the PDF of the latest version of a bioRxiv/medRxiv preprint.

    Asks the bioRxiv API rather than Unpaywall, which needs a contact email
    and lags days behind new preprints.
    """
    import json
    import urllib.request

    if not doi.lower().startswith(_RXIV_DOI_PREFIXES):
        return None
    for server in ("biorxiv", "medrxiv"):
        try:
            req = urllib.request.Request(
                f"https://api.biorxiv.org/details/{server}/{doi}",
                headers={"User-Agent": _PDF_USER_AGENT},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                versions = json.load(resp).get("collection") or []
        except Exception:
            continue
        if versions:
            latest = versions[-1]
            return (f"https://www.{server}.org/content/"
                    f"{latest.get('doi', doi)}v{latest.get('version', 1)}.full.pdf")
    return None


def unpaywall_email() -> Optional[str]:
    """Contact email for Unpaywall, from UNPAYWALL_EMAIL or the config."""
    import os
    from .config import load_config

    return os.environ.get("UNPAYWALL_EMAIL") or load_config().get("unpaywall_email")


def find_pdf_url(doi: str) -> Optional[str]:
    """Find a freely downloadable PDF URL for a DOI.

    - arXiv DOIs map directly to ``https://arxiv.org/pdf/<id>``.
    - ACL Anthology IDs and DOIs map to ``https://aclanthology.org/<id>.pdf``.
    - bioRxiv/medRxiv DOIs are resolved through the bioRxiv API.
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
    acl_id = _extract_acl_id(doi)
    if acl_id:
        return f"https://aclanthology.org/{acl_id}.pdf"
    rxiv_url = _find_rxiv_pdf(doi)
    if rxiv_url:
        return rxiv_url

    email = unpaywall_email()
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
