/**
 * Passagens do SDP: RT e bilhete, fatura, solicitação de crédito,
 * carta de crédito e autorização de pagamento.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const money = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

export default function Passagens() {
  const [dados, setDados] = useState(null);
  const [erro, setErro] = useState('');
  const [msg, setMsg] = useState('');

  function carregar() {
    Promise.all([
      api.listarRts(), api.listarFaturas(), api.listarCreditos(), api.listarCartas(),
      api.listarAutorizacoesPagamento(),
    ]).then(([rts, faturas, creditos, cartas, autorizacoes]) => {
      setDados({ rts, faturas, creditos, cartas, autorizacoes });
    }).catch((e) => setErro(firstError(e)));
  }
  useEffect(carregar, []);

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
        <h3>Requisições de transporte</h3>
        <table className="table">
          <thead><tr><th>Número</th><th>Trecho</th><th>Voo</th><th>Bilhete</th><th>Valor</th><th></th></tr></thead>
          <tbody>
            {dados.rts.map((r) => (
              <tr key={r.id}>
                <td className="mono">{r.number}</td>
                <td>{r.origin_airport} → {r.destination_airport}</td>
                <td>{r.airline} {r.flight_number}</td>
                <td>{r.ticket_status} {r.ticket_number}</td>
                <td className="mono">{money(r.estimated_value)}</td>
                <td>{r.ticket_status !== 'CONFIRMED' && (
                  <button className="btn ghost" onClick={() => confirmarBilhete(r)}>Confirmar bilhete</button>
                )}</td>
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
              <tr key={f.id}><td className="mono">{f.number}</td><td>{f.status}</td><td className="mono">{money(f.gross_amount)}</td></tr>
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
        <h3>Cartas de crédito</h3>
        <table className="table">
          <thead><tr><th>Carta</th><th>Bruto</th><th>IRRF</th><th>INSS</th><th>ISS</th></tr></thead>
          <tbody>
            {dados.cartas.map((c) => (
              <tr key={c.id}>
                <td className="mono">{c.number}</td>
                <td className="mono">{money(c.gross_amount)}</td>
                <td className="mono">{money(c.irrf)}</td>
                <td className="mono">{money(c.inss)}</td>
                <td className="mono">{money(c.iss)}</td>
              </tr>
            ))}
            {dados.cartas.length === 0 && <tr><td colSpan={5}>Nenhuma carta.</td></tr>}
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
      </div>
    </>
  );
}
