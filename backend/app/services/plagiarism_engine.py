"""Module I — Plagiarism & Similarity Checker (Sentence/Paragraph Matching + Originality PDF Report)."""

from __future__ import annotations

import difflib
import re
from io import BytesIO
from typing import Any

import httpx
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

CITATION_MARKER_RE = re.compile(
    r"(\[[0-9,\s-]+\]|\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?,?\s*\d{4}[a-z]?\)|\\cite\{[^}]+\})"
)


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text.strip()) if len(s.strip()) >= 20]


def _split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if len(p.strip()) >= 30]


def _ngrams(text: str, n: int = 4) -> set[tuple[str, ...]]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    if len(words) < n:
        return {tuple(words)} if words else set()
    return {tuple(words[i : i + n]) for i in range(len(words) - n + 1)}


def _similarity_score(a: str, b: str) -> float:
    ga = _ngrams(a, 4)
    gb = _ngrams(b, 4)
    jaccard = len(ga & gb) / max(len(ga | gb), 1)
    seq = difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio()
    return round(max(jaccard, seq * 0.95), 4)


def _fetch_open_academic_snippets(query_text: str) -> tuple[bool, list[dict[str, str]]]:
    """Optional OpenAlex open-index abstract comparison (only when reachable)."""
    keywords = " ".join(re.findall(r"[A-Za-z]{4,}", query_text)[:8])
    if not keywords:
        return False, []
    try:
        resp = httpx.get(
            "https://api.openalex.org/works",
            params={"search": keywords, "per-page": 5},
            timeout=5,
        )
        if resp.status_code != 200:
            return False, []
        works = resp.json().get("results", [])
        corpus: list[dict[str, str]] = []
        for w in works:
            inv = w.get("abstract_inverted_index") or {}
            if not inv:
                continue
            words_pos: list[tuple[int, str]] = []
            for word, positions in inv.items():
                for pos in positions:
                    words_pos.append((pos, word))
            words_pos.sort()
            abstract = " ".join(wp[1] for wp in words_pos)
            corpus.append(
                {
                    "source_id": w.get("id", ""),
                    "title": f"OpenAlex: {w.get('title', 'Published Work')}",
                    "text": abstract,
                    "scope": "open_academic_index",
                }
            )
        return True, corpus
    except Exception:
        return False, []


def analyze_similarity(
    target_text: str,
    internal_sources: list[dict[str, str]],
    check_open_academic_index: bool = False,
    threshold: float = 0.45,
) -> dict[str, Any]:
    """
    Analyze sentence-level and paragraph-level similarity against internal project documents
    and (optionally) OpenAlex open academic abstracts.
    Explicitly separates coverage scopes and flags uncited matching sentences.
    """
    corpus = [
        {
            "source_id": src.get("id", ""),
            "title": src.get("title", "Internal Document"),
            "text": src.get("text", ""),
            "scope": "internal_corpus",
        }
        for src in internal_sources
        if src.get("text", "").strip()
    ]

    open_checked = False
    if check_open_academic_index:
        open_checked, open_corpus = _fetch_open_academic_snippets(target_text)
        corpus.extend(open_corpus)

    target_sentences = _split_sentences(target_text)
    target_paragraphs = _split_paragraphs(target_text)

    sentence_matches: list[dict[str, Any]] = []
    missing_citation_warnings: list[dict[str, Any]] = []
    matched_sentence_indices: set[int] = set()

    for idx, sent in enumerate(target_sentences):
        best_score = 0.0
        best_src = None
        best_src_sent = ""

        for src in corpus:
            for src_sent in _split_sentences(src["text"]):
                sc = _similarity_score(sent, src_sent)
                if sc > best_score:
                    best_score = sc
                    best_src = src
                    best_src_sent = src_sent

        if best_src and best_score >= threshold:
            matched_sentence_indices.add(idx)
            has_citation = bool(CITATION_MARKER_RE.search(sent)) or ('"' in sent)
            entry = {
                "sentence_index": idx + 1,
                "sentence": sent,
                "matched_source": best_src["title"],
                "source_scope": best_src["scope"],
                "matched_excerpt": best_src_sent,
                "similarity": best_score,
                "has_citation_marker": has_citation,
            }
            sentence_matches.append(entry)
            if not has_citation:
                missing_citation_warnings.append(
                    {
                        "sentence_index": idx + 1,
                        "sentence": sent[:220],
                        "source": best_src["title"],
                        "similarity": best_score,
                        "warning": "High textual overlap detected without an inline citation or quotation marks.",
                    }
                )

    paragraph_matches: list[dict[str, Any]] = []
    for p_idx, para in enumerate(target_paragraphs):
        best_score = 0.0
        best_src = None
        for src in corpus:
            for src_para in _split_paragraphs(src["text"]):
                sc = _similarity_score(para, src_para)
                if sc > best_score:
                    best_score = sc
                    best_src = src
        if best_src and best_score >= max(0.35, threshold - 0.1):
            paragraph_matches.append(
                {
                    "paragraph_index": p_idx + 1,
                    "similarity": best_score,
                    "matched_source": best_src["title"],
                    "source_scope": best_src["scope"],
                    "excerpt": para[:280],
                }
            )

    overall_pct = round(
        (len(matched_sentence_indices) / max(len(target_sentences), 1)) * 100.0,
        2,
    )

    return {
        "overall_similarity_pct": overall_pct,
        "sentences_analyzed": len(target_sentences),
        "paragraphs_analyzed": len(target_paragraphs),
        "sentence_matches": sentence_matches,
        "paragraph_matches": paragraph_matches,
        "missing_citation_warnings": missing_citation_warnings,
        "coverage_disclosure": {
            "internal_document_corpus": True,
            "internal_sources_count": len(internal_sources),
            "open_academic_index_checked": open_checked,
            "web_index_coverage": False,
            "licensed_academic_databases": False,
            "note": (
                "Similarity scores reflect comparisons against the checked internal corpus"
                + (" and OpenAlex open abstracts" if open_checked else "")
                + ". Licensed publisher databases (e.g., Crossref Similarity Check / iThenticate) and full web crawling require an external provider integration."
            ),
        },
    }


def build_originality_report_pdf(title: str, report: dict[str, Any]) -> bytes:
    """Generate a downloadable PDF Originality & Similarity Report."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=LETTER, leftMargin=0.8 * inch, rightMargin=0.8 * inch)
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("OrigH1", parent=styles["Title"], fontSize=16, spaceAfter=10)
    h2 = ParagraphStyle("OrigH2", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=6)
    body = ParagraphStyle("OrigBody", parent=styles["BodyText"], fontSize=10, leading=14, spaceAfter=6)

    story: list[Any] = [
        Paragraph(f"NIRA Originality &amp; Similarity Report: {title}", h1),
        Paragraph(
            f"<b>Overall Matched Sentences:</b> {report['overall_similarity_pct']}% "
            f"({len(report['sentence_matches'])} of {report['sentences_analyzed']} sentences)",
            body,
        ),
        Paragraph(
            f"<b>Missing Citation Warnings:</b> {len(report['missing_citation_warnings'])}",
            body,
        ),
        Spacer(1, 6),
        Paragraph("Coverage &amp; Methodology Disclosure", h2),
        Paragraph(report["coverage_disclosure"]["note"], body),
    ]

    if report["sentence_matches"]:
        story.append(Paragraph("Sentence-Level Matches", h2))
        rows = [["#", "Similarity", "Matched Source", "Cited?"]]
        for m in report["sentence_matches"][:25]:
            rows.append(
                [
                    str(m["sentence_index"]),
                    f"{round(m['similarity'] * 100, 1)}%",
                    m["matched_source"][:45],
                    "Yes" if m["has_citation_marker"] else "No (Warning)",
                ]
            )
        tbl = Table(rows, colWidths=[0.5 * inch, 1.0 * inch, 3.6 * inch, 1.2 * inch])
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(tbl)

    doc.build(story)
    return buf.getvalue()
