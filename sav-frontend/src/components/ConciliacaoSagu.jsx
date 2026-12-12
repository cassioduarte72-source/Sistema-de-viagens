/**
 * Conciliação do orçamento com exportação do SAGU (mock ou arquivo CSV/XLSX).
 * Não há API pública do SAGU.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const ROTULO = {
  conferido: 'Conferido', divergente: 'Divergente', so_sagu: 'Só no SAGU', so_local: 'Só no SAGU local',
};

export default function ConciliacaoSagu() {
  const [status, setStatus] = useState(null);
  const [saldo, setSaldo] = useState(null);
  const [linhas, setLinhas] = useState([]);
  const [cotas, setCotas] = useState([]);
  const [erro, setErro] = useState('');

  useEffect(() => {
    api.saguStatus().then(setStatus).catch((e) => setErro(firstError(e)));
    api.cotas().then(setCotas).catch(() => {});
    api.saguSaldo('10.25.11.001.00.03.008').then(setSaldo).catch(() => {});
    api.saguConciliar().then((r) => setLinhas(r.linhas || [])).catch(() => {});
  }, []);

  async function enviarArquivo(e) {
    const arquivo = e.target.files?.[0];
    if (!arquivo) return;
    setErro('');
    try {
      const r = await api.saguConciliarArquivo(arquivo);
      setLinhas(r.linhas || []);
    } catch (err) { setErro(firstError(err)); }
  }

  return (
    <>
      <h1 className="page-title">Conciliação com o SAGU</h1>
      <p className="page-sub">
        Consulta de saldo, reserva e baixa passam por um adaptador. O conector padrão desta instalação é{' '}
        <strong>{status?.conector_padrao || '…'}</strong>. Não há API pública: use o mock ou um CSV/XLSX exportado.
      </p>
      {erro && <div className="alert error">{erro}</div>}
      <div className="card block">
        <h3>Cotas da unidade</h3>
        <table className="table">
          <thead><tr><th>Tipo</th><th>Inicial</th><th>Remanejado</th><th>Suplementado</th><th>Bloqueado</th><th>Utilizado</th><th>Saldo</th></tr></thead>
          <tbody>
            {cotas.map((c) => (
              <tr key={c.id}>
                <td>{c.tipo}</td>
                <td className="mono">{c.inicial}</td>
                <td className="mono">{c.remanejado}</td>
                <td className="mono">{c.suplementado}</td>
                <td className="mono">{c.bloqueado}</td>
                <td className="mono">{c.utilizado}</td>
                <td className="mono">{c.saldo}</td>
              </tr>
            ))}
            {cotas.length === 0 && <tr><td colSpan={7}>Nenhuma cota cadastrada.</td></tr>}
          </tbody>
        </table>
      </div>
      {saldo && (
        <div className="card block">
          <h3>Saldo consultado ({saldo.conector})</h3>
          <p>Atividade {saldo.atividade} · plano {saldo.plano || '—'} · centro {saldo.centro_custo || '—'}</p>
          <p>Saldo informado pelo conector: <strong>{saldo.saldo || saldo.aviso}</strong></p>
        </div>
      )}
      <div className="card block">
        <h3>Empenhos e autorizações de pagamento</h3>
        <label className="btn ghost">Importar CSV ou XLSX
          <input type="file" accept=".csv,.xlsx" hidden onChange={enviarArquivo} />
        </label>
        <table className="table">
          <thead><tr><th>Empenho</th><th>AP</th><th>Valor no arquivo</th><th>Valor local</th><th>Viagem</th><th>Situação</th></tr></thead>
          <tbody>
            {linhas.map((l, i) => (
              <tr key={`${l.empenho}-${i}`}>
                <td className="mono">{l.empenho || '—'}</td>
                <td className="mono">{l.ap || '—'}</td>
                <td className="mono">{l.valor || '—'}</td>
                <td className="mono">{l.valor_local || '—'}</td>
                <td className="mono">{l.viagem || '—'}</td>
                <td>{ROTULO[l.situacao] || l.situacao}</td>
              </tr>
            ))}
            {linhas.length === 0 && <tr><td colSpan={6}>Nenhum lançamento para conciliar.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
