import { ShieldAlert } from "lucide-react";
import { EmptyState, ErrorState, Panel } from "../components/ui";
import { QueryError } from "../services/api";

/** Indisponibilidade distinta de falha: não configurado, bloqueado ou erro. */
export function S51Failure({
  error,
  retry,
  subject,
}: {
  error: Error;
  retry: () => void;
  subject: string;
}) {
  const code = error instanceof QueryError ? error.code : null;
  if (code === "HTTP_503")
    return (
      <Panel title="Condição não configurada">
        <EmptyState title={`Indisponível neste servidor: ${subject}`}>
          O servidor local não recebeu os pacotes privados necessários. Nenhum
          resultado é exibido e nada é processado pela interface. O operador
          configura os pacotes ao iniciar o servidor.
        </EmptyState>
      </Panel>
    );
  if (code === "HTTP_409")
    return (
      <div className="error-state" role="alert">
        <ShieldAlert aria-hidden="true" />
        <h2>Consulta bloqueada pelo contrato</h2>
        <p>
          A reabertura canônica do corpus ou da condição falhou (direitos,
          integridade, identidade ou software). Nenhum conteúdo foi liberado.
        </p>
        <button className="button" onClick={retry}>
          Consultar novamente
        </button>
      </div>
    );
  return <ErrorState error={error} retry={retry} />;
}
