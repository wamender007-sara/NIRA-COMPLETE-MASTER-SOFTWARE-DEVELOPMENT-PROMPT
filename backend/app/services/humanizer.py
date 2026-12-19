"""Module H — AI Humanizer (Natural Clarity, Citation/Equation Preservation & Sentence Diffs)."""

from __future__ import annotations

import difflib
import re
from typing import Any

from app.services.ai_provider import generate_completion

HUMANIZER_MODES: dict[str, str] = {
    "academic": "Scholarly, objective, precise, and clear academic prose.",
    "professional": "Polished, concise executive and institutional communication.",
    "technical": "Rigorous engineering and scientific clarity preserving exact terminology.",
    "simple_english": "Clear, accessible plain English avoiding unnecessary jargon.",
    "detailed": "Thorough, well-elaborated explanatory prose with smooth transitions.",
    "concise": "Tight, high-signal writing removing redundancy and filler.",
    "conversational": "Warm, natural, human-readable flow suitable for outreach or blogs.",
}

# Patterns protected verbatim during rewriting: LaTeX math, \cite{...}, [1], (Author, 2024)
PROTECTED_PATTERN = re.compile(
    r"(\$\$[\s\S]*?\$\$|\$[^$\n]+?\$|\\cite\{[^}]+\}|\\ref\{[^}]+\}|\\eqref\{[^}]+\}|\[[0-9,\s-]+\]|\([A-Z][A-Za-z\-]+(?:\s+et\s+al\.)?,?\s*\d{4}[a-z]?\))"
)


def _mask_protected(text: str) -> tuple[str, dict[str, str]]:
    tokens: dict[str, str] = {}

    def _repl(m: re.Match) -> str:
        key = f"NIRA_TOK_{len(tokens)}"
        tokens[key] = m.group(0)
        return key

    masked = PROTECTED_PATTERN.sub(_repl, text)
    return masked, tokens


def _restore_protected(text: str, tokens: dict[str, str]) -> str:
    restored = text
    for key, orig in tokens.items():
        restored = restored.replace(key, orig)
    return restored


def _rule_based_improve(masked_text: str, mode: str) -> str:
    """Deterministic naturalness, grammar, and repetition improvement fallback."""
    out = masked_text
    # Remove accidental repeated words
    out = re.sub(r"\b([A-Za-z]+)\s+\1\b", r"\1", out, flags=re.IGNORECASE)
    # Normalize multiple spaces
    out = re.sub(r"[ \t]{2,}", " ", out)

    replacements = {
        r"\bin order to\b": "to",
        r"\bdue to the fact that\b": "because",
        r"\bat this point in time\b": "currently",
        r"\bhas the ability to\b": "can",
        r"\ba large number of\b": "many",
        r"\butilize\b": "use",
        r"\bfacilitate\b": "support" if mode == "simple_english" else "enable",
    }
    if mode in {"concise", "simple_english", "academic", "professional", "technical"}:
        for pat, rep in replacements.items():
            out = re.sub(pat, rep, out, flags=re.IGNORECASE)

    if mode == "academic":
        out = re.sub(r"\bvery good\b", "effective", out, flags=re.IGNORECASE)
        out = re.sub(r"\bbig difference\b", "substantial difference", out, flags=re.IGNORECASE)
        out = re.sub(r"\ba lot of\b", "numerous", out, flags=re.IGNORECASE)
    elif mode == "simple_english":
        out = re.sub(r"\bsubsequently\b", "then", out, flags=re.IGNORECASE)
        out = re.sub(r"\bconsequently\b", "as a result", out, flags=re.IGNORECASE)

    # Capitalize sentence starts cleanly
    sents = re.split(r"(?<=[.!?])\s+", out.strip())
    fixed_sents = [s[0].upper() + s[1:] if s else s for s in sents]
    return " ".join(fixed_sents)


def _build_sentence_diff(original: str, revised: str) -> list[dict[str, Any]]:
    orig_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", original.strip()) if s.strip()]
    rev_sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+", revised.strip()) if s.strip()]
    sm = difflib.SequenceMatcher(None, orig_sents, rev_sents)
    hunks: list[dict[str, Any]] = []
    idx = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        orig_chunk = " ".join(orig_sents[i1:i2])
        rev_chunk = " ".join(rev_sents[j1:j2])
        idx += 1
        hunks.append(
            {
                "id": f"hunk-{idx}",
                "op": tag,
                "original": orig_chunk,
                "revised": rev_chunk,
                "changed": tag != "equal",
                "accepted": True,
            }
        )
    return hunks


def humanize_text(
    text: str,
    mode: str = "academic",
    preferred_provider: str | None = None,
) -> dict[str, Any]:
    """
    Improve writing clarity, flow, grammar, and tone while preserving citations,
    equations, and technical terms. Never promises AI detector bypass.
    """
    mode_key = mode if mode in HUMANIZER_MODES else "academic"
    masked, protected_tokens = _mask_protected(text)

    system_prompt = (
        "You are an academic and technical writing editor. Improve natural flow, clarity, grammar, "
        "and remove repetition while strictly preserving meaning, technical terminology, and all placeholder tokens "
        "like NIRA_TOK_0 verbatim. Return only the revised text."
    )
    user_prompt = (
        f"Target Writing Mode: {mode_key} ({HUMANIZER_MODES[mode_key]})\n\n"
        f"Text to revise:\n{masked}"
    )

    completion = generate_completion(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        preferred_provider=preferred_provider,
        fallback_fn=lambda: _rule_based_improve(masked, mode_key),
    )

    revised = _restore_protected(completion["text"], protected_tokens)
    diff_hunks = _build_sentence_diff(text, revised)

    return {
        "mode": mode_key,
        "original_text": text,
        "revised_text": revised,
        "preserved_tokens": list(protected_tokens.values()),
        "diff_hunks": diff_hunks,
        "provider_used": completion["provider_used"],
        "estimated_tokens": completion["estimated_tokens"],
        "ethics_notice": "NIRA improves clarity, natural flow, and grammar; it does not promise AI detector evasion.",
    }
