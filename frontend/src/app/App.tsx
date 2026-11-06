import { lazy, Suspense } from "react";
import { Routes, Route } from "react-router-dom";
import { SourceProvider } from "./context";
import { Layout } from "./Layout";
import { Dashboard } from "../features/Dashboard";
import { Documents } from "../features/Documents";
import { DocumentDetail } from "../features/DocumentDetail";
import { EvidenceExplorer } from "../features/EvidenceExplorer";
import { Triage } from "../features/Triage";
import { Runs } from "../features/Runs";
import { Settings, Unavailable } from "../features/Unavailable";
import { LoadingState } from "../components/ui";

const S50Results = lazy(() =>
  import("../features/S50Results").then((module) => ({
    default: module.S50Results,
  })),
);
export function App() {
  return (
    <SourceProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="documents" element={<Documents />} />
          <Route path="documents/:identity" element={<DocumentDetail />} />
          <Route path="evidence" element={<EvidenceExplorer />} />
          <Route path="triage" element={<Triage />} />
          <Route path="runs" element={<Runs />} />
          <Route
            path="s50"
            element={
              <Suspense fallback={<LoadingState />}>
                <S50Results />
              </Suspense>
            }
          />
          <Route
            path="experiments"
            element={
              <Unavailable
                title="Experimentos"
                description="Comparações futuras exigem protocolos e decisões científicas próprios."
              />
            }
          />
          <Route path="settings" element={<Settings />} />
          <Route
            path="*"
            element={
              <Unavailable
                title="Página não encontrada"
                description="Use a navegação para acessar as consultas disponíveis."
              />
            }
          />
        </Route>
      </Routes>
    </SourceProvider>
  );
}
