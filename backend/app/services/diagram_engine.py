"""Module M — AI Diagram Generator (Editable Mermaid.js + Structured Node/Edge JSON)."""

from __future__ import annotations

import re
from typing import Any

from app.services.ai_provider import generate_completion

DIAGRAM_TYPES: dict[str, str] = {
    "flowchart": "Flowchart (flowchart TD)",
    "uml_class": "UML Class Diagram (classDiagram)",
    "uml_sequence": "UML Sequence Diagram (sequenceDiagram)",
    "er_diagram": "Entity-Relationship Diagram (erDiagram)",
    "architecture": "System Architecture Diagram (flowchart LR)",
    "block": "Block Diagram (flowchart LR)",
    "research_methodology": "Research Methodology Pipeline (flowchart TD)",
    "data_flow": "Data Flow Diagram (flowchart LR)",
    "scientific_process": "Scientific Process Diagram (flowchart TD)",
}

STARTER_DIAGRAMS: dict[str, str] = {
    "flowchart": """flowchart TD
    A[Define Research Problem] --> B[Literature & Gap Analysis]
    B --> C{Hypothesis Formulated?}
    C -- Yes --> D[Design Controlled Experiment]
    C -- No --> B
    D --> E[Statistical Evaluation & Reporting]""",
    "uml_class": """classDiagram
    class ResearchProject {
      +String id
      +String title
      +createDocument()
    }
    class Document {
      +String docType
      +Int version
      +saveVersion()
    }
    ResearchProject "1" --> "*" Document : contains""",
    "uml_sequence": """sequenceDiagram
    participant Researcher
    participant NIRA_API
    participant KnowledgeBase
    Researcher->>NIRA_API: Upload PDF & Query
    NIRA_API->>KnowledgeBase: Semantic Vector Search
    KnowledgeBase-->>NIRA_API: Ranked Page Excerpts
    NIRA_API-->>Researcher: Grounded Answer [Doc, p. 4]""",
    "er_diagram": """erDiagram
    WORKSPACE ||--o{ PROJECT : organizes
    PROJECT ||--o{ DOCUMENT : contains
    DOCUMENT ||--o{ DOCUMENT_VERSION : tracks
    PROJECT ||--o{ REFERENCE_ITEM : cites""",
    "architecture": """flowchart LR
    UI[React + TipTap + Monaco] --> API[FastAPI Gateway]
    API --> Auth[Argon2 + JWT RBAC]
    API --> Docs[5-Format Document Engine]
    API --> AI[Provider Adapter: Gemini / OpenAI / Ollama]
    Docs --> Store[(Local FS / S3)]
    API --> DB[(SQLite / PostgreSQL)]""",
    "block": """flowchart LR
    Input[Raw Experimental Data] --> Preproc[Cleaning & Normalization]
    Preproc --> Model[Statistical / ML Core]
    Model --> Eval[Cross-Validation]
    Eval --> Output[Publication Charts & PDF]""",
    "research_methodology": """flowchart TD
    S1[Stage 1: Problem & Hypothesis] --> S2[Stage 2: Corpus Collection]
    S2 --> S3[Stage 3: Preprocessing & Feature Extraction]
    S3 --> S4[Stage 4: Baseline vs Proposed Model]
    S4 --> S5[Stage 5: Statistical Significance Testing]
    S5 --> S6[Stage 6: Reproducible Publication]""",
    "data_flow": """flowchart LR
    User([Researcher]) -->|Upload CSV/PDF| Validator[Security & Magic-Byte Check]
    Validator -->|Clean Payload| Parser[Text & Table Extractor]
    Parser -->|Chunks| Index[(Vector Store)]
    Parser -->|Tables| Stats[EDA & SciPy Engine]""",
    "scientific_process": """flowchart TD
    Obs[Observation] --> Q[Research Question]
    Q --> H[Testable Hypothesis]
    H --> Exp[Controlled Experiment]
    Exp --> Data[Data Analysis]
    Data --> Conc{Supported?}
    Conc -- Yes --> Pub[Peer-Reviewed Manuscript]
    Conc -- No --> H""",
}


def _clean_mermaid(raw: str, fallback_type: str) -> str:
    m = re.search(r"```(?:mermaid)?\s*([\s\S]*?)```", raw, re.IGNORECASE)
    code = m.group(1).strip() if m else raw.strip()
    valid_headers = ("flowchart", "graph", "sequenceDiagram", "classDiagram", "erDiagram", "stateDiagram")
    if not any(code.startswith(h) for h in valid_headers):
        return STARTER_DIAGRAMS.get(fallback_type, STARTER_DIAGRAMS["flowchart"])
    return code


def _local_prompt_to_mermaid(diagram_type: str, prompt: str) -> str:
    """Build an editable Mermaid diagram from prompt steps when offline."""
    if diagram_type in {"uml_class", "uml_sequence", "er_diagram"}:
        return STARTER_DIAGRAMS[diagram_type]

    steps = [
        re.sub(r"[^A-Za-z0-9 .,:/()-]", "", s).strip()
        for s in re.split(r"(?:->|then|,|;|\n)+", prompt)
        if len(s.strip()) >= 3
    ]
    if len(steps) < 2:
        return STARTER_DIAGRAMS.get(diagram_type, STARTER_DIAGRAMS["flowchart"])

    direction = "LR" if diagram_type in {"architecture", "block", "data_flow"} else "TD"
    lines = [f"flowchart {direction}"]
    for i, step in enumerate(steps[:10]):
        node_id = f"N{i + 1}"
        label = step[:60]
        lines.append(f'    {node_id}["{label}"]')
        if i > 0:
            lines.append(f"    N{i} --> {node_id}")
    return "\n".join(lines)


def generate_diagram(
    diagram_type: str,
    prompt: str,
    preferred_provider: str | None = None,
) -> dict[str, Any]:
    """Generate editable Mermaid diagram syntax from a natural-language specification."""
    dtype = diagram_type if diagram_type in DIAGRAM_TYPES else "flowchart"
    system_prompt = (
        "You are a software and scientific diagram architect. Output ONLY valid Mermaid.js syntax "
        "using flowchart TD/LR, classDiagram, sequenceDiagram, or erDiagram. No prose outside code."
    )
    user_prompt = f"Diagram Type: {DIAGRAM_TYPES[dtype]}\nSpecification:\n{prompt}"

    completion = generate_completion(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        preferred_provider=preferred_provider,
        fallback_fn=lambda: _local_prompt_to_mermaid(dtype, prompt),
    )

    mermaid_code = _clean_mermaid(completion["text"], dtype)
    return {
        "diagram_type": dtype,
        "mermaid_code": mermaid_code,
        "provider_used": completion["provider_used"],
    }
