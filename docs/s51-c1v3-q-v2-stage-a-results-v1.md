# S51-B C1-v3 — Q-v2 estágio A: inventário selado (v1)

**Status: SELADO em 14/11/2026. Referência automatizada exploratória, não gold.**

O inventário cobre os 13 documentos de P13 e foi selado antes de qualquer saída da
C1-v3, conforme o [pré-registro E1](s51-c1v3-preregistration-e1-v1.md#9-q-v2) e o
[protocolo Q-v2](s51-c1v3-q-v2-protocol-v1.md).

Os pacotes, as saídas brutas e o inventário são privados, guardados fora do
repositório. Este registro traz só contagens e hashes, sem texto dos documentos.

## 1. Execução

| Lote | Documentos | Avaliador (`evaluator.model`) | Resultado |
| --- | --- | --- | --- |
| A-1 | 5 | `claude-sonnet-5-5` | Válido na 1ª tentativa |
| A-2 | 4 | `claude-opus-5-5` | Válido na 1ª tentativa |
| A-3 | 4 | `claude-opus-5-5` | Válido na 1ª tentativa |

Todas as saídas passaram pelo validador canônico. Nenhuma segunda tentativa foi usada e
nada foi corrigido à mão.

**Interrupções registradas** (nenhuma produziu saída nem consumiu tentativa):

- Uma sessão A-2 foi parada pelo operador antes de gravar, por erro de transcrição do
  `package_sha256` no lançamento.
- Duas sessões A-1 (`claude-opus-5-5`) tiveram a resposta interrompida por um
  classificador de segurança da plataforma durante a geração da gravação. A plataforma
  não informou motivo nem código. **A causa não foi confirmada**, e nenhuma tentativa
  foi feita para isolá-la.
- Por decisão do responsável, A-1 foi reavaliado em sessão independente nova com outro
  modelo. O lançamento, o pacote, as instruções e o protocolo foram os mesmos, sem
  nenhuma alteração.

## 2. Integridade

| Artefato | SHA-256 |
| --- | --- |
| Protocolo Q-v2 | `5527d212f31b89c490877235f505f22d1dbf87b48cf23d9314edc1a96885c14a` |
| Instruções Q-v2 | `4189acf09d65857ba8bbf4604b9b3abd118f54ad6b59be20fde88b2d2e0e90a8` |
| Manifesto do estágio A | `8160ae873eaa6adf87467accc9651b1e74232c7adac3d431499cc4b7dff8c34e` |
| Selo (`seal.json`) | `442e86787ebb7635892ac7ee41bd20386b3373cf2e6f65c4626ac855430c34fd` |
| Inventário (`inventory.json`) | `d136c7ffe836de8850397a3671ce2a31f6e4744d234816efc142dc6027d88797` |
| Inventário (fingerprint canônico) | `767e805c082627596a23b9f2c33461de6dc901c41c671b98466e5d10830d5835` |
| Saída A-1 | `cbd2b07acf6e57a9c76b3ece55a8af72d091c99ce27ad181e865a5024f3add53` |
| Saída A-2 | `c8f2aedab38da7f4ae43102a23b7e719c6368cea4c1b5dc6083c4bda9d19a33f` |
| Saída A-3 | `9e36d91ea5c77a3be858daf74e26cc5ae16e659e08d5cfb0e476af5e2d239889` |

O inventário é rederivado do selo a cada uso e precisa conferir com o arquivo gravado.

## 3. Resultados descritivos

| Medida | Total |
| --- | --- |
| Itens | 205 |
| Centrais (I_c) | 95 |
| Secundários | 110 |
| `FORA_DO_CONTRATO` | 88, sendo 30 centrais |
| C\*: centrais representáveis no contrato e citáveis | 58 |
| I_nr: centrais fora da cobertura mensurável | 37 (30 por categoria fora do contrato, 7 sem ocorrência única) |
| Itens não citáveis, sem ocorrência única no campo | 20 |
| Unidades essenciais para sumarização | 69 |
| Confiança por documento | 4 `high`, 9 `medium` |
| Incertezas declaradas | 27 |

Itens centrais por categoria do contrato:

| Categoria | Itens centrais |
| --- | --- |
| `resistance` | 26 |
| `antimicrobial` | 14 |
| `one_health` | 12 |
| `location` | 6 |
| `microorganism` | 6 |
| `date` | 1 |

**Leitura do teto:** C\* tem 58 dos 95 itens centrais. A cobertura contratual da C1-v3
poderá alcançar, no máximo, cerca de 61% da informação central inventariada. O resto
está fora das categorias atuais ou não tem ocorrência única, que são limites do
contrato e não da extração.

## 4. Limitações

- **Referência:** exploratória e automatizada. Não é gold e não mede acurácia.
- **Avaliadores:** um único avaliador por documento, sem segunda leitura. A
  centralidade reflete o julgamento desse avaliador.
- **Modelos mistos:** Sonnet nos 5 documentos de A-1 e Opus nos 8 de A-2 e A-3. A
  diferença pode afetar a granularidade e a centralidade dos itens. As análises devem
  identificar o avaliador por documento e ser estratificadas.
- **Isolamento:** é por instrução e conteúdo neutro, não técnico.
- **Escopo:** o E23 é conjunto de desenvolvimento; nada aqui se generaliza.
- **Uso do inventário:** só na avaliação posterior (B1, B2 e revelação). Nunca para
  ajustar prompts H1/H3 nem os validadores V1/V2.
