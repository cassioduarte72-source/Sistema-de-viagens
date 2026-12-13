/**
 * Configuração > Notificações por e-mail.
 * A unidade liga cada aviso, edita o texto e escolhe os destinatários.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const EVENTOS = [
  ['av_autorizada', 'AV autorizada'],
  ['sv_devolvida', 'SV devolvida'],
  ['sv_reprovada', 'SV não aprovada'],
  ['pagamento_efetuado', 'Adiantamento ou diárias pagos'],
  ['bilhete_confirmado', 'Bilhete emitido ou RT confirmada'],
  ['pcv_lembrete', 'Lembrete do prazo da PCV'],
  ['pcv_vencida', 'PCV vencida'],
  ['pcv_devolvida', 'PCV devolvida para ajuste'],
  ['pcv_encerrada', 'PCV aprovada e encerrada'],
  ['veiculo_agendado', 'Veículo agendado'],
  ['grupo_logistica', 'Aviso à Logística – viagem em grupo'],
  ['cnh_a_vencer', 'CNH a vencer'],
  ['fase', 'Mudança de fase'],
  ['situacao', 'Mudança de situação'],
];

const VAZIO = {
  name: '', event: 'av_autorizada', fase: 'APPROVED', subject: '[SAGU] {numero_viagem}',
  body: 'Prezado(a) {nome},\n\nViagem {numero_viagem} para {destino}, período {periodo}. Prazo da PCV: {prazo_pcv}. Valor: {valor}. Motivo: {motivo}.\n{link}',
  to_requester: true, to_beneficiary: false, to_approver: false, to_finance: false, to_logistics: false, copy_to: '',
  business_days: 2, repeat_business_days: 0,
};

export default function Notificacoes({ onEnvios }) {
  const [avisos, setAvisos] = useState([]);
  const [atual, setAtual] = useState(null);
  const [novo, setNovo] = useState(VAZIO);
  const [msg, setMsg] = useState('');
  const [erro, setErro] = useState('');

  function carregar() {
    api.avisos().then((lista) => {
      setAvisos(lista);
      setAtual((atual) => atual || lista[0] || null);
    }).catch((e) => setErro(firstError(e)));
  }
  useEffect(carregar, []);

  function escolher(aviso) {
    setAtual({ ...aviso });
  }

  async function salvar(aviso) {
    try {
      const salvo = await api.salvarAviso(aviso.id, aviso);
      setMsg(`${salvo.name} atualizado.`);
      setAvisos(await api.avisos());
      setAtual(salvo);
    } catch (e) { setErro(firstError(e)); }
  }

  async function incluir() {
    const prazo = ['pcv_lembrete', 'pcv_vencida', 'cnh_a_vencer'].includes(novo.event);
    const event = novo.event === 'fase' ? `fase:${novo.fase}` : novo.event === 'situacao' ? `situacao:${novo.fase}` : novo.event;
    try {
      await api.criarAviso({
        ...novo, event, trigger: prazo ? 'PRAZO' : 'EVENTO',
        code: `custom-${Date.now()}`,
      });
      setMsg('Aviso incluído.');
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  return (
    <>
      <h1 className="page-title">Notificações por e-mail</h1>
      <p className="page-sub">
        Configuração. Variáveis do modelo: {'{nome}'}, {'{numero_viagem}'}, {'{destino}'}, {'{periodo}'}, {'{prazo_pcv}'}, {'{valor}'}, {'{link}'}, {'{motivo}'}.
        Em desenvolvimento o envio fica no console ou em arquivo; não sai e-mail real.
      </p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}
      <div className="card block">
        <h3>Avisos</h3>
        <table className="table">
          <thead><tr><th>Aviso</th><th>Ligado</th><th>Assunto</th><th>Antecedência</th></tr></thead>
          <tbody>
            {avisos.map((a) => (
              <tr key={a.id} onClick={() => escolher(a)} style={{ cursor: 'pointer' }}>
                <td>{a.name}</td>
                <td>{a.active ? 'Sim' : 'Não'}</td>
                <td>{a.subject}</td>
                <td>{a.event === 'pcv_vencida'
                  ? (a.repeat_business_days ? `a cada ${a.repeat_business_days} dias úteis` : 'uma vez')
                  : a.trigger === 'PRAZO' ? `${a.business_days} dias úteis` : 'No evento'}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <button className="btn ghost" onClick={onEnvios}>Ver registro de envios</button>
      </div>
      {atual && (
        <div className="card block">
          <h3>Editar — {atual.name}</h3>
          <label style={{ display: 'flex', gap: 8 }}>
            <input type="checkbox" checked={!!atual.active} onChange={(e) => setAtual({ ...atual, active: e.target.checked })} />
            Aviso ligado
          </label>
          <div className="field"><label>Assunto</label>
            <input value={atual.subject} onChange={(e) => setAtual({ ...atual, subject: e.target.value })} />
          </div>
          <div className="field"><label>Corpo</label>
            <textarea rows={5} value={atual.body} onChange={(e) => setAtual({ ...atual, body: e.target.value })} />
          </div>
          <div style={{ display: 'flex', gap: 14, flexWrap: 'wrap' }}>
            <label><input type="checkbox" checked={!!atual.to_requester} onChange={(e) => setAtual({ ...atual, to_requester: e.target.checked })} /> Solicitante</label>
            <label><input type="checkbox" checked={!!atual.to_beneficiary} onChange={(e) => setAtual({ ...atual, to_beneficiary: e.target.checked })} /> Favorecido</label>
            <label><input type="checkbox" checked={!!atual.to_approver} onChange={(e) => setAtual({ ...atual, to_approver: e.target.checked })} /> Aprovador</label>
            <label><input type="checkbox" checked={!!atual.to_finance} onChange={(e) => setAtual({ ...atual, to_finance: e.target.checked })} /> SOF</label>
            <label><input type="checkbox" checked={!!atual.to_logistics} onChange={(e) => setAtual({ ...atual, to_logistics: e.target.checked })} /> Logística (SLT)</label>
          </div>
          <div className="field"><label>Cópia fixa</label>
            <input value={atual.copy_to || ''} placeholder="emails separados por vírgula" onChange={(e) => setAtual({ ...atual, copy_to: e.target.value })} />
          </div>
          {atual.trigger === 'PRAZO' && (
            <div style={{ display: 'flex', gap: 12 }}>
              <div className="field"><label>Dias úteis de antecedência</label>
                <input type="number" value={atual.business_days} onChange={(e) => setAtual({ ...atual, business_days: Number(e.target.value) })} />
              </div>
              <div className="field"><label>Repetir cobrança a cada (dias úteis)</label>
                <input type="number" value={atual.repeat_business_days} onChange={(e) => setAtual({ ...atual, repeat_business_days: Number(e.target.value) })} />
              </div>
            </div>
          )}
          <button className="btn" onClick={() => salvar(atual)}>Salvar aviso</button>
        </div>
      )}
      <div className="card block">
        <h3>Novo aviso</h3>
        <div className="field"><label>Nome</label>
          <input value={novo.name} onChange={(e) => setNovo({ ...novo, name: e.target.value })} />
        </div>
        <div className="field"><label>Evento</label>
          <select value={novo.event} onChange={(e) => setNovo({ ...novo, event: e.target.value })}>
            {EVENTOS.map(([v, r]) => <option key={v} value={v}>{r}</option>)}
          </select>
        </div>
        {(novo.event === 'fase' || novo.event === 'situacao') && (
          <div className="field"><label>Código da fase ou da situação</label>
            <input value={novo.fase} onChange={(e) => setNovo({ ...novo, fase: e.target.value })} />
          </div>
        )}
        <button className="btn" onClick={incluir}>Incluir aviso</button>
      </div>
    </>
  );
}
