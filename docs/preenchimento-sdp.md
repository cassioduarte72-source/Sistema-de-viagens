# Preenchimento assistido da tela Nova SV (SDP)

Durante a transição, a unidade lança a viagem no SAGU e a Sede continua no SDP
(`https://sistemas.sede.embrapa.br/sdp/`). O SDP não tem API e não será alterado.
O SAGU só prepara os dados. A pessoa confere na tela Nova SV e ela mesma clica
em Encaminhar.

## O que acontece

1. Na viagem, **Copiar para o SDP** grava na área de transferência um texto
   `SAGU-SDP:v1:` seguido do JSON em base64. O JSON traz tipo de viagem
   (Nacional ou Internacional), tipo de favorecido (Empregado, Colaborador
   Brasileiro ou Colaborador Estrangeiro), ônus, unidade gestora, matrícula,
   CPF, passaporte, objetivo, ordenador, unidade executora, plano de ação,
   centro de custo, fonte de recurso, meio de transporte, período, roteiro,
   descrição, observações, diárias (localidade, período, quantidade em passos
   de 0,5 e justificativa), outros adiantamentos e trechos aéreos.
2. O favorito **Preencher Nova SV do SDP** (página Preenchimento no SDP) lê
   esse texto. Se o navegador bloquear a área de transferência, ele abre uma
   janela para colar. Ele procura cada campo pelo texto do rótulo: `label`,
   célula anterior da tabela, placeholder ou `title`. Também olha o cabeçalho
   da coluna, para as tabelas de diárias, adiantamentos e trechos. Procura nos
   frames do mesmo domínio e ignora frame de outro site.
3. Em lista (`select`), a opção é escolhida pelo texto sem acento e sem
   diferença de maiúsculas. O favorito dispara `input` e `change`.
4. Campo preenchido fica amarelo. Campo não achado fica vermelho (o rótulo,
   quando existe na página). Um quadro diz
   “X campos preenchidos, Y não encontrados — confira e clique em Encaminhar você mesmo”.
5. O favorito não clica em Encaminhar, Salvar nem em qualquer botão, e não
   envia o formulário.
6. A pessoa cola o número da SV (`CNPMF-000004/2026`, formato
   `UNIDADE-NNNNNN/AAAA`) de volta na viagem. O SAGU guarda o número e a data
   do registro.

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
| Montagem do JSON e do número | `backend/apps/travel_requests/sdp_preenchimento.py` |
| Mapa padrão de rótulos | `backend/apps/travel_requests/mapa_rotulos_sdp.json` |
| Mapa gravado pela tela | tabela `sdp_rotulo_mapas` |
| Fonte do favorito | `sav-frontend/bookmarklet/preencher-sdp.js` |
| Favorito minificado (no build do Vite) | `sav-frontend/public/preencher-sdp.min.js` |
| Página fictícia para treino | `sav-frontend/bookmarklet/fixtures/nova-sv-ficticia.html` |

`GET /api/v1/travel-requests/{id}/sdp-nova-sv/` devolve o JSON e o texto.
`POST /api/v1/travel-requests/{id}/numero-sv-sdp/` grava o número.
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
usa uma página HTML inventada, com tabelas, listas e um frame.
