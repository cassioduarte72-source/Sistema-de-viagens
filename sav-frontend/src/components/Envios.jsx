/**
 * Registro dos e-mails disparados, com reenvio manual.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const quando = (d) => (d ? new Date(d).toLocaleString('pt-BR') : '—');

export default function Envios() {
  const [linhas, setLinhas] = useState([]);
  const [msg, setMsg] = useState('');
  const [erro, setErro] = useState('');

  function carregar() {
    api.envios().then(setLinhas).catch((e) => setErro(firstError(e)));
  }
  useEffect(carregar, []);

  async function reenviar(id) {
    try {
      await api.reenviarEmail(id);
      setMsg('Reenvio registrado.');
      carregar();
    } catch (e) { setErro(firstError(e)); }
  }

  return (
    <>
      <h1 className="page-title">Registro de envios</h1>
      <p className="page-sub">Data, destinatário, aviso e viagem. O reenvio manual grava uma nova linha.</p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}
      <div className="card block">
        <table className="table">
          <thead><tr><th>Data</th><th>Aviso</th><th>Viagem</th><th>Destinatário</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {linhas.map((e) => (
              <tr key={e.id}>
                <td className="mono">{quando(e.created_at)}</td>
                <td>{e.aviso}</td>
                <td className="mono">{e.viagem || e.reference || '—'}</td>
                <td>{e.recipient}</td>
                <td>{e.status === 'ENVIADO' ? 'Enviado' : e.status}</td>
                <td><button className="btn ghost" onClick={() => reenviar(e.id)}>Reenviar</button></td>
              </tr>
            ))}
            {linhas.length === 0 && <tr><td colSpan={6}>Nenhum envio registrado.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
