/**
 * Agenda de veículos e motoristas em grade diária, como no SAGU.
 * Também mostra o alerta de CNH vencida ou a vencer.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

function iso(d) {
  const z = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
}
function diasEntre(start, end) {
  const out = [];
  const a = new Date(`${start}T12:00:00`);
  const b = new Date(`${end}T12:00:00`);
  for (let d = new Date(a); d <= b; d.setDate(d.getDate() + 1)) out.push(iso(d));
  return out;
}
function ocupa(busy, dia) {
  return (busy || []).some((p) => dia >= p.start && dia <= p.end);
}

function Grade({ titulo, linhas, dias, rotulo }) {
  return (
    <div className="card block" style={{ overflowX: 'auto' }}>
      <h3>{titulo}</h3>
      <table className="agenda">
        <thead>
          <tr>
            <th>{rotulo}</th>
            {dias.map((d) => <th key={d}>{d.slice(8)}/{d.slice(5, 7)}</th>)}
          </tr>
        </thead>
        <tbody>
          {linhas.map((linha) => (
            <tr key={linha.id}>
              <td className={`recurso ${linha.alerta ? 'alerta' : ''}`}>
                {linha.nome}
                {linha.alerta && linha.alerta !== 'OK' && (
                  <div className="badge-exemplo">{linha.alerta === 'VENCIDA' ? 'CNH vencida' : 'CNH a vencer'}</div>
                )}
              </td>
              {dias.map((d) => (
                <td key={d} className={ocupa(linha.busy, d) ? 'ocupado' : ''} title={ocupa(linha.busy, d) ? 'Ocupado' : 'Livre'}>
                  {ocupa(linha.busy, d) ? '●' : ''}
                </td>
              ))}
            </tr>
          ))}
          {linhas.length === 0 && (
            <tr><td colSpan={dias.length + 1}>Nenhum cadastro ativo.</td></tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

export default function AgendaFrota() {
  const [dados, setDados] = useState(null);
  const [manutencoes, setManutencoes] = useState([]);
  const [error, setError] = useState('');
  const hoje = new Date();
  const fim = new Date(hoje); fim.setDate(fim.getDate() + 13);

  useEffect(() => {
    const start = iso(hoje);
    const end = iso(fim);
    Promise.all([api.agendaVeiculos(start, end), api.agendaMotoristas(start, end), api.manutencoes()])
      .then(([v, m, manut]) => { setDados({ v, m, start, end }); setManutencoes(manut); })
      .catch((e) => setError(firstError(e)));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <div className="alert error">{error}</div>;
  if (!dados) return <div className="card empty">Carregando agenda…</div>;
  const dias = diasEntre(dados.start, dados.end);
  const veiculos = (dados.v.vehicles || []).map((v) => ({
    id: v.vehicle_id, nome: v.vehicle, busy: v.busy,
  }));
  const motoristas = (dados.m.drivers || []).map((d) => ({
    id: d.driver_id, nome: d.driver, busy: d.busy, alerta: d.cnh_alert,
  }));

  return (
    <>
      <h1 className="page-title">Agenda da frota</h1>
      <p className="page-sub">Próximos 14 dias. Célula marcada é dia ocupado. A reserva recusa conflito de veículo, de motorista e CNH vencida.</p>
      {manutencoes.length > 0 && (
        <div className="card block">
          <h3>Manutenção preventiva</h3>
          <ul>
            {manutencoes.map((m) => (
              <li key={m.id}>{m.title} — {m.alerta === 'OK' ? 'em dia' : m.alerta}
                {m.due_km ? ` · ${m.due_km} km` : ''}{m.due_date ? ` · ${m.due_date}` : ''}</li>
            ))}
          </ul>
        </div>
      )}
      <Grade titulo="Veículos" rotulo="Veículo" linhas={veiculos} dias={dias} />
      <Grade titulo="Motoristas" rotulo="Motorista" linhas={motoristas} dias={dias} />
    </>
  );
}
