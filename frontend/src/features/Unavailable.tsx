import { Link } from "react-router-dom";
import { Badge, EmptyState, PageHeader, Panel } from "../components/ui";
export function Unavailable({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <>
      <PageHeader eyebrow="WORKSPACE ARIES" title={title}>
        {description}
      </PageHeader>
      <Panel title="Evolução incremental">
        <Badge>Não iniciado nesta interface</Badge>
        <EmptyState title="Este espaço ainda não está disponível">
          O S39-UI estabelece a consulta de documentos e suas evidências. As
          próximas funcionalidades dependem de incrementos específicos.
        </EmptyState>
        <Link className="text-link" to="/documents">
          Explorar documentos disponíveis →
        </Link>
      </Panel>
    </>
  );
}
export function Settings() {
  return (
    <>
      <PageHeader eyebrow="INFORMAÇÕES DA APLICAÇÃO" title="Configurações">
        Estado explícito da fundação local. Nenhuma alteração operacional pela
        interface.
      </PageHeader>
      <Panel title="Ambiente e limites">
        <dl className="provenance">
          <dt>Interface</dt>
          <dd>S39-UI · fundação v1</dd>
          <dt>Contrato de apresentação</dt>
          <dd>functional-demo-integration-v1</dd>
          <dt>Acesso</dt>
          <dd>Consultas somente leitura via /api</dd>
          <dt>Cache</dt>
          <dd>Somente memória; descartado na mudança de origem</dd>
          <dt>Autenticação institucional</dt>
          <dd>Não implementada</dd>
          <dt>Distribuição em produção</dt>
          <dd>Pendente de decisão e implementação</dd>
          <dt>Ciência</dt>
          <dd>
            Sem avaliação científica, anotação humana ou autorização de alertas
          </dd>
        </dl>
      </Panel>
    </>
  );
}
