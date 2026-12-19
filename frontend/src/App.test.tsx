import { describe, expect, it } from 'vitest';
import { NAV_ITEMS } from './components/AppLayout';

describe('NIRA Frontend Navigation & Architecture', () => {
  it('contains all 18 required workspace and studio routes', () => {
    expect(NAV_ITEMS).toHaveLength(18);
    const labels = NAV_ITEMS.map((i) => i.label);
    expect(labels).toContain('Overview');
    expect(labels).toContain('AI Research Assistant');
    expect(labels).toContain('PDF Studio');
    expect(labels).toContain('Word Studio');
    expect(labels).toContain('Excel Studio');
    expect(labels).toContain('Presentation Studio');
    expect(labels).toContain('ZIP Manager');
    expect(labels).toContain('LaTeX Studio');
    expect(labels).toContain('AI Humanizer');
    expect(labels).toContain('Plagiarism Checker');
    expect(labels).toContain('Citation Manager');
    expect(labels).toContain('Knowledge Base');
    expect(labels).toContain('Data Laboratory');
    expect(labels).toContain('Diagram Generator');
    expect(labels).toContain('Templates');
    expect(labels).toContain('Team Workspace');
    expect(labels).toContain('Settings');
  });
});
