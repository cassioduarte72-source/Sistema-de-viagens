/**
 * Integração com o SEI WebService. Desligada por padrão.
 * O botão simula gerarProcedimento e incluirDocumento no mock.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

export default function IntegracaoSei({ onOpen }) {
  const [status, setStatus] = useState(null);
  const [viagens, setViagens] = useState([]);
  const [resultado, setResultado] = useState(null);
  const [erro, setErro] = useState('');

  useEffect(() => {
    api.seiStatus().then(setStatus).catch((e) => setErro(firstError(e)));
    api.minhasViagens().then(setViagens).catch(() => {});
  }, []);

  async function simular(id) {
    setErro('');
    try {
      setResultado(await api.seiGerar(id));
      setViagens(await api.minhasViagens());
    } catch (e) { setErro(firstError(e)); }
  }

  return (
    <>
      <h1 className="page-title">Integração com o SEI</h1>
      <p className="page-sub">
        Operações previstas do SeiWS: {status?.operacoes?.join(', ') || '…'}.
        Situação: <strong>{status?.implementacao || '…'}</strong>. {status?.aviso}
      </p>
      {erro && <div className="alert error">{erro}</div>}
      {resultado && (
        <div className="alert warn">
          {resultado.habilitado
            ? `Processo simulado ${resultado.numero} (${resultado.operacao}). A AV foi incluída como documento no mock.`
            : resultado.aviso}
        </div>
      )}
      <div className="card block">
        <h3>Viagens</h3>
        <table className="table">
          <thead><tr><th>Número</th><th>Processo SEI</th><th>Roteiro</th><th>Situação</th><th></th></tr></thead>
          <tbody>
            {(viagens || []).slice(0, 12).map((v) => (
              <tr key={v.id}>
                <td className="mono"><button className="btn quiet" onClick={() => onOpen?.(v.id)}>{v.numero}</button></td>
                <td className="mono">{v.sei || '—'}</td>
                <td>{v.roteiro}</td>
                <td>{v.status}</td>
                <td><button className="btn ghost" onClick={() => simular(v.id)}>Simular processo SEI</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
