/**
 * Manutenção preventiva da frota, por quilometragem ou por data.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

export default function Manutencao() {
  const [itens, setItens] = useState([]);
  const [veiculos, setVeiculos] = useState([]);
  const [form, setForm] = useState({ title: 'Troca de óleo', due_km: '25000', due_date: '' });
  const [erro, setErro] = useState('');
  const [msg, setMsg] = useState('');

  function carregar() {
    api.manutencoes().then(setItens).catch((e) => setErro(firstError(e)));
    api.vehicles().then(setVeiculos).catch(() => {});
  }
  useEffect(carregar, []);

  async function incluir() {
    try {
      await api.criarManutencao({
        vehicle: veiculos[0]?.id,
        title: form.title,
        due_km: form.due_km || null,
        due_date: form.due_date || null,
        is_example: true,
      });
      setMsg('Manutenção preventiva incluída.');
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  return (
    <>
      <h1 className="page-title">Manutenção preventiva</h1>
      <p className="page-sub">Revisões da frota por quilometragem ou por data, com o alerta de vencimento.</p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}
      <div className="card block">
        <table className="table">
          <thead><tr><th>Veículo</th><th>Serviço</th><th>Km previsto</th><th>Data</th><th>Alerta</th></tr></thead>
          <tbody>
            {itens.map((m) => (
              <tr key={m.id}>
                <td className="mono">{m.vehicle_plate || m.vehicle}</td>
                <td>{m.title}{m.is_example && <div className="badge-exemplo">exemplo</div>}</td>
                <td>{m.due_km || '—'}</td>
                <td>{m.due_date || '—'}</td>
                <td>{m.alerta}</td>
              </tr>
            ))}
            {itens.length === 0 && <tr><td colSpan={5}>Nenhuma manutenção cadastrada.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="card block">
        <h3>Nova manutenção</h3>
        <div className="field"><label>Serviço</label><input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
        <div className="field"><label>Quilometragem prevista</label><input value={form.due_km} onChange={(e) => setForm({ ...form, due_km: e.target.value })} /></div>
        <div className="field"><label>Data prevista</label><input type="date" value={form.due_date} onChange={(e) => setForm({ ...form, due_date: e.target.value })} /></div>
        <button className="btn" onClick={incluir}>Incluir manutenção</button>
      </div>
    </>
  );
}
