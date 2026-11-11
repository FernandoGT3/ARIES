import type { ReactNode } from "react";
import {
  AlertCircle,
  ArrowUpRight,
  CircleCheck,
  CircleMinus,
  CircleX,
  Database,
  Info,
  LoaderCircle,
  TriangleAlert,
} from "lucide-react";
import { Link } from "react-router-dom";
import { QueryError } from "../services/api";
import type { Semantic, Tone } from "../services/s50-presentation";

const toneIcon: Record<Tone, typeof Info> = {
  positive: CircleCheck,
  neutral: CircleMinus,
  attention: TriangleAlert,
  error: CircleX,
  info: Info,
};
/**
 * Estado semântico: ícone e cor apenas reforçam o texto. O código original
 * fica visível somente quando `showCode` é pedido (detalhes técnicos).
 */
export function StatusPill({
  value,
  showCode = false,
  compact = false,
}: {
  value: Pick<Semantic, "label" | "tone" | "code" | "short">;
  showCode?: boolean;
  compact?: boolean;
}) {
  const Icon = toneIcon[value.tone];
  return (
    <span className={`status-pill status-${value.tone}`}>
      <Icon size={14} aria-hidden="true" />
      <span>{compact ? (value.short ?? value.label) : value.label}</span>
      {showCode && value.code && <code>{value.code}</code>}
    </span>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: ReactNode;
  tone?: "neutral" | "teal" | "warning" | "error";
}) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}
export function PageHeader({
  eyebrow,
  title,
  children,
  action,
}: {
  eyebrow: string;
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <p className="eyebrow">{eyebrow}</p>
        <h1 tabIndex={-1}>{title}</h1>
        <p className="subtitle">{children}</p>
      </div>
      {action}
    </div>
  );
}
export function Panel({
  title,
  description,
  children,
  className = "",
}: {
  title: string;
  description?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="section-heading">
        <h2>{title}</h2>
        {description && <p>{description}</p>}
      </div>
      {children}
    </section>
  );
}
export function EmptyState({
  title = "Nenhum documento disponível",
  children,
}: {
  title?: string;
  children?: ReactNode;
}) {
  return (
    <div className="empty-state">
      <Database size={28} />
      <h2>{title}</h2>
      <p>
        {children ??
          "Esta consulta não contém documentos. Nenhuma análise é executada pela interface."}
      </p>
    </div>
  );
}
export function LoadingState() {
  return (
    <div className="loading-state" role="status">
      <LoaderCircle className="spin" />
      <p>Verificando a origem e consultando resultados…</p>
      <div className="skeleton" />
      <div className="skeleton" />
    </div>
  );
}
export function ErrorState({
  error,
  retry,
}: {
  error: Error;
  retry: () => void;
}) {
  return (
    <div className="error-state" role="alert">
      <AlertCircle />
      <h2>Consulta indisponível</h2>
      <p>
        {error instanceof QueryError
          ? error.message
          : "Não foi possível validar a consulta."}
      </p>
      <p className="metadata">
        Nenhum snapshot anterior foi usado como alternativa.
      </p>
      <button className="button" onClick={retry}>
        Consultar novamente
      </button>
    </div>
  );
}
export function StatCard({
  label,
  value,
  note,
  icon,
}: {
  label: string;
  value: number | undefined;
  note: string;
  icon: ReactNode;
}) {
  return (
    <div className="stat-card">
      <div className="stat-top">
        <span>{label}</span>
        {icon}
      </div>
      <strong>
        {value === undefined ? "—" : value.toLocaleString("pt-BR")}
      </strong>
      <p>{value === undefined ? "Dado indisponível" : note}</p>
    </div>
  );
}
export function DocumentLink({
  identity,
  children,
  stage,
}: {
  identity: string;
  stage?:
    | "preparation"
    | "classification"
    | "extraction"
    | "summarization"
    | "prioritization";
  children: ReactNode;
}) {
  return (
    <Link
      className="document-link"
      to={`/documents/${encodeURIComponent(identity)}${stage ? `#stage-${stage}` : ""}`}
    >
      {children}
      <ArrowUpRight size={16} aria-hidden="true" />
    </Link>
  );
}
export const labelText = (decision: string | null, label: string | null) =>
  decision === "abstained"
    ? "Abstenção"
    : label === "relevant"
      ? "Relevante"
      : label === "irrelevant"
        ? "Irrelevante"
        : "Indisponível";
export const stageText: Record<string, string> = {
  preparation: "Preparação",
  classification: "Classificação",
  extraction: "Extração",
  summarization: "Sumarização",
  prioritization: "Priorização",
  SUCCEEDED: "Concluída",
  FAILED: "Falhou",
  SKIPPED: "Não executada",
};

const stateLabels: Record<string, string> = {
  SUPPORTED_EXTRACTION: "Menções ou eventos suportados",
  NO_SUPPORTED_EXTRACTION: "Sem menção ou evento suportado",
  SUMMARIZED: "Resumo extrativo gerado",
};
export const stateLabel = (code: string) => stateLabels[code];
/** Estado S38 de uma etapa: rótulo legível e código original. */
export function StateValue({ code }: { code: string | null }) {
  if (code === null) return <>Indisponível</>;
  return (
    <>
      {stateLabels[code] ?? "Estado não traduzido"}{" "}
      <code className="inline-code">{code}</code>
    </>
  );
}
