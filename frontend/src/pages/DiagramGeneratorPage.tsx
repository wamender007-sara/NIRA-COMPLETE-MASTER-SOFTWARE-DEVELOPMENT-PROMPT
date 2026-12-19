import React, { useEffect, useId, useRef, useState } from 'react';
import mermaid from 'mermaid';
import { GitBranch, Sparkles, Download } from 'lucide-react';
import { apiRequest, triggerBlobDownload } from '../api/client';
import { useAppStore } from '../store/useAppStore';

mermaid.initialize({ startOnLoad: false, theme: 'dark', securityLevel: 'strict' });

const DIAGRAM_TYPES = [
  { id: 'flowchart', label: 'Flowchart' },
  { id: 'research_methodology', label: 'Research Methodology' },
  { id: 'architecture', label: 'System Architecture' },
  { id: 'uml_class', label: 'UML Class Diagram' },
  { id: 'uml_sequence', label: 'UML Sequence' },
  { id: 'er_diagram', label: 'ER Diagram' },
  { id: 'data_flow', label: 'Data Flow Diagram' },
  { id: 'block', label: 'Block Diagram' },
  { id: 'scientific_process', label: 'Scientific Process' },
];

export function DiagramGeneratorPage() {
  const { notify } = useAppStore();
  const [diagramType, setDiagramType] = useState('research_methodology');
  const [prompt, setPrompt] = useState('Literature Review -> Gap Identification -> Hypothesis -> Controlled Experiment -> Statistical Analysis');
  const [mermaidCode, setMermaidCode] = useState(
    `flowchart TD\n    A[Literature Review] --> B[Gap Identification]\n    B --> C[Testable Hypothesis]\n    C --> D[Controlled Experiment]\n    D --> E[Statistical Evaluation]`
  );
  const [svgOutput, setSvgOutput] = useState('');
  const [renderErr, setRenderErr] = useState('');
  const renderId = useId().replace(/:/g, '_');

  useEffect(() => {
    let active = true;
    async function render() {
      setRenderErr('');
      try {
        const { svg } = await mermaid.render(`m_${renderId}_${Date.now()}`, mermaidCode);
        if (active) setSvgOutput(svg);
      } catch (err) {
        if (active) setRenderErr(err instanceof Error ? err.message : 'Invalid Mermaid syntax');
      }
    }
    render();
    return () => {
      active = false;
    };
  }, [mermaidCode, renderId]);

  async function handleGenerate(e: React.FormEvent) {
    e.preventDefault();
    try {
      const res = await apiRequest<{ mermaid_code: string }>('/diagrams/generate', {
        method: 'POST',
        body: JSON.stringify({ diagram_type: diagramType, prompt }),
      });
      setMermaidCode(res.mermaid_code);
      notify('success', 'Editable diagram generated.');
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Diagram generation failed');
    }
  }

  return (
    <div className="max-w-7xl mx-auto space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <GitBranch className="h-5 w-5 text-indigo-400" />
            AI Diagram Generator (Editable Mermaid + SVG)
          </h1>
          <p className="text-xs text-[var(--muted)]">
            Generate editable Flowcharts, UML, ER, Architecture, Block, DFD & Research Methodology diagrams.
          </p>
        </div>

        {svgOutput && (
          <button
            type="button"
            onClick={() => triggerBlobDownload(new Blob([svgOutput], { type: 'image/svg+xml' }), `${diagramType}.svg`)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white"
          >
            <Download className="h-3.5 w-3.5" /> Export SVG
          </button>
        )}
      </div>

      <form onSubmit={handleGenerate} className="rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 flex flex-col md:flex-row gap-3 text-xs">
        <select
          value={diagramType}
          onChange={(e) => setDiagramType(e.target.value)}
          className="rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
        >
          {DIAGRAM_TYPES.map((t) => (
            <option key={t.id} value={t.id}>
              {t.label}
            </option>
          ))}
        </select>
        <input
          type="text"
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder="Describe diagram steps or architecture..."
          className="flex-1 rounded-lg border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2"
        />
        <button type="submit" className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 font-semibold text-white">
          <Sparkles className="h-3.5 w-3.5" /> Generate
        </button>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-5 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 space-y-2">
          <div className="text-xs font-semibold">Editable Mermaid Code</div>
          <textarea
            rows={16}
            value={mermaidCode}
            onChange={(e) => setMermaidCode(e.target.value)}
            className="w-full rounded-lg border border-[var(--border)] bg-[var(--surface-2)] p-3 font-mono text-xs"
          />
          {renderErr && <p className="text-xs text-red-400">{renderErr}</p>}
        </div>

        <div className="lg:col-span-7 rounded-xl border border-[var(--border)] bg-[var(--surface)] p-4 overflow-auto">
          <div className="text-xs font-semibold mb-2">Live Vector Preview</div>
          <div className="flex justify-center p-2" dangerouslySetInnerHTML={{ __html: svgOutput }} />
        </div>
      </div>
    </div>
  );
}
