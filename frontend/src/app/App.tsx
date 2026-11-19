import { Component, lazy, Suspense, type ReactNode } from "react";
import { Routes, Route, useLocation } from "react-router-dom";
import { AlertCircle } from "lucide-react";
import { SourceProvider } from "./context";
import { Layout } from "./Layout";
import { Dashboard } from "../features/Dashboard";
import { Documents } from "../features/Documents";
import { Settings, Unavailable } from "../features/Unavailable";
import { LoadingState } from "../components/ui";

// Páginas que reutilizam as traduções S50 ficam em chunks próprios.
const DocumentDetail = lazy(() =>
  import("../features/DocumentDetail").then((module) => ({
    default: module.DocumentDetail,
  })),
);
const Triage = lazy(() =>
  import("../features/Triage").then((module) => ({ default: module.Triage })),
);
const EvidenceExplorer = lazy(() =>
  import("../features/EvidenceExplorer").then((module) => ({
    default: module.EvidenceExplorer,
  })),
);
const Runs = lazy(() =>
  import("../features/Runs").then((module) => ({ default: module.Runs })),
);
const S50Results = lazy(() =>
  import("../features/S50Results").then((module) => ({
    default: module.S50Results,
  })),
);
const Briefing = lazy(() =>
  import("../features/Briefing").then((module) => ({
    default: module.Briefing,
  })),
);
const S51Experiments = lazy(() =>
  import("../features/S51Experiments").then((module) => ({
    default: module.S51Experiments,
  })),
);
/**
 * Falha ao carregar o código de uma página sob demanda (por exemplo, arquivos
 * substituídos por um novo build com a aba aberta): a navegação continua
 * disponível e a mensagem não é confundida com falha de consulta. A fronteira
 * só reinicia depois de uma falha, quando a rota muda; páginas íntegras não
 * são remontadas.
 */
class PageBoundary extends Component<
  { children: ReactNode; route: string },
  { failed: boolean }
> {
  state = { failed: false };
  static getDerivedStateFromError() {
    return { failed: true };
  }
  componentDidUpdate(previous: { route: string }) {
    if (this.state.failed && previous.route !== this.props.route)
      this.setState({ failed: false });
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <div className="error-state" role="alert">
        <AlertCircle aria-hidden="true" />
        <h2>Página indisponível</h2>
        <p>
          Não foi possível carregar o código desta página. Recarregue o portal
          para obter os arquivos atuais.
        </p>
        <button className="button" onClick={() => window.location.reload()}>
          Recarregar o portal
        </button>
      </div>
    );
  }
}
/** Página carregada sob demanda, com estado de carregamento e de falha. */
function Deferred({ children }: { children: ReactNode }) {
  const { pathname } = useLocation();
  return (
    <PageBoundary route={pathname}>
      <Suspense fallback={<LoadingState />}>{children}</Suspense>
    </PageBoundary>
  );
}
export function App() {
  return (
    <SourceProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Dashboard />} />
          <Route path="documents" element={<Documents />} />
          <Route
            path="documents/:identity"
            element={
              <Deferred>
                <DocumentDetail />
              </Deferred>
            }
          />
          <Route
            path="evidence"
            element={
              <Deferred>
                <EvidenceExplorer />
              </Deferred>
            }
          />
          <Route
            path="triage"
            element={
              <Deferred>
                <Triage />
              </Deferred>
            }
          />
          <Route
            path="runs"
            element={
              <Deferred>
                <Runs />
              </Deferred>
            }
          />
          <Route
            path="s50"
            element={
              <Deferred>
                <S50Results />
              </Deferred>
            }
          />
          <Route
            path="experiments"
            element={
              <Deferred>
                <S51Experiments />
              </Deferred>
            }
          />
          <Route
            path="briefing"
            element={
              <Deferred>
                <Briefing />
              </Deferred>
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
