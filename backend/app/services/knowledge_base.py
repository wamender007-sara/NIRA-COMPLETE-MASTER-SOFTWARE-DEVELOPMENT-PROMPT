"""Module K — Research Knowledge Base (Page-Aware Chunking, Vector Embeddings & Semantic Search)."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Any

import httpx

from app.core.config import get_settings

EMBED_DIM = 256


def chunk_pages(
    pages: list[dict[str, Any]],
    chunk_size_chars: int = 900,
    overlap_chars: int = 120,
) -> list[dict[str, Any]]:
    """Split page-level text into overlapping chunks while preserving exact page numbers."""
    chunks: list[dict[str, Any]] = []
    idx = 0
    for p in pages:
        page_num = int(p.get("page_number", 1))
        text = re.sub(r"\s+", " ", (p.get("text") or "")).strip()
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(len(text), start + chunk_size_chars)
            piece = text[start:end].strip()
            if piece:
                chunks.append(
                    {
                        "page_number": page_num,
                        "chunk_index": idx,
                        "content_text": piece,
                    }
                )
                idx += 1
            if end >= len(text):
                break
            start = max(0, end - overlap_chars)
    return chunks


def compute_local_embedding(text: str, dim: int = EMBED_DIM) -> list[float]:
    """
    Deterministic local semantic hash-embedding combining word unigrams and character 3-grams.
    Produces an L2-normalized dense vector that works 100% offline with zero model downloads.
    """
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]{2,}", text.lower())
    for tok in tokens:
        h = int(hashlib.blake2b(tok.encode("utf-8"), digest_size=4).hexdigest(), 16)
        vec[h % dim] += 1.0
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                tri = tok[i : i + 3]
                ht = int(hashlib.blake2b(tri.encode("utf-8"), digest_size=4).hexdigest(), 16)
                vec[ht % dim] += 0.35

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def compute_embedding(text: str) -> list[float]:
    """Compute embedding via Ollama if configured/reachable, else deterministic local vector."""
    settings = get_settings()
    if settings.default_ai_provider == "ollama":
        try:
            resp = httpx.post(
                f"{settings.ollama_base_url.rstrip('/')}/api/embeddings",
                json={"model": settings.ollama_model, "prompt": text[:2000]},
                timeout=3,
            )
            if resp.status_code == 200 and resp.json().get("embedding"):
                raw = resp.json()["embedding"]
                norm = math.sqrt(sum(x * x for x in raw)) or 1.0
                return [float(x) / norm for x in raw]
        except Exception:
            pass
    return compute_local_embedding(text)


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return sum(x * y for x, y in zip(a, b))
