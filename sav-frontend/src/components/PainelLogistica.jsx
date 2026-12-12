/**
 * Grupos com veículo da empresa que ainda não têm carro e motorista.
 * A logística reserva um veículo só, conferindo lugares e a agenda.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

export default function PainelLogistica({ user }) {
  const [grupos, setGrupos] = useState([]);
  const [veiculos, setVeiculos] = useState([]);
  const [motoristas, setMotoristas] = useState([]);
  const [escolha, setEscolha] = useState({});
  const [erro, setErro] = useState('');
  const [msg, setMsg] = useState('');

  function carregar() {
    Promise.all([api.gruposPendentes(), api.vehicles(), api.drivers()])
      .then(([g, v, d]) => { setGrupos(g); setVeiculos(v); setMotoristas(d); })
      .catch((e) => setErro(firstError(e)));
  }
  useEffect(carregar, []);

  function setCampo(id, campo, valor) {
    setEscolha((atual) => ({ ...atual, [id]: { ...(atual[id] || {}), [campo]: valor } }));
  }

  async function reservar(grupo) {
    setErro(''); setMsg('');
    const op = escolha[grupo.id] || {};
    try {
      await api.alocarGrupo(grupo.id, { vehicle: op.vehicle, driver: op.driver || null });
      setMsg(`${grupo.numero} programado. Um veículo para todo o grupo.`);
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  const podeReservar = user?.profile_role === 'SIL' || user?.profile_role === 'ADMIN';

  return (
    <>
      <h1 className="page-title">Painel da logística</h1>
      <p className="page-sub">
        Viagens em grupo com veículo da empresa, ainda sem programação.
        A reserva confere a quantidade de lugares e se o veículo ou o motorista já estão em outra viagem.
      </p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}
      {grupos.length === 0 && <div className="card block">Nenhum grupo aguardando programação.</div>}
      {grupos.map((g) => (
        <div className="card block" key={g.id} id={`logistica-${g.numero}`}>
          <h3>{g.numero} — {g.roteiro}</h3>
          <p>{g.objetivo}</p>
          <p>
            {g.saida?.split('-').reverse().join('/')} a {g.retorno?.split('-').reverse().join('/')}
            {g.hora_saida ? ` · saída ${g.hora_saida}` : ''}
            {g.hora_retorno ? ` · retorno ${g.hora_retorno}` : ''}
          </p>
          <p>
            Lugares necessários: <strong>{g.requisicao?.lugares ?? g.viajantes.length}</strong>
            {g.requisicao?.condutor ? ` · Condutor (viajante): ${g.requisicao.condutor}` : ''}
            {g.requisicao?.precisa_motorista ? ' · Precisa de motorista do SLT' : ''}
          </p>
          {g.avisos?.map((t) => <div key={t} className="alert warn">{t}</div>)}
          <table className="table">
            <thead><tr><th>Passageiro</th><th>Solicitação</th><th>Período</th><th>Conduz</th></tr></thead>
            <tbody>
              {g.viajantes.map((v) => (
                <tr key={v.id}>
                  <td>{v.nome}</td>
                  <td className="mono">{v.numero}</td>
                  <td>
                    {v.saida?.split('-').reverse().join('/')} a {v.retorno?.split('-').reverse().join('/')}
                    {v.periodo_divergente ? ' · diferente do grupo' : ''}
                  </td>
                  <td>{v.conduz ? 'Sim' : 'Não'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {podeReservar && (
            <div className="grid2" style={{ marginTop: 12 }}>
              <div className="field"><label>Veículo</label>
                <select value={escolha[g.id]?.vehicle || ''} onChange={(e) => setCampo(g.id, 'vehicle', e.target.value)}>
                  <option value="">Escolha</option>
                  {veiculos.map((v) => (
                    <option key={v.id} value={v.id}>{v.plate} — {v.model} ({v.seats} lugares)</option>
                  ))}
                </select>
              </div>
              <div className="field"><label>Motorista do SLT</label>
                <select value={escolha[g.id]?.driver || ''} onChange={(e) => setCampo(g.id, 'driver', e.target.value)}>
                  <option value="">{g.requisicao?.precisa_motorista ? 'Obrigatório' : 'Não precisa — um viajante conduz'}</option>
                  {motoristas.map((d) => (
                    <option key={d.id} value={d.id}>{d.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <button className="btn" type="button" onClick={() => reservar(g)}>Reservar este veículo para o grupo</button>
              </div>
            </div>
          )}
        </div>
      ))}
    </>
  );
}
