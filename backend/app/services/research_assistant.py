"""Module A — AI Research Assistant (16 Academic Workflows + Source-Grounded Citations)."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Any

from app.services.ai_provider import generate_completion

RESEARCH_TASKS: dict[str, str] = {
    "topic_exploration": "Explore emerging directions, key variables, and scope boundaries for the research topic.",
    "research_questions": "Formulate clear, testable, and specific primary and secondary research questions.",
    "research_objectives": "Define measurable research objectives aligned with empirical validation.",
    "problem_statement": "Draft a rigorous problem statement detailing context, gap, impact, and research focus.",
    "hypothesis": "Propose falsifiable null (H0) and alternative (H1) hypotheses with measurable indicators.",
    "methodology": "Recommend research design, sampling/dataset strategy, controls, and evaluation metrics.",
    "literature_review": "Synthesize key themes, consensus findings, and methodological trends from provided sources.",
    "gap_analysis": "Identify methodological, empirical, or theoretical gaps grounded in the provided sources.",
    "summarization": "Summarize core objectives, methods, findings, and limitations concisely.",
    "multi_doc_comparison": "Compare multiple documents across methods, datasets, results, and limitations.",
    "proposal": "Draft a structured research proposal covering background, objectives, methods, timeline, and outcomes.",
    "abstract_conclusion": "Draft a structured academic abstract and concise conclusion grounded in provided details.",
    "technical_explanation": "Provide a clear, rigorous technical explanation with definitions and step-by-step intuition.",
    "experimental_design": "Design controlled experiments with independent/dependent variables, baselines, and ablation checks.",
    "future_scope": "Outline credible future research directions and open limitations.",
    "source_chat": "Answer the researcher's question strictly grounded in the provided uploaded documents.",
}

SYSTEM_PROMPT = (
    "You are NIRA (Neural Intelligence for Research & Academia), a rigorous academic research assistant. "
    "STRICT ANTI-FABRICATION RULE: Never invent publications, authors, DOIs, datasets, or experimental results. "
    "When source excerpts are provided, cite them explicitly as [Source Title, p. N]. "
    "If information is not present in the provided sources or general foundational concepts, state the gap transparently."
)


def _tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]{2,}", text.lower())]


def rank_source_passages(
    query: str,
    passages: list[dict[str, Any]],
    top_k: int = 5,
) -> list[dict[str, Any]]:
    """Rank page-indexed passages against a query using TF-IDF cosine similarity."""
    if not passages:
        return []
    q_tokens = Counter(_tokenize(query))
    if not q_tokens:
        return passages[:top_k]

    doc_tokens = [Counter(_tokenize(p.get("text", ""))) for p in passages]
    n_docs = len(passages)
    df: Counter[str] = Counter()
    for dt in doc_tokens:
        for term in dt:
            df[term] += 1

    def _tfidf_vec(counts: Counter[str]) -> dict[str, float]:
        return {
            term: (1.0 + math.log(cnt)) * math.log((n_docs + 1) / (df[term] + 1) + 1)
            for term, cnt in counts.items()
        }

    q_vec = _tfidf_vec(q_tokens)
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0

    scored: list[tuple[float, dict[str, Any]]] = []
    for p, dt in zip(passages, doc_tokens):
        d_vec = _tfidf_vec(dt)
        d_norm = math.sqrt(sum(v * v for v in d_vec.values())) or 1.0
        dot = sum(q_vec[t] * d_vec.get(t, 0.0) for t in q_vec)
        score = dot / (q_norm * d_norm)
        scored.append((score, p))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [
        {
            "doc_id": p.get("doc_id", ""),
            "title": p.get("title", "Document"),
            "page_number": p.get("page_number", 1),
            "excerpt": p.get("text", "")[:480],
            "score": round(score, 4),
        }
        for score, p in scored[:top_k]
    ]


def _local_extractive_response(
    task: str,
    prompt: str,
    citations: list[dict[str, Any]],
) -> str:
    """Deterministic academic response & grounded synthesis when running offline without an LLM."""
    header = f"### NIRA Research Output ({task.replace('_', ' ').title()})\n"
    cite_block = ""
    if citations:
        lines = []
        for c in citations:
            lines.append(f"- **[{c['title']}, p. {c['page_number']}]** (relevance {c['score']}): {c['excerpt'][:260].strip()}...")
        cite_block = "\n#### Grounded Source Excerpts\n" + "\n".join(lines) + "\n"

    scaffolds: dict[str, str] = {
        "research_questions": (
            f"**Topic Focus:** {prompt}\n\n"
            "1. **Primary Research Question:** How does the proposed mechanism affect measurable performance outcomes compared with established baselines under controlled conditions?\n"
            "2. **Secondary Question (Mechanism):** Which key variables or architectural components drive the observed variance?\n"
            "3. **Secondary Question (Generalizability):** Under what boundary conditions or domain shifts does the approach retain reliability?"
        ),
        "hypothesis": (
            f"**Investigation Scope:** {prompt}\n\n"
            "- **Null Hypothesis (H0):** There is no statistically significant difference (alpha = 0.05) between the proposed intervention and the baseline control across primary evaluation metrics.\n"
            "- **Alternative Hypothesis (H1):** The proposed intervention produces a statistically significant improvement over the baseline while controlling for confounding covariates."
        ),
        "problem_statement": (
            f"**Context & Challenge:** {prompt}\n\n"
            "**Identified Gap:** Current workflows often lack verifiable source linkage, reproducible evaluation pipelines, or domain adaptability.\n"
            "**Research Objective:** Design, validate, and benchmark a rigorous methodology that directly addresses this gap with reproducible metrics."
        ),
        "methodology": (
            f"**Research Design for:** {prompt}\n\n"
            "1. **Data & Corpus Preparation:** Define inclusion/exclusion criteria, split into train/validation/test partitions without leakage.\n"
            "2. **Baseline & Controls:** Benchmark against reproducible standard baselines.\n"
            "3. **Quantitative Metrics & Significance Testing:** Report central tendency, variance, confidence intervals, and paired hypothesis tests.\n"
            "4. **Ablation & Error Analysis:** Isolate component contributions and document failure modes."
        ),
    }

    if task in scaffolds:
        body = scaffolds[task]
    elif citations:
        # Extractive summary across top sentences from matched passages
        joined = " ".join(c["excerpt"] for c in citations)
        sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", joined) if len(s.strip()) > 25]
        body = (
            f"**Query:** {prompt}\n\n"
            "**Grounded Synthesis (Extractive Mode):**\n"
            + "\n".join(f"- {s}" for s in sents[:5])
        )
    else:
        body = (
            f"**Research Focus:** {prompt}\n\n"
            "- **Objective:** Clarify scope, measurable outcomes, and validation criteria.\n"
            "- **Recommended Next Step:** Upload source PDFs or datasets to the project Knowledge Base for page-grounded synthesis, or connect Gemini/OpenAI/Ollama in Settings for generative drafting."
        )

    note = "\n\n> *Note: Generated in offline `local-extractive` mode without fabricating external citations or experimental results.*"
    return f"{header}\n{body}\n{cite_block}{note}"


def run_research_assistant(
    task: str,
    prompt: str,
    source_passages: list[dict[str, Any]] | None = None,
    preferred_provider: str | None = None,
) -> dict[str, Any]:
    """Execute one of the 16 NIRA AI Research Assistant workflows with grounded page citations."""
    task_key = task if task in RESEARCH_TASKS else "source_chat"
    task_instruction = RESEARCH_TASKS[task_key]

    citations = rank_source_passages(prompt, source_passages or [], top_k=5)
    context_str = "\n\n".join(
        f"[{c['title']}, p. {c['page_number']}]: {c['excerpt']}" for c in citations
    )

    user_prompt = (
        f"Research Task: {task_key}\n"
        f"Task Objective: {task_instruction}\n\n"
        f"User Prompt:\n{prompt}\n\n"
        + (f"Verified Source Passages:\n{context_str}\n" if context_str else "No external documents attached.\n")
    )

    completion = generate_completion(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        preferred_provider=preferred_provider,
        fallback_fn=lambda: _local_extractive_response(task_key, prompt, citations),
    )

    return {
        "task": task_key,
        "answer": completion["text"],
        "citations": citations,
        "provider_used": completion["provider_used"],
        "model": completion["model"],
        "estimated_tokens": completion["estimated_tokens"],
    }
