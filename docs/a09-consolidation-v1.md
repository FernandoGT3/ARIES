# A09 — consolidação P1/P2/P3 como evidência técnica

**Marco: primeiro ciclo funcional completo da A09 consultiva, 16/11/2026.** Este
documento resume o que foi implementado e verificado nas etapas P1, P2 e P3. A
evidência é de engenharia e avaliação técnica. **Não é validação científica com
pesquisadores**, não estima risco epidemiológico e não autoriza alertas. FR-007;
P8-01 parcial; OQ-009 aberta.

## 1. O que existe

| Etapa | Entrega | Documento |
| --- | --- | --- |
| P1 | Contrato `a09-consultative-assessment-v1` e política determinística `a09-consultative-routing/a09-p1-v1` | [P1](a09-p1-consultative-contract-v1.md) |
| P2 | Avaliações derivadas de C0 e C1-v2 selados, persistência privada, reabertura e rederivação | [P2](a09-p2-derived-assessments-v1.md) |
| P3 | Fila consultiva no portal, com direitos correntes a cada consulta e navegação ao detalhe S51 | [P3](a09-p3-consultative-queue-v1.md) |

## 2. Evidência técnica obtida

- **Determinismo e integridade.** As mesmas entradas e a mesma versão da política
  produzem a mesma identidade lógica. A saída real P2 (`1bdbe092…`) reabre e se
  rederiva das fontes canônicas. Adulterações, duplicações e score forjado são
  recusados.
- **Preservação.** E23, C0, C1-v2, C1-v3, S34 e assinaturas dos produtores ficaram
  intactos em todas as etapas. Os 209 arquivos da saída P2 e das fontes ficaram byte
  a byte iguais antes e depois das verificações.
- **Execução real offline (E23).** 46 avaliações documento–condição para 23
  documentos:
  - C0: 11 `S34_COMPATIBLE`, 7 `NOT_RELEVANT`, 5 `ABSTAINED`;
  - C1-v2: 9 `NOT_RELEVANT`, 7 `PROCESSING_ERROR`, 6 `INCOMPLETE`, 1
    `NEEDS_HUMAN_REVIEW`.

  Todos os 34 vínculos de evidência foram resolvidos no detalhe S51 real.
- **Testes.** Suíte Python integral com 3.267 aprovados, 5 ignorados e 0 falhas
  (`pytest_exit=0`); frontend com 342 testes (`vitest_exit=0`).
- **Interface.** Inspeção real em desktop e mobile: teclado, foco visível, contraste
  medido (mínimo 5,54:1) e reorganização em cartões. Leitor de tela `NOT_PERFORMED`.

## 3. O que a evidência não demonstra

- **Nenhuma superioridade da ordem de revisão.** Os resultados comprovam o
  funcionamento técnico, não que a ordem de revisão da A09 seja cientificamente
  melhor que outra política. Os 11 documentos elegíveis de C0 receberam o mesmo score
  ordinal 1, porque C0 não tem eventos candidatos e toda relevância C0 vem de menção
  de resistência. Logo, dentro de C0 a fila S34 não discrimina entre esses
  documentos: a ordem é o desempate por `prepared_id`.
- **Nenhuma priorização numérica de resultados generativos.** C1-v2 permanece sem
  score, por falta de política numérica validada.
- **Nenhuma validade dos encaminhamentos.** Não há gold, revisão humana registrada
  nem métricas de utilidade, carga de revisão ou acurácia. Encaminhamentos diferentes
  do mesmo documento em C0 e C1-v2 não indicam qual está correto.

Essa é uma limitação experimental a documentar. Não é uma deficiência a corrigir com
pesos arbitrários. Investigá-la exige avaliação humana com pesquisadores, sob
protocolo, direitos e governança próprios.

## 4. Pendências complementares (fora do marco)

| Pendência | Natureza |
| --- | --- |
| Avaliação manual com Orca | Acessibilidade; supervisionada pelo usuário |
| Integração autenticada com S50-B | Revisão humana registrada ligada a `record_id` e manifesto |
| Rótulo compacto "S34" na fila | Interpretabilidade; melhoria de texto |
| Teste S49 com porta fixa `127.0.0.1:8080` | Dívida técnica; falha quando um túnel LIVE ocupa a porta |

## 5. A09-P4

Só depois que a C1-v3 estiver encerrada, formalmente selada, canonicamente reabrível
e autorizada para avaliação derivada. Exigirá nova derivação P2 versionada, manifesto
próprio e inclusão da condição na API e no frontend. A C1-v3 permanece experimento
independente.
