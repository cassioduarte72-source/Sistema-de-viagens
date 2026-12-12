/**
 * Alçadas condicionais do SDP: Diretor, Presidente, DE e DE/MAPA.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const FASES = [
  ['AWAITING_DIRECTOR', 'Diretor da unidade'],
  ['AWAITING_PRESIDENT', 'Presidente'],
  ['AWAITING_DE', 'DE'],
  ['AWAITING_DE_MAPA', 'DE e MAPA'],
];

export default function Alcadas() {
  const [regras, setRegras] = useState([]);
  const [nome, setNome] = useState('Viagem sem ônus');
  const [fase, setFase] = useState('AWAITING_DIRECTOR');
  const [quando, setQuando] = useState('sem_onus');
  const [erro, setErro] = useState('');
  const [msg, setMsg] = useState('');

  function carregar() {
    api.regras().then(setRegras).catch((e) => setErro(firstError(e)));
  }
  useEffect(carregar, []);

  async function incluir() {
    const mapa = {
      sem_onus: { sem_onus: true },
      internacional: { internacional: true },
      valor: { valor_min: 8000 },
      antecedencia: { antecedencia_max_dias: 5 },
    };
    try {
      await api.criarRegra({ nome, fase, quando: mapa[quando] || {}, prioridade: 40, descricao: 'Regra incluída na tela de alçadas.' });
      setMsg('Alçada incluída.');
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  return (
    <>
      <h1 className="page-title">Alçadas</h1>
      <p className="page-sub">Regras que escolhem Diretor, Presidente, DE ou DE e MAPA conforme a viagem.</p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}
      <div className="card block">
        <table className="table">
          <thead><tr><th>Código</th><th>Nome</th><th>Fase</th><th>Quando</th><th>Prioridade</th></tr></thead>
          <tbody>
            {regras.map((r) => (
              <tr key={r.id}>
                <td className="mono">{r.codigo}</td>
                <td>{r.nome}</td>
                <td>{r.fase}</td>
                <td className="mono">{JSON.stringify(r.quando)}</td>
                <td>{r.prioridade}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="card block">
        <h3>Nova alçada</h3>
        <div className="field"><label>Nome</label><input value={nome} onChange={(e) => setNome(e.target.value)} /></div>
        <div className="field"><label>Encaminhar para</label>
          <select value={fase} onChange={(e) => setFase(e.target.value)}>
            {FASES.map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </div>
        <div className="field"><label>Condição</label>
          <select value={quando} onChange={(e) => setQuando(e.target.value)}>
            <option value="sem_onus">Sem ônus</option>
            <option value="internacional">Internacional</option>
            <option value="valor">Valor a partir de R$ 8.000</option>
            <option value="antecedencia">Antecedência de até 5 dias</option>
          </select>
        </div>
        <button className="btn" onClick={incluir}>Incluir alçada</button>
      </div>
    </>
  );
}
