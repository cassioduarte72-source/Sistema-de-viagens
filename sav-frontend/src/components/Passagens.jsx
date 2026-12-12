/**
 * Passagens do SDP: RT e bilhete, fatura, solicitação de crédito,
 * carta de crédito e autorização de pagamento.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const money = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const BILHETE = { NONE: 'Sem bilhete', REGISTERED: 'Cadastrado', CONFIRMED: 'Confirmado' };
const FATURA = { NONE: 'Sem registro', EDITING: 'Em edição', AUTHENTICATED: 'Autenticada' };
const PAGAMENTO = { REQUESTED: 'Solicitado', EXCLUDED: 'Excluído', SUSPENDED: 'Suspenso' };

export default function Passagens() {
  const [dados, setDados] = useState(null);
  const [erro, setErro] = useState('');
  const [msg, setMsg] = useState('');
  const [form, setForm] = useState({
    origem: 'SSA', destino: 'BSB', voo: '1842', valor: '980.00', fatura: '4200.00',
  });

  function carregar() {
    Promise.all([
      api.listarRts(), api.listarFaturas(), api.listarCreditos(), api.listarCartas(),
      api.listarAutorizacoesPagamento(), api.listarSolicitacoesPagamento(), api.listarAgencias(),
      api.minhasViagens(),
    ]).then(([rts, faturas, creditos, cartas, autorizacoes, pagamentos, agencias, viagens]) => {
      setDados({ rts, faturas, creditos, cartas, autorizacoes, pagamentos, agencias, viagens });
    }).catch((e) => setErro(firstError(e)));
  }
  useEffect(carregar, []);

  async function incluirRt() {
    setErro('');
    try {
      const agencia = dados.agencias[0]?.id;
      await api.criarRt({
        travel_request: dados.viagens[0]?.id, agency: agencia,
        origin_airport: form.origem, destination_airport: form.destino,
        airline: 'G3', flight_number: form.voo, estimated_value: form.valor,
        status: 'APPROVED', ticket_status: 'REGISTERED',
      });
      setMsg('Requisição de transporte incluída.');
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  async function incluirFatura() {
    setErro('');
    try {
      const agencia = dados.agencias[0]?.id;
      const fatura = await api.criarFatura({ agency: agencia, gross_amount: form.fatura, status: 'EDITING' });
      const credito = await api.criarCredito({ invoice: fatura.id, amount: form.fatura });
      await api.criarCarta({ credit_request: credito.id, gross_amount: form.fatura });
      setMsg('Fatura, solicitação de crédito e carta com as alíquotas atuais foram geradas.');
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  async function autorizar(carta) {
    setErro('');
    try {
      const aut = await api.criarAutorizacaoPagamento({
        credit_letter: carta.id, amount: carta.gross_amount, authorized: true,
        payment_method: 'PIX', pix_key_type: 'CNPJ', pix_key: '11222333000181',
        pix_holder_name: 'Ideias Turismo', pix_holder_document: '11222333000181',
      });
      await api.criarSolicitacaoPagamento({ payment_authorization: aut.id, amount: carta.gross_amount });
      setMsg('Pagamento da fatura autorizado e solicitado.');
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  async function desfazerBilhete(rt) {
    setErro('');
    try {
      await api.desfazerBilhete(rt.id);
      setMsg('Confirmação do bilhete desfeita.');
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  async function confirmarBilhete(rt) {
    setErro('');
    try {
      await api.atualizarRt(rt.id, { ticket_status: 'CONFIRMED', status: 'TICKET_CONFIRMED' });
      setMsg(`Bilhete ${rt.ticket_number || rt.number} confirmado.`);
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  if (erro && !dados) return <div className="alert error">{erro}</div>;
  if (!dados) return <div className="card empty">Carregando passagens…</div>;

  return (
    <>
      <h1 className="page-title">Passagens e faturas</h1>
      <p className="page-sub">Requisição de transporte, bilhete, fatura da agência, crédito, carta com retenções e autorização de pagamento.</p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}
      <div className="card block">
        <h3>Incluir passagem e fatura</h3>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'end' }}>
          <div className="field"><label>Origem</label><input value={form.origem} onChange={(e) => setForm({ ...form, origem: e.target.value })} /></div>
          <div className="field"><label>Destino</label><input value={form.destino} onChange={(e) => setForm({ ...form, destino: e.target.value })} /></div>
          <div className="field"><label>Valor do bilhete</label><input value={form.valor} onChange={(e) => setForm({ ...form, valor: e.target.value })} /></div>
          <button className="btn" onClick={incluirRt}>Cadastrar RT</button>
          <div className="field"><label>Valor da fatura</label><input value={form.fatura} onChange={(e) => setForm({ ...form, fatura: e.target.value })} /></div>
          <button className="btn ghost" onClick={incluirFatura}>Cadastrar fatura, crédito e carta</button>
        </div>
      </div>
      <div className="card block">
        <h3>Cartas de crédito</h3>
        <table className="table">
          <thead><tr><th>Carta</th><th>Bruto</th><th>IRRF</th><th>INSS</th><th>ISS</th><th></th></tr></thead>
          <tbody>
            {dados.cartas.map((c) => (
              <tr key={c.id}>
                <td className="mono">{c.number}</td>
                <td className="mono">{money(c.gross_amount)}</td>
                <td className="mono">{money(c.irrf)}</td>
                <td className="mono">{money(c.inss)}</td>
                <td className="mono">{money(c.iss)}</td>
                <td><button className="btn ghost" onClick={() => autorizar(c)}>Autorizar e solicitar pagamento</button></td>
              </tr>
            ))}
            {dados.cartas.length === 0 && <tr><td colSpan={6}>Nenhuma carta.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="card block">
        <h3>Requisições de transporte</h3>
        <table className="table">
          <thead><tr><th>Número</th><th>Trecho</th><th>Voo</th><th>Bilhete</th><th>Valor</th><th></th></tr></thead>
          <tbody>
            {dados.rts.map((r) => (
              <tr key={r.id}>
                <td className="mono">{r.number}</td>
                <td>{r.origin_airport} → {r.destination_airport}</td>
                <td>{r.airline} {r.flight_number}</td>
                <td>{BILHETE[r.ticket_status] || r.ticket_status} {r.ticket_number}</td>
                <td className="mono">{money(r.estimated_value)}</td>
                <td>
                  {r.ticket_status !== 'CONFIRMED' && (
                    <button className="btn ghost" onClick={() => confirmarBilhete(r)}>Confirmar bilhete</button>
                  )}
                  {r.ticket_status === 'CONFIRMED' && (
                    <button className="btn ghost" onClick={() => desfazerBilhete(r)}>Desfazer confirmação</button>
                  )}
                </td>
              </tr>
            ))}
            {dados.rts.length === 0 && <tr><td colSpan={6}>Nenhuma RT.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="card block">
        <h3>Faturas e solicitações de crédito</h3>
        <table className="table">
          <thead><tr><th>Fatura</th><th>Situação</th><th>Bruto</th></tr></thead>
          <tbody>
            {dados.faturas.map((f) => (
              <tr key={f.id}><td className="mono">{f.number}</td><td>{FATURA[f.status] || f.status}</td><td className="mono">{money(f.gross_amount)}</td></tr>
            ))}
          </tbody>
        </table>
        <table className="table">
          <thead><tr><th>Solicitação de crédito</th><th>Valor</th></tr></thead>
          <tbody>
            {dados.creditos.map((c) => (
              <tr key={c.id}><td className="mono">{c.number}</td><td className="mono">{money(c.amount)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="card block">
        <h3>Autorizações de pagamento</h3>
        <table className="table">
          <thead><tr><th>Número</th><th>Valor</th><th>Forma</th><th>PIX</th></tr></thead>
          <tbody>
            {dados.autorizacoes.map((a) => (
              <tr key={a.id}>
                <td className="mono">{a.number || a.id.slice(0, 8)}</td>
                <td className="mono">{money(a.amount)}</td>
                <td>{a.payment_method}</td>
                <td>{a.payment_method === 'PIX' ? `${a.pix_key_type} ${a.pix_key}` : '—'}</td>
              </tr>
            ))}
            {dados.autorizacoes.length === 0 && <tr><td colSpan={4}>Nenhuma autorização além do fluxo da viagem.</td></tr>}
          </tbody>
        </table>
        <h3>Solicitações de pagamento</h3>
        <table className="table">
          <thead><tr><th>Valor</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {(dados.pagamentos || []).map((p) => (
              <tr key={p.id}>
                <td className="mono">{money(p.amount)}</td>
                <td>{PAGAMENTO[p.status] || p.status}</td>
                <td>
                  {p.status !== 'EXCLUDED' && <button className="btn ghost" onClick={() => api.excluirSolicitacaoPagamento(p.id).then(carregar)}>Excluir</button>}{' '}
                  {p.status === 'REQUESTED' && <button className="btn ghost" onClick={() => api.suspenderSolicitacaoPagamento(p.id).then(carregar)}>Suspender</button>}
                  {p.status === 'SUSPENDED' && <button className="btn ghost" onClick={() => api.desfazerSuspensaoPagamento(p.id).then(carregar)}>Desfazer suspensão</button>}
                </td>
              </tr>
            ))}
            {(dados.pagamentos || []).length === 0 && <tr><td colSpan={3}>Nenhuma solicitação de pagamento.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
