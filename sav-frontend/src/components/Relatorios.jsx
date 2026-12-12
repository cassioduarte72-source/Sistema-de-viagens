/**
 * Consultas do SDP: tributos por colaborador, gerador de relatórios salvos e pedidos de passaporte.
 * Tela distinta do painel de gastos.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const money = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

export default function Relatorios({ onImpressao }) {
  const [tributos, setTributos] = useState(null);
  const [salvos, setSalvos] = useState([]);
  const [resultado, setResultado] = useState(null);
  const [passaportes, setPassaportes] = useState([]);
  const [nome, setNome] = useState('Diárias por colaborador');
  const [metrica, setMetrica] = useState('diarias_por_empregado');
  const [erro, setErro] = useState('');

  function carregar() {
    api.tributos().then(setTributos).catch((e) => setErro(firstError(e)));
    api.relatoriosSalvos().then(setSalvos).catch(() => {});
    api.passaportes().then(setPassaportes).catch(() => {});
  }
  useEffect(carregar, []);

  async function salvar() {
    try {
      await api.salvarRelatorio({ nome, contexto: 'SV', definicao: { metrica } });
      setSalvos(await api.relatoriosSalvos());
    } catch (e) { setErro(firstError(e)); }
  }

  const codigos = tributos?.aliquotas || [];

  return (
    <>
      <h1 className="page-title">Relatórios</h1>
      <p className="page-sub">Tributos por colaborador, gerador de relatórios salvos e pedidos de passaporte. O painel de gastos fica em outro menu.</p>
      {erro && <div className="alert error">{erro}</div>}
      <div className="card block">
        <h3>Tributos por colaborador</h3>
        <table className="table">
          <thead>
            <tr>
              <th>Colaborador</th><th>Base</th>
              {codigos.map((a) => <th key={a.codigo}>{a.nome} ({a.aliquota}%)</th>)}
            </tr>
          </thead>
          <tbody>
            {(tributos?.linhas || []).map((l) => (
              <tr key={l.colaborador}>
                <td>{l.colaborador}</td>
                <td className="mono">{money(l.base)}</td>
                {codigos.map((a) => <td key={a.codigo} className="mono">{money(l.tributos[a.codigo])}</td>)}
              </tr>
            ))}
            {(tributos?.linhas || []).length === 0 && <tr><td colSpan={2 + codigos.length}>Nenhum colaborador com valor.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="card block">
        <h3>Gerador de relatórios</h3>
        <div className="field"><label>Nome</label><input value={nome} onChange={(e) => setNome(e.target.value)} /></div>
        <div className="field"><label>Métrica</label>
          <select value={metrica} onChange={(e) => setMetrica(e.target.value)}>
            <option value="diarias_por_empregado">Diárias por favorecido</option>
            <option value="abastecimento_por_pcv">Abastecimento por prestação</option>
          </select>
        </div>
        <button className="btn" onClick={salvar}>Salvar relatório</button>
        <table className="table">
          <thead><tr><th>Nome</th><th>Contexto</th><th></th></tr></thead>
          <tbody>
            {salvos.map((r) => (
              <tr key={r.id}>
                <td>{r.nome}{r.exemplo && <div className="badge-exemplo">exemplo</div>}</td>
                <td>{r.contexto}</td>
                <td><button className="btn ghost" onClick={() => api.executarRelatorio(r.id).then(setResultado)}>Executar</button></td>
              </tr>
            ))}
          </tbody>
        </table>
        {resultado && (
          <pre className="mono" style={{ whiteSpace: 'pre-wrap' }}>{resultado.nome}{'\n'}{JSON.stringify(resultado.linhas, null, 2)}</pre>
        )}
      </div>
      <div className="card block">
        <h3>Pedidos de passaporte</h3>
        <table className="table">
          <thead><tr><th>Requerente</th><th>País</th><th>Situação</th></tr></thead>
          <tbody>
            {passaportes.map((p) => (
              <tr key={p.id}><td>{p.holder_name}</td><td>{p.destination_country}</td><td>{p.status}</td></tr>
            ))}
            {passaportes.length === 0 && <tr><td colSpan={3}>Nenhum pedido.</td></tr>}
          </tbody>
        </table>
        <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
          <button className="btn ghost" onClick={() => onImpressao('rt')}>Impressão da RT</button>
          <button className="btn ghost" onClick={() => onImpressao('pcv')}>Impressão da PCV</button>
          <button className="btn ghost" onClick={() => onImpressao('seguro')}>Seguro</button>
          <button className="btn ghost" onClick={() => onImpressao('papeleta')}>Papeleta</button>
        </div>
      </div>
    </>
  );
}
