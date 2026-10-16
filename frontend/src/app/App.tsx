import { Routes, Route } from "react-router-dom";
import { SourceProvider } from "./context";
import { Layout } from "./Layout";
import { Dashboard } from "../features/Dashboard";
import { Documents } from "../features/Documents";
import { DocumentDetail } from "../features/DocumentDetail";
import { Settings, Unavailable } from "../features/Unavailable";
export function App() {
  return (
    <SourceProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="documents" element={<Documents />} />
          <Route path="documents/:identity" element={<DocumentDetail />} />
          <Route
            path="evidence"
            element={
              <Unavailable
                title="Evidências"
                description="Os trechos literais já podem ser consultados dentro de cada documento. A exploração transversal está planejada."
              />
            }
          />
          <Route
            path="triage"
            element={
              <Unavailable
                title="Triagem"
                description="A fila consultiva será integrada em um próximo incremento. Nenhum alerta é autorizado aqui."
              />
            }
          />
          <Route
            path="runs"
            element={
              <Unavailable
                title="Execuções"
                description="Exploração de conjuntos e metadados planejada. Esta interface não inicia processamento."
              />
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
