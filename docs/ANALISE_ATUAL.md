# Análise do SAV no início deste trabalho

Registro do que o repositório já fazia antes da rodada que incorpora o
mapeamento do módulo de viagens do SAGU e as regras federais de diárias.
A leitura cobre o código em `main` (commit `070935c`).

O sistema se chama SAV — Sistema de Autorização de Viagens — e foi pensado
para a Embrapa Mandioca e Fruticultura (CNPMF), em Cruz das Almas-BA, como
substituto do módulo de viagens do SAGU e, no limite, do SDP oficial.

## Stack que realmente roda

O `README.md` ainda descreve um desenho anterior (TypeScript, Ant Design,
Zustand, frontend em `frontend/`). O código que executa é outro:

| Camada | O que está no repositório |
|---|---|
| API | Django 5 + Django REST Framework, JWT (SimpleJWT, 8 h / 24 h) |
| Interface | React 19 + Vite, JavaScript (sem TypeScript), CSS próprio em `sav-frontend/` |
| Banco | PostgreSQL no Docker e em produção; SQLite se `DB_ENGINE=sqlite3` |
| Filas | Celery + Redis, com tarefa diária de prestação de contas pendente |
| PDF | ReportLab, prestação de contas no formato usado para subir no SEI |
| Planilha | `openpyxl` já estava nas dependências, sem uso até esta rodada |
| Deploy | Dockerfile único (API + build do frontend via WhiteNoise) e `render.yaml` |

Não há os apps `allowances/`, `flights/` e `integrations/` citados no README.
Passagem, diária e referência externa moram em `travel_requests`.

## Como o código está organizado

- `backend/core` — `BaseModel` (UUID e datas), `SystemConfig` (parâmetros sem deploy) e `AuditLog` (só inserção). O helper `core/audit.py` lia `request.user.userprofile`, mas o perfil está em `user.profile`, então a trilha quase não era gravada.
- `apps/users` — `UserProfile` (papéis: solicitante, supervisor, analista, SOF, CHADM, SLT, ordenador, admin) e `Favorecido` (empregado ou colaborador, com bloqueio de CPF por prestação atrasada).
- `apps/travel_requests` — solicitação, favorecidos, projeto, atividade, patrocinador, passagem, adiantamento, empenho e processo SEI.
- `apps/fleet` — veículo, motorista, alocação com trava de agenda, requisição (SLT/CHADM) e check-list de saída e retorno.
- `apps/accountability` — prestação de contas, itens de despesa, histórico de encaminhamento e PDF.
- `apps/notifications` — e-mails (aprovação, decisão, AV pronta, mudança de status, PCV atrasada).
- `sav-frontend` — login, minhas viagens, formulário no visual do SDP, detalhe, caixas do SLT e do SOF, prestação de contas, análise do SOF e requisição de veículo.

O comando `seed_demo` cria os usuários `cassio`, `chefe`, `sof`, `sil` e `chadm` (senha `sav@2026`), favorecidos, atividades com saldo, um veículo e um motorista.

## Fluxo que a tela já percorria

1. O solicitante preenche a solicitação (rascunho) e encaminha. O status vai para **Solicitada**.
2. A caixa do SLT lista o que está solicitado. O SLT informa o processo SEI (`NNNNN.NNNNNN/AAAA-NN`), a viagem passa a **Em análise** e sai o e-mail de autorização pronta.
3. A caixa do SOF recebe o que está em análise. O SOF informa o empenho (`AAAANE000000`) e o valor, e a viagem ia direto para **Finalizada**.
4. Depois da viagem, o favorecido abre a prestação de contas, lança despesas e envia. O SOF atesta ou devolve, e pode encerrar. O encerramento marca a viagem como concluída.
5. Veículo da frota: a requisição nasce com a viagem e o SLT reserva veículo e motorista, faz o check-list e fecha com a quilometragem.

A chefia e o ordenador existiam como papéis e havia autorização eletrônica com hash SHA-256, mas o caminho da tela não passava por eles: o envio ia direto ao SLT.

Status internos e o rótulo do SAGU:

| Código | Rótulo na tela |
|---|---|
| DRAFT | Rascunho |
| SUBMITTED | Solicitada |
| UNDER_REVIEW | Em análise |
| APPROVED | Aprovada |
| REJECTED | Não atendida |
| CANCELLED | Cancelada |
| COMPLETED | Finalizada |

Não havia o status **Cancelada pelo solicitante**. O cancelamento do próprio usuário gravava o mesmo código do cancelamento administrativo.

## O que cada bloco já cobria

**Solicitação.** Número `SAV-AAAA-NNNNN`, origem, roteiro, meio de transporte (aéreo, aéreo/rodoviário, fluvial, fluvial/rodoviário, rodoviário), tipo de viagem no vocabulário do SAGU, ônus (sem custo no município, com ônus, sem ônus, projeto externo, patrocinador), justificativa abaixo de 15 dias e excepcionalidade aérea abaixo de 17 dias. Vários favorecidos, com quantidade de diárias, valor, hotel, adicionais e processo SEI próprio. Outros adiantamentos (despesa comprovada, hospedagem, deslocamento urbano, serviço, taxa de inscrição). Passagens com origem, destino e valor estimado.

**Diárias na tela.** O formulário calculava no navegador: último dia como meia diária, capital R$ 160 e interior R$ 128. A configuração do servidor ainda tinha `DAILY_RATE_NATIONAL=756,02`, usada só no cálculo antigo do serializer, sem relação com a tabela do Decreto nº 11.872/2023. Não havia adicional de deslocamento.

**Orçamento.** `ResearchActivity` guarda um saldo numérico. A escolha da atividade na tela com ônus mostra esse saldo, mas solicitar a viagem não reservava, pagar não consumia e cancelar não devolvia. `BudgetAllocation` é a classificação do favorecido (elemento, UGR, fonte, PTRES, PI, empenho), preenchida pelo SOF, e não é um envelope com movimentos.

**Frota.** Placa, modelo, ano, carga e ativo. Motorista com CNH, validade e a marca Embrapa ou SLT. Conflito de agenda de veículo e de motorista já era recusado, e viagem cancelada libera a agenda. Não havia grade diária na interface, abastecimento, custo de combustível por viagem, odômetro inicial e final na finalização, nem alerta de CNH vencida. A CNH vencida ainda podia ser alocada.

**Prestação de contas.** Saldo a devolver ou a complementar, itens com valor comprovado e aprovado, PDF, bloqueio de CPF um dia depois do prazo e aviso um dia antes. O prazo era a data de retorno mais 5 dias corridos, não 5 dias úteis. Não havia upload de comprovante nem despacho de “somente diárias”.

**Relatórios.** Não havia painel nem exportação anual em XLSX.

**Integração.** Processo SEI e nota de empenho já existiam como texto. Não havia ordem bancária, autorização de pagamento nem um lugar genérico para cota, fonte e centro de custo sem criar coluna nova. Nenhuma chamada externa ao SDP, ao SEI ou ao SIAFI.

## Testes que já existiam

A suíte de partida cobria numeração da solicitação, o fluxo de status do SAGU, favorecidos, conflito de agenda, o wizard (projeto externo, patrocinador, antecedência) e o saldo simples da prestação. Não havia teste da tabela do decreto, de dias úteis nem de reserva orçamentária.

## Onde mexer quando o mapeamento do SDP chegar

O formulário que imita o SDP está em `sav-frontend/src/components/SolicitacaoViagem.jsx`. Os rótulos de status estão em `SAGU_STATUS_LABELS`. Os parâmetros numéricos (diárias, adicional, prazos, antecedência) estão em `SystemConfig`, editáveis sem deploy. A partir desta rodada, o roteiro de aprovação e os identificadores externos também são dado, não código fixo — ver `docs/REQUISITOS.md`.
