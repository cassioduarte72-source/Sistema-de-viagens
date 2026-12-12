# Checklist — SDP e o que o SAGU de viagens faz a mais

Sistema: **SAGU — Solicitação de Viagens e Gestão de Frotas** (Embrapa CNPMF).

Fonte do SDP: mapeamento somente leitura da versão 4.21.0, em 11/12/2026, unidade CNPMF.
Fonte do módulo antigo: mapeamento do SAGU de viagens na mesma data.

Legenda: ✅ o gesto existe na tela. Quando o dado vem de outro sistema, a coluna Observação diz como esta instalação o obtém (mock ou planilha). Não há chamada real ao SDP, ao SEI, ao SIAFI, ao SIRH nem ao SAGU de orçamento.

## Solicitação de Viagem

| Função do SDP | Como o SAGU atende | Status | Observação |
|---|---|---|---|
| Cadastrar — nova viagem | Formulário com favorecido, diárias, hotel, adiantamentos, veículo e atividade | ✅ | |
| Cadastrar — complementação | Botão Complementar na lista, gravando `complement_of` | ✅ | |
| Cadastrar — cópia | Botão Copiar na lista, em rascunho | ✅ | |
| Confirmar cota — nacional | Botão na viagem, com as três fontes, e a tabela de cotas na conciliação | ✅ | A cota é local. O SIAFI não é consultado |
| Cancelar | O solicitante cancela com status próprio | ✅ | |
| Bilhete — cadastrar | Formulário de RT em Passagens e faturas | ✅ | |
| Bilhete — confirmar | Botão na lista da RT | ✅ | |
| Bilhete — desfazer confirmação | Botão na RT já confirmada | ✅ | |
| Solicitar pagamento (diárias) | Autorização e solicitação, com conta ou PIX | ✅ | |
| Excluir solicitação de pagamento / desfazer suspensão | Botões na lista de solicitações | ✅ | |
| Viagem nacional e internacional | Destino internacional e diária internacional parametrizável | ✅ | O valor internacional não veio na tabela nacional de 2025; o padrão é R$ 200,00 |
| Favorecido empregado, colaborador brasileiro e estrangeiro | Tipos no cadastro, com passaporte no colaborador estrangeiro | ✅ | |
| Com ônus e sem ônus | Fontes de custeio do formulário | ✅ | |
| Objetivo da viagem | Lista editável em Configuração, com os nomes que o mapeamento citou | ✅ | O catálogo de cerca de 56 nomes não veio no mapeamento; a unidade inclui os que faltarem |
| Diárias com fator e quantidade em 0,5 | Cálculo e campo `daily_factor` | ✅ | |
| Outros adiantamentos por natureza | Bloco do formulário | ✅ | |
| Meio de transporte, período, roteiro | Formulário | ✅ | |
| Histórico de encaminhamento | Histórico de situação e trilha de fase SDP | ✅ | |
| Alçadas Diretor/Supervisor, Presidente, DE, DE e MAPA | Tela Alçadas, com condição e fase | ✅ | Os gatilhos numéricos são regras da unidade, não artigo de norma |
| Reedição e retorno à fase anterior | Botões na viagem | ✅ | |

## Prestação de Contas

| Função do SDP | Como o SAGU atende | Status | Observação |
|---|---|---|---|
| Cadastrar PCV | Tela do favorecido, com despesas e comprovante | ✅ | |
| Relatório de viagem (número e entregue) | Campos na prestação | ✅ | |
| Diárias efetivas e comprovação (comprovado e aprovado) | Itens com os dois valores; o SOF ajusta na análise | ✅ | |
| Acerto: devolver ou receber | Cálculo na tela e no PDF | ✅ | |
| Bilhetes não utilizados | Lista dos trechos na prestação, com a marca | ✅ | |
| Atestar | Análise do SOF | ✅ | |
| Atesto financeiro | Botão separado na análise | ✅ | |
| Aprovação e encerramento (com devolução ou recebimento) | Botões de encerrar com o desfecho | ✅ | |
| Prazo dentro ou fora | Prazo de 5 ou 8 dias úteis, aviso e lista de pendentes | ✅ | |

## Fatura

| Função do SDP | Como o SAGU atende | Status | Observação |
|---|---|---|---|
| Cadastrar fatura | Formulário em Passagens e faturas | ✅ | |
| Emitir solicitação de crédito | Gerada junto com a fatura | ✅ | |
| Carta de crédito com IRRF, INSS e ISS | A carta mostra o valor da fatura e o valor a pagar, iguais | ✅ | Regra do SOF: não há retenção de IRRF, INSS ou ISS. O valor a pagar é o da fatura |
| Autorizar pagamento | Botão na carta, com PIX da agência | ✅ | |
| Solicitar pagamento da fatura | O mesmo botão gera a solicitação | ✅ | |

## Configuração

| Função do SDP | Como o SAGU atende | Status | Observação |
|---|---|---|---|
| Agência de turismo (unidade, ativa, desconto) | Cadastro, inclusive Ideias Turismo no exemplo | ✅ | |
| Valores de diárias nacionais | Tela Configuração, tabela de 01/05/2025 | ✅ | |
| Diária internacional | Mesma tela (`DAILY_RATE_INTERNATIONAL`) | ✅ | Padrão R$ 200,00, editável |
| Parâmetros de impostos | Não há tela de alíquota | ✅ | Regra do SOF: a fatura de passagens não tem IRRF, INSS nem ISS, então não há alíquota para editar |

## Consultas e relatórios

| Função do SDP | Como o SAGU atende | Status | Observação |
|---|---|---|---|
| Consulta de SV, AV, RT e PCV | Minhas viagens, detalhe, passagens e prestação | ✅ | |
| Faturar passagens (fatura, crédito, carta, autorização) | Tela de passagens e faturas | ✅ | |
| Relatório de tributos por colaborador | Tela Relatórios, com a base do favorecido | ✅ | Não aplica IRRF, INSS ou ISS: esses pagamentos não têm retenção |
| Cotas por unidade | Tabela na tela de conciliação | ✅ | Saldo local |
| Integração com o SIRH | Tela Configuração: mock e importação de planilha de empregados | ✅ | Não há API do SIRH. O mock e a planilha gravam o cadastro de favorecidos |
| Gerador de relatórios salvos | Tela Relatórios: salvar definição e executar | ✅ | Métricas iniciais: diárias por favorecido e abastecimento |
| Impressão da AV | Documento na tela e PDF | ✅ | |
| Impressão da RT, do seguro e da papeleta | Pré-visualização na tela e PDF em `/api/v1/impressoes/` | ✅ | Layout simples, não o formulário gráfico do SDP |
| Impressão da PCV | Pré-visualização e PDF para o SEI | ✅ | |
| Pedido de passaporte | Formulário na viagem e lista em Relatórios | ✅ | |

## O que o SDP não faz e este SAGU faz

| Automação | Situação |
|---|---|
| Reserva, consumo e liberação do orçamento da atividade ao solicitar, pagar e cancelar | Feito no banco local, com alerta de saldo |
| Conector de orçamento do SAGU (saldo, plano, centro de custo, reserva, baixa, empenho e AP) | Interface pronta. Conector **mock** e conector de **arquivo CSV/XLSX**. Não há API pública; a chamada real fica no mesmo contrato, desligada (`SAGU_CONECTOR=nenhum`) |
| Tela de conciliação | Feita. Compara o arquivo ou o mock com os empenhos locais e marca divergência |
| SEI WebService (`gerarProcedimento`, `incluirDocumento`, `consultarProcedimento`) | Adaptador com **mock**. Desligado por padrão (`SEI_HABILITADO=false`). A tela simula e grava o número |
| SIRH | Adaptador com **mock** e importação de planilha. Não substitui o SIRH |
| Frota: agenda, conflito, abastecimento, odômetro, CNH e manutenção preventiva por km ou data | Feito, com tela própria de manutenção |
| E-mails configuráveis para solicitante e favorecido | Tela em Configuração: cada aviso liga e desliga, com assunto, corpo e destinatários. O comando `enviar_avisos` dispara lembrete e cobrança sem repetir o mesmo ciclo. Em desenvolvimento o backend é o console ou arquivo (`EMAIL_BACKEND`); não há envio real |
| Cálculo automático de diárias, teto de hotel, adiantamento e acerto da prestação | Feito, pela Deliberação 17/2012 e pela tabela de 01/05/2025 |
| PIX além da conta bancária | Feito para favorecido, fornecedor, agência e pagamento |

## Contagem

| Status | Quantidade |
|---|---|
| ✅ Completo | 48 |
| 🟡 Parcial | 0 |
| ❌ Falta | 0 |

A tabela tem 48 linhas: Solicitação 20, Prestação de Contas 9, Fatura 5, Configuração 4 e Consultas 10. A leitura que chega a 47 conta 19 funções em Solicitação. A vigésima é **Reedição e retorno à fase anterior**. O bullet de menu do mapeamento não a lista solta; o fluxo do mesmo mapeamento a descreve como loop (“Reedição, Retornar fase anterior”). Ela permanece no checklist. Não falta função do mapeamento.

A seção “o que o SDP não faz” não entra nessa conta. Onde o dado depende de sistema externo, a observação explica o mock ou a planilha.
