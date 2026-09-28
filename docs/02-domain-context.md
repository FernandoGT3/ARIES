# Contexto de domínio

Base acadêmica: S1, pp.2–5. Definições introdutórias complementadas por V1/V2; referências em [references.md](references.md). As regras de representação abaixo operacionalizam o domínio e são propostas desta consolidação, salvo obrigações explícitas em S2.

## AMR e One Health

**Antimicrobial resistance (AMR), resistência antimicrobiana**, ocorre quando microrganismos deixam de responder aos medicamentos antimicrobianos. O conceito abrange resistência em bactérias, vírus, fungos e parasitas; resistência a antibióticos é um subconjunto. A resistência é característica do microrganismo em relação a um agente/condição, não uma propriedade de “o paciente ter ficado resistente”. Fonte de apoio: [OMS — AMR](https://www.who.int/en/news-room/fact-sheets/detail/antimicrobial-resistance).

**One Health / Saúde Única** conecta saúde humana, animal e dos ecossistemas. Para a representação computacional, documento humano, amostra animal e achado ambiental devem conservar seus contextos; não implicam automaticamente transmissão entre setores. Fonte de apoio: [OMS — One Health](https://www.who.int/health-topics/one-health).

## Vigilância em fontes abertas

Vigilância baseada em eventos (Event-Based Surveillance, EBS) organiza sinais provenientes de relatos e outras informações sobre eventos potencialmente relevantes. Vigilância baseada em indicadores (Indicator-Based Surveillance, IBS) acompanha dados estruturados e indicadores em sistemas definidos. O TCC se aproxima de EBS com fontes abertas; não cria, por si, uma série de incidência populacional.

**Epidemiological intelligence** é a análise contextual de informação para identificar e avaliar ameaças à saúde. No projeto, a expressão designa apoio à triagem e análise humana, sem conferir autoridade sanitária ao sistema. O uso de OSINT indica informação de acesso aberto, sujeito às condições de uso e à qualidade de cada fonte.

Notícias podem revelar sinais oportunos, mas contêm versões, duplicação, rumores e simplificações. Artigos podem descrever eventos antigos, estudos experimentais ou revisões; a data de publicação não é necessariamente a data do evento. Boletins oficiais têm finalidade e cobertura próprias. Nenhuma dessas classes deve receber certeza automática.

## Entidades e representação

“Confirmada” nesta tabela significa mencionada como conceito relevante no TCC, não ontologia aprovada nem anotação implementada.

| Grupo | Entidades/atributos | Evidência / status |
|---|---|---|
| Agente biológico | Patógeno, microrganismo, bactéria, agente etiológico | S1, pp.2–5,7. Bactéria é um tipo de microrganismo; granularidade taxonômica TBD. |
| Resistência | Antimicrobiano/antibiótico, mecanismo de resistência, resistência relatada | S1, pp.3,7. Relações e vocabulário controlado TBD. |
| Clínica/epidemiologia | Doença, tipo de evento/surto | S1, pp.4–7. Menção a evento não significa confirmação. |
| Espaço/tempo | Localização, data, espécies afetadas | S1, pp.3–5,7. País/região são detalhamento conceitual proposto. |
| Procedência | Fonte, documento e trecho | S1, pp.7,11; obrigatório por S2. |
| Dimensões One Health | Humano, animal, ambiente | S1, pp.2,9–11; hospedeiro, reservatório e veículo são papéis propostos. |
| Extensões a validar | Gene de resistência, classe antimicrobiana, alimento, hospitalização, mortalidade, número de casos | S2/S4; candidatos ao schema, não campos já aprovados no TCC. |

## Distinções que a análise deve preservar

- Gene detectado, mecanismo inferido, fenótipo resistente e infecção clínica são tipos de afirmação diferentes.
- Local da instituição/autoria não é necessariamente local do evento.
- Identificação de patógeno, exposição, colonização, infecção e transmissão não são equivalentes.
- Ausência de menção não prova ausência de resistência, óbitos ou casos.
- A data do documento, da coleta, do processamento e do evento deve ser separada.
- Contagem precisa de unidade, população, intervalo e qualificadores; “pelo menos”, “suspeitos” e “confirmados” alteram o significado.
- Uma fonte replicada por vários sites não constitui várias confirmações independentes.

Essas são regras de representação para evitar extrapolação; critérios clínicos ou laboratoriais específicos exigem validação especializada e não estão definidos aqui.

## Evidência, confiança e prioridade

Proposta: armazenar separadamente tipo editorial da fonte, status de revisão científica, afirmação original, suporte textual, incerteza da extração, confirmação epidemiológica documentada e decisão do revisor. Não condensar todos esses eixos em um único score.

S4 sugere estágios de eventos e distinção entre reservatório, ambiente e veículo. O ciclo `detectado → confirmado → expandido → controlado → encerrado` permanece **Proposed**, não uma máquina de estados oficial ou universal. A ontologia final deve permitir conflitos, desconhecidos e atualizações sem apagar história. Ver OQ-008 e OQ-010.

Um sinal pode merecer revisão rápida mesmo com evidência inicial. Prioridade não equivale a confiança; validação humana não deve ocultar a incerteza original.
