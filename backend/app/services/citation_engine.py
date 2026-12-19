"""Module J — Citation Manager (IEEE, APA 7, MLA, Chicago, Harvard, BibTeX, Crossref DOI Lookup)."""

from __future__ import annotations

import difflib
import json
import re
from typing import Any

import httpx


def _parse_authors(authors: list[str] | str) -> list[str]:
    if isinstance(authors, list):
        return [a.strip() for a in authors if a.strip()]
    if not authors:
        return []
    if " and " in authors:
        return [a.strip() for a in authors.split(" and ") if a.strip()]
    return [a.strip() for a in authors.split(";") if a.strip()] or [authors.strip()]


def _format_author_initials(name: str) -> str:
    parts = name.replace(",", " ").split()
    if not parts:
        return name
    if len(parts) == 1:
        return parts[0]
    last = parts[-1]
    initials = " ".join(f"{p[0].upper()}." for p in parts[:-1] if p)
    return f"{initials} {last}"


def _format_author_last_first(name: str) -> str:
    if "," in name:
        return name.strip()
    parts = name.split()
    if len(parts) <= 1:
        return name
    last = parts[-1]
    initials = " ".join(f"{p[0].upper()}." for p in parts[:-1] if p)
    return f"{last}, {initials}"


def format_citation(ref: dict[str, Any], style: str = "apa7") -> str:
    """Format a reference dictionary in IEEE, APA 7, MLA, Chicago, or Harvard style."""
    style_key = style.lower().replace(" ", "")
    authors = _parse_authors(ref.get("authors") or [])
    title = (ref.get("title") or "Untitled").strip()
    year = ref.get("year") or "n.d."
    venue = (ref.get("venue") or "").strip()
    vol = (ref.get("volume") or "").strip()
    issue = (ref.get("issue") or "").strip()
    pages = (ref.get("pages") or "").strip()
    doi = (ref.get("doi") or "").strip()
    doi_str = f"https://doi.org/{doi}" if doi and not doi.startswith("http") else doi

    if style_key == "ieee":
        auth_str = ", ".join(_format_author_initials(a) for a in authors) if authors else "Anonymous"
        parts = [f'{auth_str}, "{title},"']
        if venue:
            parts.append(f"{venue},")
        if vol:
            parts.append(f"vol. {vol},")
        if issue:
            parts.append(f"no. {issue},")
        if pages:
            parts.append(f"pp. {pages},")
        parts.append(f"{year}.")
        if doi_str:
            parts.append(f"doi: {doi}.")
        return " ".join(parts)

    if style_key in {"apa", "apa7"}:
        if len(authors) > 1:
            auth_str = ", ".join(_format_author_last_first(a) for a in authors[:-1]) + f", & {_format_author_last_first(authors[-1])}"
        elif authors:
            auth_str = _format_author_last_first(authors[0])
        else:
            auth_str = "Anonymous"
        vol_issue = f"{vol}({issue})" if vol and issue else vol
        venue_part = f"{venue}" + (f", {vol_issue}" if vol_issue else "") + (f", {pages}" if pages else "")
        out = f"{auth_str} ({year}). {title}."
        if venue_part:
            out += f" {venue_part}."
        if doi_str:
            out += f" {doi_str}"
        return out

    if style_key == "mla":
        auth_str = authors[0] if authors else "Anonymous"
        if len(authors) > 2:
            auth_str = f"{authors[0]}, et al."
        elif len(authors) == 2:
            auth_str = f"{authors[0]}, and {authors[1]}"
        out = f'{auth_str}. "{title}."'
        if venue:
            out += f" {venue},"
        if vol:
            out += f" vol. {vol},"
        if issue:
            out += f" no. {issue},"
        out += f" {year}"
        if pages:
            out += f", pp. {pages}"
        out += "."
        return out

    if style_key == "chicago":
        auth_str = ", ".join(authors) if authors else "Anonymous"
        out = f'{auth_str}. "{title}."'
        if venue:
            out += f" {venue}"
        if vol:
            out += f" {vol}"
        if issue:
            out += f", no. {issue}"
        out += f" ({year})"
        if pages:
            out += f": {pages}"
        out += "."
        if doi_str:
            out += f" {doi_str}."
        return out

    # Harvard
    auth_str = ", ".join(_format_author_last_first(a) for a in authors) if authors else "Anonymous"
    out = f"{auth_str} ({year}) '{title}',"
    if venue:
        out += f" {venue},"
    if vol:
        out += f" {vol}({issue})," if issue else f" {vol},"
    if pages:
        out += f" pp. {pages}."
    return out.rstrip(",") + ("." if not out.endswith(".") else "")


def to_bibtex(ref: dict[str, Any]) -> str:
    """Serialize a reference item into a valid BibTeX entry."""
    entry_type = ref.get("entry_type") or "article"
    cite_key = ref.get("cite_key") or "ref2026"
    authors = " and ".join(_parse_authors(ref.get("authors") or []))
    fields = [
        ("author", authors),
        ("title", ref.get("title", "")),
        ("journal", ref.get("venue", "")),
        ("year", str(ref.get("year") or "")),
        ("volume", ref.get("volume", "")),
        ("number", ref.get("issue", "")),
        ("pages", ref.get("pages", "")),
        ("doi", ref.get("doi", "")),
        ("url", ref.get("url", "")),
    ]
    lines = [f"@{entry_type}{{{cite_key},"]
    for k, v in fields:
        if v:
            lines.append(f"  {k} = {{{v}}},")
    lines.append("}")
    return "\n".join(lines)


def parse_bibtex(bib_text: str) -> list[dict[str, Any]]:
    """Parse one or more BibTeX entries into structured reference dictionaries."""
    entries: list[dict[str, Any]] = []
    pattern = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,([\s\S]*?)\n\}", re.MULTILINE)
    for m in pattern.finditer(bib_text):
        entry_type = m.group(1).lower()
        cite_key = m.group(2).strip()
        body = m.group(3)

        def _get(field: str) -> str:
            fm = re.search(rf"\b{field}\s*=\s*(?:\{{([\s\S]*?)\}}|\"([\s\S]*?)\"|(\d+))", body, re.IGNORECASE)
            if not fm:
                return ""
            return (fm.group(1) or fm.group(2) or fm.group(3) or "").strip()

        year_raw = _get("year")
        year = int(year_raw) if year_raw.isdigit() else None
        authors = _parse_authors(_get("author"))
        ref = {
            "cite_key": cite_key,
            "entry_type": entry_type,
            "title": re.sub(r"\s+", " ", _get("title")),
            "authors": authors,
            "year": year,
            "venue": _get("journal") or _get("booktitle") or _get("publisher"),
            "doi": _get("doi"),
            "url": _get("url"),
            "volume": _get("volume"),
            "issue": _get("number"),
            "pages": _get("pages"),
            "abstract": _get("abstract"),
            "verification_status": "imported_bibtex",
            "source_provider": "bibtex",
        }
        ref["bibtex"] = to_bibtex(ref)
        entries.append(ref)
    return entries


def lookup_doi_crossref(doi: str) -> dict[str, Any]:
    """
    Look up verified publication metadata from Crossref REST API.
    Never invents DOIs or metadata when lookup fails.
    """
    clean_doi = doi.strip().replace("https://doi.org/", "").replace("http://doi.org/", "")
    if not clean_doi:
        raise ValueError("DOI cannot be empty.")

    url = f"https://api.crossref.org/works/{clean_doi}"
    resp = httpx.get(
        url,
        headers={"User-Agent": "NIRA-Research-Platform/1.0 (mailto:support@nira.local)"},
        timeout=10,
    )
    if resp.status_code == 404:
        raise LookupError(f"DOI '{clean_doi}' not found in Crossref registry.")
    resp.raise_for_status()
    msg = resp.json().get("message", {})

    titles = msg.get("title") or ["Untitled"]
    authors = []
    for a in msg.get("author", []):
        given = a.get("given", "")
        family = a.get("family", "")
        full = f"{given} {family}".strip()
        if full:
            authors.append(full)

    published = msg.get("published-print") or msg.get("published-online") or msg.get("created") or {}
    date_parts = published.get("date-parts", [[None]])
    year = date_parts[0][0] if date_parts and date_parts[0] else None

    venue_list = msg.get("container-title") or []
    venue = venue_list[0] if venue_list else msg.get("publisher", "")
    first_surname = (authors[0].split()[-1].lower() if authors else "ref")
    cite_key = re.sub(r"[^a-z0-9]", "", f"{first_surname}{year or ''}")

    ref = {
        "cite_key": cite_key or "ref",
        "entry_type": "article" if msg.get("type") == "journal-article" else "inproceedings",
        "title": titles[0],
        "authors": authors,
        "year": year,
        "venue": venue,
        "doi": clean_doi,
        "url": msg.get("URL", f"https://doi.org/{clean_doi}"),
        "volume": str(msg.get("volume", "")),
        "issue": str(msg.get("issue", "")),
        "pages": str(msg.get("page", "")),
        "abstract": re.sub(r"<[^>]+>", "", msg.get("abstract", "")),
        "verification_status": "verified_crossref",
        "source_provider": "crossref",
    }
    ref["bibtex"] = to_bibtex(ref)
    return ref


def detect_duplicate_references(refs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect duplicate references by normalized DOI or fuzzy title similarity."""
    duplicates: list[dict[str, Any]] = []
    for i in range(len(refs)):
        for j in range(i + 1, len(refs)):
            a, b = refs[i], refs[j]
            doi_a = (a.get("doi") or "").strip().lower()
            doi_b = (b.get("doi") or "").strip().lower()
            if doi_a and doi_b and doi_a == doi_b:
                duplicates.append(
                    {"ref_a_id": a["id"], "ref_b_id": b["id"], "reason": f"Identical DOI ({doi_a})", "similarity": 1.0}
                )
                continue
            ta = re.sub(r"\W+", " ", (a.get("title") or "").lower()).strip()
            tb = re.sub(r"\W+", " ", (b.get("title") or "").lower()).strip()
            if ta and tb:
                ratio = difflib.SequenceMatcher(None, ta, tb).ratio()
                if ratio >= 0.88:
                    duplicates.append(
                        {"ref_a_id": a["id"], "ref_b_id": b["id"], "reason": "High title similarity", "similarity": round(ratio, 3)}
                    )
    return duplicates
