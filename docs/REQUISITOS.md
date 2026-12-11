# Requisitos do SAV para substituir o SAGU e o SDP

Documento de regras e de cobertura. A interface, as mensagens e este texto ficam em português do Brasil.

O mapeamento tela a tela do SDP ainda não chegou. O do SAGU foi informado nesta continuação (leitura somente, em 11/12/2026). O arquivo `mapeamento_viagens/SAGU_viagens.md` citado na mensagem não estava no diretório de trabalho; os pontos abaixo são os que vieram junto com esse aviso, cruzados com o código que já buscava paridade (`PARIDADE-SAGU.md`). Quando o arquivo ou o mapeamento do SDP forem colocados no repositório, os pontos de extensão estão no final deste documento.

## 1. Regras federais usadas no cálculo

Fontes consultadas em dezembro de 2026:

- [Decreto nº 5.992/2006](https://www.planalto.gov.br/ccivil_03/_ato2004-2006/2006/decreto/d5992.htm), com as redações posteriores dos Decretos nº 6.258/2007, nº 6.907/2009, nº 11.117/2022, nº 11.872/2023 e nº 12.434/2025.
- [Página de diárias e passagens da Embrapa](https://www.embrapa.br/acessoainformacao/diarias-e-passagens), que informa que os valores do decreto seguem em uso em 2026 porque a União não publicou tabela nova.
- O SCDP (Sistema de Concessão de Diárias e Passagens) é a referência de processo do Poder Executivo. O SDP da Embrapa é o sistema próprio da empresa (`https://sistemas.sede.embrapa.br/sdp/`) e não publica manual de campos. O que se sabe do uso no CNPMF está na seção 3.

### Diárias (art. 2º)

A diária indeniza pousada, alimentação e locomoção urbana, por dia de afastamento da sede.

Conta meia diária:

- no dia do retorno;
- quando não há pernoite (ida e volta no mesmo dia);
- quando a União custeia a pousada por outro meio, ou o favorecido fica em imóvel da União.

Implementação: do dia de saída ao dia de retorno, os dias intermediários e o da saída são diária cheia e o do retorno é meia. Sem pernoite, só meia. Com pousada custeada pela União, cada dia do afastamento vale meia. Exemplo: 1º a 3 de agosto = 2,5 diárias.

### Tabela nacional vigente (Anexo I do Decreto nº 11.872/2023)

Grupo **d) Demais cargos, empregos e funções**, que é o enquadramento usual de pesquisador e analista. Os grupos a, b e c (ministro, natureza especial, CCE) também estão no código, escolhidos por `DAILY_RATE_GROUP` (padrão `D`).

| Faixa | Localidades | Valor |
|---|---|---|
| Especial | Brasília, Manaus, Rio de Janeiro e São Paulo | R$ 425,00 |
| Capital | Demais capitais | R$ 380,00 |
| Interior | Demais municípios | R$ 335,00 |

O protótipo da tela usava R$ 160 (capital) e R$ 128 (interior), e a configuração antiga `DAILY_RATE_NATIONAL=756,02` não correspondia ao decreto. A tela passou a ler `/api/v1/travel-requests/tabela-diarias/`. Se o mapeamento do SDP mostrar outra tabela interna da Embrapa, basta gravar `DAILY_RATE_D_ESPECIAL`, `DAILY_RATE_D_CAPITAL` e `DAILY_RATE_D_INTERIOR` no `SystemConfig`.

Diária internacional continua em `DAILY_RATE_INTERNATIONAL` (padrão R$ 1.200,00, à espera da tabela do exterior).

### Adicional de deslocamento (art. 8º)

R$ 95,00 por localidade de destino, no país (Anexo II, mantido pelo Decreto nº 12.434/2025). Não é devido quando o deslocamento urbano é feito por transporte oficial. No SAV, “veículo da frota = sim” desliga o adicional. Viagem internacional também não gera esse adicional.

### Adiantamento (art. 5º)

As diárias são pagas antecipadamente, de uma só vez, salvo critério da autoridade. No CNPMF o SOF paga o adiantamento antes da viagem. O valor antecipado no SAV é:

diárias + adicional de deslocamento + hotel + adicionais do favorecido + outros adiantamentos.

### Prestação de contas

O art. 7º do decreto manda restituir o excesso em cinco dias contados do retorno. O fluxo do SOF/CNPMF, e normas de outros órgãos que espelham o SCDP, contam **cinco dias úteis**. O padrão do SAV é esse: fim da viagem + 5 dias úteis (`PCV_DEADLINE_DAYS` e `PCV_DEADLINE_MODE=uteis`). `PCV_DEADLINE_MODE=corridos` volta ao calendário corrido.

Dia útil aqui é dia que não é sábado, domingo, feriado nacional da Lei nº 662/1949 nem Sexta-feira da Paixão. Carnaval e Corpus Christi ficam de fora (ponto facultativo); entram se forem listados em `FERIADOS_EXTRAS` (datas ISO separadas por vírgula).

Um dia antes do vencimento o sistema avisa por e-mail. Um dia depois, sem prestação enviada, bloqueia o CPF do favorecido até a regularização. Se o viajante só recebeu diárias, a prestação aceita um despacho no lugar das notas. Havendo saldo, a tela indica devolução por GRU ou complementação.

Comprovantes (PDF ou imagem, até 10 MB) ficam anexados ao item: hospedagem, cartão de embarque, combustível, estacionamento e os demais tipos já cadastrados.

## 2. Mapeamento do SAGU (11/12/2026)

O que o módulo de viagens do SAGU já faz, e o que o SAV precisa ter para desligá-lo.

| Função no SAGU | Como fica no SAV |
|---|---|
| Status Solicitada, Em análise, Aprovada, Não atendida, Cancelada, **Cancelada pelo solicitante**, Finalizada | Os sete rótulos. O cancelamento feito pelo solicitante grava `CANCELLED_REQUESTER`, distinto do cancelamento administrativo. |
| Troca de status com opção de enviar e-mail | `POST /travel-requests/{id}/change-status/` com `send_email`, e a decisão de etapa também dispara e-mail. |
| Recurso por patrocinador, com CNPJ | `Sponsor.document` (rótulo CNPJ). Cadastro na tela Cadastros. |
| Projeto externo: agência, número, coordenador, vigência | `ResearchProject` com agência, número, coordenador (`responsible`), `start_date` e `end_date`, flag `is_external`. |
| Favorecido com marca de motorista | `TravelBeneficiary.is_driver`. A solicitação tem o checkbox. |
| Diárias por favorecido, com meia diária, hotel e adicionais | Quantidade, valor, hotel, adicionais e adicional de deslocamento, por favorecido. O total da pessoa soma os quatro. |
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
| Adiantamento | Bloco que já existia, agora entra no valor reservado e no cálculo do decreto. |
| Prestação de contas | Fluxo que já existia, com prazo em dias úteis, comprovante, despacho de somente diárias e saldo de GRU ou complementação. |
| Histórico e tramitação | `StatusChange` (situação), `ApprovalDecision` (quem aprovou cada etapa, com hash) e `AuditLog` (inserção). |
| Alerta de CNH e conflito de agenda | Conflito já existia. CNH vencida passa a impedir a alocação e a aparecer na agenda e no painel. |

## 3. Fluxo do CNPMF em relação ao SDP

Enquanto o mapeamento de telas do SDP não chega, o roteiro padrão (`FLUXO_CNPMF`, criado pelo `seed_demo` e por `garantir_fluxo_padrao`) segue o que o setor descreveu:

1. Solicitante encaminha → situação Solicitada, etapa da chefia, reserva orçamentária.
2. Chefia aprova → continua Solicitada e aparece na caixa do SLT.
3. SLT informa o processo SEI → Em análise, e-mail de autorização pronta, etapa do SOF.
4. SOF confirma cota (campos livres de integração), informa o empenho e o pagamento consome a reserva. A viagem segue para o ordenador, ainda em análise.
5. Ordenador aprova → Aprovada (autorização de viagem).
6. SOF pode lançar ordem bancária e autorização de pagamento, só como número.
7. Depois da viagem, finalização com horário real e odômetro → Finalizada. Prestação de contas no prazo de 5 dias úteis.

Sem o roteiro gravado, o atalho antigo continua: SLT informa o SEI e o SOF, ao empenhar, finaliza a viagem. Assim os testes e as bases já em uso não quebram.

Papéis: solicitante, chefia (`SUPERVISOR`, e só a chefia do solicitante quando ela está cadastrada), SLT (`SIL`), SOF (`FINANCE`), ordenador (`DIRECTOR`). Administrador atua em qualquer etapa.

## 4. Matriz SDP × SAGU × SAV

“SDP” aqui é o que se conhece do uso no CNPMF e do decreto, não uma transcrição de tela. A coluna será refeita quando o mapeamento do SDP chegar.

| Função | SDP (conhecido) | SAGU | SAV nesta entrega |
|---|---|---|---|
| Criar solicitação | Sim, formulário simples | Wizard por fonte de recurso | Formulário no visual do SDP + wizard antigo |
| Chefia autoriza | Sim | Troca manual de status | Etapa configurável |
| SLT abre processo SEI | Fora do SDP (o SLT lança no SEI) | Número por favorecido | Número da viagem e do favorecido, formato validado |
| Confirmar cota (cota, fonte, UG, plano, centro de custo) | Tela “Confirmar Cota - Nacional” | Não | `IntegrationSlot` (COTA, FONTE_COTA, UNIDADE_EXECUTORA, PLANO_ACAO, CENTRO_CUSTO) e a linha orçamentária |
| Diárias e meia diária | Calculadas no SDP | Por favorecido, com meia | Cálculo do decreto, configurável |
| Adicional de deslocamento | Previsto na norma | Campo de adicionais, sem a regra do art. 8º | R$ 95 por localidade, zero com transporte oficial |
| Adiantamento antes da viagem | SOF paga | Não controla | Valor calculado, reservado e consumido no empenho |
| Passagem por agência | Fatura e DARF (Ideias Turismo) | Não | Fora desta rodada; o campo de passagem estimada permanece |
| Prestação de contas e GRU | Até 5 dias, comprovantes | Não | Prazo em dias úteis, upload, despacho, saldo |
| Frota, motorista, combustível | Não | Veículo, motorista, agenda, odômetro | Tudo isso, mais abastecimento, custo e CNH |
| Orçamento por atividade | Não | Não | Reserva, consumo, liberação, alerta |
| Empenho, OB, AP | Empenho no SIAFI, fora do SDP | Não | Números gravados, sem integração |
| Relatório anual | Consultas próprias | XLSX | XLSX e painel (atividade, pessoa, período, PCV pendente) |
| Várias unidades | O SDP é da Embrapa toda | Uma unidade | Uma unidade (CNPMF), de propósito |

## 5. Onde ajustar sem reescrever o fluxo

Quando o mapeamento do SDP (e o arquivo integral do SAGU) chegarem:

- **Novo campo de integração.** `POST /travel-requests/{id}/integracao/` com `system` e `kind` livres. Não precisa de migração. O JSON `extra` guarda atributo que ainda não virou coluna.
- **Outra ordem de aprovação.** Editar `ApprovalRoute` / `ApprovalRouteStep` no admin (código, papel, status ao aprovar). A trilha já aberta não muda, porque a decisão copia o passo.
- **Outra tabela de diárias ou outro prazo.** Chaves de `SystemConfig` citadas na seção 1.
- **Rótulo de tela.** `SAGU_STATUS_LABELS` e os textos do formulário em `SolicitacaoViagem.jsx`. O formulário já busca a tabela de diárias na API.

Dados criados por `python manage.py seed_demo` estão marcados com `is_example=true` ou com o prefixo `[EXEMPLO]` no nome. Não são movimento real da unidade.
