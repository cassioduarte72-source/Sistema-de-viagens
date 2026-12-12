# Checklist — SDP e o que o SAGU de viagens faz a mais

Sistema: **SAGU — Solicitação de Viagens e Gestão de Frotas** (Embrapa CNPMF).

Fonte do SDP: mapeamento somente leitura da versão 4.21.0, em 11/12/2026, unidade CNPMF.
Fonte do módulo antigo: mapeamento do SAGU de viagens na mesma data.

Legenda: ✅ atende de ponta a ponta na tela · 🟡 modelo ou API prontos, tela incompleta ou regra ainda configurável · ❌ não feito.

## Solicitação de Viagem

| Função do SDP | Como o SAGU atende | Status |
|---|---|---|
| Cadastrar — nova viagem | Formulário com favorecido, diárias, hotel, adiantamentos, veículo e atividade | ✅ |
| Cadastrar — complementação | Campo `complement_of` liga uma SV nova à original. Não há botão “Complementar” na lista | 🟡 |
| Cadastrar — cópia | Não há ação de copiar uma SV | ❌ |
| Confirmar cota — nacional | Cota da unidade (inicial, remanejado, suplementado, bloqueado, utilizado, saldo) e confirmação com três fontes. Tela na conciliação; o lançamento fino da cota na SV é pela API | 🟡 |
| Cancelar | O solicitante cancela com status próprio | ✅ |
| Bilhete — cadastrar | RT no modelo e na lista de passagens. Incluir uma RT nova pela tela ainda não tem formulário | 🟡 |
| Bilhete — confirmar | Botão na tela de passagens | ✅ |
| Bilhete — desfazer confirmação | Não há ação | ❌ |
| Solicitar pagamento (diárias) | Autorização e solicitação de pagamento na API, com conta ou PIX. A tela lista; o lançamento novo é pela API | 🟡 |
| Excluir solicitação de pagamento / desfazer suspensão | Status no modelo (`EXCLUDED`, `SUSPENDED`). Sem botões | 🟡 |
| Viagem nacional e internacional | Destino internacional e diária internacional parametrizável (`DAILY_RATE_INTERNATIONAL`) | ✅ |
| Favorecido empregado, colaborador brasileiro e estrangeiro | Tipos no cadastro, com passaporte no colaborador estrangeiro | ✅ |
| Com ônus e sem ônus | Fontes de custeio do formulário | ✅ |
| Objetivo da viagem | Cadastro editável, com a lista inicial que o mapeamento nomeou (não os cerca de 56) | 🟡 |
| Diárias com fator e quantidade em 0,5 | Cálculo e campo `daily_factor` | ✅ |
| Outros adiantamentos por natureza | Bloco do formulário | ✅ |
| Meio de transporte, período, roteiro | Formulário | ✅ |
| Histórico de encaminhamento | Histórico de situação e trilha de fase SDP | ✅ |
| Alçadas Diretor/Supervisor, Presidente, DE, DE e MAPA | Regras por internacional, sem ônus, cargo, valor e antecedência. Exemplos no seed; a unidade edita | ✅ |
| Reedição e retorno à fase anterior | API de fase. Sem botão dedicado em cada caixa | 🟡 |

## Prestação de Contas

| Função do SDP | Como o SAGU atende | Status |
|---|---|---|
| Cadastrar PCV | Tela do favorecido, com despesas e comprovante | ✅ |
| Relatório de viagem (número e entregue) | Campos no modelo. A tela pede o despacho quando só houve diárias | 🟡 |
| Diárias efetivas e comprovação (comprovado e aprovado) | Itens com os dois valores; o SOF ajusta na análise | ✅ |
| Acerto: devolver ou receber | Cálculo na tela e no PDF | ✅ |
| Bilhetes não utilizados | Marca na RT. A PCV não lista o trecho na tela | 🟡 |
| Atestar | Análise do SOF | ✅ |
| Atesto financeiro | Fase no modelo. A tela de análise não separa o atesto do financeiro | 🟡 |
| Aprovação e encerramento (com devolução ou recebimento) | Encerramento pela API. A tela não tem o botão de encerrar com o desfecho | 🟡 |
| Prazo dentro ou fora | Prazo de 5 ou 8 dias úteis, aviso e lista de pendentes | ✅ |

## Fatura

| Função do SDP | Como o SAGU atende | Status |
|---|---|---|
| Cadastrar fatura | Modelo, API e lista na tela de passagens. Sem formulário de inclusão | 🟡 |
| Emitir solicitação de crédito | Modelo, API e lista | 🟡 |
| Carta de crédito com IRRF, INSS e ISS | Cálculo pelas alíquotas parametrizadas e lista na tela. As alíquotas nascem zeradas: o mapeamento não trouxe o percentual | 🟡 |
| Autorizar pagamento | API e lista, com conta ou PIX | 🟡 |
| Solicitar pagamento da fatura | API. Sem botão na fatura | 🟡 |

## Configuração

| Função do SDP | Como o SAGU atende | Status |
|---|---|---|
| Agência de turismo (unidade, ativa, desconto) | Cadastro, inclusive Ideias Turismo no exemplo | ✅ |
| Valores de diárias nacionais | Tabela de 01/05/2025 no cálculo e na tela. Alterar o número é pelo `SystemConfig`, não por uma tela de configuração | 🟡 |
| Diária internacional | Parâmetro `DAILY_RATE_INTERNATIONAL` (padrão R$ 200,00, editável). Não veio na tabela nacional de 2025 | ✅ |
| Parâmetros de impostos | Modelo `TaxParameter`. Sem tela para editar a alíquota | 🟡 |

## Consultas e relatórios

| Função do SDP | Como o SAGU atende | Status |
|---|---|---|
| Consulta de SV, AV, RT e PCV | Minhas viagens, detalhe, passagens e prestação | ✅ |
| Faturar passagens (fatura, crédito, carta, autorização) | Tela de passagens e faturas | 🟡 |
| Relatório de tributos por colaborador | Não feito | ❌ |
| Cotas por unidade | Tabela na tela de conciliação | ✅ |
| Integração com o SIRH | Não há conector | ❌ |
| Gerador de relatórios salvos | Duas métricas (diárias por favorecido e abastecimento) pela API. Sem o desenhador de relatórios | 🟡 |
| Impressão da AV | Documento na tela e PDF em `/api/v1/impressoes/av/{id}/` | ✅ |
| Impressão da RT, do seguro e da papeleta | PDF simples nas rotas de impressão. Não é o formulário gráfico do SDP | 🟡 |
| Impressão da PCV | PDF para o SEI, com pagamento e acerto | ✅ |
| Pedido de passaporte | Não feito | ❌ |

## O que o SDP não faz e este SAGU faz

| Automação | Situação |
|---|---|
| Reserva, consumo e liberação do orçamento da atividade ao solicitar, pagar e cancelar | Feito no banco local, com alerta de saldo |
| Conector de orçamento do SAGU (saldo, plano, centro de custo, reserva, baixa, empenho e AP) | Interface pronta. Conector **mock** e conector de **arquivo CSV/XLSX**. Não há API pública; a chamada real fica no mesmo contrato, desligada (`SAGU_CONECTOR=nenhum`) |
| Tela de conciliação | Feita. Compara o arquivo ou o mock com os empenhos locais |
| SEI WebService (`gerarProcedimento`, `incluirDocumento`, `consultarProcedimento`) | Adaptador com **mock**. Desligado por padrão (`SEI_HABILITADO=false`). A tela tem o botão “simular”, que grava o número e anexa a AV no mock |
| Frota: agenda, conflito, abastecimento, odômetro, CNH e manutenção preventiva por km ou data | Feito |
| E-mail em mudança de fase, lembrete da PCV e alerta de CNH | Feito (o e-mail de desenvolvimento sai no console) |
| Cálculo automático de diárias, teto de hotel, adiantamento e acerto da prestação | Feito, pela Deliberação 17/2012 e pela tabela de 01/05/2025 |
| PIX além da conta bancária | Feito para favorecido, fornecedor, agência e pagamento |

## Contagem

| Status | Quantidade |
|---|---|
| ✅ Completo | 22 |
| 🟡 Parcial | 21 |
| ❌ Falta | 5 |

As linhas da seção “o que o SDP não faz” não entram nessa contagem: são acréscimo, não item do menu do SDP.
