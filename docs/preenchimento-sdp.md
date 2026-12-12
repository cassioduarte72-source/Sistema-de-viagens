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
   JSON daquele viajante (e o id da linha). O favorito preenche a Nova SV.
   A pessoa da logística confere e ela mesma clica em Encaminhar.
4. Se o favorito for clicado numa página do SDP que já mostre um número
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

O solicitante não vê **Copiar para o SDP**, a menos que em Configuração se
marque “Solicitante também pode copiar para o SDP”.

O modo **Aprovação no SDP** fica em Configuração e vem ligado. Desligado, a
fila não recebe viagens e vale a aprovação própria do SAGU (para uma unidade
que no futuro não use o SDP).

## O que o favorito preenche

O JSON traz tipo de viagem (Nacional ou Internacional), tipo de favorecido
(Empregado, Colaborador Brasileiro ou Colaborador Estrangeiro), ônus, unidade
gestora, matrícula, CPF, passaporte, objetivo, ordenador, unidade executora,
plano de ação, centro de custo, fonte de recurso, meio de transporte, período,
roteiro, descrição, observações, diárias, outros adiantamentos e trechos aéreos.

O favorito procura cada campo pelo texto do rótulo (`label`, célula anterior,
placeholder ou `title`) e pelo cabeçalho da coluna. Procura nos frames do
mesmo domínio. Em lista, escolhe a opção pelo texto sem acento e sem diferença
de maiúsculas, e dispara `input` e `change`. Campo preenchido fica amarelo;
o que não achar fica vermelho. O quadro diz
“X campos preenchidos, Y não encontrados — confira e clique em Encaminhar você mesmo”.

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
| Fonte do favorito | `sav-frontend/bookmarklet/preencher-sdp.js` |
| Favorito minificado (no build do Vite) | `sav-frontend/public/preencher-sdp.min.js` |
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
4. Salve. Abra **Preenchimento no SDP** e arraste o favorito de novo para a
   barra. O mapa vai dentro do favorito; mudar a configuração sem arrastar
   de novo não atualiza o favorito antigo.
5. Liste vazia desliga aquele campo (o favorito não procura e não conta como
   falta).
6. Treine na página fictícia (`/nova-sv-ficticia.html`) ou na tela real, só
   conferindo. O favorito continua sem clicar em Encaminhar.

O build do portal (`npm run build` ou `npm run dev`) gera o JavaScript
minificado a partir de `bookmarklet/preencher-sdp.js`. O teste desse arquivo
está em `bookmarklet/preencher-sdp.test.mjs` (`npm run test:bookmarklet`) e
usa páginas HTML inventadas: o formulário (tabelas, listas e um frame) e a
tela que já mostra o número da SV.

## Painel da logística (viagem em grupo)

O outro pull request (viagem em grupo) tem `PainelLogistica.jsx`, no menu
**Painel da logística**, para reservar um veículo do grupo. Esta fila é outro
trabalho da mesma equipe e não depende daquele código. No merge, o componente
entra como aba daquele painel:

```jsx
import FilaEnviarSdp from './FilaEnviarSdp';

{aba === 'sdp' && <FilaEnviarSdp user={user} embutida />}
```

A migração da fila é `0022_fila_sv_sdp` e depende de `0021_numero_sv_sdp`.
O pull request do grupo cria outra `0021`. No merge, o Django pede uma
migração de junção entre as duas.
