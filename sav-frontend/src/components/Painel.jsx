/**
 * Painel: gastos por atividade, por pessoa e por mês, PCV pendente e alertas.
 * O relatório anual sai em XLSX, como no SAGU.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const money = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

export default function Painel() {
  const [painel, setPainel] = useState(null);
  const [agrupar, setAgrupar] = useState('atividade');
  const [gastos, setGastos] = useState([]);
  const [pcv, setPcv] = useState([]);
  const [error, setError] = useState('');
  const ano = new Date().getFullYear();

  useEffect(() => {
    api.painel().then(setPainel).catch((e) => setError(firstError(e)));
    api.pcvPendentes().then(setPcv).catch(() => {});
  }, []);
  useEffect(() => {
    api.gastos(agrupar).then(setGastos).catch((e) => setError(firstError(e)));
  }, [agrupar]);

  return (
    <>
      <h1 className="page-title">Painel</h1>
      <p className="page-sub">Gastos, prestações em aberto e alertas de saldo e de CNH. Dados marcados como exemplo entram na conta e aparecem com o aviso.</p>
      {error && <div className="alert error">{error}</div>}
      {painel && (
        <div className="card block">
          <h3>Resumo</h3>
          <p>Prestações de contas em aberto: <strong>{painel.pcv_pendentes}</strong> ({painel.pcv_vencidas} vencidas).</p>
          <p>Linhas orçamentárias em alerta: <strong>{painel.orcamento_em_alerta.length}</strong>.
            CNH em alerta: <strong>{painel.cnh_em_alerta.length}</strong>.</p>
          {painel.orcamento_em_alerta.map((l) => (
            <div key={l.codigo} className="alert warn">
              {l.codigo}: disponível {money(l.disponivel)} de {money(l.autorizado)}
              {l.exemplo ? ' (exemplo)' : ''}
            </div>
          ))}
          {painel.cnh_em_alerta.map((c) => (
            <div key={c.nome} className="alert warn">
              CNH de {c.nome} {c.alerta === 'VENCIDA' ? 'vencida' : 'a vencer'} em {c.validade}
            </div>
          ))}
          <button className="btn" onClick={() => api.baixarAnual(ano).catch((e) => setError(firstError(e)))}>
            Baixar relatório anual {ano} (XLSX)
          </button>
        </div>
      )}
      <div className="card block">
        <h3>Gastos</h3>
        <div className="field" style={{ maxWidth: 280 }}>
          <label>Agrupar por</label>
          <select value={agrupar} onChange={(e) => setAgrupar(e.target.value)}>
            <option value="atividade">Atividade / plano de ação</option>
            <option value="pessoa">Pessoa</option>
            <option value="periodo">Período (mês)</option>
          </select>
        </div>
        <table className="table">
          <thead><tr><th>Grupo</th><th>Viagens</th><th>Valor</th></tr></thead>
          <tbody>
            {gastos.map((g) => (
              <tr key={g.chave}><td>{g.chave}</td><td className="mono">{g.viagens}</td><td className="mono">{money(g.valor)}</td></tr>
            ))}
            {gastos.length === 0 && <tr><td colSpan={3}>Nenhum gasto no recorte.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="card block">
        <h3>Viagens pendentes de prestação de contas</h3>
        <table className="table">
          <thead><tr><th>Nº</th><th>Solicitante</th><th>Retorno</th><th>Prazo</th><th></th></tr></thead>
          <tbody>
            {pcv.map((p) => (
              <tr key={p.id}>
                <td className="mono">{p.numero}{p.exemplo && <div className="badge-exemplo">exemplo</div>}</td>
                <td>{p.solicitante}</td>
                <td className="mono">{p.retorno}</td>
                <td className="mono">{p.prazo}</td>
                <td>{p.vencida ? 'Vencida' : 'No prazo'}</td>
              </tr>
            ))}
            {pcv.length === 0 && <tr><td colSpan={5}>Nenhuma pendência.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
