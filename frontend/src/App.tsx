import React, { useEffect } from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useAppStore } from './store/useAppStore';
import { AppLayout } from './components/AppLayout';
import { AuthPage } from './pages/AuthPage';
import { OverviewPage } from './pages/OverviewPage';
import { AiAssistantPage } from './pages/AiAssistantPage';
import { MyResearchPage } from './pages/MyResearchPage';
import { PdfStudioPage } from './pages/PdfStudioPage';
import { WordStudioPage } from './pages/WordStudioPage';
import { ExcelStudioPage } from './pages/ExcelStudioPage';
import { PresentationStudioPage } from './pages/PresentationStudioPage';
import { ZipManagerPage } from './pages/ZipManagerPage';
import { LatexStudioPage } from './pages/LatexStudioPage';
import { HumanizerPage } from './pages/HumanizerPage';
import { PlagiarismPage } from './pages/PlagiarismPage';
import { CitationManagerPage } from './pages/CitationManagerPage';
import { KnowledgeBasePage } from './pages/KnowledgeBasePage';
import { DataLabPage } from './pages/DataLabPage';
import { DiagramGeneratorPage } from './pages/DiagramGeneratorPage';
import { TemplatesPage } from './pages/TemplatesPage';
import { TeamWorkspacePage } from './pages/TeamWorkspacePage';
import { SettingsPage } from './pages/SettingsPage';

const queryClient = new QueryClient({
  defaultOptions: { queries: { refetchOnWindowFocus: false, retry: 1 } },
});

function AppRoutes() {
  const { user, authChecked, hydrateAuth } = useAppStore();

  useEffect(() => {
    hydrateAuth();
  }, [hydrateAuth]);

  if (!authChecked) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[var(--bg)] text-sm text-[var(--muted)]">
        Initializing NIRA Workspace...
      </div>
    );
  }

  if (!user) {
    return <AuthPage />;
  }

  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route path="/" element={<OverviewPage />} />
        <Route path="/assistant" element={<AiAssistantPage />} />
        <Route path="/research" element={<MyResearchPage />} />
        <Route path="/pdf" element={<PdfStudioPage />} />
        <Route path="/word" element={<WordStudioPage />} />
        <Route path="/excel" element={<ExcelStudioPage />} />
        <Route path="/presentation" element={<PresentationStudioPage />} />
        <Route path="/zip" element={<ZipManagerPage />} />
        <Route path="/latex" element={<LatexStudioPage />} />
        <Route path="/humanizer" element={<HumanizerPage />} />
        <Route path="/plagiarism" element={<PlagiarismPage />} />
        <Route path="/citations" element={<CitationManagerPage />} />
        <Route path="/knowledge" element={<KnowledgeBasePage />} />
        <Route path="/datalab" element={<DataLabPage />} />
        <Route path="/diagrams" element={<DiagramGeneratorPage />} />
        <Route path="/templates" element={<TemplatesPage />} />
        <Route path="/team" element={<TeamWorkspacePage />} />
        <Route path="/settings" element={<SettingsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
