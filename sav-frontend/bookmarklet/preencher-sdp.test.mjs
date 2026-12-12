/**
 * O favorito contra uma página HTML fictícia (tabelas, selects e um frame).
 * Dados inventados. Não há clique em Encaminhar nem Salvar.
 */
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { JSDOM } from 'jsdom';
import {
  PREFIXO, PREFIXO_SV, aplicar, decodificar, documentos, escolherOpcao, iniciar, normalizar,
} from './preencher-sdp.js';

const mapa = JSON.parse(readFileSync(
  new URL('../../backend/apps/travel_requests/mapa_rotulos_sdp.json', import.meta.url),
  'utf8',
));
const html = readFileSync(new URL('./fixtures/nova-sv-ficticia.html', import.meta.url), 'utf8');

const payload = {
  versao: 'v1',
  campos: {
    tipo_viagem: 'Nacional',
    tipo_favorecido: 'Empregado',
    onus: 'Ônus da Embrapa',
    unidade_gestora: 'CNPMF',
    matricula: 'MAT-9001',
    cpf: '111.444.777-35',
    passaporte: 'XS1234567',
    nome_favorecido: 'Marina Costa Exemplo',
    objetivo: 'CONFERENCIA',
    ordenador: 'Helena Ordenadora Exemplo',
    unidade_executora: 'UEXE',
    plano_acao: 'PA-01',
    centro_custo: 'CC-77',
    fonte_recurso: '0100',
    meio_transporte: 'Aéreo',
    periodo_inicio: '2026-04-15',
    periodo_fim: '2026-04-17',
    roteiro: 'Cruz das Almas - Salvador',
    descricao: 'Participação em congresso de fruticultura',
    observacoes: 'Levar amostras fictícias.',
  },
  diarias: [{
    localidade: 'Salvador/BA',
    periodo_inicio: '2026-04-15',
    periodo_fim: '2026-04-17',
    quantidade: '2,5',
    justificativa: 'Meia diária no deslocamento.',
  }],
  adiantamentos: [{
    natureza: 'Hospedagem',
    justificativa: 'Hotel fictício',
    valor: '350,00',
  }],
  trechos: [
    { origem: 'SSA', destino: 'BSB', data: '2026-04-15' },
    { origem: 'BSB', destino: 'SSA', data: '2026-04-17' },
  ],
};

function textoPacote(dados) {
  return `${PREFIXO}${Buffer.from(JSON.stringify(dados), 'utf8').toString('base64')}`;
}

function pagina() {
  const dom = new JSDOM(html, {
    url: 'https://sdp.exemplo.local/nova-sv',
    pretendToBeVisual: true,
    runScripts: 'dangerously',
  });
  const iframe = dom.window.document.querySelector('#quadro-passaporte');
  const doc = iframe.contentDocument;
  if (!doc || !doc.getElementById('passaporte')) {
    doc.open();
    doc.write('<!DOCTYPE html><html><body><table><tr><td>Passaporte</td><td><input id="passaporte"></td></tr></table></body></html>');
    doc.close();
  }
  return dom;
}

test('normaliza acento e caixa', () => {
  assert.equal(normalizar('  Conferência '), 'conferencia');
  assert.equal(normalizar('Ônus da Embrapa'), 'onus da embrapa');
});

test('decodifica o prefixo com acento e ignora texto em volta', () => {
  const texto = `cole aqui\n${textoPacote({ campos: { objetivo: 'Dia-de-campo' } })}`;
  assert.equal(decodificar(texto).campos.objetivo, 'Dia-de-campo');
  assert.equal(decodificar('nada'), null);
  assert.equal(decodificar(`${PREFIXO}%%%`), null);
});

test('preenche a página fictícia pelo rótulo, inclusive o frame, e não envia', () => {
  const dom = pagina();
  const { document: doc, HTMLElement } = dom.window;
  let cliques = 0;
  const clickOriginal = HTMLElement.prototype.click;
  HTMLElement.prototype.click = function clicou() {
    cliques += 1;
    return clickOriginal.apply(this, arguments);
  };
  let eventos = 0;
  doc.getElementById('roteiro').addEventListener('input', () => { eventos += 1; });
  doc.getElementById('roteiro').addEventListener('change', () => { eventos += 1; });

  const docs = documentos(dom.window);
  assert.ok(docs.length >= 2, 'o passaporte está num frame do mesmo domínio');

  const resultado = aplicar(dom.window, payload, mapa);

  assert.equal(doc.getElementById('tipo-viagem').selectedOptions[0].text, 'Nacional');
  assert.equal(doc.getElementById('tipo-favorecido').value, 'Empregado');
  assert.equal(doc.getElementById('onus').selectedOptions[0].text, 'Ônus da Embrapa');
  assert.equal(doc.getElementById('ug').value, 'CNPMF');
  assert.equal(doc.getElementById('matricula').value, 'MAT-9001');
  assert.equal(doc.getElementById('cpf').value, '111.444.777-35');
  assert.equal(doc.getElementById('nome').value, 'Marina Costa Exemplo');
  assert.equal(doc.getElementById('objetivo').selectedOptions[0].text, 'Conferência');
  assert.equal(doc.getElementById('objetivo').value, 'conf');
  assert.equal(doc.getElementById('ordenador').value, 'Helena Ordenadora Exemplo');
  assert.equal(doc.getElementById('ue').value, 'UEXE');
  assert.equal(doc.getElementById('pa').value, 'PA-01');
  assert.equal(doc.getElementById('meio').value, 'Aéreo');
  assert.equal(doc.getElementById('inicio').value, '15/04/2026');
  assert.equal(doc.getElementById('fim').value, '2026-04-17');
  assert.equal(doc.getElementById('roteiro').value, 'Cruz das Almas - Salvador');
  assert.equal(doc.getElementById('descricao').value, 'Participação em congresso de fruticultura');
  assert.equal(doc.getElementById('obs').value, 'Levar amostras fictícias.');
  assert.equal(doc.getElementById('quadro-passaporte').contentDocument.getElementById('passaporte').value, 'XS1234567');

  assert.equal(doc.getElementById('d-loc').value, 'Salvador/BA');
  assert.equal(doc.getElementById('d-ini').value, '15/04/2026');
  assert.equal(doc.getElementById('d-qtd').value, '2,5');
  assert.equal(doc.getElementById('d-jus').value, 'Meia diária no deslocamento.');
  assert.equal(doc.getElementById('a-nat').value, 'Hospedagem');
  assert.equal(doc.getElementById('a-val').value, '350,00');
  assert.equal(doc.getElementById('t1-o').value, 'SSA');
  assert.equal(doc.getElementById('t1-data').value, '15/04/2026');
  assert.equal(doc.getElementById('t2-o').value, 'BSB');
  assert.equal(doc.getElementById('t2-d').value, 'SSA');
  assert.equal(doc.getElementById('t2-data').value, '17/04/2026');

  assert.equal(doc.getElementById('ug').style.backgroundColor, 'rgb(255, 243, 160)');
  assert.equal(doc.getElementById('ug').getAttribute('data-sagu-sdp'), 'preenchido');
  const celulaCentro = [...doc.querySelectorAll('td')].find((td) => td.textContent.trim() === 'Centro de custo');
  assert.equal(celulaCentro.getAttribute('data-sagu-sdp'), 'nao-encontrado');
  assert.equal(doc.getElementById('objetivo').getAttribute('data-sagu-sdp'), 'preenchido');

  assert.equal(resultado.preenchidos, 32);
  assert.equal(resultado.naoEncontrados, 2);
  assert.ok(resultado.faltas.includes('centro_custo'));
  assert.ok(resultado.faltas.includes('fonte_recurso'));

  const resumo = doc.getElementById('sagu-sdp-resumo').textContent;
  assert.match(resumo, /32 campos preenchidos, 2 não encontrados — confira e clique em Encaminhar você mesmo/);
  assert.equal(cliques, 0);
  assert.equal(dom.window.__envio || 0, 0);
  assert.equal(eventos, 2);
  assert.equal(doc.getElementById('encaminhar').textContent, 'Encaminhar');
});

test('lê a área de transferência e, se falhar, pede para colar', async () => {
  const dom = pagina();
  const texto = textoPacote(payload);
  dom.window.navigator.clipboard = { readText: async () => texto };
  dom.window.alert = () => { throw new Error('não deveria alertar'); };
  const ok = await iniciar(mapa, { window: dom.window });
  assert.equal(ok.preenchidos, 32);
  assert.equal(dom.window.document.getElementById('nome').value, 'Marina Costa Exemplo');

  const outro = pagina();
  let pediu = 0;
  outro.window.navigator.clipboard = { readText: async () => { throw new Error('negado'); } };
  outro.window.prompt = () => { pediu += 1; return texto; };
  outro.window.alert = () => {};
  const viaPrompt = await iniciar(mapa, { window: outro.window });
  assert.equal(pediu, 1);
  assert.equal(viaPrompt.preenchidos, 32);

  const semTexto = pagina();
  semTexto.window.navigator.clipboard = { readText: async () => 'outro texto' };
  semTexto.window.prompt = () => null;
  let alertou = '';
  semTexto.window.alert = (msg) => { alertou = msg; };
  const vazio = await iniciar(mapa, { window: semTexto.window });
  assert.equal(vazio.preenchidos, 0);
  assert.match(alertou, /SAGU-SDP:v1/);
});

test('select sem a opção fica vermelho e o código não chama click nem submit', () => {
  const dom = new JSDOM('<select id="s"><option>Nacional</option></select>', { url: 'https://sdp.exemplo.local/' });
  const select = dom.window.document.getElementById('s');
  assert.equal(escolherOpcao(select, 'nacional'), true);
  assert.equal(escolherOpcao(select, 'Intermunicipal'), false);

  const fonte = readFileSync(new URL('./preencher-sdp.js', import.meta.url), 'utf8');
  assert.doesNotMatch(fonte, /\.click\s*\(/);
  assert.doesNotMatch(fonte, /\.submit\s*\(/);
});

test('o pacote minificado do build também preenche', async () => {
  const esbuild = await import('esbuild');
  const gerado = await esbuild.build({
    entryPoints: [new URL('./preencher-sdp.js', import.meta.url).pathname],
    bundle: true,
    minify: true,
    format: 'iife',
    globalName: 'SaguSdp',
    write: false,
    target: ['es2018'],
    legalComments: 'none',
  });
  const codigo = gerado.outputFiles[0].text;
  assert.doesNotMatch(codigo, /\.click\s*\(/);
  assert.doesNotMatch(codigo, /\.submit\s*\(/);
  const dom = pagina();
  dom.window.eval(codigo);
  const resultado = dom.window.SaguSdp.aplicar(dom.window, payload, mapa);
  assert.equal(resultado.preenchidos, 32);
  assert.equal(dom.window.document.getElementById('roteiro').value, 'Cruz das Almas - Salvador');
  assert.match(dom.window.document.getElementById('sagu-sdp-resumo').textContent, /confira e clique em Encaminhar você mesmo/);
});

test('numa página que já mostra a SV, copia o número e não envia', async () => {
  const htmlNumero = `<!DOCTYPE html><html><body>
    <h1>SV gerada — página fictícia</h1>
    <p>Número da SV: CNPMF-000004/2026</p>
    <button type="submit" id="encaminhar" onclick="window.__envio=(window.__envio||0)+1">Encaminhar</button>
    <button type="submit" id="salvar">Salvar</button>
  </body></html>`;
  const dom = new JSDOM(htmlNumero, { url: 'https://sdp.exemplo.local/sv/1', runScripts: 'dangerously' });
  let cliques = 0;
  dom.window.HTMLElement.prototype.click = () => { cliques += 1; };
  dom.window.localStorage.setItem('sagu-sdp-id', 'viajante:11111111-1111-1111-1111-111111111111');
  let escrito = '';
  dom.window.navigator.clipboard = {
    readText: async () => '',
    writeText: async (t) => { escrito = t; },
  };
  const r = await iniciar(mapa, { window: dom.window });
  assert.equal(r.capturado, true);
  assert.equal(r.numero, 'CNPMF-000004/2026');
  assert.equal(escrito, `${PREFIXO_SV}viajante:11111111-1111-1111-1111-111111111111:CNPMF-000004/2026`);
  assert.match(dom.window.document.getElementById('sagu-sdp-resumo').textContent, /número copiado, cole no SAGU/);
  assert.equal(cliques, 0);
  assert.equal(dom.window.__envio || 0, 0);

  const dois = new JSDOM(`<body><p>CNPMF-000004/2026</p><p>CNPMF-000009/2026</p></body>`, {
    url: 'https://sdp.exemplo.local/sv/2',
  });
  let escolha = '';
  dois.window.prompt = () => '2';
  dois.window.navigator.clipboard = {
    readText: async () => '',
    writeText: async (t) => { escolha = t; },
  };
  const segundo = await iniciar(mapa, { window: dois.window });
  assert.equal(segundo.numero, 'CNPMF-000009/2026');
  assert.match(escolha, /CNPMF-000009\/2026$/);
});
