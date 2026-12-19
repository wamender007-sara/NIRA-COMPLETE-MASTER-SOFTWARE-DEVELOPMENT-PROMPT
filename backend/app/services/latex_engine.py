"""Module G — LaTeX Scientific Studio (Sandboxed Compiler + Pure-Python Fallback Typesetter + Templates)."""

from __future__ import annotations

import base64
import re
import shutil
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors

from app.services import zip_engine

DANGEROUS_TEX_PATTERNS = [
    re.compile(r"\\write18\b", re.IGNORECASE),
    re.compile(r"\\immediate\s*\\write", re.IGNORECASE),
    re.compile(r"\\openout\b", re.IGNORECASE),
    re.compile(r"\\openin\b", re.IGNORECASE),
    re.compile(r"\\catcode\b", re.IGNORECASE),
    re.compile(r"\\input\s*\{?\s*(?:/etc/|C:\\|/proc/|~/)", re.IGNORECASE),
]

LATEX_TEMPLATES: dict[str, dict[str, str]] = {
    "ieee": {
        "name": "IEEE Conference / Journal Starter",
        "license": "NIRA Open Academic Starter (MIT-compatible, inspired by IEEEtran structure)",
        "tex": r"""\documentclass[conference]{IEEEtran}
\usepackage{amsmath,amssymb,graphicx,booktabs}

\title{Scalable Neural Architectures for Scientific Document Understanding}
\author{A. Researcher, B. Collaborator\\Department of Computer Science, Research Institute}

\begin{document}
\maketitle

\begin{abstract}
Scientific literature growth demands automated tools that preserve provenance and analytical rigor. We present a modular framework combining structured document parsing, semantic retrieval, and reproducible verification.
\end{abstract}

\section{Introduction}
Modern research workflows span heterogeneous formats including LaTeX, PDF, spreadsheets, and slide decks. Bridging these artifacts within a unified pipeline reduces transcription errors and accelerates publication readiness \cite{nira2026}.

\section{Methodology}
We formulate the retrieval scoring objective as:
\begin{equation}
S(q, d) = \frac{\mathbf{v}_q \cdot \mathbf{v}_d}{\|\mathbf{v}_q\| \|\mathbf{v}_d\|}
\end{equation}

\begin{itemize}
  \item Stage 1: Deterministic structural extraction with bounding-box provenance.
  \item Stage 2: Grounded synthesis with strict citation verification.
\end{itemize}

\section{Experimental Results}
\begin{table}[h]
\centering
\caption{Benchmark Comparison}
\begin{tabular}{lcc}
\toprule
Method & F1 Score & Latency (ms) \\
\midrule
Baseline TF-IDF & 0.78 & 14 \\
NIRA Hybrid & 0.91 & 32 \\
\bottomrule
\end{tabular}
\end{table}

\section{Conclusion}
Our empirical evaluation demonstrates consistent gains in accuracy and workflow reproducibility.

\bibliographystyle{IEEEtran}
\bibliography{references}
\end{document}
""",
        "bib": """@article{nira2026,
  author  = {Researcher, A. and Collaborator, B.},
  title   = {Modular Scientific Document Pipelines},
  journal = {Journal of Computational Research},
  year    = {2026},
  volume  = {12},
  pages   = {44--58}
}
""",
    },
    "acm": {
        "name": "ACM Research Article Starter",
        "license": "NIRA Open Academic Starter (MIT-compatible, inspired by acmart layout)",
        "tex": r"""\documentclass[sigconf]{acmart}
\usepackage{amsmath,booktabs}

\title{Human-Centered Interfaces for Reproducible Academic Computing}
\author{First Author\\Research University}

\begin{document}
\maketitle

\begin{abstract}
We investigate interactive authoring environments that couple live statistical computation with scholarly typesetting.
\end{abstract}

\section{Background}
Reproducibility requires transparent linkage between raw experimental tables and narrative claims.

\section{System Design}
The system enforces cryptographic validation on uploaded datasets and deterministic audit logs across versions.

\section{Conclusion}
Integrated tooling lowers barriers to verifiable scientific communication.

\end{document}
""",
        "bib": "",
    },
    "thesis": {
        "name": "Graduate Thesis / Dissertation Template",
        "license": "NIRA Open Academic Starter (MIT)",
        "tex": r"""\documentclass[12pt,a4paper]{report}
\usepackage{amsmath,amssymb,graphicx}

\title{Foundations of Intelligent Research Environments}
\author{Candidate Name\\Submitted for the Degree of Doctor of Philosophy}

\begin{document}
\maketitle

\begin{abstract}
This dissertation investigates integrated architectures for scholarly knowledge synthesis and verification.
\end{abstract}

\section{Chapter 1: Introduction}
Motivation, scope, and research questions addressed in this thesis.

\section{Chapter 2: Literature Review}
Survey of prior work on document engineering and retrieval-augmented generation.

\section{Chapter 3: Methodology and Implementation}
Formal system architecture and evaluation criteria.

\end{document}
""",
        "bib": "",
    },
    "journal": {
        "name": "Standard Journal Manuscript",
        "license": "NIRA Open Academic Starter (MIT)",
        "tex": r"""\documentclass[11pt]{article}
\usepackage{amsmath,amssymb,booktabs}

\title{Empirical Analysis of Multi-Modal Research Corpora}
\author{Corresponding Author}

\begin{document}
\maketitle

\begin{abstract}
Concise summary of objectives, methods, primary findings, and implications.
\end{abstract}

\section{Introduction}
Contextualize the research gap and state testable hypotheses.

\section{Methods}
Describe experimental variables, controls, and statistical tests.

\section{Results and Discussion}
Present quantitative findings and discuss limitations transparently.

\end{document}
""",
        "bib": "",
    },
}


def validate_tex_safety(tex_source: str) -> list[str]:
    """Check LaTeX source for unsafe shell-escape or file-system primitives."""
    violations = []
    for pat in DANGEROUS_TEX_PATTERNS:
        m = pat.search(tex_source)
        if m:
            violations.append(f"Blocked unsafe TeX primitive: '{m.group(0)}'")
    return violations


def lint_and_debug_tex(tex_source: str) -> list[dict[str, Any]]:
    """Static LaTeX diagnostics: unmatched braces, unclosed environments, missing document block."""
    issues: list[dict[str, Any]] = []
    lines = tex_source.splitlines()

    if r"\begin{document}" not in tex_source:
        issues.append({"line": 1, "severity": "error", "message": "Missing \\begin{document} environment.", "fix": "Add \\begin{document} before body content."})
    if r"\end{document}" not in tex_source:
        issues.append({"line": max(len(lines), 1), "severity": "error", "message": "Missing \\end{document}.", "fix": "Append \\end{document} at the end of your file."})

    env_stack: list[tuple[str, int]] = []
    begin_re = re.compile(r"\\begin\{([^}]+)\}")
    end_re = re.compile(r"\\end\{([^}]+)\}")

    for idx, line in enumerate(lines, start=1):
        stripped = re.sub(r"(?<!\\)%.*$", "", line)
        # Check brace balance per line only for obvious runaway
        for m in begin_re.finditer(stripped):
            env_stack.append((m.group(1), idx))
        for m in end_re.finditer(stripped):
            env_name = m.group(1)
            if not env_stack:
                issues.append({"line": idx, "severity": "error", "message": f"Unexpected \\end{{{env_name}}} without matching \\begin.", "fix": f"Remove extra \\end{{{env_name}}} or add \\begin{{{env_name}}}."})
            elif env_stack[-1][0] != env_name:
                expected, open_line = env_stack[-1]
                issues.append({"line": idx, "severity": "error", "message": f"Mismatched environment: expected \\end{{{expected}}} (opened at line {open_line}), found \\end{{{env_name}}}.", "fix": f"Change to \\end{{{expected}}}."})
            else:
                env_stack.pop()

    for env_name, open_line in env_stack:
        issues.append({"line": open_line, "severity": "error", "message": f"Unclosed environment \\begin{{{env_name}}}.", "fix": f"Add \\end{{{env_name}}}."})

    # Overall brace balance
    no_comments = re.sub(r"(?<!\\)%.*$", "", tex_source, flags=re.MULTILINE)
    opens = len(re.findall(r"(?<!\\)\{", no_comments))
    closes = len(re.findall(r"(?<!\\)\}", no_comments))
    if opens != closes:
        issues.append({"line": 1, "severity": "warning", "message": f"Unbalanced curly braces detected ({opens} '{{' vs {closes} '}}').", "fix": "Verify matching braces in commands and math expressions."})

    return issues


def extract_tex_symbols_and_refs(tex_source: str, bib_source: str = "") -> dict[str, list[str]]:
    """Extract defined \\label keys, \\cite keys, and BibTeX entry keys."""
    labels = re.findall(r"\\label\{([^}]+)\}", tex_source)
    cites = re.findall(r"\\cite\{([^}]+)\}", tex_source)
    bib_keys = re.findall(r"@\w+\s*\{\s*([^,\s]+)", bib_source)
    return {
        "labels": sorted(set(labels)),
        "cited_keys": sorted({k.strip() for c in cites for k in c.split(",") if k.strip()}),
        "bib_keys": sorted(set(bib_keys)),
    }


def _render_math_png(expr: str) -> BytesIO | None:
    """Render a LaTeX math expression to a high-DPI PNG via matplotlib mathtext."""
    cleaned = expr.strip()
    if not cleaned:
        return None
    try:
        fig = plt.figure(figsize=(6, 0.9), dpi=200)
        fig.patch.set_alpha(0.0)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.axis("off")
        ax.text(0.5, 0.5, f"${cleaned}$", fontsize=14, ha="center", va="center")
        buf = BytesIO()
        fig.savefig(buf, format="png", bbox_inches="tight", pad_inches=0.08, transparent=False, facecolor="white")
        plt.close(fig)
        buf.seek(0)
        return buf
    except Exception:
        plt.close("all")
        return None


def _parse_bib_entries(bib_source: str) -> dict[str, str]:
    entries: dict[str, str] = {}
    for m in re.finditer(r"@\w+\s*\{\s*([^,]+),([\s\S]*?)\n\}", bib_source):
        key = m.group(1).strip()
        body = m.group(2)
        author = re.search(r"author\s*=\s*[\{\"]([^\}\"]+)", body, re.IGNORECASE)
        title = re.search(r"title\s*=\s*[\{\"]([^\}\"]+)", body, re.IGNORECASE)
        year = re.search(r"year\s*=\s*[\{\"]?(\d{4})", body, re.IGNORECASE)
        parts = []
        if author:
            parts.append(author.group(1).strip())
        if year:
            parts.append(f"({year.group(1)})")
        if title:
            parts.append(f"{title.group(1).strip()}.")
        entries[key] = " ".join(parts) or key
    return entries


def _pure_python_tex_to_pdf(tex_source: str, bib_source: str = "") -> bytes:
    """
    Pure-Python LaTeX-to-PDF typesetter fallback when pdflatex/tectonic are not installed.
    Supports title, author, abstract, sections, subsections, bold/italic, itemize/enumerate,
    equations (rendered via matplotlib), tabular tables, and BibTeX citations.
    """
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=LETTER,
        leftMargin=0.85 * inch,
        rightMargin=0.85 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
    )
    styles = getSampleStyleSheet()
    title_st = ParagraphStyle("TexTitle", parent=styles["Title"], fontName="Times-Bold", fontSize=17, leading=21, spaceAfter=8)
    author_st = ParagraphStyle("TexAuthor", parent=styles["Normal"], fontName="Times-Italic", fontSize=10.5, alignment=1, spaceAfter=14)
    abs_title_st = ParagraphStyle("TexAbsH", parent=styles["Heading3"], fontName="Times-Bold", fontSize=11, alignment=1, spaceAfter=4)
    abs_st = ParagraphStyle("TexAbs", parent=styles["Normal"], fontName="Times-Roman", fontSize=9.8, leading=14, leftIndent=24, rightIndent=24, spaceAfter=12)
    h1_st = ParagraphStyle("TexH1", parent=styles["Heading2"], fontName="Times-Bold", fontSize=13, spaceBefore=12, spaceAfter=6)
    h2_st = ParagraphStyle("TexH2", parent=styles["Heading3"], fontName="Times-Bold", fontSize=11.5, spaceBefore=9, spaceAfter=4)
    body_st = ParagraphStyle("TexBody", parent=styles["Normal"], fontName="Times-Roman", fontSize=10.5, leading=15, spaceAfter=7)
    bullet_st = ParagraphStyle("TexBullet", parent=body_st, leftIndent=18)

    bib_map = _parse_bib_entries(bib_source)
    cited_order: list[str] = []

    def _cite_repl(m: re.Match) -> str:
        keys = [k.strip() for k in m.group(1).split(",") if k.strip()]
        nums = []
        for k in keys:
            if k not in cited_order:
                cited_order.append(k)
            nums.append(str(cited_order.index(k) + 1))
        return f"[{', '.join(nums)}]"

    def _inline_markup(s: str) -> str:
        s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        s = re.sub(r"\\cite\{([^}]+)\}", _cite_repl, s)
        s = re.sub(r"\\textbf\{([^}]*)\}", r"<b>\1</b>", s)
        s = re.sub(r"\\textit\{([^}]*)\}", r"<i>\1</i>", s)
        s = re.sub(r"\\emph\{([^}]*)\}", r"<i>\1</i>", s)
        s = re.sub(r"\\texttt\{([^}]*)\}", r"<font name='Courier'>\1</font>", s)
        s = re.sub(r"\\\\", "<br/>", s)
        s = re.sub(r"\$([^$]+)\$", r"<i>\1</i>", s)
        return s

    title_m = re.search(r"\\title\{([\s\S]*?)\}", tex_source)
    author_m = re.search(r"\\author\{([\s\S]*?)\}", tex_source)
    abs_m = re.search(r"\\begin\{abstract\}([\s\S]*?)\\end\{abstract\}", tex_source)

    story: list[Any] = []
    if title_m:
        story.append(Paragraph(_inline_markup(title_m.group(1).strip()), title_st))
    if author_m:
        story.append(Paragraph(_inline_markup(author_m.group(1).strip()), author_st))
    if abs_m:
        story.append(Paragraph("Abstract", abs_title_st))
        story.append(Paragraph(_inline_markup(abs_m.group(1).strip()), abs_st))

    body_m = re.search(r"\\begin\{document\}([\s\S]*?)\\end\{document\}", tex_source)
    body = body_m.group(1) if body_m else tex_source
    # Remove preamble commands already rendered
    body = re.sub(r"\\maketitle", "", body)
    body = re.sub(r"\\begin\{abstract\}[\s\S]*?\\end\{abstract\}", "", body)
    body = re.sub(r"\\bibliographystyle\{[^}]*\}", "", body)
    body = re.sub(r"\\bibliography\{[^}]*\}", "", body)
    body = re.sub(r"(?<!\\)%.*$", "", body, flags=re.MULTILINE)

    sec_num = 0
    sub_num = 0
    eq_num = 0

    # Tokenize environments (equation, itemize, enumerate, table) vs lines
    token_re = re.compile(
        r"(\\begin\{(?:equation\*?|align\*?|itemize|enumerate|table)\}[\s\S]*?\\end\{(?:equation\*?|align\*?|itemize|enumerate|table)\})",
        re.MULTILINE,
    )
    chunks = token_re.split(body)
    for chunk in chunks:
        c = chunk.strip()
        if not c:
            continue
        if c.startswith(r"\begin{equation") or c.startswith(r"\begin{align"):
            inner = re.sub(r"\\begin\{[^}]+\}|\\end\{[^}]+\}|\\label\{[^}]+\}", "", c).strip()
            eq_num += 1
            png = _render_math_png(inner)
            if png:
                img = RLImage(png, width=4.2 * inch, height=0.65 * inch, kind="proportional")
                tbl = Table([[img, Paragraph(f"({eq_num})", body_st)]], colWidths=[5.6 * inch, 0.7 * inch])
                tbl.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
                story.append(tbl)
            else:
                story.append(Paragraph(f"<i>{inner}</i>   ({eq_num})", body_st))
            story.append(Spacer(1, 6))
        elif c.startswith(r"\begin{itemize}") or c.startswith(r"\begin{enumerate}"):
            is_enum = c.startswith(r"\begin{enumerate}")
            items = re.split(r"\\item\b", re.sub(r"\\begin\{[^}]+\}|\\end\{[^}]+\}", "", c))
            idx = 0
            for item in items:
                txt = item.strip()
                if not txt:
                    continue
                idx += 1
                prefix = f"{idx}." if is_enum else "•"
                story.append(Paragraph(f"{prefix}  {_inline_markup(txt)}", bullet_st))
        elif c.startswith(r"\begin{table}"):
            cap_m = re.search(r"\\caption\{([^}]*)\}", c)
            if cap_m:
                story.append(Paragraph(f"<b>Table:</b> {_inline_markup(cap_m.group(1))}", body_st))
            tab_m = re.search(r"\\begin\{tabular\}\{[^}]*\}([\s\S]*?)\\end\{tabular\}", c)
            if tab_m:
                raw_rows = [
                    r.strip()
                    for r in tab_m.group(1).split(r"\\")
                    if r.strip() and not any(cmd in r for cmd in [r"\toprule", r"\midrule", r"\bottomrule", r"\hline"])
                ]
                # Clean leading booktabs commands if inline
                parsed_rows = []
                for rr in raw_rows:
                    rr_clean = re.sub(r"\\(?:toprule|midrule|bottomrule|hline)\b", "", rr).strip()
                    if rr_clean:
                        parsed_rows.append([cell.strip() for cell in rr_clean.split("&")])
                if parsed_rows:
                    t = Table(parsed_rows)
                    t.setStyle(
                        TableStyle(
                            [
                                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                                ("FONTNAME", (0, 0), (-1, 0), "Times-Bold"),
                                ("FONTNAME", (0, 1), (-1, -1), "Times-Roman"),
                                ("PADDING", (0, 0), (-1, -1), 5),
                            ]
                        )
                    )
                    story.append(t)
                    story.append(Spacer(1, 8))
        else:
            for block in re.split(r"\n\s*\n", c):
                b = block.strip()
                if not b:
                    continue
                for line in b.splitlines():
                    ln = line.strip()
                    if not ln:
                        continue
                    sec_m = re.match(r"^\\section\*?\{([^}]*)\}", ln)
                    sub_m = re.match(r"^\\subsection\*?\{([^}]*)\}", ln)
                    if sec_m:
                        sec_num += 1
                        sub_num = 0
                        story.append(Paragraph(f"{sec_num}. {_inline_markup(sec_m.group(1))}", h1_st))
                    elif sub_m:
                        sub_num += 1
                        story.append(Paragraph(f"{sec_num}.{sub_num} {_inline_markup(sub_m.group(1))}", h2_st))
                    else:
                        story.append(Paragraph(_inline_markup(ln), body_st))

    if cited_order:
        story.append(Paragraph("References", h1_st))
        for idx, k in enumerate(cited_order, start=1):
            desc = bib_map.get(k, f"BibTeX key '{k}' (add to .bib)")
            story.append(Paragraph(f"[{idx}] {_inline_markup(desc)}", body_st))

    doc.build(story)
    return buf.getvalue()


def compile_latex(tex_source: str, bib_source: str = "") -> dict[str, Any]:
    """
    Compile LaTeX source into PDF.
    1. Enforces safety checks against shell-escape & file traversal.
    2. Uses sandboxed tectonic or pdflatex if installed on host/container.
    3. Falls back to NIRA's pure-Python LaTeX typesetter so Windows/Local Edition always compiles.
    """
    violations = validate_tex_safety(tex_source)
    if violations:
        return {
            "success": False,
            "engine": "security-guard",
            "log": "\n".join(violations),
            "diagnostics": [{"line": 1, "severity": "error", "message": v, "fix": "Remove restricted TeX command."} for v in violations],
            "pdf_base64": None,
        }

    diagnostics = lint_and_debug_tex(tex_source)
    tectonic = shutil.which("tectonic")
    pdflatex = shutil.which("pdflatex")

    if tectonic or pdflatex:
        with tempfile.TemporaryDirectory(prefix="nira_tex_") as tmp:
            tmp_path = Path(tmp)
            tex_file = tmp_path / "main.tex"
            tex_file.write_text(tex_source, encoding="utf-8")
            if bib_source.strip():
                (tmp_path / "references.bib").write_text(bib_source, encoding="utf-8")

            if tectonic:
                cmd = [tectonic, "-Z", "untrusted", "--outdir", tmp, str(tex_file)]
                engine_name = "tectonic"
            else:
                cmd = [pdflatex, "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error", "-output-directory", tmp, str(tex_file)]
                engine_name = "pdflatex"

            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
            pdf_file = tmp_path / "main.pdf"
            if proc.returncode == 0 and pdf_file.is_file():
                pdf_bytes = pdf_file.read_bytes()
                return {
                    "success": True,
                    "engine": engine_name,
                    "log": proc.stdout[-4000:],
                    "diagnostics": diagnostics,
                    "pdf_base64": base64.b64encode(pdf_bytes).decode("ascii"),
                    "size_bytes": len(pdf_bytes),
                }
            return {
                "success": False,
                "engine": engine_name,
                "log": (proc.stdout + "\n" + proc.stderr)[-4000:],
                "diagnostics": diagnostics,
                "pdf_base64": None,
            }

    # Pure-Python fallback compiler (zero external TeX binary needed)
    pdf_bytes = _pure_python_tex_to_pdf(tex_source, bib_source)
    return {
        "success": True,
        "engine": "nira-python-tex",
        "log": "Compiled with NIRA Pure-Python TeX Typesetter (install tectonic or TeXLive for full native TeX engine).",
        "diagnostics": diagnostics,
        "pdf_base64": base64.b64encode(pdf_bytes).decode("ascii"),
        "size_bytes": len(pdf_bytes),
    }


def generate_latex_table(headers: list[str], rows: list[list[str]], caption: str = "Data Summary") -> str:
    """Generate clean booktabs LaTeX table code."""
    col_spec = "l" + "c" * max(len(headers) - 1, 0)
    lines = [
        r"\begin{table}[h]",
        r"\centering",
        f"\\caption{{{caption}}}",
        f"\\begin{{tabular}}{{{col_spec}}}",
        r"\toprule",
        " & ".join(headers) + r" \\",
        r"\midrule",
    ]
    for r in rows:
        padded = [str(r[i]) if i < len(r) else "" for i in range(len(headers))]
        lines.append(" & ".join(padded) + r" \\")
    lines.extend([r"\bottomrule", r"\end{tabular}", r"\end{table}"])
    return "\n".join(lines)


def export_latex_project_zip(
    project_title: str,
    tex_source: str,
    bib_source: str = "",
) -> bytes:
    """Compile and package main.tex, references.bib, and compiled PDF into a ZIP archive."""
    compiled = compile_latex(tex_source, bib_source)
    files: list[tuple[str, bytes]] = [("main.tex", tex_source.encode("utf-8"))]
    if bib_source.strip():
        files.append(("references.bib", bib_source.encode("utf-8")))
    if compiled.get("pdf_base64"):
        files.append(("main.pdf", base64.b64decode(compiled["pdf_base64"])))
    files.append(("README.txt", f"NIRA LaTeX Project: {project_title}\nEngine: {compiled['engine']}\n".encode("utf-8")))
    return zip_engine.create_zip_from_files(files)
