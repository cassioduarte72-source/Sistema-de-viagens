/**
 * O botão Preencher SV contra uma página HTML fictícia (tabelas e selects).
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
    matricula: '900001',
    cpf: '900.000.001-75',
    passaporte: '',
    nome_favorecido: 'André Lima Exemplo',
    objetivo: 'CONFERENCIA',
    ordenador: 'Helena Ordenadora Exemplo',
    unidade_executora: 'UEXE',
    plano_acao: 'PA-01',
    centro_custo: 'CC-77',
    fonte_recurso: '0100',
    valor_estimado_bt: '890,00',
    periodo_inicio: '2026-04-15',
    periodo_fim: '2026-04-17',
    roteiro: 'Cruz das Almas - Salvador',
    descricao: 'Participação em congresso de fruticultura',
    observacoes: 'Levar amostras fictícias.\nData fictícia anterior a hoje.',
    meio_transporte: 'Aereo',
  },
  diarias: [{
    localidade: 'Salvador/BA',
    periodo_inicio: '2026-04-15',
    periodo_fim: '2026-04-17',
    quantidade: '2,5',
    justificativa: 'Meia diária no deslocamento.',
    valor_base: '160,00',
    fator: '1',
  }],
  adiantamentos: [{
    natureza: 'Hospedagem',
    justificativa: 'Hotel fictício',
    valor: '350,00',
  }],
  trechos: [
    { origem: 'SSA', destino: 'BSB', data: '2026-04-15', cia: 'G3', voo: '1842', observacao: 'Ida fictícia' },
    { origem: 'BSB', destino: 'SSA', data: '2026-04-17', cia: 'G3', voo: '1843', observacao: 'Volta fictícia' },
  ],
  objetivos: [{ descricao: 'Conferência' }],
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
  dom.window.alert = (msg) => {
    dom.window.__alertas = (dom.window.__alertas || []).concat(String(msg));
  };
  return dom;
}

function abrirFormulario(dom) {
  const doc = dom.window.document;
  const clique = new dom.window.MouseEvent('click', { bubbles: true });
  doc.getElementById('lupa-empregado').dispatchEvent(clique);
  const radio = doc.querySelector('#popup-empregado input[type=radio]');
  radio.checked = true;
  radio.dispatchEvent(new dom.window.Event('change', { bubbles: true }));
  doc.getElementById('fechar-pesquisa').dispatchEvent(clique);
  doc.getElementById('continuar').dispatchEvent(clique);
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

test('no passo da pesquisa, orienta e não abre o popup', async () => {
  const dom = pagina();
  const doc = dom.window.document;
  let cliques = 0;
  ['lupa-empregado', 'fechar-pesquisa', 'continuar', 'pesquisar-empregado'].forEach((id) => {
    doc.getElementById(id).addEventListener('click', () => { cliques += 1; });
  });
  let copiado = '';
  dom.window.navigator.clipboard = { writeText: async (texto) => { copiado = texto; } };
  const resultado = await aplicar(dom.window, payload, mapa);
  assert.equal(resultado.passo, 'pesquisa');
  assert.equal(resultado.preenchidos, 0);
  assert.equal(doc.getElementById('form-sv').hidden, true);
  assert.match(doc.getElementById('sagu-sdp-resumo').textContent, /não abre o popup/);
  assert.match(doc.getElementById('sagu-sdp-resumo').textContent, /900001/);
  doc.getElementById('sagu-copiar-matricula').dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  await new Promise((resolve) => { setTimeout(resolve, 0); });
  assert.equal(copiado, '900001');
  assert.equal(cliques, 0);
});

test('reconhece o passo 1 pelo rótulo Empregado e não aperta OK', async () => {
  const dom = new JSDOM(`<title>Solicitação de Viagem Nacional para Empregado</title>
    <label>Empregado</label><input><button type="button" id="ok">OK</button>`, {
    url: 'https://sdp.exemplo.local/passo-1',
  });
  let apertou = 0;
  dom.window.document.getElementById('ok').addEventListener('click', () => { apertou += 1; });
  const resultado = await aplicar(dom.window, payload, mapa);
  assert.equal(resultado.passo, 'pesquisa');
  assert.equal(apertou, 0);
});

test('ignora página com outro título', async () => {
  const dom = new JSDOM('<title>Outra tela</title><label>Nome</label><input>', {
    url: 'https://sdp.exemplo.local/outra',
  });
  const resultado = await aplicar(dom.window, payload, mapa);
  assert.equal(resultado.passo, 'desconhecida');
  assert.equal(resultado.preenchidos, 0);
});

test('preenche a tela fictícia da Nova SV pelo rótulo e não envia', async () => {
  const dom = pagina();
  abrirFormulario(dom);
  const { document: doc } = dom.window;
  let enviou = 0;
  doc.getElementById('encaminhar').addEventListener('click', () => { enviou += 1; });
  doc.getElementById('salvar').addEventListener('click', () => { enviou += 1; });
  doc.getElementById('roteiro').addEventListener('input', () => { enviou += 0; });

  const resultado = await aplicar(dom.window, payload, mapa);

  assert.equal(doc.getElementById('nome-favorecido').textContent, 'André Lima Exemplo');
  assert.equal(doc.getElementById('matricula-favorecido').textContent, '900001');
  assert.equal(doc.getElementById('meio').value, 'Aéreo');
  assert.equal(doc.getElementById('periodo-inicio').value, '15/04/2026');
  assert.equal(doc.getElementById('periodo-fim').value, '17/04/2026');
  assert.equal(doc.getElementById('roteiro').value, 'Cruz das Almas - Salvador');
  assert.equal(doc.getElementById('descricao').value, 'Participação em congresso de fruticultura');
  assert.equal(doc.getElementById('observacoes').value, 'Levar amostras fictícias.\nData fictícia anterior a hoje.');
  assert.match(doc.getElementById('sagu-sdp-resumo').textContent, /clique em OK/);
  assert.ok((dom.window.__alertas || []).some((msg) => msg.includes('retroativa')));
  assert.equal(doc.querySelector('#tabela-objetivos select').selectedOptions[0].text, 'Conferência');
  assert.equal(doc.getElementById('unidade-executora').value, 'UEXE');
  assert.equal(doc.getElementById('plano-acao').value, 'PA-01');
  assert.equal(doc.getElementById('centro-custo').value, 'CC-77');
  assert.equal(doc.getElementById('fonte').value, '0100');
  assert.equal(doc.querySelector('#tabela-diarias .localidade').value, 'Salvador/BA');
  assert.equal(doc.querySelector('#tabela-diarias .qtd').value, '2,5');
  assert.equal(doc.querySelector('#tabela-diarias .base').value, '160,00');
  assert.equal(doc.querySelector('#tabela-adiantamentos .natureza').value, 'Hospedagem');
  assert.equal(doc.querySelector('#tabela-passagens .origem').value, 'SSA');
  assert.equal(doc.querySelectorAll('#tabela-passagens tr.modelo, #tabela-passagens tr').length > 2, true);
  assert.equal(doc.getElementById('valor-bt').value, '890,00');
  assert.ok(resultado.manuais.some((item) => item.includes('lupa')));
  assert.match(doc.getElementById('sagu-sdp-resumo').textContent, /confira e clique em Encaminhar você mesmo/);
  assert.equal(enviou, 0);
  assert.equal(dom.window.__envio || 0, 0);
});

test('data que não está na lista fica para escolha manual', async () => {
  const dom = pagina();
  abrirFormulario(dom);
  const fora = {
    ...payload,
    campos: { ...payload.campos, periodo_inicio: '2026-04-18', periodo_fim: '2026-04-20' },
  };
  const resultado = await aplicar(dom.window, fora, mapa);
  assert.equal(dom.window.document.getElementById('periodo-inicio').value, '');
  assert.ok(resultado.manuais.some((item) => item.includes('não está na lista')));
  assert.equal(dom.window.document.getElementById('periodo-fim').value, '20/04/2026');
});

test('lê a área de transferência e, se falhar, pede para colar', async () => {
  const dom = pagina();
  abrirFormulario(dom);
  const texto = textoPacote(payload);
  dom.window.navigator.clipboard = { readText: async () => texto };
  dom.window.alert = (msg) => {
    if (!String(msg).includes('retroativa')) throw new Error(msg);
  };
  const ok = await iniciar(mapa, { window: dom.window });
  assert.ok(ok.preenchidos > 10);
  assert.equal(dom.window.document.getElementById('roteiro').value, 'Cruz das Almas - Salvador');

  const outro = pagina();
  abrirFormulario(outro);
  let pediu = 0;
  outro.window.navigator.clipboard = { readText: async () => { throw new Error('negado'); } };
  outro.window.prompt = () => { pediu += 1; return texto; };
  outro.window.alert = () => {};
  const viaPrompt = await iniciar(mapa, { window: outro.window });
  assert.equal(pediu, 1);
  assert.ok(viaPrompt.preenchidos > 10);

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
  const datas = new JSDOM('<select id="d"><option>15/04/2026</option></select>', {
    url: 'https://sdp.exemplo.local/datas',
  }).window.document.getElementById('d');
  assert.equal(escolherOpcao(datas, '2026-04-15'), true);
  assert.equal(datas.value, '15/04/2026');
  assert.equal(escolherOpcao(datas, '2026-04-18'), false);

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
  abrirFormulario(dom);
  dom.window.eval(codigo);
  const resultado = await dom.window.SaguSdp.aplicar(dom.window, payload, mapa);
  assert.ok(resultado.preenchidos > 10);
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
