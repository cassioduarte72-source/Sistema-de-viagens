# Requisitos do SAGU — Solicitação de Viagens e Gestão de Frotas

Documento de regras e de cobertura. A interface, as mensagens e este texto ficam em português do Brasil.

Fontes lidas em 11/12/2026: a Deliberação nº 17, de 14/12/2012 (BCA nº 1, de 07/01/2013), em PDF escaneado com OCR; a nota de valores a partir de 01/05/2025; o mapeamento do SAGU (`SAGU_viagens.md`) e o do SDP v4.21.0 (`SDP_mapeamento.md`), os dois somente leitura, unidade CNPMF.

A Embrapa **não** usa a tabela do Decreto nº 11.872/2023. O item 8 da deliberação diz que o Presidente fixa os valores. A tabela vigente é a de 01/05/2025.

## 1. Diárias, hospedagem, adiantamento e prestação (Deliberação 17/2012)

### Categorias e valores (tabela de 01/05/2025)

DF e capitais ficam na mesma faixa. Não há valor distinto para Brasília, Manaus, Rio ou São Paulo.

| Categoria | Quem é (item 1.1 e item 8) | DF e capitais | Interior |
|---|---|---|---|
| I | Diretoria Executiva, empregados e servidores de outros órgãos | R$ 160,00 fixo | R$ 128,00 fixo |
| II | Convidado (vínculo com o serviço público federal) | até R$ 640,00 | até R$ 512,00 |
| III | Colaborador especial (vínculo estadual ou municipal) | até R$ 640,00 | até R$ 512,00 |
| IV | Colaborador eventual (sem vínculo) | até R$ 640,00 | até R$ 512,00 |

Chaves no `SystemConfig`: `DAILY_RATE_I_CAPITAL`, `DAILY_RATE_I_INTERIOR`, `DAILY_RATE_II_IV_CAPITAL`, `DAILY_RATE_II_IV_INTERIOR`. O item 8.4 previa majoração de até 30% da capital sobre o interior; 160/128 é 25%, dentro desse limite, e a tabela de 2025 é a que vale.

Estagiário (item 8.3): não é linha da tabela de 2025. O ressarcimento vai até a metade da diária do empregado (R$ 80 ou R$ 64) e **não há adiantamento** (item 8.3.1). Conta contábil da restituição: 3.3.3.9.0.93.02.

Contas (itens 8.1 e 8.2): categorias da alínea “a” e convidados em 3.3.3.9.0.14.14 (diárias no país); colaboradores especial e eventual em 3.3.3.9.0.36.02.

### Meia diária

- Item 8.6: com pernoite, uma diária por dia de afastamento e metade no dia do retorno, qualquer que seja o horário. De 1º a 3 = 2,5.
- Item 8.7: sem pernoite, para município que não é limítrofe nem está na mesma região metropolitana, somente meia diária.
- Item 8.8: sem pernoite, em município limítrofe ou na mesma região metropolitana, não há diária automática. Ressarcimento com comprovante, até meia diária, por autorização de pagamento (conta 3.3.3.9.0.95.01).
- Quantidade e fator no SDP: múltiplos de 0,5, com fator sobre o valor base (`daily_factor`, padrão 1).

Item 8.10: em local sem hospedagem e alimentação adequadas, o ordenador pode autorizar até o dobro da diária do empregado, sem comprovante. Item 8.11: a critério do ordenador, despesa comprovada até o valor da diária.

### Hospedagem

Nota de 01/05/2025: o teto diário é 3 vezes a diária da categoria I — R$ 480,00 na capital e R$ 384,00 no interior. O campo é o “Vl. do Hotel” do favorecido, total do período, e não pode passar de teto diário × pernoites. O item 21, “a”, ainda limita o total da hospedagem a 3 vezes a soma das diárias do afastamento; o teto diário de 2025 é o que a tela valida.

Para as categorias II, III e IV, o item 13 diz que a diária já indeniza hospedagem, alimentação e transporte urbano. O campo de hotel continua na tela, com o mesmo teto de R$ 480/384 por noite.

### O que não é adicional de R$ 95

A deliberação não adota o adicional do art. 8º do Decreto nº 5.992/2006. O item 8.5 inclui locomoção urbana e telefonemas particulares na diária do empregado, sem comprovante. O trecho entre trabalho, residência ou hotel e o embarque é transporte não urbano (itens 21, “c”, e 21.2), pago com recibo, no valor comprovado — não numa parcela fixa.

### Adiantamento (item 9)

Até 4 vezes o valor das diárias do período (item 9.1), salvo justificativa do ordenador. Não se adianta quando a Embrapa paga hospedagem, alimentação e transporte direto ao prestador (item 9.2). Estagiário não recebe adiantamento. Veículo da Embrapa pode ter adiantamento excepcional para despesa do veículo (item 16).

### Prestação, prazos e devolução

- Item 2: bilhete aéreo com antecedência mínima de 10 dias; abaixo disso, justificativa.
- Item 4: início em sexta, sábado ou feriado, ou término em domingo, segunda ou feriado, exige justificativa.
- Item 6: vedada viagem em férias ou licença (não há integração com o RH, então isso não é barrado automaticamente); vedada com prestação vencida; vedada com 3 prestações de adiantamento ainda abertas. O envio da solicitação recusa o terceiro caso.
- Item 7.1: o ordenador não autoriza a própria viagem. Quem decide não pode ser o solicitante.
- Item 17: veículo próprio é excepcional, com seguro total (apólice no campo da viagem) e ressarcimento de combustível e pedágio em documento fiscal no nome do favorecido.
- Item 18: convidado e colaborador prestam contas dos comprovantes de transporte em até 5 dias úteis.
- Item 19: empregado, 5 dias úteis se a própria unidade custeia; 8 dias úteis se outra unidade custeia (`funded_by_other_unit`, `PCV_DEADLINE_OTHER_UNIT_DAYS`). Entre unidades centrais, vale a alínea “a”.
- Item 20: viagens em sequência — o vencimento das anteriores acompanha o prazo da última. Ainda não está automatizado.
- Item 22: fora do prazo, devolve o adiantamento corrigido pelo INPC do mês anterior (ou pró-rata), e fica impedido de nova viagem. O bloqueio do CPF está feito. A correção pelo INPC não é calculada: não há série do índice no sistema.
- Item 23: depois de apurado o valor e aprovada a prestação, a devolução por GRU é em até 5 dias úteis.
- Item 24: se a viagem não ocorre, devolve passagem e diárias em até 5 dias úteis do recebimento.

Dia útil: dia de semana, fora feriado nacional da Lei nº 662/1949 e Sexta-feira da Paixão. Lista extra em `FERIADOS_EXTRAS`.

## 2. Mapeamento do SAGU (11/12/2026)

O que o módulo de viagens do SAGU já faz, e o que o SAV precisa ter para desligá-lo.

| Função no SAGU | Como fica no SAV |
|---|---|
| Status Solicitada, Em análise, Aprovada, Não atendida, Cancelada, **Cancelada pelo solicitante**, Finalizada | Os sete rótulos. O cancelamento feito pelo solicitante grava `CANCELLED_REQUESTER`, distinto do cancelamento administrativo. |
| Troca de status com opção de enviar e-mail | `POST /travel-requests/{id}/change-status/` com `send_email`, e a decisão de etapa também dispara e-mail. |
| Recurso por patrocinador, com CNPJ | `Sponsor.document` (rótulo CNPJ). Cadastro na tela Cadastros. |
| Projeto externo: agência, número, coordenador, vigência | `ResearchProject` com agência, número, coordenador (`responsible`), `start_date` e `end_date`, flag `is_external`. |
| Favorecido com marca de motorista | `TravelBeneficiary.is_driver`. A solicitação tem o checkbox. |
| Diárias por favorecido, com meia diária, hotel e adicionais | Quantidade (múltiplos de 0,5), valor da tabela Embrapa, fator, hotel com teto e adicionais. Sem adicional fixo de deslocamento. |
| Alocação de veículo e agenda de veículos e de motoristas em grade por dia | A API de agenda já existia. A tela Agenda da frota pinta 14 dias. Conflito de veículo ou de motorista continua recusado. |
| Finalização com horários reais e odômetro inicial e final | `POST /travel-requests/{id}/finalizar/` grava saída e retorno reais e, havendo requisição, os dois odômetros e a quilometragem (final − inicial). |
| Cadastro de veículo (carga, ativo) | Já existia no modelo. A tela Cadastros inclui e lista. |
| Cadastro de motorista (CNH, validade, motorista Embrapa) | Já existia. A tela Cadastros inclui. CNH vencida antes da saída bloqueia a reserva. Alerta na agenda e e-mail ao SLT 30 dias antes e no dia do vencimento. |
| Colaboradores e usuários liberados | `Favorecido` ganhou o tipo Usuário liberado, além de empregado e colaborador. |
| Relatório anual em XLSX | `GET /api/v1/relatorios/anual/?ano=AAAA`. |

### O que o SAGU não faz e o SAV passa a fazer

| Lacuna do SAGU | Regra no SAV |
|---|---|
| Orçamento por atividade, centro de custo, fonte e empenho | `BudgetLine`: plano de ação, centro de custo, fonte, unidade executora, exercício e valor autorizado. O empenho continua na viagem e em `IntegrationSlot`. |
| Reserva, consumo e liberação | Ao encaminhar, reserva o custo na linha da atividade. Ao informar o empenho, consome. Ao cancelar ou não atender, libera o que ainda estava reservado. Saldo abaixo do percentual (`alert_percent`, padrão 20%) aparece na atividade e no painel. Sem linha orçamentária (viagem sem ônus, patrocinador, ou atividade ainda sem envelope) o encaminhamento não é bloqueado. |
| Adiantamento | Até 4 vezes as diárias do período (item 9.1), salvo justificativa. Estagiário não adianta. |
| Prestação de contas | Fluxo que já existia, com prazo em dias úteis, comprovante, despacho de somente diárias e saldo de GRU ou complementação. |
| Histórico e tramitação | `StatusChange` (situação), `ApprovalDecision` (quem aprovou cada etapa, com hash) e `AuditLog` (inserção). |
| Alerta de CNH e conflito de agenda | Conflito já existia. CNH vencida passa a impedir a alocação e a aparecer na agenda e no painel. |

## 3. O que o SDP faz (v4.21.0, leitura de 11/12/2026) e o que o SAV já cobre

O roteiro interno do CNPMF (chefia, SLT, SEI, SOF, ordenador) continua em `FLUXO_CNPMF`. Ele não substitui a máquina de fases do SDP; convive com ela. `TravelRequest.status` é o status do SAGU. `TravelRequest.sdp_phase` é a fase da SV no SDP.

Documentos numerados `UNIDADE-NNNNNN/AAAA` (`proximo_numero`): SV, AV, RT, PCV, fatura, solicitação de crédito, carta de crédito e autorização de pagamento.

Fases da SV, com reedição, retorno à fase anterior e complementação (`complement_of`): em edição, em reedição, aguardando cota, atesto de documento, aprovação, dados complementares, diretor/supervisor, presidente, DE, DE e MAPA, aprovada, não aprovada, cancelada, fechada. As alçadas estão nomeadas. O mapeamento não diz o valor ou o tipo de viagem que dispara presidente, DE ou DE e MAPA; por isso `SdpApprovalRule.when` fica vazio e, ao confirmar a cota, a fase padrão é a do diretor/supervisor — a do chefe de unidade no item 7. Ajustar o gatilho é dado, não código.

Cota por unidade e tipo: inicial, remanejado, suplementado, bloqueado/empenhado, utilizado e saldo calculado. A confirmação guarda três fontes (solicitação, confirmação, aprovação), unidade executora, plano de ação e centro de custo.

Passagem: RT com bilhete cadastrado ou confirmado, agência (desconto nacional e internacional; no CNPMF, Ideias Turismo), fatura, solicitação de crédito e carta de crédito. Regra do SOF: o pagamento da fatura de passagens não tem retenção de IRRF, INSS ou ISS. O valor a pagar é o valor da fatura. Autorização e solicitação de pagamento usam esse valor, com exclusão e suspensão.

PCV no modelo: fases até atesto, atesto financeiro, aprovação e encerramento com devolução ou recebimento; número do relatório de viagem e se foi entregue; valor comprovado e valor aprovado; marca de comprovante; bilhete não utilizado na RT. O PDF que já existia não é o formulário oficial do SDP.

Objetivos de viagem: cadastro (`TravelObjective`). A leitura citou parte da lista (campanha, colheita, congresso, curso, dia de campo, feira, fórum, inauguração e outras) e indicou cerca de 56. O restante entra no cadastro, sem inventar nome.

Favorecido no SDP: empregado, colaborador brasileiro, colaborador estrangeiro (passaporte), com ônus ou sem ônus, viagem nacional ou internacional.

Relatório salvo: nome, contexto (SV, AV, RT, PCV, fatura, solicitação de crédito) e definição em JSON. Duas métricas rodam: diárias por favorecido e abastecimento por viagem. O gerador visual do SDP não foi reproduzido.

### Fora desta entrega (tela ou regra ainda sem forma)

- Impressão no leiaute oficial de AV, RT, PCV, seguro viagem, papeleta e pedido de passaporte. Há PDF simples da PCV para o SEI; os outros formulários não foram desenhados.
- Telas de bilhete (cadastrar, confirmar, desfazer), fatura, carta de crédito e solicitar pagamento. O modelo e a API de fase, cota, número e relatório salvo estão em `/api/v1/sdp/`.
- Item 20 (prazo das viagens em sequência) e correção pelo INPC (item 22).
- Gatilho numérico de cada alçada (presidente, DE, DE e MAPA).
- Relatório de integração com o SIRH e a lista completa dos 56 objetivos.
- Diária internacional: a tabela de 01/05/2025 que chegou é nacional.

## 4. Fluxo do CNPMF ao lado do SDP

O roteiro `FLUXO_CNPMF` segue o que o setor descreveu, em paralelo à fase SDP:

1. Solicitante encaminha → situação Solicitada, etapa da chefia, reserva orçamentária.
2. Chefia aprova → continua Solicitada e aparece na caixa do SLT.
3. SLT informa o processo SEI → Em análise, e-mail de autorização pronta, etapa do SOF.
4. SOF confirma a cota (modelo de cota da unidade) e informa o empenho; o pagamento consome a reserva da atividade. A viagem segue para o ordenador, ainda em análise.
5. Ordenador aprova → Aprovada (autorização de viagem).
6. SOF pode lançar ordem bancária e autorização de pagamento, só como número.
7. Depois da viagem, finalização com horário real e odômetro → Finalizada. Prestação de contas no prazo de 5 dias úteis.

Sem o roteiro gravado, o atalho antigo continua: SLT informa o SEI e o SOF, ao empenhar, finaliza a viagem. Assim os testes e as bases já em uso não quebram.

Papéis: solicitante, chefia (`SUPERVISOR`, e só a chefia do solicitante quando ela está cadastrada), SLT (`SIL`), SOF (`FINANCE`), ordenador (`DIRECTOR`). Administrador atua em qualquer etapa.

## 5. Matriz SDP × SAGU × SAV

| Função | SDP (v4.21.0) | SAGU | SAV nesta entrega |
|---|---|---|---|
| Número UNIDADE-NNNNNN/AAAA | SV, AV, RT, PCV, fatura, crédito, carta, autorização de pagamento | Número interno | `proximo_numero` por tipo e ano |
| Fases da SV e alçadas | Edição, cota, diretor, presidente, DE, DE e MAPA, reedição, retorno, complementação | Sete status, troca manual | Fase SDP no modelo e na API; gatilho de cada alçada ainda sem regra numérica; telas do fluxo CNPMF separadas |
| Cota | Confirmar cota; fontes por fase; relatório inicial, remanejado, suplementado, bloqueado, utilizado, saldo | Não | `UnitQuota` e `QuotaConfirmation` |
| Objetivo e tipo de favorecido | ~56 objetivos; empregado, colaborador brasileiro ou estrangeiro; ônus; nacional/internacional | Modalidade e favorecido com motorista | Objetivo cadastrável (lista parcial); tipos do SDP no favorecido; ônus já existia |
| Diárias | Qtd em 0,5, valor base 160, fator, total | Qtd, valor, hotel, adicionais | Tabela 160/128 e tetos 640/512; fator; hotel com teto 480/384 |
| Outros adiantamentos | Natureza, valor, justificativa | Não | Já existia; entra no teto de 4 vezes as diárias |
| Passagens | RT, bilhete, agência, fatura, crédito, carta com IRRF/INSS/ISS, autorização e solicitação de pagamento | Não | Modelos e tela. O valor a pagar é o da fatura, sem retenção de IRRF, INSS ou ISS |
| PCV | Relatório, comprovado x aprovado, devolver ou receber, bilhete não usado, atesto, atesto financeiro, encerramento | Não | Fases e campos no modelo; tela atual cobre lançamento, atesto do SOF e PDF |
| Impressões | AV, RT, PCV, seguro, papeleta | Não | Só o PDF da PCV já existente |
| Relatórios salvos | Gerador por contexto | XLSX anual | Definição salva e duas métricas; painel e XLSX anual do SAGU |
| Frota | Filtro “com veículo da empresa” | Agenda, motorista, odômetro | Agenda, CNH, abastecimento, odômetro |
| Orçamento por atividade | Plano, centro, fonte, cota | Não | Linha orçamentária (reserva, consumo, liberação) e a cota da unidade |

## 6. PIX

A forma de pagamento é conta bancária ou PIX, no favorecido (empregado e colaborador), no fornecedor, na agência e nos documentos de autorização e solicitação de pagamento. O favorecido da viagem guarda uma cópia, usada no adiantamento, no acerto da prestação de contas, na autorização de viagem e na planilha anual.

Campos: tipo da chave (CPF, CNPJ, e-mail, telefone ou aleatória), a chave, o nome do titular e o CPF ou CNPJ do titular. A chave é conferida conforme o tipo: dígitos verificadores de CPF e CNPJ, e-mail, telefone no formato +55 com DDD, ou UUID na chave aleatória. Conta bancária não exige chave.

## 7. Onde ajustar sem reescrever o fluxo

- Tabela de diárias e prazos: `SystemConfig` (seção 1).
- Alçada do SDP: `SdpApprovalRule.when`, quando o gatilho for conhecido.
- Fatura de passagens: não há alíquota. O valor a pagar é o da fatura, sem IRRF, INSS ou ISS.
- Objetivo novo: cadastro `TravelObjective`.
- Campo de integração ainda sem coluna: `POST /travel-requests/{id}/integracao/`.
- Ordem da chefia, do SLT, do SOF e do ordenador: `ApprovalRoute` no admin.

Dados de `seed_demo` estão marcados com `is_example` ou com o prefixo `[EXEMPLO]`. Não são movimento real da unidade.

## 8. Ordens bancárias

Cada parcela (adiantamento, diárias ou acerto) recebe um código curto e único, no formato `SAGU V2026-0123 ADT` (diárias usam `DIA`, acerto usa `ACE`). Na tela de ordens bancárias, e no detalhe da viagem para a SOF, o texto já vem pronto, com botão de copiar, para colar na observação do documento hábil no SIAFI.

A fonte principal é a planilha XLSX do Tesouro Gerencial, lida em streaming (`openpyxl` somente leitura). As primeiras linhas são o cabeçalho do relatório (`01 - DOCUMENTOS CNPMF`, filtro, páginas). A linha de títulos é a que contém `Favorecido Doc.`. As colunas são mês (`DEZ/2026`), dia (`dd/mm/aaaa`), documento do favorecido (CPF com 11 dígitos, CNPJ com 14, ou 6 e 9 dígitos de UG; guarda-se como texto e completa zeros à esquerda quando parece CPF), o nome na coluna sem título, o documento longo da OB (`135014132032026OB001384`, do qual se tira `2026OB001384`), a observação e o valor com vírgula decimal e sem milhar (`2343,21`, `64`, `6901,2`). Só entram OBs a partir de `OB_DATA_MINIMA` (padrão: 1º de janeiro do ano corrente) e de favorecidos com viagem pendente.

A ordem do casamento na planilha é: (1) código `SAGU V...` na observação, com registro e encerramento automáticos; (2) número da PCV e/ou da AV mais o CPF, conferindo o valor — uma OB com duas PCVs (`PCV-0890 E 1008/2026`) pode cobrir a soma dos pagamentos dessas viagens; (3) processo SEI mais o CPF, mesmo se o SEI vier cortado no fim; (4) CPF, valor exato e data para desempatar. Texto de cancelamento (`CANCELAMENTO DA 2007OB902093`) não registra a OB nova e, se a citada já estava gravada, marca o cancelamento e reabre a pendência.

A fonte alternativa é o PDF da tela CONOB do SIAFI, texto sem CPF. O cabeçalho traz `SIAFI2026-DOCUMENTO-CONSULTA-CONOB`, a UG emitente e a data `10Dez26`. Cada linha tem o número com seis dígitos, o nome cortado em 19 caracteres, o TP, o valor e o estado `SACADA` ou `CANCELADA`. O número gravado é `{ano}OB{número}`. Canceladas, o rodapé `PF1=AJUDA` e a marca `CONTINUA` são ignorados. O casamento é pelo prefixo de 19 caracteres do nome, sem acento e em maiúsculas, mais o valor exato; a data desempata. Nada disso é registrado sozinho: a SOF confirma na tela de conferência. Se havia mais de um candidato, confirmar não encerra a viagem automaticamente.

Uma OB já gravada não entra de novo. A mesma OB pode ficar nas várias parcelas quando o valor é a soma de mais de uma PCV. Cada carga fica no log. O adaptador reserva o nome `api` para o Portal da Transparência ou o SIAFI, ainda desligado. As fixtures `backend/tests/fixtures/tesouro_exemplo.xlsx` e `conob_exemplo.pdf` usam só nomes, CPFs e números fictícios.
