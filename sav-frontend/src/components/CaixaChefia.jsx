/**
 * Caixa da etapa pendente: chefia, ordenador ou outro papel do fluxo.
 * Aprovar ou não atender, com e-mail ao solicitante.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const fmt = (d) => (d ? new Date(`${d}T12:00:00`).toLocaleDateString('pt-BR') : '—');

export default function CaixaChefia({ onOpen }) {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState('');
  const [nota, setNota] = useState({});
  const [busy, setBusy] = useState(false);

  function carregar() {
    api.minhaCaixa().then(setRows).catch((e) => setError(firstError(e)));
  }
  useEffect(carregar, []);

  async function decidir(id, decision) {
    if (decision === 'REJECTED' && !(nota[id] || '').trim()) {
      setError('Informe o motivo para não atender.');
      return;
    }
    setBusy(true); setError('');
    try {
      await api.decidir(id, decision, nota[id] || '');
      carregar();
    } catch (e) { setError(firstError(e)); } finally { setBusy(false); }
  }

  return (
    <>
      <h1 className="page-title">Caixa de aprovação</h1>
      <p className="page-sub">Etapas que esperam a sua decisão. O e-mail ao solicitante sai junto com a decisão.</p>
      {error && <div className="alert error">{error}</div>}
      {rows === null && <div className="card empty">Carregando…</div>}
      {rows && rows.length === 0 && <div className="card empty">Nenhuma etapa pendente para o seu papel.</div>}
      {rows && rows.length > 0 && (
        <table className="table">
          <thead>
            <tr><th>Nº</th><th>Solicitante</th><th>Roteiro</th><th>Período</th><th>Etapa</th><th>Observação</th><th></th></tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td className="mono">
                  <button className="btn quiet" onClick={() => onOpen(r.id)}>{r.numero}</button>
                  {r.exemplo && <div className="badge-exemplo">exemplo</div>}
                </td>
                <td>{r.solicitante}</td>
                <td>{r.roteiro}</td>
                <td className="mono">{fmt(r.saida)} – {fmt(r.retorno)}</td>
                <td>{r.etapa}</td>
                <td>
                  <input value={nota[r.id] || ''} placeholder="Observação"
                    onChange={(e) => setNota((n) => ({ ...n, [r.id]: e.target.value }))} />
                </td>
                <td style={{ whiteSpace: 'nowrap' }}>
                  <button className="btn" disabled={busy} onClick={() => decidir(r.id, 'APPROVED')}>Aprovar</button>
                  {' '}
                  <button className="btn danger" disabled={busy} onClick={() => decidir(r.id, 'REJECTED')}>Não atender</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
