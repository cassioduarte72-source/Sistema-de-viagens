# Preenchimento assistido da tela Nova SV (SDP)

Durante a transição, a unidade usa o SAGU e a Sede continua no SDP
(`https://sistemas.sede.embrapa.br/sdp/`). O SDP não tem API e não será alterado.
A aprovação da viagem, enquanto o SDP estiver em uso, acontece no SDP — não no SAGU.

## Fluxo: solicitante → logística → SDP

1. O solicitante preenche a viagem no SAGU e clica em **Enviar solicitação**.
   O sistema confere saldo, prazos e as outras validações. Não abre a chefia
   nem o ordenador do SAGU.
2. A viagem entra na fila **Enviar ao SDP** da logística (papel `SIL`, o SLT).
   A fila tem **uma linha por viajante**, porque no SDP cada favorecido tem a
   sua SV. Dá para filtrar por unidade, período e situação.
3. Em cada linha, **Copiar para o SDP** grava um texto `SAGU-SDP:v1:` com o
   JSON daquele viajante (e o id da linha). O botão Preencher SV preenche a
   Nova SV. A pessoa da logística confere e ela mesma clica em Encaminhar.
4. Se o botão Preencher SV for clicado numa página do SDP que já mostre um número
   `UNIDADE-NNNNNN/AAAA`, ele copia `SAGU-SV:<id da linha>:CNPMF-000004/2026`
   e avisa “número copiado, cole no SAGU”. Se houver mais de um número, pede
   para escolher. Continua sem clicar em Encaminhar ou Salvar.
5. Na fila, cola-se esse texto (ou só o número). O SAGU confere se o id é
   daquela linha. Ao registrar, grava quem enviou e quando, e a linha sai da
   fila. Quando todos os viajantes têm número, a situação da viagem fica
   **Enviada ao SDP – aguardando aprovação no SDP**.
6. A logística ou o financeiro marca o resultado do SDP: Aprovada, Não
   aprovada, Cancelada ou Devolvida para reedição. Os números de AV e RT são
   opcionais. Se for aprovada, o SAGU segue com frota, pagamentos, prestação
   de contas e ordens bancárias.

Em Configuração, **Quem leva a viagem ao SDP** escolhe:

- **Logística (fila Enviar ao SDP)** — o padrão. O solicitante não vê o botão.
- **Próprio solicitante** — o botão Copiar para o SDP, o botão Preencher SV e a
  colagem do número ficam na viagem dele. A fila da logística fica vazia. A
  aprovação continua no SDP.

O modo **Aprovação no SDP** fica em Configuração e vem ligado. Desligado, a
fila não recebe viagens e vale a aprovação própria do SAGU (para uma unidade
que no futuro não use o SDP).

## O que o botão Preencher SV preenche

O JSON traz tipo de viagem (Nacional ou Internacional), tipo de favorecido
(Empregado, Colaborador Brasileiro ou Colaborador Estrangeiro), ônus, unidade
gestora, matrícula, CPF, passaporte, objetivo, ordenador, unidade executora,
plano de ação, centro de custo, fonte de recurso, meio de transporte, período,
roteiro, descrição, observações, diárias, outros adiantamentos e trechos aéreos.

A página fictícia (`bookmarklet/fixtures/nova-sv-ficticia.html`) imita a tela
real do SDP 4.21.0, “Solicitação de Viagem Nacional para Empregado”: favorecido
e ordenador só para leitura, dados da viagem, objetivos, custo, diárias,
adiantamentos, passagens e o valor estimado do BT. O botão Preencher SV não preenche
favorecido nem ordenador; só confere se o nome ou a matrícula batem com o
viajante. Se não bater, avisa.

O botão reconhece a tela pelo título “Solicitação de Viagem Nacional para Empregado”
e pelos rótulos. Não usa o endereço da página. No primeiro passo (rótulo Nome,
Empregado ou Matrícula, ainda sem Meio de Transporte), ele mostra o viajante,
com botões para copiar o nome e a matrícula, e pede para usar a lupa e Continuar.
Não abre o popup de pesquisa (o botão de fechar pode ser “Fechar” ou “OK”).

No formulário completo, ele escolhe o meio de transporte primeiro e espera o
recarregamento (até uns oito segundos, observando o campo de data). Os oito
rótulos iniciais — Aéreo, Aéreo/Rodoviário, Fluvial, Misto, Próprio, Rodoviário,
Veículo da Empresa e Veículo Locado — ficam em Configuração e podem ser trocados.
A comparação ignora acento e maiúsculas. Se a opção não existir, só avisa.

A data de ida e a de volta são preenchidas conforme o controle da hora: lista,
campo de texto ou seletor de data. Se for lista e a data do SAGU não estiver
nela, avisa e deixa para escolha manual. Uma ida anterior a hoje pode fazer o
SDP abrir um alerta nativo; a pessoa clica em OK e o botão segue. A justificativa
gravada no SAGU vai para Observações.

Ele procura o rótulo da linha ou o cabeçalho da coluna, sem depender de id.
Em lista, escolhe a opção pelo texto. Se não houver opção igual, só avisa.
Quando faltam linhas de diária, adiantamento, objetivo ou passagem, aperta o
botão “+” daquela seção. Não aperta Encaminhar, Salvar nem Voltar. Localidade,
plano de ação e aeroportos são digitados, com o aviso de que a lupa pode pedir
confirmação manual. O quadro final lista o que foi preenchido, o que precisa
de ação manual e o que o SAGU não tinha, e pede para a pessoa clicar em
Encaminhar.

O objetivo do SDP sai de uma lista. Os nomes que o mapeamento de 11/12/2026
citou (Campanha, Colheita, Conferência, Congresso, Consultoria/assessoria,
Curso/treinamento/palestra, Dia-de-campo e os outros do cadastro inicial)
estão no código. Um objetivo incluído em Configuração também vale. O texto
livre da viagem casa com esses nomes (por exemplo “congresso de fruticultura”
vira Congresso). Se não casar, o SAGU não inventa um nome: o campo objetivo
vai vazio, a observação explica, e a pessoa escolhe na lista do SDP.

## Onde está o código

| Peça | Arquivo |
|---|---|
| Fila, modo e resultado do SDP | `backend/apps/travel_requests/fila_sdp.py` |
| Tela da fila | `sav-frontend/src/components/FilaEnviarSdp.jsx` |
| Montagem do JSON e do número | `backend/apps/travel_requests/sdp_preenchimento.py` |
| Mapa padrão de rótulos | `backend/apps/travel_requests/mapa_rotulos_sdp.json` |
| Mapa gravado pela tela | tabela `sdp_rotulo_mapas` |
| Fonte do botão Preencher SV | `sav-frontend/bookmarklet/preencher-sdp.js` |
| Botão Preencher SV minificado (no build do Vite) | `sav-frontend/public/preencher-sdp.min.js` |
| Página fictícia para treino | `sav-frontend/bookmarklet/fixtures/nova-sv-ficticia.html` |

`GET /api/v1/sdp/fila-envio/` lista a fila (logística).
`POST /api/v1/sdp/registrar-fila/` grava o número de uma linha.
`POST /api/v1/travel-requests/{id}/resultado-sdp/` grava Aprovada, Não aprovada, Cancelada ou Devolvida.
`GET/PUT /api/v1/sdp/modo-aprovacao/` lê e grava o modo.
`GET /api/v1/travel-requests/{id}/sdp-nova-sv/?viajante=` devolve o JSON de um viajante.
`POST /api/v1/travel-requests/{id}/numero-sv-sdp/` grava o número na viagem.
`GET/PUT /api/v1/sdp/mapa-rotulos/` lê e grava o mapa. Quem configura
(administrador ou SOF) é quem altera. `POST /api/v1/sdp/restaurar-mapa-rotulos/`
volta ao arquivo padrão.

## Calibrar quando chegar o HTML real

1. Abra a tela Nova SV no navegador e veja o texto ao lado de cada campo
   (ou o `placeholder` / `title`).
2. Em **Configuração → Rótulos da tela Nova SV**, acrescente esse texto na
   lista do campo. Exemplo: se o rótulo for “Finalidade”, troque `objetivo`
   para `["Objetivo da viagem", "Objetivo", "Finalidade"]`.
3. Se o campo não tiver rótulo legível, use `seletores`, com um seletor CSS
   estável, por exemplo `"matricula": "input[name=matricula]"`. Dá para fazer
   o mesmo dentro do campo, no objeto `{ "rotulos": ["Matrícula"], "seletor": "#idReal" }`.
4. Salve. Abra **Preenchimento no SDP** e arraste o botão Preencher SV de novo
   para a barra de marcadores do navegador. O mapa vai dentro do botão; mudar
   a configuração sem arrastar de novo não atualiza o botão antigo.
5. Liste vazia desliga aquele campo (o botão Preencher SV não procura e não
   conta como falta).
6. Treine na página fictícia (`/nova-sv-ficticia.html`) ou na tela real, só
   conferindo. O botão Preencher SV continua sem clicar em Encaminhar.

O build do portal (`npm run build` ou `npm run dev`) gera o JavaScript
minificado a partir de `bookmarklet/preencher-sdp.js`. O teste desse arquivo
está em `bookmarklet/preencher-sdp.test.mjs` (`npm run test:bookmarklet`) e
usa páginas HTML inventadas: o formulário (tabelas, listas e um frame) e a
tela que já mostra o número da SV.

## Viagem em grupo na fila

Quando a viagem é um grupo, cada viajante continua com a própria solicitação.
Ao enviar uma delas, as outras do mesmo grupo também vão para a fila. Cada
linha tem o número de SV, as diárias e o adiantamento daquela pessoa. Roteiro
e meio de transporte são os do grupo. O período é o do grupo, ou o próprio
quando a ida ou a volta da pessoa é diferente.

O menu **Painel da logística** reserva o veículo do grupo. A fila **Enviar ao
SDP** é a lista de viajantes. O botão Preencher SV preenche a tela Nova SV.

A cadeia do SDP vai até `0024_meio_retroativa`. O grupo entra em
`0021_grupo_viagem`. A junção das duas folhas é `0025_merge_grupo_viagem_sdp`.
