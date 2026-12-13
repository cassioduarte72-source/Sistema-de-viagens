/**
 * api.js — cliente HTTP do SAV.
 * JWT em localStorage, renovação automática via refresh token,
 * e helpers para todos os endpoints usados pelo portal.
 */
const BASE = '/api/v1';

const tokens = {
  get access() { return localStorage.getItem('sav_access'); },
  get refresh() { return localStorage.getItem('sav_refresh'); },
  set({ access, refresh }) {
    if (access) localStorage.setItem('sav_access', access);
    if (refresh) localStorage.setItem('sav_refresh', refresh);
  },
  clear() {
    localStorage.removeItem('sav_access');
    localStorage.removeItem('sav_refresh');
  },
};

export class ApiError extends Error {
  constructor(status, body) {
    super(`HTTP ${status}`);
    this.status = status;
    this.body = body; // erros de campo do DRF: { campo: [mensagens] }
  }
}

async function refreshAccess() {
  const r = await fetch(`${BASE}/auth/token/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh: tokens.refresh }),
  });
  if (!r.ok) { tokens.clear(); return false; }
  tokens.set(await r.json());
  return true;
}

async function request(path, { method = 'GET', body, retry = true } = {}) {
  const headers = { 'Content-Type': 'application/json' };
  if (tokens.access) headers.Authorization = `Bearer ${tokens.access}`;
  const r = await fetch(`${BASE}${path}`, {
    method, headers, body: body ? JSON.stringify(body) : undefined,
  });
  if (r.status === 401 && retry && tokens.refresh) {
    if (await refreshAccess()) return request(path, { method, body, retry: false });
  }
  if (r.status === 204) return null;
  const data = await r.json().catch(() => null);
  if (!r.ok) throw new ApiError(r.status, data);
  return data;
}

export const api = {
  async login(username, password) {
    const r = await fetch(`${BASE}/auth/token/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    });
    const data = await r.json().catch(() => null);
    if (!r.ok) throw new ApiError(r.status, data);
    tokens.set(data);
    return request('/users/me/');
  },
  logout: () => tokens.clear(),
  hasSession: () => Boolean(tokens.access),
  me: () => request('/users/me/'),
  searchFavorecidos: (q, tipo) =>
    request(`/favorecidos/?q=${encodeURIComponent(q)}${tipo ? `&tipo=${tipo}` : ''}`),

  wizardOptions: () => request('/travel-requests/wizard-options/'),
  minhasViagens: () => request('/travel-requests/mine/'),
  trip: (id) => request(`/travel-requests/${id}/`),
  createTrip: (payload) => request('/travel-requests/', { method: 'POST', body: payload }),
  submitTrip: (id) => request(`/travel-requests/${id}/submit/`, { method: 'POST' }),
  cancelTrip: (id) => request(`/travel-requests/${id}/cancel/`, { method: 'POST' }),
  statusHistory: (id) => request(`/travel-requests/${id}/status-history/`),
  sdpTranscript: (id) => request(`/travel-requests/${id}/sdp-transcript/`),
  sdpNovaSv: (id, viajante) => request(
    `/travel-requests/${id}/sdp-nova-sv/${viajante ? `?viajante=${encodeURIComponent(viajante)}` : ''}`,
  ),
  meiosTransporte: () => request('/sdp/meios-transporte/'),
  salvarMeiosTransporte: (rotulos) => request('/sdp/meios-transporte/', { method: 'PUT', body: { rotulos } }),
  modoAprovacao: () => request('/sdp/modo-aprovacao/'),
  salvarModoAprovacao: (body) => request('/sdp/modo-aprovacao/', { method: 'PUT', body }),
  filaSdp: (q) => request(`/sdp/fila-envio/${q ? `?${q}` : ''}`),
  registrarLinhaSdp: (linha, texto) => request('/sdp/registrar-fila/', {
    method: 'POST', body: { linha, texto },
  }),
  resultadoSdp: (id, body) => request(`/travel-requests/${id}/resultado-sdp/`, { method: 'POST', body }),
  registrarNumeroSv: (id, numero) => request(`/travel-requests/${id}/numero-sv-sdp/`, {
    method: 'POST', body: { numero_sv_sdp: numero },
  }),
  mapaRotulos: () => request('/sdp/mapa-rotulos/'),
  salvarMapaRotulos: (mapa) => request('/sdp/mapa-rotulos/', { method: 'PUT', body: { mapa } }),
  restaurarMapaRotulos: () => request('/sdp/restaurar-mapa-rotulos/', { method: 'POST', body: {} }),
  sltInbox: () => request('/travel-requests/slt-inbox/'),
  concluirSdp: (id) => request(`/travel-requests/${id}/concluir-sdp/`, { method: 'POST' }),
  informarSei: (id, sei) =>
    request(`/travel-requests/${id}/informar-sei/`, { method: 'POST', body: { sei_process: sei } }),
  sofInbox: () => request('/travel-requests/sof-inbox/'),
  informarEmpenho: (id, empenho, valor) =>
    request(`/travel-requests/${id}/informar-empenho/`, {
      method: 'POST', body: { commitment_number: empenho, committed_value: valor },
    }),

  destinations: () => request('/destinations/'),
  projects: () => request('/projects/?active=true'),
  sponsors: () => request('/sponsors/?active=true'),

  addBeneficiary: (payload) => request('/beneficiaries/', { method: 'POST', body: payload }),
  addTicket: (payload) => request('/tickets/', { method: 'POST', body: payload }),
  addAdvance: (payload) => request('/advances/', { method: 'POST', body: payload }),
  activitiesByResponsavel: (nome) =>
    request(`/atividades-pesquisa/?responsavel=${encodeURIComponent(nome)}`),
  tabelaDiarias: () => request('/travel-requests/tabela-diarias/'),
  minhaCaixa: () => request('/travel-requests/minha-caixa/'),
  decidir: (id, decision, note) =>
    request(`/travel-requests/${id}/decidir/`, { method: 'POST', body: { decision, note, send_email: true } }),
  finalizarViagem: (id, body) =>
    request(`/travel-requests/${id}/finalizar/`, { method: 'POST', body }),
  integracao: (id, slots) =>
    request(`/travel-requests/${id}/integracao/`, { method: 'POST', body: { slots } }),
  painel: () => request('/relatorios/painel/'),
  gastos: (agrupar, inicio, fim) => {
    const q = new URLSearchParams({ agrupar });
    if (inicio) q.set('inicio', inicio);
    if (fim) q.set('fim', fim);
    return request(`/relatorios/gastos/?${q}`);
  },
  pcvPendentes: () => request('/relatorios/pcv-pendentes/'),
  baixarAnual: async (ano) => {
    const r = await fetch(`${BASE}/relatorios/anual/?ano=${ano}`, {
      headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {},
    });
    if (!r.ok) throw new ApiError(r.status, null);
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement('a');
    a.href = url; a.download = `viagens-${ano}.xlsx`;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  },
  agendaVeiculos: (start, end) => request(`/fleet/vehicles/agenda/?start=${start}&end=${end}`),
  agendaMotoristas: (start, end) => request(`/fleet/drivers/agenda/?start=${start}&end=${end}`),
  criarVeiculo: (body) => request('/fleet/vehicles/', { method: 'POST', body }),
  criarMotorista: (body) => request('/fleet/drivers/', { method: 'POST', body }),
  criarFavorecido: (body) => request('/favorecidos-cadastro/', { method: 'POST', body }),
  listarFornecedores: () => unwrap(request('/fornecedores/')),
  criarFornecedor: (body) => request('/fornecedores/', { method: 'POST', body }),
  listarAgencias: () => unwrap(request('/agencias/')),
  listarRts: () => unwrap(request('/requisicoes-transporte/')),
  atualizarRt: (id, body) => request(`/requisicoes-transporte/${id}/`, { method: 'PATCH', body }),
  listarFaturas: () => unwrap(request('/faturas/')),
  listarCreditos: () => unwrap(request('/solicitacoes-credito/')),
  listarCartas: () => unwrap(request('/cartas-credito/')),
  listarAutorizacoesPagamento: () => unwrap(request('/autorizacoes-pagamento/')),
  cotas: () => request('/sdp/cotas/'),
  saguStatus: () => request('/integracoes/sagu/'),
  saguSaldo: (atividade) => request(`/integracoes/sagu/saldo/?atividade=${encodeURIComponent(atividade)}&conector=mock`),
  saguConciliar: () => request('/integracoes/sagu/conciliar/', { method: 'POST', body: { conector: 'mock' } }),
  async saguConciliarArquivo(arquivo) {
    const data = new FormData();
    data.append('arquivo', arquivo);
    data.append('conector', 'arquivo');
    const r = await fetch(`${BASE}/integracoes/sagu/conciliar/`, {
      method: 'POST',
      headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {},
      body: data,
    });
    const body = await r.json().catch(() => null);
    if (!r.ok) throw new ApiError(r.status, body);
    return body;
  },
  seiStatus: () => request('/integracoes/sei/'),
  seiGerar: (viagem) => request('/integracoes/sei/gerar/', { method: 'POST', body: { viagem, simular: true } }),
  manutencoes: () => unwrap(request('/fleet/manutencoes/')),
  baixarImpressao: (tipo, id) => {
    window.open(`${BASE}/impressoes/${tipo}/${id}/`, '_blank');
  },
  criarAgencia: (body) => request('/agencias/', { method: 'POST', body }),
  listarFavorecidos: () => unwrap(request('/favorecidos-cadastro/')),
  criarPatrocinador: (body) => request('/sponsors/', { method: 'POST', body }),
  criarProjeto: (body) => request('/projects/', { method: 'POST', body }),
  listarProjetos: () => unwrap(request('/projects/')),
  listarPatrocinadores: () => unwrap(request('/sponsors/')),
  abastecimentos: (tripId) => unwrap(request(`/fleet/abastecimentos/${tripId ? `?travel_request=${tripId}` : ''}`)),
  criarAbastecimento: (body) => request('/fleet/abastecimentos/', { method: 'POST', body }),
  enviarComprovante: async (itemId, file) => {
    const data = new FormData();
    data.append('arquivo', file);
    const r = await fetch(`${BASE}/expense-items/${itemId}/comprovante/`, {
      method: 'POST',
      headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {},
      body: data,
    });
    const body = await r.json().catch(() => null);
    if (!r.ok) throw new ApiError(r.status, body);
    return body;
  },

  // ─── Prestação de Contas (PCV) ───────────────────────────────────────────
  pcvElegiveis: () => request('/accountability/elegiveis/'),
  createPcv: (travelId) => request('/accountability/', { method: 'POST', body: { travel_request: travelId } }),
  pcv: (id) => request(`/accountability/${id}/`),
  updatePcv: (id, payload) => request(`/accountability/${id}/`, { method: 'PATCH', body: payload }),
  submitPcv: (id) => request(`/accountability/${id}/submit/`, { method: 'POST' }),
  baixarPcvPdf: async (id, numero) => {
    const r = await fetch(`${BASE}/accountability/${id}/pdf/`, {
      headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {},
    });
    if (!r.ok) throw new ApiError(r.status, null);
    const url = URL.createObjectURL(await r.blob());
    const a = document.createElement('a');
    a.href = url; a.download = `PCV-${numero || id}.pdf`;
    document.body.appendChild(a); a.click(); a.remove();
    URL.revokeObjectURL(url);
  },
  addExpense: (payload) => request('/expense-items/', { method: 'POST', body: payload }),
  updateExpense: (id, payload) => request(`/expense-items/${id}/`, { method: 'PATCH', body: payload }),
  deleteExpense: (id) => request(`/expense-items/${id}/`, { method: 'DELETE' }),
  // Análise do SOF
  pcvAnalise: () => request('/accountability/analise/'),
  pcvReview: (id, payload) => request(`/accountability/${id}/review/`, { method: 'POST', body: payload }),

  // ─── Requisição de veículo (frota) ───────────────────────────────────────
  vehicles: () => unwrap(request('/fleet/vehicles/?active=true')),
  drivers: () => unwrap(request('/fleet/drivers/?active=true')),
  tripRequisitions: (tripId) =>
    unwrap(request(`/fleet/requisitions/?travel_request=${tripId}`)),
  createRequisition: (payload) =>
    request('/fleet/requisitions/', { method: 'POST', body: payload }),
  // action: enviar-chadm | remeter-sil | negar | reservar | iniciar-uso | fechar | cancelar
  requisitionAction: (id, action, body) =>
    request(`/fleet/requisitions/${id}/${action}/`, { method: 'POST', body: body || {} }),
  copiarViagem: (id) => request(`/travel-requests/${id}/copiar/`, { method: 'POST' }),
  complementarViagem: (id) => request(`/travel-requests/${id}/complementar/`, { method: 'POST' }),
  criarRt: (body) => request('/requisicoes-transporte/', { method: 'POST', body }),
  desfazerBilhete: (id) => request(`/requisicoes-transporte/${id}/desfazer-confirmacao/`, { method: 'POST' }),
  criarFatura: (body) => request('/faturas/', { method: 'POST', body }),
  criarCredito: (body) => request('/solicitacoes-credito/', { method: 'POST', body }),
  criarCarta: (body) => request('/cartas-credito/', { method: 'POST', body }),
  criarAutorizacaoPagamento: (body) => request('/autorizacoes-pagamento/', { method: 'POST', body }),
  listarSolicitacoesPagamento: () => unwrap(request('/solicitacoes-pagamento/')),
  criarSolicitacaoPagamento: (body) => request('/solicitacoes-pagamento/', { method: 'POST', body }),
  excluirSolicitacaoPagamento: (id) => request(`/solicitacoes-pagamento/${id}/excluir/`, { method: 'POST' }),
  suspenderSolicitacaoPagamento: (id) => request(`/solicitacoes-pagamento/${id}/suspender/`, { method: 'POST' }),
  desfazerSuspensaoPagamento: (id) => request(`/solicitacoes-pagamento/${id}/desfazer-suspensao/`, { method: 'POST' }),
  diariasConfig: () => request('/sdp/diarias/'),
  salvarDiarias: (body) => request('/sdp/diarias/', { method: 'PUT', body }),
  objetivos: () => unwrap(request('/objetivos/')),
  criarObjetivo: (name) => request('/objetivos/', { method: 'POST', body: { name, active: true } }),
  regras: () => request('/sdp/regras/'),
  criarRegra: (body) => request('/sdp/regras/', { method: 'POST', body }),
  confirmarCota: (body) => request('/sdp/confirmar-cota/', { method: 'POST', body }),
  mudarFase: (viagem, fase) => request('/sdp/fase/', { method: 'POST', body: { viagem, fase } }),
  retornarFase: (viagem) => request('/sdp/retornar-fase/', { method: 'POST', body: { viagem } }),
  relatoriosSalvos: () => request('/sdp/relatorios-salvos/'),
  salvarRelatorio: (body) => request('/sdp/relatorios-salvos/', { method: 'POST', body }),
  executarRelatorio: (id) => request(`/sdp/${id}/executar/`),
  tributos: () => request('/relatorios/tributos/'),
  sirh: () => request('/integracoes/sirh/'),
  importarSirh: () => request('/integracoes/sirh/importar/', { method: 'POST', body: {} }),
  async importarSirhArquivo(arquivo) {
    const data = new FormData();
    data.append('arquivo', arquivo);
    const r = await fetch(`${BASE}/integracoes/sirh/importar/`, {
      method: 'POST',
      headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {},
      body: data,
    });
    const body = await r.json().catch(() => null);
    if (!r.ok) throw new ApiError(r.status, body);
    return body;
  },
  passaportes: () => unwrap(request('/passaportes/')),
  criarPassaporte: (body) => request('/passaportes/', { method: 'POST', body }),
  criarManutencao: (body) => request('/fleet/manutencoes/', { method: 'POST', body }),
  atestoFinanceiro: (id) => request(`/accountability/${id}/atesto-financeiro/`, { method: 'POST', body: {} }),
  encerrarPcv: (id, desfecho) => request(`/accountability/${id}/close/`, { method: 'POST', body: { desfecho } }),
  grupos: () => unwrap(request('/grupos/')),
  grupo: (id) => request(`/grupos/${id}/`),
  criarGrupo: (body) => request('/grupos/', { method: 'POST', body }),
  vincularGrupo: (id, solicitacoes) => request(`/grupos/${id}/vincular/`, { method: 'POST', body: { solicitacoes } }),
  retirarDoGrupo: (id, membro) => request(`/grupos/${id}/retirar/`, { method: 'POST', body: { membro } }),
  gruposPendentes: () => unwrap(request('/grupos/pendentes/')),
  alocarGrupo: (id, body) => request(`/grupos/${id}/alocar/`, { method: 'POST', body }),
  conferenciaSaldo: (viagem) => request(`/grupos/conferencia/?viagem=${viagem}`),
  politicaSaldo: () => request('/grupos/politica-saldo/'),
  salvarPoliticaSaldo: (modo) => request('/grupos/politica-saldo/', { method: 'PUT', body: { modo } }),
  avisos: () => unwrap(request('/avisos/')),
  criarAviso: (body) => request('/avisos/', { method: 'POST', body }),
  salvarAviso: (id, body) => request(`/avisos/${id}/`, { method: 'PATCH', body }),
  envios: () => unwrap(request('/envios/')),
  reenviarEmail: (id) => request(`/envios/${id}/reenviar/`, { method: 'POST' }),
  ordensFonte: () => request('/ordens-bancarias/fonte/'),
  pagamentosOb: (viagem) => request(`/ordens-bancarias/pagamentos/${viagem ? `?viagem=${viagem}` : ''}`),
  ordensImportacoes: () => request('/ordens-bancarias/importacoes/'),
  vincularOb: (linhaId, pagamento) => request(
    `/ordens-bancarias/linhas/${linhaId}/vincular/`,
    { method: 'POST', body: { pagamento } },
  ),
  async importarConob(arquivo) {
    const data = new FormData();
    data.append('arquivo', arquivo);
    const r = await fetch(`${BASE}/ordens-bancarias/importar/`, {
      method: 'POST',
      headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {},
      body: data,
    });
    const body = await r.json().catch(() => null);
    if (!r.ok) throw new ApiError(r.status, body);
    return body;
  },
};

/** Normaliza respostas paginadas do DRF ({results:[...]}) para lista simples. */
async function unwrap(promise) {
  const data = await promise;
  return Array.isArray(data) ? data : (data?.results ?? []);
}

/** Extrai a primeira mensagem legível de um erro da API. */
export function firstError(err, fallback = 'Não foi possível concluir a operação.') {
  if (err instanceof ApiError && err.body && typeof err.body === 'object') {
    const v = Object.values(err.body)[0];
    if (Array.isArray(v)) return v[0];
    if (typeof v === 'string') return v;
  }
  return fallback;
}
