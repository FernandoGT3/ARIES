import { useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  ChevronRight,
  FileText,
  FlaskConical,
  Layers3,
  LayoutDashboard,
  Menu,
  Settings2,
  ShieldCheck,
  SearchCheck,
  X,
} from "lucide-react";
import { kindNames, useSource } from "./context";
import { kindSchema } from "../services/contracts";
import { Badge, LoadingState } from "../components/ui";

const navigation = [
  ["/", "Visão geral", LayoutDashboard],
  ["/documents", "Documentos", FileText],
  ["/evidence", "Evidências", BookOpen],
  ["/triage", "Triagem", Layers3],
  ["/runs", "Execuções", Activity],
  ["/s50", "Resultados de lotes", SearchCheck],
  ["/experiments", "Experimentos", FlaskConical],
  ["/settings", "Configurações", Settings2],
] as const;
function Navigation({ close }: { close?: () => void }) {
  return (
    <>
      <div className="brand">
        <div className="brand-mark">
          A<span />
        </div>
        <div>
          <strong>ARIES</strong>
          <small>Inteligência para Saúde Única</small>
        </div>
      </div>
      <p className="nav-caption">EXPLORAR</p>
      <nav className="primary-navigation" aria-label="Navegação principal">
        {navigation.map(([path, name, Icon]) => (
          <NavLink end={path === "/"} onClick={close} key={path} to={path}>
            <Icon size={19} />
            <span>{name}</span>
            <ChevronRight className="nav-chevron" size={14} />
          </NavLink>
        ))}
      </nav>
      <div className="sidebar-footer">
        <ShieldCheck size={20} />
        <strong>Pesquisa com rastreabilidade</strong>
        <p>Fontes, resultados e evidências em uma consulta integrada.</p>
        <span>Ambiente local · S41-UI</span>
      </div>
    </>
  );
}
export function Layout() {
  const { kind, change, changing } = useSource();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const main = useRef<HTMLElement>(null);
  const current =
    navigation.find(([path]) =>
      path === "/"
        ? location.pathname === "/"
        : location.pathname.startsWith(path),
    )?.[1] ?? "Página";
  useEffect(() => {
    document.title = `${current} · ARIES`;
    main.current?.focus();
    window.scrollTo?.(0, 0);
  }, [location.pathname, current]);
  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Ir para o conteúdo
      </a>
      <aside className="sidebar">
        <Navigation />
      </aside>
      <div className="workspace">
        <header className="topbar">
          <Dialog.Root open={open} onOpenChange={setOpen}>
            <Dialog.Trigger asChild>
              <button
                className="icon-button mobile-menu"
                aria-label="Abrir navegação"
              >
                <Menu />
              </button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="sheet-overlay" />
              <Dialog.Content className="mobile-sheet">
                <Dialog.Title className="sr-only">Navegação ARIES</Dialog.Title>
                <Dialog.Description className="sr-only">
                  Páginas da aplicação local
                </Dialog.Description>
                <Dialog.Close
                  className="icon-button sheet-close"
                  aria-label="Fechar navegação"
                >
                  <X />
                </Dialog.Close>
                <Navigation close={() => setOpen(false)} />
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
          <div className="breadcrumb" aria-label="Caminho">
            Workspace <ChevronRight size={14} />
            <span>{current}</span>
          </div>
          <div className="topbar-right">
            <span className="local-status">
              <i />
              Consulta local
            </span>
            <a
              href="https://www.unifesp.br"
              target="_blank"
              rel="noopener noreferrer"
              className="institution"
            >
              UNIFESP <ArrowUpRight size={13} />
            </a>
          </div>
        </header>
        <main ref={main} tabIndex={-1} id="main-content">
          {!location.pathname.startsWith("/s50") && (
            <div className="source-bar">
              <Badge tone="teal">Somente leitura</Badge>
              <label htmlFor="source-kind">Origem dos resultados</label>
              <select
                id="source-kind"
                value={kind}
                onChange={(e) => change(kindSchema.parse(e.target.value))}
              >
                {Object.entries(kindNames).map(([value, name]) => (
                  <option key={value} value={value}>
                    {name}
                  </option>
                ))}
              </select>
            </div>
          )}
          <div key={kind}>{changing ? <LoadingState /> : <Outlet />}</div>
          <footer className="page-footer">
            <span>ARIES / Antimicrobial Resistance Intelligence</span>
            <span>Resultados experimentais · Sem validação científica</span>
          </footer>
        </main>
      </div>
    </div>
  );
}
