/**
 * Botão Preencher SV: preenche a tela Nova SV do SDP a partir do texto copiado no SAGU.
 *
 * Não clica em Encaminhar, Salvar nem em qualquer botão. Não envia o formulário.
 * A pessoa confere os campos amarelos e clica em Encaminhar ela mesma.
 *
 * O mapa (rótulos e seletores) entra em `iniciar(mapa)` e vai embutido no
 * botão Preencher SV gerado pela tela Preenchimento no SDP.
 */

export const PREFIXO = 'SAGU-SDP:v1:';
export const PREFIXO_SV = 'SAGU-SV:';

const AMARELO = '#fff3a0';
const BORDA_AMARELA = '#e6b800';
const VERMELHO = '#ffd6d6';
const BORDA_VERMELHA = '#b3261e';

export function normalizar(texto) {
  return String(texto || '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

function janelaRaiz(win) {
  try {
    if (win.top && win.top.document) return win.top;
  } catch {
    /* frame de outro domínio: segue na janela atual */
  }
  return win;
}

export function documentos(win) {
  const raiz = janelaRaiz(win);
  const vistos = new Set();
  const lista = [];
  function visitar(janela) {
    let doc;
    try {
      doc = janela.document;
    } catch {
      return;
    }
    if (!doc || vistos.has(doc)) return;
    vistos.add(doc);
    lista.push(doc);
    const quadros = doc.querySelectorAll('iframe, frame');
    quadros.forEach((quadro) => {
      try {
        if (quadro.contentWindow) visitar(quadro.contentWindow);
      } catch {
        /* outro domínio */
      }
    });
  }
  visitar(raiz);
  return lista;
}

function textoDe(el) {
  if (!el) return '';
  return String(el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim();
}

function textoProprio(el) {
  let s = '';
  for (const n of el.childNodes) {
    if (n.nodeType === 3) s += n.nodeValue;
  }
  return s.replace(/\s+/g, ' ').trim();
}

function cssEscape(valor) {
  if (typeof CSS !== 'undefined' && CSS.escape) return CSS.escape(valor);
  return String(valor).replace(/[^a-zA-Z0-9_-]/g, '\\$&');
}

function rotuloColuna(el) {
  const celula = el.closest('td');
  if (!celula || !celula.parentElement) return '';
  const linha = celula.parentElement;
  const indice = Array.prototype.indexOf.call(linha.children, celula);
  const tabela = celula.closest('table');
  if (!tabela || indice < 0) return '';
  const cabecalho = tabela.querySelector('tr');
  if (!cabecalho || cabecalho === linha) return '';
  const titulo = cabecalho.children[indice];
  return titulo ? textoDe(titulo) : '';
}

function rotulosDe(el) {
  const doc = el.ownerDocument;
  const achados = [];
  function add(valor) {
    const t = String(valor || '').replace(/\s+/g, ' ').trim();
    if (t) achados.push(t);
  }
  if (el.id) {
    try {
      const lab = doc.querySelector(`label[for="${cssEscape(el.id)}"]`);
      if (lab) add(textoDe(lab));
    } catch {
      /* id que não entra num seletor */
    }
  }
  let pai = el.parentElement;
  while (pai) {
    if (pai.tagName === 'LABEL') {
      add(textoDe(pai));
      break;
    }
    pai = pai.parentElement;
  }
  const celula = el.closest('td, th');
  if (celula && celula.previousElementSibling) add(textoDe(celula.previousElementSibling));
  add(rotuloColuna(el));
  add(el.getAttribute('placeholder'));
  add(el.getAttribute('title'));
  add(el.getAttribute('aria-label'));
  return achados;
}

function ehCampo(el) {
  if (!el || el.disabled) return false;
  const tag = el.tagName;
  if (tag === 'SELECT' || tag === 'TEXTAREA') return true;
  if (tag !== 'INPUT') return false;
  const tipo = (el.getAttribute('type') || 'text').toLowerCase();
  return !['hidden', 'submit', 'button', 'reset', 'image', 'file', 'checkbox', 'radio'].includes(tipo);
}

function controlesEm(docs, container) {
  const todos = [];
  docs.forEach((doc) => {
    doc.querySelectorAll('input, select, textarea').forEach((el) => {
      if (!ehCampo(el)) return;
      if (container && !container.contains(el)) return;
      todos.push(el);
    });
  });
  return todos;
}

function specDe(entrada) {
  if (Array.isArray(entrada)) return { rotulos: entrada.filter(Boolean), seletor: '', lupa: false };
  if (entrada && typeof entrada === 'object') {
    return {
      rotulos: Array.isArray(entrada.rotulos) ? entrada.rotulos.filter(Boolean) : [],
      seletor: entrada.seletor || '',
      lupa: Boolean(entrada.lupa),
    };
  }
  return { rotulos: [], seletor: '', lupa: false };
}

function combina(rotulos, sinonimos) {
  const alvos = sinonimos.map(normalizar).filter(Boolean);
  return rotulos.some((rotulo) => alvos.includes(normalizar(rotulo)));
}

function acharControle(controles, spec, usados, seletorExtra) {
  const seletor = spec.seletor || seletorExtra || '';
  if (seletor) {
    for (const el of controles) {
      if (usados.has(el)) continue;
      try {
        if (el.matches(seletor)) return el;
      } catch {
        break;
      }
    }
  }
  if (!spec.rotulos.length) return null;
  for (const el of controles) {
    if (usados.has(el)) continue;
    if (combina(rotulosDe(el), spec.rotulos)) return el;
  }
  return null;
}

function acharContainer(docs, ancoras) {
  const alvos = (ancoras || []).map(normalizar).filter(Boolean);
  if (!alvos.length) return null;
  for (const doc of docs) {
    const candidatos = doc.querySelectorAll('h1,h2,h3,h4,h5,legend,caption,p,div,span,td,th');
    for (const el of candidatos) {
      const t = normalizar(textoProprio(el));
      if (!t || t.length > 80) continue;
      if (!alvos.some((ancora) => t === ancora)) continue;
      let irmao = el.nextElementSibling;
      while (irmao && !['TABLE', 'FIELDSET', 'DIV', 'TBODY'].includes(irmao.tagName)) {
        irmao = irmao.nextElementSibling;
      }
      if (irmao && irmao.querySelector('input, select, textarea')) return irmao;
      const tabela = el.closest('table');
      if (tabela && tabela.querySelector('input, select, textarea')) return tabela;
      if (el.parentElement && el.parentElement.querySelector('input, select, textarea')) {
        return el.parentElement;
      }
    }
  }
  return null;
}

function dataChave(texto) {
  const bruto = String(texto || '').trim();
  let encontrado = /^(\d{4})-(\d{2})-(\d{2})/.exec(bruto);
  if (encontrado) return `${encontrado[3]}/${encontrado[2]}/${encontrado[1]}`;
  encontrado = /^(\d{2})\/(\d{2})\/(\d{4})/.exec(bruto);
  if (encontrado) return `${encontrado[1]}/${encontrado[2]}/${encontrado[3]}`;
  return '';
}

export function escolherOpcao(select, valor) {
  const alvo = normalizar(valor);
  const alvoData = dataChave(valor);
  if (!alvo && !alvoData) return false;
  const opcoes = Array.from(select.options || []);
  const exata = opcoes.find((op) => {
    if (alvo && (normalizar(op.text) === alvo || normalizar(op.value) === alvo)) return true;
    if (!alvoData) return false;
    return dataChave(op.text) === alvoData || dataChave(op.value) === alvoData;
  });
  if (!exata) return false;
  select.value = exata.value;
  return true;
}

function valorParaCampo(el, valor) {
  const texto = String(valor).trim();
  const tipo = (el.getAttribute('type') || el.type || '').toLowerCase();
  const iso = /^(\d{4})-(\d{2})-(\d{2})$/.exec(texto);
  if (tipo === 'date') {
    if (iso) return texto;
    const br = /^(\d{2})\/(\d{2})\/(\d{4})$/.exec(texto);
    if (br) return `${br[3]}-${br[2]}-${br[1]}`;
    return texto;
  }
  if (iso && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA')) {
    return `${iso[3]}/${iso[2]}/${iso[1]}`;
  }
  return texto;
}

function disparar(el) {
  const Evento = el.ownerDocument.defaultView.Event;
  try {
    el.dispatchEvent(new Evento('input', { bubbles: true }));
    el.dispatchEvent(new Evento('change', { bubbles: true }));
  } catch {
    /* O SDP pode abrir um alert() nativo ao mudar a data. O usuário clica em OK. */
  }
}

function definirValor(el, valor) {
  if (el.tagName === 'SELECT') {
    const ok = escolherOpcao(el, valor);
    if (ok) disparar(el);
    return ok;
  }
  const texto = valorParaCampo(el, valor);
  const win = el.ownerDocument.defaultView;
  const proto = el.tagName === 'TEXTAREA'
    ? win.HTMLTextAreaElement.prototype
    : win.HTMLInputElement.prototype;
  const desc = Object.getOwnPropertyDescriptor(proto, 'value');
  if (desc && desc.set) desc.set.call(el, texto);
  else el.value = texto;
  disparar(el);
  return true;
}

function pintar(el, fundo, borda, marca) {
  el.style.backgroundColor = fundo;
  el.style.outline = `3px solid ${borda}`;
  el.setAttribute('data-sagu-sdp', marca);
}

function marcarRotulo(docs, sinonimos) {
  const alvos = sinonimos.map(normalizar).filter(Boolean);
  if (!alvos.length) return;
  for (const doc of docs) {
    const els = doc.querySelectorAll('label, td, th, legend');
    for (const el of els) {
      const t = normalizar(textoProprio(el) || textoDe(el));
      if (alvos.includes(t)) {
        pintar(el, VERMELHO, BORDA_VERMELHA, 'nao-encontrado');
        return;
      }
    }
  }
}

function linhaResumo(box, titulo, itens, cor) {
  if (!itens.length) return;
  const bloco = docSeguro(box);
  bloco.style.marginTop = '8px';
  bloco.style.color = cor;
  bloco.textContent = `${titulo}: ${itens.join('; ')}`;
  box.appendChild(bloco);
}

function docSeguro(box) {
  return box.ownerDocument.createElement('div');
}

function mostrarResumo(doc, preenchidos, manuais, semDado) {
  const antigo = doc.getElementById('sagu-sdp-resumo');
  if (antigo) antigo.remove();
  const box = doc.createElement('div');
  box.id = 'sagu-sdp-resumo';
  box.setAttribute('role', 'status');
  const linha = doc.createElement('div');
  linha.textContent = `${preenchidos} campos preenchidos, ${manuais.length} para conferir na mão, ${semDado.length} que o SAGU não tinha — confira e clique em Encaminhar você mesmo`;
  box.appendChild(linha);
  linhaResumo(box, 'Conferir na mão', manuais, '#ffe08a');
  linhaResumo(box, 'O SAGU não tinha', semDado, '#ffd0d0');
  box.style.cssText = [
    'position:fixed', 'bottom:16px', 'right:16px', 'z-index:2147483647',
    'background:#14532d', 'color:#fff', 'padding:14px 16px', 'border-radius:10px',
    'max-width:460px', 'font:14px/1.45 Arial,sans-serif',
    'box-shadow:0 8px 24px rgba(0,0,0,.3)',
  ].join(';');
  (doc.body || doc.documentElement).appendChild(box);
}

const BOTOES_PROIBIDOS = ['encaminhar', 'salvar', 'voltar'];

function acionar(el) {
  const Evento = el.ownerDocument.defaultView.MouseEvent;
  el.dispatchEvent(new Evento('click', { bubbles: true }));
}

function botaoMais(raiz) {
  if (!raiz) return null;
  const botoes = raiz.querySelectorAll('button, a');
  for (const botao of botoes) {
    const cru = (textoDe(botao) || botao.value || '').trim();
    if (cru === '+' || cru === '＋') return botao;
    const texto = normalizar(cru);
    if (BOTOES_PROIBIDOS.includes(texto)) continue;
    if (texto === 'adicionar') return botao;
  }
  return null;
}

function linhasDeDados(container) {
  return [...container.querySelectorAll('tr')].filter((tr) => (
    tr.querySelector('input, select, textarea') && !tr.querySelector('th')
  ));
}

function garantirLinhas(container, quantidade) {
  if (!container || quantidade < 1) return;
  const secao = container.parentElement || container;
  let guarda = 0;
  while (linhasDeDados(container).length < quantidade && guarda < 8) {
    const botao = botaoMais(secao) || botaoMais(container);
    if (!botao) break;
    acionar(botao);
    guarda += 1;
  }
}

function vazio(valor) {
  return valor === undefined || valor === null || String(valor).trim() === '';
}

function textoDaTela(docs) {
  return docs.map((doc) => normalizar((doc.body || doc.documentElement)?.textContent || '')).join(' ');
}

function conferirFavorecido(docs, campos) {
  const nome = normalizar(campos.nome_favorecido);
  const matricula = normalizar(campos.matricula);
  if (!nome && !matricula) return [];
  const tela = textoDaTela(docs);
  const bate = (nome && tela.includes(nome)) || (matricula && tela.includes(matricula));
  if (bate) return [];
  const quem = campos.nome_favorecido || campos.matricula;
  return [`Favorecido da tela não bate com ${quem}. Confira antes de encaminhar.`];
}

function estaVisivel(el) {
  let no = el;
  while (no && no.nodeType === 1) {
    if (no.hidden) return false;
    no = no.parentElement;
  }
  return true;
}

function controlesData(alvo) {
  return [...alvo.querySelectorAll('input, select')].filter((el) => {
    if (!estaVisivel(el) || el.disabled) return false;
    if (el.tagName === 'SELECT') return true;
    const tipo = (el.getAttribute('type') || el.type || '').toLowerCase();
    return !['checkbox', 'radio', 'hidden', 'button', 'submit', 'file'].includes(tipo);
  });
}

function preencherPeriodo(docs, inicio, fim, usados) {
  const feitos = [];
  const ausentes = [];
  if (vazio(inicio) && vazio(fim)) return { feitos, ausentes };
  for (const doc of docs) {
    const cels = doc.querySelectorAll('td, th, label');
    for (const cel of cels) {
      if (!estaVisivel(cel)) continue;
      const rotulo = normalizar(textoProprio(cel) || '');
      if (rotulo !== 'periodo') continue;
      const tabela = cel.closest('table');
      if (tabela && normalizar(textoDe(tabela)).includes('qtd')) continue;
      const alvo = cel.nextElementSibling || cel.parentElement;
      if (!alvo) continue;
      const camposData = controlesData(alvo).filter((el) => !usados.has(el));
      if (camposData.length < 1) continue;
      [
        [camposData[0], inicio, 'periodo_inicio', 'Data de ida'],
        [camposData[1], fim, 'periodo_fim', 'Data de volta'],
      ].forEach(([el, valor, chave, nome]) => {
        if (!el || vazio(valor)) return;
        const ok = definirValor(el, String(valor));
        usados.add(el);
        if (ok) {
          pintar(el, AMARELO, BORDA_AMARELA, 'preenchido');
          feitos.push(chave);
        } else {
          pintar(el, VERMELHO, BORDA_VERMELHA, 'nao-encontrado');
          ausentes.push(`${nome}: ${valorParaCampo(el, valor)} não está na lista. Escolha na mão.`);
        }
      });
      return { feitos, ausentes };
    }
  }
  return { feitos, ausentes };
}

const TITULO_TELA = 'solicitacao de viagem nacional para empregado';

function tituloDaTela(docs) {
  const doc = docs[0];
  return normalizar((doc && doc.title) || '');
}

function rotuloVisivel(docs, nomes) {
  const alvos = nomes.map(normalizar);
  for (const doc of docs) {
    const els = doc.querySelectorAll('td, th, label, legend, span, h1, h2, h3');
    for (const el of els) {
      if (!estaVisivel(el)) continue;
      const texto = normalizar(textoProprio(el) || '');
      if (alvos.includes(texto)) return true;
    }
  }
  return false;
}

export function telaReconhecida(docs) {
  if (!tituloDaTela(docs).includes(TITULO_TELA)) return false;
  return rotuloVisivel(docs, ['meio de transporte', 'roteiro', 'nome', 'empregado', 'matricula', 'favorecido']);
}

export function formularioCompleto(docs) {
  return rotuloVisivel(docs, ['meio de transporte', 'roteiro']);
}

export function passoPesquisa(docs) {
  if (formularioCompleto(docs)) return false;
  return rotuloVisivel(docs, ['nome', 'empregado', 'matricula']);
}

function campoPeriodoUtil(docs) {
  for (const doc of docs) {
    const cels = doc.querySelectorAll('td, th, label');
    for (const cel of cels) {
      if (!estaVisivel(cel)) continue;
      if (normalizar(textoProprio(cel) || '') !== 'periodo') continue;
      const alvo = cel.nextElementSibling || cel.parentElement;
      if (alvo && controlesData(alvo).length) return true;
    }
  }
  return false;
}

function ocupado(docs) {
  return docs.some((doc) => {
    const marca = doc.querySelector('[aria-busy="true"]');
    if (marca && estaVisivel(marca)) return true;
    const spinner = doc.querySelector('.sagu-spinner');
    return Boolean(spinner && !spinner.hidden && estaVisivel(spinner));
  });
}

function esperarRecarga(win) {
  return new Promise((resolve) => {
    let viuOcupado = false;
    const inicio = Date.now();
    const ver = () => {
      const docs = documentos(win);
      const espera = ocupado(docs);
      const pronto = campoPeriodoUtil(docs);
      if (espera) viuOcupado = true;
      const passou = Date.now() - inicio;
      const estourou = passou > 8000;
      if (estourou || (pronto && !espera && (viuOcupado || passou > 40))) {
        resolve({ recarregou: viuOcupado, pronto, estourou });
        return;
      }
      if (!espera && !pronto && passou > 80 && !viuOcupado) {
        resolve({ recarregou: false, pronto: false, estourou: false });
        return;
      }
      win.setTimeout(ver, 40);
    };
    win.setTimeout(ver, 20);
  });
}

function dataAnterior(valor) {
  const chave = dataChave(valor);
  if (!chave) return false;
  const partes = chave.split('/');
  const dia = new Date(Number(partes[2]), Number(partes[1]) - 1, Number(partes[0]));
  const hoje = new Date();
  hoje.setHours(0, 0, 0, 0);
  return dia < hoje;
}

function copiarTexto(win, texto) {
  const clip = win.navigator && win.navigator.clipboard;
  if (clip && clip.writeText) {
    clip.writeText(texto).catch(() => { win.prompt('Copie este texto:', texto); });
    return;
  }
  win.prompt('Copie este texto:', texto);
}

function mostrarPasso1(doc, win, campos) {
  const antigo = doc.getElementById('sagu-sdp-resumo');
  if (antigo) antigo.remove();
  const box = doc.createElement('div');
  box.id = 'sagu-sdp-resumo';
  box.setAttribute('role', 'status');
  const nome = (campos.nome_favorecido || '').trim();
  const matricula = (campos.matricula || '').trim();
  const linha = doc.createElement('div');
  linha.textContent = `Pesquisa do empregado. Viajante: ${nome || 'sem nome no SAGU'}. Matrícula: ${matricula || 'sem matrícula no SAGU'}. Use a lupa, escolha a pessoa e clique em Continuar. O botão Preencher SV não abre o popup.`;
  box.appendChild(linha);
  function botao(id, rotulo, texto) {
    if (!texto) return;
    const el = doc.createElement('button');
    el.type = 'button';
    el.id = id;
    el.textContent = rotulo;
    el.style.cssText = 'margin:8px 8px 0 0;padding:4px 8px;';
    el.addEventListener('click', (evento) => {
      evento.preventDefault();
      copiarTexto(win, texto);
    });
    box.appendChild(el);
  }
  botao('sagu-copiar-nome', 'Copiar nome', nome);
  botao('sagu-copiar-matricula', 'Copiar matrícula', matricula);
  box.style.cssText = [
    'position:fixed', 'bottom:16px', 'right:16px', 'z-index:2147483647',
    'background:#14532d', 'color:#fff', 'padding:14px 16px', 'border-radius:10px',
    'max-width:460px', 'font:14px/1.45 Arial,sans-serif',
    'box-shadow:0 8px 24px rgba(0,0,0,.3)',
  ].join(';');
  (doc.body || doc.documentElement).appendChild(box);
}

function resultadoDe(passo, preenchidos, manuais, semDado) {
  return {
    passo,
    preenchidos,
    naoEncontrados: manuais.length,
    manuais,
    semDado,
    faltas: manuais,
  };
}

function preencherFormulario(win, payload, mapa) {
  const docs = documentos(win);
  const docPrincipal = docs[0];
  const usados = new Set();
  const grupos = (mapa && mapa.grupos) || {};
  const containers = {};
  Object.entries(grupos).forEach(([nome, grupo]) => {
    const container = acharContainer(docs, grupo.ancoras || []);
    containers[nome] = container;
    const itens = Array.isArray(payload[nome]) ? payload[nome] : [];
    if (nome === 'objetivos' && !itens.length && payload.campos && payload.campos.objetivo) {
      payload.objetivos = [{ descricao: payload.campos.objetivo }];
    }
    garantirLinhas(container, (payload[nome] || []).length);
  });

  const reservados = new Set();
  Object.values(containers).forEach((container) => {
    if (container) controlesEm(docs, container).forEach((el) => reservados.add(el));
  });

  let preenchidos = 0;
  const manuais = conferirFavorecido(docs, (payload && payload.campos) || {});
  const semDado = [];
  (payload.avisos || []).forEach((aviso) => manuais.push(aviso));
  const inicio = payload.campos && payload.campos.periodo_inicio;
  if (dataAnterior(inicio)) {
    manuais.push('Data de ida anterior a hoje. Se o SDP mostrar um alerta, clique em OK. A justificativa vai em Observações.');
  }

  function tentar(controles, specBruta, valor, nomeLegivel, seletorExtra) {
    const spec = specDe(specBruta);
    const seletor = spec.seletor || seletorExtra || '';
    if (!spec.rotulos.length && !seletor) return;
    if (vazio(valor)) {
      semDado.push(nomeLegivel);
      return;
    }
    const el = acharControle(controles, spec, usados, seletorExtra);
    if (!el || !estaVisivel(el)) {
      manuais.push(`${nomeLegivel}: rótulo não encontrado`);
      marcarRotulo(docs, spec.rotulos);
      return;
    }
    const ok = definirValor(el, String(valor));
    usados.add(el);
    if (ok) {
      preenchidos += 1;
      pintar(el, AMARELO, BORDA_AMARELA, 'preenchido');
      if (spec.lupa) manuais.push(`${nomeLegivel}: a lupa pode exigir confirmação manual`);
    } else {
      manuais.push(`${nomeLegivel}: nenhuma opção “${valor}” na lista`);
      pintar(el, VERMELHO, BORDA_VERMELHA, 'nao-encontrado');
    }
  }

  const periodo = preencherPeriodo(docs, inicio, payload.campos && payload.campos.periodo_fim, usados);
  preenchidos += periodo.feitos.length;
  periodo.ausentes.forEach((item) => manuais.push(item));

  const fora = controlesEm(docs, null).filter((el) => !reservados.has(el) && !usados.has(el) && estaVisivel(el));
  const seletores = (mapa && mapa.seletores) || {};
  const camposMapa = (mapa && mapa.campos) || {};
  const campos = (payload && payload.campos) || {};
  const pular = new Set([
    'periodo_inicio', 'periodo_fim', 'meio_transporte',
    ...((mapa && mapa.nao_preencher) || []),
  ]);
  Object.entries(camposMapa).forEach(([chave, spec]) => {
    if (pular.has(chave)) return;
    tentar(fora, spec, campos[chave], chave, seletores[chave]);
  });

  Object.entries(grupos).forEach(([nome, grupo]) => {
    const itens = Array.isArray(payload[nome]) ? payload[nome] : [];
    const container = containers[nome];
    const colunas = grupo.colunas || {};
    if (!itens.length) {
      semDado.push(nome);
      return;
    }
    itens.forEach((itemBruto, indice) => {
      const item = typeof itemBruto === 'string' ? { descricao: itemBruto } : itemBruto;
      Object.entries(colunas).forEach(([coluna, spec]) => {
        if (!container || !estaVisivel(container)) {
          const specOk = specDe(spec);
          if ((!specOk.rotulos.length && !specOk.seletor) || vazio(item[coluna])) {
            if (vazio(item[coluna])) semDado.push(`${nome} ${indice + 1}: ${coluna}`);
            return;
          }
          manuais.push(`${nome} ${indice + 1}: ${coluna} — seção não encontrada`);
          return;
        }
        const controles = controlesEm([container.ownerDocument], container)
          .filter((el) => estaVisivel(el));
        tentar(controles, spec, item[coluna], `${nome} ${indice + 1}: ${coluna}`, '');
      });
    });
  });

  mostrarResumo(docPrincipal, preenchidos, manuais, semDado);
  return resultadoDe('formulario', preenchidos, manuais, semDado);
}

export function aplicar(win, payload, mapa) {
  const docs = documentos(win);
  const docPrincipal = docs[0];
  const campos = (payload && payload.campos) || {};
  if (!telaReconhecida(docs)) {
    mostrarAviso(docPrincipal, 'Esta página não é a Nova SV (título ou rótulos diferentes). Nada foi preenchido.');
    return Promise.resolve(resultadoDe('desconhecida', 0, [], []));
  }
  if (passoPesquisa(docs)) {
    mostrarPasso1(docPrincipal, win, campos);
    return Promise.resolve(resultadoDe('pesquisa', 0, [], []));
  }

  const mapaCampos = (mapa && mapa.campos) || {};
  const seletores = (mapa && mapa.seletores) || {};
  if (vazio(campos.meio_transporte)) {
    const preenchido = preencherFormulario(win, payload, mapa);
    preenchido.semDado.push('meio_transporte');
    return Promise.resolve(preenchido);
  }

  const usadosMeio = new Set();
  const controles = controlesEm(docs, null).filter((el) => estaVisivel(el));
  const meio = acharControle(
    controles, specDe(mapaCampos.meio_transporte), usadosMeio, seletores.meio_transporte,
  );
  let avisoMeio = '';
  if (!meio) {
    avisoMeio = 'meio_transporte: rótulo não encontrado';
  } else if (!definirValor(meio, String(campos.meio_transporte))) {
    avisoMeio = `meio_transporte: nenhuma opção “${campos.meio_transporte}” na lista`;
    pintar(meio, VERMELHO, BORDA_VERMELHA, 'nao-encontrado');
  } else {
    pintar(meio, AMARELO, BORDA_AMARELA, 'preenchido');
  }

  return esperarRecarga(win).then((espera) => {
    const pronto = preencherFormulario(win, payload, mapa);
    if (!avisoMeio) pronto.preenchidos += 1;
    else pronto.manuais.push(avisoMeio);
    if (espera.estourou) {
      pronto.manuais.push('O formulário não terminou de recarregar depois do meio de transporte.');
    }
    mostrarResumo(documentos(win)[0], pronto.preenchidos, pronto.manuais, pronto.semDado);
    pronto.naoEncontrados = pronto.manuais.length;
    pronto.faltas = pronto.manuais;
    return pronto;
  });
}

export function decodificar(texto) {
  if (!texto) return null;
  const bruto = String(texto);
  const i = bruto.indexOf(PREFIXO);
  if (i < 0) return null;
  const b64 = bruto.slice(i + PREFIXO.length).trim();
  try {
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let n = 0; n < bin.length; n += 1) bytes[n] = bin.charCodeAt(n);
    const dados = JSON.parse(new TextDecoder('utf-8').decode(bytes));
    if (!dados || typeof dados !== 'object') return null;
    return dados;
  } catch {
    return null;
  }
}

function pedirCola(win) {
  const colado = win.prompt(
    'Não foi possível ler a área de transferência. Cole o texto copiado no SAGU (começa com SAGU-SDP:v1:).',
  );
  return colado || '';
}

function lerTexto(win) {
  const clip = win.navigator && win.navigator.clipboard;
  if (clip && clip.readText) {
    return Promise.resolve()
      .then(() => clip.readText())
      .then((t) => (t && String(t).includes(PREFIXO) ? t : pedirCola(win)))
      .catch(() => pedirCola(win));
  }
  return Promise.resolve(pedirCola(win));
}

export function numerosVisiveis(win) {
  const achados = [];
  const vistos = new Set();
  const regra = /[A-Z]{2,12}-\d{6}\/\d{4}(?!\d)/g;
  documentos(win).forEach((doc) => {
    const raiz = doc.body || doc.documentElement;
    if (!raiz) return;
    const texto = raiz.innerText || raiz.textContent || '';
    regra.lastIndex = 0;
    let achado = regra.exec(texto);
    while (achado) {
      if (!vistos.has(achado[0])) {
        vistos.add(achado[0]);
        achados.push(achado[0]);
      }
      achado = regra.exec(texto);
    }
  });
  return achados;
}

function mostrarAviso(doc, texto) {
  if (!doc) return;
  const antigo = doc.getElementById('sagu-sdp-resumo');
  if (antigo) antigo.remove();
  const box = doc.createElement('div');
  box.id = 'sagu-sdp-resumo';
  box.setAttribute('role', 'status');
  box.textContent = texto;
  box.style.cssText = [
    'position:fixed', 'bottom:16px', 'right:16px', 'z-index:2147483647',
    'background:#14532d', 'color:#fff', 'padding:14px 16px', 'border-radius:10px',
    'max-width:420px', 'font:14px/1.45 Arial,sans-serif',
    'box-shadow:0 8px 24px rgba(0,0,0,.3)',
  ].join(';');
  (doc.body || doc.documentElement).appendChild(box);
}

function idNoTexto(texto) {
  const payload = decodificar(texto);
  return (payload && payload.id_linha) || '';
}

function idGuardado(win) {
  let local = '';
  try { local = win.localStorage.getItem('sagu-sdp-id') || ''; } catch { /* navegador privado */ }
  const clip = win.navigator && win.navigator.clipboard;
  if (clip && clip.readText) {
    return clip.readText().then((t) => idNoTexto(t) || local).catch(() => local);
  }
  return Promise.resolve(local);
}

function lembrarLinha(win, payload) {
  const id = payload && payload.id_linha;
  if (!id) return;
  try { win.localStorage.setItem('sagu-sdp-id', id); } catch { /* navegador privado */ }
}

export function capturarNumero(win, numeros) {
  let escolhido = numeros[0];
  if (numeros.length > 1) {
    const lista = numeros.map((n, i) => `${i + 1}) ${n}`).join('\n');
    const resp = win.prompt(
      `Há mais de um número de SV nesta página. Digite o da lista (1 a ${numeros.length}):\n${lista}`,
      '1',
    );
    const indice = Number.parseInt(resp, 10) - 1;
    if (!numeros[indice]) {
      win.alert('Nenhum número escolhido. Nada foi copiado.');
      return Promise.resolve({ capturado: false, numeros });
    }
    escolhido = numeros[indice];
  }
  return idGuardado(win).then((id) => {
    const texto = id ? `${PREFIXO_SV}${id}:${escolhido}` : `${PREFIXO_SV}${escolhido}`;
    const clip = win.navigator && win.navigator.clipboard;
    const copiar = clip && clip.writeText
      ? clip.writeText(texto).catch(() => { win.prompt('Copie este texto e cole no SAGU:', texto); })
      : Promise.resolve(win.prompt('Copie este texto e cole no SAGU:', texto));
    return copiar.then(() => {
      mostrarAviso(documentos(win)[0], 'número copiado, cole no SAGU');
      return { capturado: true, numero: escolhido, texto };
    });
  });
}

export function iniciar(mapa, opcoes) {
  const win = (opcoes && opcoes.window) || janelaRaiz(typeof window !== 'undefined' ? window : globalThis);
  const numeros = numerosVisiveis(win);
  if (numeros.length) return capturarNumero(win, numeros);
  return lerTexto(win).then((texto) => {
    const payload = decodificar(texto);
    if (!payload) {
      win.alert('O texto não é um pacote do SAGU (deve começar com SAGU-SDP:v1:). Nada foi preenchido.');
      return { preenchidos: 0, naoEncontrados: 0, faltas: [] };
    }
    lembrarLinha(win, payload);
    return aplicar(win, payload, mapa || {});
  });
}
