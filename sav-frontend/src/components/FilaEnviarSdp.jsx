/**
 * Fila da logística: uma linha por viajante, pronta para colar na Nova SV do SDP.
 * Componente solto de propósito. O painel de veículo da viagem em grupo
 * (outro PR) pode embutir esta tela numa aba, passando embutida.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const vazio = { unidade: '', inicio: '', fim: '', situacao: 'na_fila' };

export default function FilaEnviarSdp({ embutida = false }) {
  const [filtros, setFiltros] = useState(vazio);
  const [linhas, setLinhas] = useState([]);
  const [modo, setModo] = useState(null);
  const [textos, setTextos] = useState({});
  const [erro, setErro] = useState('');
  const [msg, setMsg] = useState('');
  const [copiado, setCopiado] = useState('');

  function carregar(proximos = filtros) {
    const q = new URLSearchParams();
    if (proximos.unidade) q.set('unidade', proximos.unidade);
    if (proximos.inicio) q.set('inicio', proximos.inicio);
    if (proximos.fim) q.set('fim', proximos.fim);
    q.set('situacao', proximos.situacao || 'na_fila');
    api.filaSdp(q.toString())
      .then((r) => { setModo(r.modo); setLinhas(r.linhas); })
      .catch((e) => setErro(firstError(e)));
  }
  useEffect(() => { carregar(vazio); }, []); // eslint-disable-line react-hooks/exhaustive-deps

  function setFiltro(campo, valor) {
    setFiltros((atual) => ({ ...atual, [campo]: valor }));
  }

  async function copiar(linha) {
    setErro('');
    try {
      const r = await api.sdpNovaSv(linha.viagem_id, linha.id_linha.startsWith('viajante:')
        ? linha.id_linha.slice('viajante:'.length) : '');
      await navigator.clipboard.writeText(r.texto);
      setCopiado(linha.id_linha);
      setMsg(`Pacote de ${linha.viajante} copiado. Abra a Nova SV no SDP e clique no botão Preencher SV.`);
    } catch (e) { setErro(firstError(e)); }
  }

  async function registrar(linha, indice) {
    setErro(''); setMsg('');
    try {
      const r = await api.registrarLinhaSdp(linha.id_linha, (textos[linha.id_linha] || '').trim());
      setMsg(r.status === 'AWAITING_SDP'
        ? `${linha.viajante}: número registrado. A viagem aguarda a aprovação no SDP.`
        : `${linha.viajante}: número registrado. A linha saiu da fila.`);
      const restantes = linhas.filter((item) => item.id_linha !== linha.id_linha);
      setLinhas(restantes);
      const seguinte = restantes[indice] || restantes[0];
      if (seguinte) {
        const campo = document.getElementById(`sv-${seguinte.id_linha}`);
        if (campo) campo.focus();
      }
    } catch (e) { setErro(firstError(e)); }
  }

  return (
    <>
      {!embutida && (
        <>
          <h1 className="page-title">Enviar ao SDP</h1>
          <p className="page-sub">
            Fila da logística. O solicitante envia a viagem no SAGU; cada viajante vira uma linha,
            porque no SDP cada um tem a sua SV. A aprovação acontece no SDP.
          </p>
        </>
      )}
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn" role="status">{msg}</div>}
      {modo && !modo.aprovacao_no_sdp && (
        <div className="alert warn">Aprovação no SDP está desligada. Esta fila não recebe viagens; a aprovação é a do próprio SAGU.</div>
      )}
      {modo?.quem_envia_sdp === 'SOLICITANTE' && (
        <div className="alert warn">Nesta instalação o próprio solicitante leva a viagem ao SDP. A fila da logística fica vazia.</div>
      )}
      <div className="card block" id="filtros-fila-sdp">
        <div className="grid4">
          <div className="field"><label htmlFor="filtro-unidade">Unidade</label>
            <input id="filtro-unidade" value={filtros.unidade} onChange={(e) => setFiltro('unidade', e.target.value)} placeholder="CNPMF" />
          </div>
          <div className="field"><label htmlFor="filtro-inicio">Período de</label>
            <input id="filtro-inicio" type="date" value={filtros.inicio} onChange={(e) => setFiltro('inicio', e.target.value)} />
          </div>
          <div className="field"><label htmlFor="filtro-fim">até</label>
            <input id="filtro-fim" type="date" value={filtros.fim} onChange={(e) => setFiltro('fim', e.target.value)} />
          </div>
          <div className="field"><label htmlFor="filtro-situacao">Situação</label>
            <select id="filtro-situacao" value={filtros.situacao} onChange={(e) => setFiltro('situacao', e.target.value)}>
              <option value="na_fila">Na fila (sem número)</option>
              <option value="enviada">Número já registrado</option>
              <option value="todas">Todas</option>
            </select>
          </div>
        </div>
        <button className="btn" type="button" onClick={() => carregar(filtros)}>Filtrar</button>
      </div>
      {linhas.length === 0 && <div className="card block">Nenhuma linha nesta situação.</div>}
      <table className="table" id="fila-sdp">
        <thead>
          <tr>
            <th>Viagem</th><th>Viajante</th><th>Unidade</th><th>Período</th><th>Diárias</th><th>Adiantamento</th><th>Situação</th><th>Número da SV</th>
          </tr>
        </thead>
        <tbody>
          {linhas.map((linha, indice) => (
            <tr key={linha.id_linha} id={`linha-${linha.id_linha}`}>
              <td className="mono">{linha.numero_sav}
                <div className="hint">{linha.roteiro}{linha.meio ? ` · ${linha.meio}` : ''}{linha.grupo ? ` · ${linha.grupo}` : ''}</div>
              </td>
              <td>{linha.viajante}</td>
              <td>{linha.unidade}</td>
              <td className="mono">{linha.saida?.split('-').reverse().join('/')} a {linha.retorno?.split('-').reverse().join('/')}</td>
              <td className="mono">{linha.diarias ?? '—'}</td>
              <td className="mono">{linha.adiantamento != null
                ? Number(linha.adiantamento).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })
                : '—'}</td>
              <td>{linha.situacao}{linha.enviado_por ? <div className="hint">Enviado por {linha.enviado_por}</div> : null}</td>
              <td>
                {linha.numero_sv ? (
                  <span className="mono">{linha.numero_sv}</span>
                ) : (
                  <span style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    <button className="btn ghost" type="button" onClick={() => copiar(linha)}>
                      {copiado === linha.id_linha ? 'Copiado ✓' : 'Copiar para o SDP'}
                    </button>
                    <input id={`sv-${linha.id_linha}`} className="mono" placeholder="CNPMF-000004/2026 ou SAGU-SV:…"
                      value={textos[linha.id_linha] || ''}
                      onChange={(e) => setTextos((atual) => ({ ...atual, [linha.id_linha]: e.target.value }))}
                      style={{ width: 220 }} />
                    <button className="btn" type="button" onClick={() => registrar(linha, indice)}>Registrar</button>
                    <button className="btn quiet" type="button" onClick={() => {
                      const seguinte = linhas[indice + 1];
                      if (!seguinte) return;
                      document.getElementById(`sv-${seguinte.id_linha}`)?.focus();
                    }}>Próximo</button>
                  </span>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
