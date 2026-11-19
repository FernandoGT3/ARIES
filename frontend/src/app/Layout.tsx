import { useEffect, useId, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import * as Dialog from "@radix-ui/react-dialog";
import {
  Activity,
  ArrowUpRight,
  BookOpen,
  ChevronRight,
  FileText,
  FlaskConical,
  Newspaper,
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

type Entry = readonly [path: string, name: string, icon: typeof Menu];
interface Group {
  id: "documental" | "persisted" | "platform";
  label: string;
  /** Contrato que alimenta as páginas do grupo; ausente quando não há consulta. */
  contract?: string;
  items: readonly Entry[];
}
/** Áreas com contratos distintos: S38 (S35/S37) e S50 nunca se misturam. */
export const navigationGroups: readonly Group[] = [
  {
    id: "documental",
    label: "Consulta documental",
    contract: "S35/S37",
    items: [
      ["/", "Visão geral", LayoutDashboard],
      ["/documents", "Documentos", FileText],
      ["/evidence", "Evidências", BookOpen],
      ["/triage", "Triagem", Layers3],
      ["/runs", "Execuções", Activity],
    ],
  },
  {
    id: "persisted",
    label: "Resultados persistidos",
    contract: "S50",
    items: [["/s50", "Lotes e revisão", SearchCheck]],
  },
  {
    id: "platform",
    label: "Plataforma",
    items: [
      ["/briefing", "Briefing", Newspaper],
      ["/experiments", "Experimentos", FlaskConical],
      ["/settings", "Configurações", Settings2],
    ],
  },
];

const matches = (path: string, pathname: string) =>
  path === "/"
    ? pathname === "/"
    : pathname === path || pathname.startsWith(`${path}/`);

/** Localização real: área, página e, no detalhe histórico, o documento. */
export function locate(pathname: string) {
  for (const group of navigationGroups)
    for (const [path, name] of group.items)
      if (matches(path, pathname)) {
        const rest =
          path === "/documents" && pathname.startsWith("/documents/")
            ? pathname.slice("/documents/".length)
            : "";
        let documentId: string | null = null;
        if (rest)
          try {
            documentId = decodeURIComponent(rest);
          } catch {
            documentId = rest;
          }
        return { group, path, page: name, documentId };
      }
  return null;
}

function Navigation({ close }: { close?: () => void }) {
  const prefix = useId();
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
      <nav className="primary-navigation" aria-label="Navegação principal">
        {navigationGroups.map((group) => (
          <div
            key={group.id}
            className="nav-group"
            role="group"
            aria-labelledby={`${prefix}-${group.id}`}
          >
            <p className="nav-caption" id={`${prefix}-${group.id}`}>
              <span>{group.label}</span>
              {group.contract && (
                <span className="nav-contract">{group.contract}</span>
              )}
            </p>
            {group.items.map(([path, name, Icon]) => (
              <NavLink end={path === "/"} onClick={close} key={path} to={path}>
                <Icon size={19} aria-hidden="true" />
                <span>{name}</span>
                <ChevronRight
                  className="nav-chevron"
                  size={14}
                  aria-hidden="true"
                />
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-footer">
        <ShieldCheck size={20} aria-hidden="true" />
        <strong>Pesquisa com rastreabilidade</strong>
        <p>
          Resultados experimentais com fontes, evidências e limitações à vista.
        </p>
        <span>Protótipo acadêmico · TCC II · uso local</span>
      </div>
    </>
  );
}

export function Layout() {
  const { kind, change, changing } = useSource();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const main = useRef<HTMLElement>(null);
  const here = locate(location.pathname);
  const documental = here?.group.id === "documental";
  const pageName = here?.page ?? "Página não encontrada";
  useEffect(() => {
    document.title = here?.documentId
      ? `${here.documentId} · Documento · ARIES`
      : `${pageName} · ARIES`;
    main.current?.focus();
    window.scrollTo?.(0, 0);
  }, [location.pathname, pageName, here?.documentId]);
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
          <nav className="breadcrumb" aria-label="Localização">
            <ol>
              {here && (
                <li className="crumb-area">
                  {here.group.label}
                  {here.group.contract && (
                    <span className="crumb-contract">
                      {" "}
                      · {here.group.contract}
                    </span>
                  )}
                </li>
              )}
              {here?.documentId ? (
                <>
                  <li>
                    <Link to={here.path}>{here.page}</Link>
                  </li>
                  <li aria-current="page" className="crumb-current identifier">
                    {here.documentId}
                  </li>
                </>
              ) : (
                <li aria-current="page" className="crumb-current">
                  {pageName}
                </li>
              )}
            </ol>
          </nav>
          <div className="topbar-right">
            <span className="local-status">
              <i aria-hidden="true" />
              Ambiente local
            </span>
            <a
              href="https://www.unifesp.br"
              target="_blank"
              rel="noopener noreferrer"
              className="institution"
            >
              UNIFESP <ArrowUpRight size={13} aria-hidden="true" />
            </a>
          </div>
        </header>
        <main ref={main} tabIndex={-1} id="main-content">
          {documental && (
            <div className="source-bar">
              <Badge tone="teal">Somente leitura</Badge>
              <div className="source-control">
                <label htmlFor="source-kind">Origem dos resultados</label>
                <select
                  id="source-kind"
                  aria-describedby="source-kind-help"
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
              <p id="source-kind-help" className="source-help">
                Vale para as páginas da consulta documental. Os lotes S50 têm
                origem própria em{" "}
                <Link to="/s50" className="text-link">
                  Lotes e revisão
                </Link>
                .
              </p>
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
