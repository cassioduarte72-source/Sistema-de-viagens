/**
 * Abre uma viagem em grupo (o solicitante e os colegas) ou vincula
 * solicitações que já existem. Cada pessoa guarda os próprios números.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';
import QuadroSaldo from './QuadroSaldo';

const money = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

function isoDaqui(dias) {
  const d = new Date();
  d.setDate(d.getDate() + dias);
  const z = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${z(d.getMonth() + 1)}-${z(d.getDate())}`;
}

function viajanteVazio(nome = '') {
  return {
    full_name: nome, cpf: '', email: '', daily_quantity: '2.5', daily_rate: '128.00',
    advance: '', estimated_ticket: '', departure_date: '', return_date: '', conduz: false,
    sdp_number: '',
  };
}

export default function GrupoViagem({ user }) {
  const [grupos, setGrupos] = useState([]);
  const [aberto, setAberto] = useState(null);
  const [atividades, setAtividades] = useState([]);
  const [minhas, setMinhas] = useState([]);
  const [marcar, setMarcar] = useState({});
  const [atividade, setAtividade] = useState('');
  const [politica, setPolitica] = useState(null);
  const [erro, setErro] = useState('');
  const [msg, setMsg] = useState('');
  const [form, setForm] = useState({
    origin_city: 'Cruz das Almas', origin_state: 'BA',
    destination_city: 'Itabuna', destination_state: 'BA',
    itinerary: 'Cruz das Almas — Itabuna — Cruz das Almas',
    departure_date: isoDaqui(70), return_date: isoDaqui(72),
    departure_time: '07:30', return_time: '17:00',
    trip_type: 'EMBRAPA_NO_SLT',
    objective: 'Visita técnica de demonstração com a equipe',
    viajantes: [{ ...viajanteVazio(user?.full_name || ''), conduz: true }, viajanteVazio()],
  });

  function carregar() {
    api.grupos().then(setGrupos).catch((e) => setErro(firstError(e)));
    api.minhasViagens().then(setMinhas).catch(() => {});
    api.politicaSaldo().then(setPolitica).catch(() => {});
    if (user?.full_name) {
      api.activitiesByResponsavel(user.full_name).then((lista) => {
        setAtividades(lista);
        setAtividade((atual) => atual || lista[0]?.id || '');
      }).catch(() => {});
    }
  }
  useEffect(carregar, [user?.full_name]);

  function atualizarViajante(i, campo, valor) {
    const copia = form.viajantes.map((v, idx) => {
      const item = { ...v };
      if (idx === i) item[campo] = valor;
      if (campo === 'conduz' && valor) item.conduz = idx === i;
      return item;
    });
    setForm({ ...form, viajantes: copia });
  }

  async function criar(e) {
    e.preventDefault();
    setErro(''); setMsg('');
    const viajantes = form.viajantes.filter((v) => v.full_name.trim()).map((v) => ({
      full_name: v.full_name.trim(),
      cpf: v.cpf, email: v.email,
      daily_quantity: v.daily_quantity, daily_rate: v.daily_rate,
      estimated_ticket: v.estimated_ticket || '0',
      departure_date: v.departure_date || null,
      return_date: v.return_date || null,
      conduz: !!v.conduz,
      sdp_number: v.sdp_number,
      research_activity: atividade || null,
      advances: v.advance ? [{ nature: 'URBAN_TRANSPORT', value: v.advance }] : [],
    }));
    if (viajantes.length < 2) {
      setErro('Inclua você e pelo menos um colega. O grupo é para quem vai junto.');
      return;
    }
    if (form.trip_type === 'EMBRAPA_NO_SLT' && !viajantes.some((v) => v.conduz)) {
      setErro('Indique qual viajante conduz o veículo da Embrapa.');
      return;
    }
    try {
      const criado = await api.criarGrupo({ ...form, transport_means: 'ROAD', viajantes });
      setAberto(criado);
      setMsg(`Grupo ${criado.numero} criado. Cada viajante ficou com a própria solicitação.`);
      setForm({
        ...form,
        viajantes: [{ ...viajanteVazio(user?.full_name || ''), conduz: true }, viajanteVazio()],
      });
      setGrupos(await api.grupos());
    } catch (err) { setErro(firstError(err)); }
  }

  async function abrir(id) {
    setErro('');
    try { setAberto(await api.grupo(id)); }
    catch (err) { setErro(firstError(err)); }
  }

  async function vincular() {
    const ids = Object.entries(marcar).filter(([, on]) => on).map(([id]) => id);
    if (!aberto || ids.length === 0) return;
    setErro('');
    try {
      const atual = await api.vincularGrupo(aberto.id, ids);
      setAberto(atual);
      setMarcar({});
      setMsg('Solicitações vinculadas. Diárias, PCV, pagamento e número do SDP de cada uma foram mantidos.');
    } catch (err) { setErro(firstError(err)); }
  }

  async function retirar(membro) {
    setErro('');
    try {
      setAberto(await api.retirarDoGrupo(aberto.id, membro));
      setMsg('Viajante retirado do grupo. A solicitação dele continua existindo.');
    } catch (err) { setErro(firstError(err)); }
  }

  async function mudarPolitica(modo) {
    try { setPolitica(await api.salvarPoliticaSaldo(modo)); }
    catch (err) { setErro(firstError(err)); }
  }

  const podePolitica = user?.profile_role === 'ADMIN' || user?.profile_role === 'FINANCE';
  const jaNoGrupo = new Set((aberto?.viajantes || []).map((v) => v.solicitacao));
  const inativas = ['Cancelada', 'Cancelada pelo solicitante', 'Não atendida'];

  return (
    <>
      <h1 className="page-title">Viagem em grupo</h1>
      <p className="page-sub">
        Uma pessoa abre a viagem para si e para os colegas, ou junta solicitações que já existem.
        O roteiro, o período e o transporte são os mesmos. Diárias, adiantamento, prestação de contas,
        ordem bancária e número no SDP continuam de cada um.
      </p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}

      <form className="card block" onSubmit={criar} id="form-grupo">
        <h3>Criar grupo</h3>
        <div className="grid2">
          <div className="field"><label>Objetivo</label>
            <input value={form.objective} onChange={(e) => setForm({ ...form, objective: e.target.value })} />
          </div>
          <div className="field"><label>Roteiro</label>
            <input value={form.itinerary} onChange={(e) => setForm({ ...form, itinerary: e.target.value })} />
          </div>
          <div className="field"><label>Destino</label>
            <input value={form.destination_city} onChange={(e) => setForm({ ...form, destination_city: e.target.value })} />
          </div>
          <div className="field"><label>UF</label>
            <input value={form.destination_state} maxLength={2} onChange={(e) => setForm({ ...form, destination_state: e.target.value })} />
          </div>
          <div className="field"><label>Saída do grupo</label>
            <input type="date" value={form.departure_date} onChange={(e) => setForm({ ...form, departure_date: e.target.value })} />
          </div>
          <div className="field"><label>Retorno do grupo</label>
            <input type="date" value={form.return_date} onChange={(e) => setForm({ ...form, return_date: e.target.value })} />
          </div>
          <div className="field"><label>Hora de saída</label>
            <input type="time" value={form.departure_time} onChange={(e) => setForm({ ...form, departure_time: e.target.value })} />
          </div>
          <div className="field"><label>Hora de retorno</label>
            <input type="time" value={form.return_time} onChange={(e) => setForm({ ...form, return_time: e.target.value })} />
          </div>
          <div className="field"><label>Transporte</label>
            <select value={form.trip_type} onChange={(e) => setForm({ ...form, trip_type: e.target.value })}>
              <option value="EMBRAPA_NO_SLT">Veículo da Embrapa, conduzido por um viajante</option>
              <option value="EMBRAPA_WITH_SLT">Veículo da Embrapa com motorista do SLT</option>
              <option value="AIR">Aéreo</option>
              <option value="PRIVATE_VEHICLE">Veículo particular</option>
            </select>
          </div>
          <div className="field"><label>Atividade / fonte (vale para os viajantes novos)</label>
            <select value={atividade} onChange={(e) => setAtividade(e.target.value)}>
              <option value="">Sem atividade</option>
              {atividades.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.code} — saldo {money(a.orcamento?.disponivel ?? a.balance)}
                </option>
              ))}
            </select>
          </div>
        </div>

        <h3 style={{ marginTop: 18 }}>Viajantes</h3>
        <p className="hint">Ida ou volta próprias são permitidas. O sistema avisa, e não deixa a mesma pessoa em dois grupos no mesmo período.</p>
        {form.viajantes.map((v, i) => (
          <div key={i} className="card" style={{ padding: 12, marginBottom: 10 }}>
            <div className="grid2">
              <div className="field"><label>Nome</label>
                <input value={v.full_name} onChange={(e) => atualizarViajante(i, 'full_name', e.target.value)} />
              </div>
              <div className="field"><label>CPF</label>
                <input value={v.cpf} onChange={(e) => atualizarViajante(i, 'cpf', e.target.value)} placeholder="000.000.000-00" />
              </div>
              <div className="field"><label>Diárias</label>
                <input value={v.daily_quantity} onChange={(e) => atualizarViajante(i, 'daily_quantity', e.target.value)} />
              </div>
              <div className="field"><label>Valor da diária (R$)</label>
                <input value={v.daily_rate} onChange={(e) => atualizarViajante(i, 'daily_rate', e.target.value)} />
              </div>
              <div className="field"><label>Adiantamento (R$)</label>
                <input value={v.advance} onChange={(e) => atualizarViajante(i, 'advance', e.target.value)} />
              </div>
              <div className="field"><label>Passagem estimada (R$)</label>
                <input value={v.estimated_ticket} onChange={(e) => atualizarViajante(i, 'estimated_ticket', e.target.value)} />
              </div>
              <div className="field"><label>Ida própria (opcional)</label>
                <input type="date" value={v.departure_date} onChange={(e) => atualizarViajante(i, 'departure_date', e.target.value)} />
              </div>
              <div className="field"><label>Volta própria (opcional)</label>
                <input type="date" value={v.return_date} onChange={(e) => atualizarViajante(i, 'return_date', e.target.value)} />
              </div>
              <div className="field"><label>Nº da SV no SDP (se já existir)</label>
                <input value={v.sdp_number} onChange={(e) => atualizarViajante(i, 'sdp_number', e.target.value)} placeholder="CNPMF-000000/2026" />
              </div>
              <label style={{ alignSelf: 'end' }}>
                <input type="checkbox" checked={!!v.conduz} onChange={(e) => atualizarViajante(i, 'conduz', e.target.checked)} />
                {' '}Este viajante conduz
              </label>
            </div>
          </div>
        ))}
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn ghost" onClick={() => setForm({ ...form, viajantes: [...form.viajantes, viajanteVazio()] })}>
            Acrescentar colega
          </button>
          <button className="btn" type="submit">Criar grupo</button>
        </div>
      </form>

      {aberto && (
        <div className="card block" id="grupo-aberto">
          <h3>{aberto.numero} — {aberto.roteiro}</h3>
          <p>{aberto.objetivo}</p>
          <p>Período do grupo: {aberto.saida.split('-').reverse().join('/')} a {aberto.retorno.split('-').reverse().join('/')}
            {aberto.hora_saida ? ` · saída ${aberto.hora_saida}` : ''}
            {aberto.hora_retorno ? ` · retorno ${aberto.hora_retorno}` : ''}
          </p>
          {aberto.requisicao && (
            <p>Requisição de veículo {aberto.requisicao.numero}: {aberto.requisicao.status_rotulo}.
              {' '}Lugares: {aberto.requisicao.lugares}.
              {aberto.requisicao.condutor ? ` Condutor: ${aberto.requisicao.condutor}.` : ''}
              {aberto.requisicao.precisa_motorista ? ' A logística indica o motorista do SLT.' : ''}
            </p>
          )}
          {aberto.avisos?.length > 0 && aberto.avisos.map((t) => <div key={t} className="alert warn">{t}</div>)}
          <table className="table">
            <thead><tr><th>Viajante</th><th>Solicitação</th><th>Nº SDP</th><th>OB</th><th>Período</th><th></th></tr></thead>
            <tbody>
              {aberto.viajantes.map((v) => (
                <tr key={v.id}>
                  <td>{v.nome}{v.conduz ? ' · conduz' : ''}{v.periodo_divergente ? ' · período próprio' : ''}</td>
                  <td className="mono">{v.numero}</td>
                  <td className="mono">{v.sdp_number || '—'}</td>
                  <td className="mono">{v.pagamento || '—'}</td>
                  <td>{v.saida?.split('-').reverse().join('/')} a {v.retorno?.split('-').reverse().join('/')}</td>
                  <td><button type="button" className="btn quiet" onClick={() => retirar(v.id)}>Sair do grupo</button></td>
                </tr>
              ))}
            </tbody>
          </table>
          <QuadroSaldo dados={aberto.conferencia} />
          <h3>Vincular solicitações que já existem</h3>
          <p className="hint">O roteiro e o transporte passam a ser os do grupo. Datas diferentes geram aviso. Números individuais não mudam.</p>
          {(minhas || []).filter((v) => !jaNoGrupo.has(v.id) && !inativas.includes(v.status)).slice(0, 8).map((v) => (
            <label key={v.id} style={{ display: 'block', marginBottom: 6 }}>
              <input type="checkbox" checked={!!marcar[v.id]} onChange={(e) => setMarcar({ ...marcar, [v.id]: e.target.checked })} />
              {' '}{v.numero} — {v.favorecido} — {v.roteiro} ({v.saida} a {v.retorno})
            </label>
          ))}
          <button type="button" className="btn" onClick={vincular}>Vincular selecionadas</button>
        </div>
      )}

      <div className="card block">
        <h3>Grupos</h3>
        <table className="table">
          <thead><tr><th>Grupo</th><th>Roteiro</th><th>Período</th><th>Viajantes</th><th>Custo</th></tr></thead>
          <tbody>
            {grupos.map((g) => (
              <tr key={g.id} onClick={() => abrir(g.id)} style={{ cursor: 'pointer' }}>
                <td className="mono">{g.numero}{g.exemplo ? ' · exemplo' : ''}</td>
                <td>{g.roteiro}</td>
                <td>{g.saida?.split('-').reverse().join('/')} a {g.retorno?.split('-').reverse().join('/')}</td>
                <td>{g.viajantes?.length || 0}</td>
                <td className="mono">{money(g.conferencia?.custo_total)}</td>
              </tr>
            ))}
            {grupos.length === 0 && <tr><td colSpan={5}>Nenhum grupo ainda.</td></tr>}
          </tbody>
        </table>
      </div>

      {podePolitica && politica && (
        <div className="card block">
          <h3>Se faltar saldo</h3>
          <p>Hoje: <strong>{politica.rotulo}</strong>.</p>
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="btn ghost" onClick={() => mudarPolitica('bloquear')}>Bloquear o envio</button>
            <button type="button" className="btn ghost" onClick={() => mudarPolitica('alertar')}>Só alertar</button>
          </div>
        </div>
      )}
    </>
  );
}
