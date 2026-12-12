/**
 * Favorito que preenche a tela Nova SV do SDP a partir do texto copiado no SAGU.
 *
 * Não clica em Encaminhar, Salvar nem em qualquer botão. Não envia o formulário.
 * A pessoa confere os campos amarelos e clica em Encaminhar ela mesma.
 *
 * O mapa (rótulos e seletores) entra em `iniciar(mapa)` e vai embutido no
 * favorito gerado pela tela Preenchimento no SDP.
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
  if (Array.isArray(entrada)) return { rotulos: entrada.filter(Boolean), seletor: '' };
  if (entrada && typeof entrada === 'object') {
    return {
      rotulos: Array.isArray(entrada.rotulos) ? entrada.rotulos.filter(Boolean) : [],
      seletor: entrada.seletor || '',
    };
  }
  return { rotulos: [], seletor: '' };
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

export function escolherOpcao(select, valor) {
  const alvo = normalizar(valor);
  if (!alvo) return false;
  const opcoes = Array.from(select.options || []);
  const exata = opcoes.find((op) => normalizar(op.text) === alvo || normalizar(op.value) === alvo);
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
  el.dispatchEvent(new Evento('input', { bubbles: true }));
  el.dispatchEvent(new Evento('change', { bubbles: true }));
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

function mostrarResumo(doc, preenchidos, naoEncontrados, faltas) {
  const antigo = doc.getElementById('sagu-sdp-resumo');
  if (antigo) antigo.remove();
  const box = doc.createElement('div');
  box.id = 'sagu-sdp-resumo';
  box.setAttribute('role', 'status');
  const linha = doc.createElement('div');
  linha.textContent = `${preenchidos} campos preenchidos, ${naoEncontrados} não encontrados — confira e clique em Encaminhar você mesmo`;
  box.appendChild(linha);
  if (faltas.length) {
    const extra = doc.createElement('div');
    extra.style.marginTop = '8px';
    extra.style.color = '#ffd0d0';
    extra.textContent = `Não encontrados: ${faltas.join(', ')}`;
    box.appendChild(extra);
  }
  box.style.cssText = [
    'position:fixed', 'bottom:16px', 'right:16px', 'z-index:2147483647',
    'background:#14532d', 'color:#fff', 'padding:14px 16px', 'border-radius:10px',
    'max-width:420px', 'font:14px/1.45 Arial,sans-serif',
    'box-shadow:0 8px 24px rgba(0,0,0,.3)',
  ].join(';');
  (doc.body || doc.documentElement).appendChild(box);
}

function vazio(valor) {
  return valor === undefined || valor === null || String(valor).trim() === '';
}

export function aplicar(win, payload, mapa) {
  const docs = documentos(win);
  const docPrincipal = docs[0];
  const usados = new Set();
  const reservados = new Set();
  const grupos = (mapa && mapa.grupos) || {};
  const containers = {};
  Object.entries(grupos).forEach(([nome, grupo]) => {
    const container = acharContainer(docs, grupo.ancoras || []);
    containers[nome] = container;
    if (container) controlesEm(docs, container).forEach((el) => reservados.add(el));
  });

  let preenchidos = 0;
  let naoEncontrados = 0;
  const faltas = [];

  function tentar(controles, specBruta, valor, nomeLegivel, seletorExtra) {
    if (vazio(valor)) return;
    const spec = specDe(specBruta);
    const seletor = spec.seletor || seletorExtra || '';
    if (!spec.rotulos.length && !seletor) return;
    const el = acharControle(controles, spec, usados, seletorExtra);
    if (!el) {
      naoEncontrados += 1;
      faltas.push(nomeLegivel);
      marcarRotulo(docs, spec.rotulos);
      return;
    }
    const ok = definirValor(el, String(valor));
    usados.add(el);
    if (ok) {
      preenchidos += 1;
      pintar(el, AMARELO, BORDA_AMARELA, 'preenchido');
    } else {
      naoEncontrados += 1;
      faltas.push(nomeLegivel);
      pintar(el, VERMELHO, BORDA_VERMELHA, 'nao-encontrado');
    }
  }

  const fora = controlesEm(docs, null).filter((el) => !reservados.has(el));
  const seletores = (mapa && mapa.seletores) || {};
  const camposMapa = (mapa && mapa.campos) || {};
  const campos = (payload && payload.campos) || {};
  Object.entries(camposMapa).forEach(([chave, spec]) => {
    tentar(fora, spec, campos[chave], chave, seletores[chave]);
  });

  Object.entries(grupos).forEach(([nome, grupo]) => {
    const itens = Array.isArray(payload[nome]) ? payload[nome] : [];
    const container = containers[nome];
    const colunas = grupo.colunas || {};
    itens.forEach((item, indice) => {
      Object.entries(colunas).forEach(([coluna, spec]) => {
        if (!container) {
          const specOk = specDe(spec);
          if ((!specOk.rotulos.length && !specOk.seletor) || vazio(item[coluna])) return;
          naoEncontrados += 1;
          faltas.push(`${nome} ${indice + 1}: ${coluna}`);
          return;
        }
        const controles = controlesEm([container.ownerDocument], container);
        tentar(controles, spec, item[coluna], `${nome} ${indice + 1}: ${coluna}`, '');
      });
    });
  });

  mostrarResumo(docPrincipal, preenchidos, naoEncontrados, faltas);
  return { preenchidos, naoEncontrados, faltas };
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
