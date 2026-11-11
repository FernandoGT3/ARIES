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
      <PageHeader eyebrow="PLATAFORMA ARIES" title={title}>
        {description}
      </PageHeader>
      <Panel title="Fora do escopo atual da interface">
        <Badge>Não disponível nesta interface</Badge>
        <EmptyState title="Este espaço ainda não está disponível">
          Nenhum dado é exibido aqui para não sugerir resultados que a interface
          não recebe. Para consultar o que existe, use a consulta documental ou
          os lotes persistidos.
        </EmptyState>
        <div className="evidence-actions">
          <Link className="text-link" to="/documents">
            Documentos da consulta documental →
          </Link>
          <Link className="text-link" to="/s50">
            Lotes e revisão (S50) →
          </Link>
        </div>
      </Panel>
    </>
  );
}
export function Settings() {
  return (
    <>
      <PageHeader eyebrow="PLATAFORMA ARIES" title="Configurações">
        Informações da aplicação local. Nada aqui altera serviços, contratos ou
        dados; a interface não oferece configuração operacional.
      </PageHeader>
      <Panel
        title="Contratos consultados"
        description="Cada área usa o seu contrato; contagens e identidades não se misturam."
      >
        <dl className="provenance">
          <dt>Consulta documental</dt>
          <dd>
            Origens S35 e S37 pelo serviço S38, somente leitura (
            <code className="inline-code">functional-demo-integration-v1</code>)
          </dd>
          <dt>Lotes persistidos</dt>
          <dd>
            Resultados S50-A reabertos pelos validadores de origem, somente
            leitura (<code className="inline-code">s50-a-presentation-v1</code>)
          </dd>
          <dt>Experimentos</dt>
          <dd>
            Corpus E23 e condição C0 reabertos pelos validadores S51, somente
            leitura (
            <code className="inline-code">s51-experiment-presentation-v1</code>
            ); C1 indisponível sem resultados e direitos próprios
          </dd>
          <dt>Revisão consultiva</dt>
          <dd>
            Feedback S50-B por proxy local opcional; quando desabilitado, a
            revisão aparece como indisponível
          </dd>
        </dl>
      </Panel>
      <Panel title="Ambiente e limites">
        <dl className="provenance">
          <dt>Acesso</dt>
          <dd>Somente pelo endereço local; consultas /api apenas GET</dd>
          <dt>Cache</dt>
          <dd>
            Somente memória; descartado ao trocar a origem ou quando uma
            revalidação falha
          </dd>
          <dt>Autenticação</dt>
          <dd>
            Token local do operador apenas para o feedback S50-B, mantido em
            memória; não há login institucional
          </dd>
          <dt>Persistência no navegador</dt>
          <dd>Nenhuma (sem localStorage, sessionStorage ou cookies)</dd>
          <dt>Ciência</dt>
          <dd>
            Sem avaliação científica nem autorização de alertas; feedback é
            consultivo
          </dd>
          <dt>Distribuição em produção</dt>
          <dd>Fora do escopo do protótipo acadêmico</dd>
        </dl>
      </Panel>
    </>
  );
}
