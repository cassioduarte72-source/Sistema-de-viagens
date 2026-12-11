/**
 * Cadastros que o SAGU já tinha: veículos, motoristas, colaboradores,
 * usuários liberados, patrocinadores (CNPJ) e projetos externos.
 * Tudo criado aqui pode ser marcado como exemplo.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const ABAS = [
  ['veiculos', 'Veículos'],
  ['motoristas', 'Motoristas'],
  ['pessoas', 'Colaboradores e liberados'],
  ['patrocinadores', 'Patrocinadores'],
  ['projetos', 'Projetos externos'],
  ['combustivel', 'Abastecimento'],
];

export default function Cadastros() {
  const [aba, setAba] = useState('veiculos');
  const [msg, setMsg] = useState('');
  const [error, setError] = useState('');
  const [listas, setListas] = useState({ veiculos: [], motoristas: [], pessoas: [], patrocinadores: [], projetos: [] });

  function carregar() {
    Promise.all([
      api.vehicles(), api.drivers(), api.listarFavorecidos(),
      api.listarPatrocinadores(), api.listarProjetos(),
    ]).then(([veiculos, motoristas, pessoas, patrocinadores, projetos]) => {
      setListas({ veiculos, motoristas, pessoas, patrocinadores, projetos });
    }).catch((e) => setError(firstError(e)));
  }
  useEffect(carregar, []);

  async function enviar(fn) {
    setError(''); setMsg('');
    try { await fn(); setMsg('Cadastro gravado.'); carregar(); }
    catch (e) { setError(firstError(e)); }
  }

  return (
    <>
      <h1 className="page-title">Cadastros</h1>
      <p className="page-sub">Os mesmos cadastros do módulo de viagens do SAGU. Marque «exemplo» quando o registro for só de demonstração.</p>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginBottom: 16 }}>
        {ABAS.map(([id, rotulo]) => (
          <button key={id} className={`btn ${aba === id ? '' : 'ghost'}`} onClick={() => setAba(id)}>{rotulo}</button>
        ))}
      </div>
      {error && <div className="alert error">{error}</div>}
      {msg && <div className="alert warn">{msg}</div>}

      {aba === 'veiculos' && (
        <Bloco titulo="Veículos" itens={listas.veiculos.map((v) => `${v.plate} — ${v.model}${v.is_cargo ? ' · carga' : ''}${v.is_example ? ' · exemplo' : ''}`)}
          onSubmit={(f) => enviar(() => api.criarVeiculo({
            plate: f.plate, model: f.model, year: f.year || null,
            is_cargo: f.is_cargo === 'on', active: true, is_example: f.is_example === 'on',
          }))}
          campos={[['plate', 'Placa'], ['model', 'Modelo'], ['year', 'Ano']]}
          checks={[['is_cargo', 'Carga'], ['is_example', 'Exemplo']]} />
      )}
      {aba === 'motoristas' && (
        <Bloco titulo="Motoristas" itens={listas.motoristas.map((d) => `${d.name} · CNH ${d.cnh_number} até ${d.cnh_expiry}${d.is_embrapa ? ' · Embrapa' : ' · SLT'}${d.cnh_alert && d.cnh_alert !== 'OK' ? ` · ${d.cnh_alert}` : ''}`)}
          onSubmit={(f) => enviar(() => api.criarMotorista({
            name: f.name, cnh_number: f.cnh_number, cnh_expiry: f.cnh_expiry,
            is_embrapa: f.is_embrapa === 'on', active: true, is_example: f.is_example === 'on',
          }))}
          campos={[['name', 'Nome'], ['cnh_number', 'CNH'], ['cnh_expiry', 'Validade', 'date']]}
          checks={[['is_embrapa', 'Motorista da Embrapa'], ['is_example', 'Exemplo']]} />
      )}
      {aba === 'pessoas' && (
        <Bloco titulo="Colaboradores e usuários liberados"
          itens={listas.pessoas.filter((p) => p.person_type !== 'EMPLOYEE').map((p) => `${p.full_name} · ${p.person_type_display}${p.is_example ? ' · exemplo' : ''}`)}
          onSubmit={(f) => enviar(() => api.criarFavorecido({
            full_name: f.full_name, person_type: f.person_type || 'COLLABORATOR',
            registration_number: f.registration_number, cpf: f.cpf, email: f.email,
            unit: 'CNPMF', is_example: f.is_example === 'on', active: true,
          }))}
          campos={[
            ['full_name', 'Nome'], ['registration_number', 'Matrícula'],
            ['cpf', 'CPF'], ['email', 'E-mail'],
          ]}
          selects={[['person_type', 'Vínculo', [['COLLABORATOR', 'Colaborador'], ['RELEASED', 'Usuário liberado']]]]}
          checks={[['is_example', 'Exemplo']]} />
      )}
      {aba === 'patrocinadores' && (
        <Bloco titulo="Patrocinadores" itens={listas.patrocinadores.map((p) => `${p.name} · CNPJ ${p.document || '—'}${p.is_example ? ' · exemplo' : ''}`)}
          onSubmit={(f) => enviar(() => api.criarPatrocinador({
            name: f.name, document: f.document, active: true, is_example: f.is_example === 'on',
          }))}
          campos={[['name', 'Nome'], ['document', 'CNPJ']]}
          checks={[['is_example', 'Exemplo']]} />
      )}
      {aba === 'projetos' && (
        <Bloco titulo="Projetos externos" itens={listas.projetos.filter((p) => p.is_external).map((p) => `${p.number} — ${p.name} · ${p.responsible || 'sem coordenador'}`)}
          onSubmit={(f) => enviar(() => api.criarProjeto({
            number: f.number, name: f.name, responsible: f.responsible,
            is_external: true, start_date: f.start_date || null, end_date: f.end_date || null,
            active: true, is_example: f.is_example === 'on',
          }))}
          campos={[
            ['number', 'Número'], ['name', 'Nome'], ['responsible', 'Coordenador'],
            ['start_date', 'Início', 'date'], ['end_date', 'Fim', 'date'],
          ]}
          checks={[['is_example', 'Exemplo']]} />
      )}
      {aba === 'combustivel' && <Abastecer veiculos={listas.veiculos} onOk={() => setMsg('Abastecimento lançado.')} />}
    </>
  );
}

function Bloco({ titulo, itens, onSubmit, campos, checks = [], selects = [] }) {
  function handle(e) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target).entries());
    onSubmit(data);
    e.target.reset();
  }
  return (
    <div className="card block">
      <h3>{titulo}</h3>
      <ul>{itens.slice(0, 12).map((t) => <li key={t}>{t}</li>)}
        {itens.length === 0 && <li>Nenhum registro.</li>}
      </ul>
      <form onSubmit={handle} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
        {campos.map(([name, label, type]) => (
          <div className="field" key={name} style={{ minWidth: 140 }}>
            <label>{label}</label>
            <input name={name} type={type || 'text'} required={name !== 'year' && name !== 'email'} />
          </div>
        ))}
        {selects.map(([name, label, opcoes]) => (
          <div className="field" key={name}>
            <label>{label}</label>
            <select name={name}>{opcoes.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          </div>
        ))}
        {checks.map(([name, label]) => (
          <label key={name} style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
            <input type="checkbox" name={name} /> {label}
          </label>
        ))}
        <button className="btn">Gravar</button>
      </form>
    </div>
  );
}

function Abastecer({ veiculos, onOk }) {
  const [error, setError] = useState('');
  async function handle(e) {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target).entries());
    setError('');
    try {
      await api.criarAbastecimento({
        vehicle: f.vehicle, fueled_at: f.fueled_at, fuel_type: f.fuel_type,
        liters: f.liters, unit_price: f.unit_price, odometer_km: f.odometer_km || null,
        station: f.station, notes: f.notes, is_example: f.is_example === 'on',
        travel_request: f.travel_request || null,
      });
      e.target.reset();
      onOk();
    } catch (err) { setError(firstError(err)); }
  }
  return (
    <div className="card block">
      <h3>Abastecimento</h3>
      <p className="hint">O custo de combustível da viagem é a soma dos abastecimentos ligados a ela.</p>
      {error && <div className="alert error">{error}</div>}
      <form onSubmit={handle} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}>
        <div className="field"><label>Veículo</label>
          <select name="vehicle" required>
            {veiculos.map((v) => <option key={v.id} value={v.id}>{v.plate}</option>)}
          </select>
        </div>
        <div className="field"><label>Data</label><input type="date" name="fueled_at" required /></div>
        <div className="field"><label>Combustível</label>
          <select name="fuel_type">
            <option value="DIESEL">Diesel</option>
            <option value="GASOLINE">Gasolina</option>
            <option value="ETHANOL">Etanol</option>
          </select>
        </div>
        <div className="field"><label>Litros</label><input name="liters" required /></div>
        <div className="field"><label>Preço/L</label><input name="unit_price" required /></div>
        <div className="field"><label>Odômetro</label><input name="odometer_km" /></div>
        <div className="field"><label>Posto</label><input name="station" /></div>
        <div className="field"><label>Viagem (id, opcional)</label><input name="travel_request" /></div>
        <label><input type="checkbox" name="is_example" /> Exemplo</label>
        <button className="btn">Lançar</button>
      </form>
    </div>
  );
}
