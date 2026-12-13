/**
 * Saldo da atividade contra o custo estimado (diárias, adiantamentos e passagens),
 * com o total do grupo quando a solicitação faz parte de um.
 */
const money = (v) =>
  Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

export default function QuadroSaldo({ dados }) {
  if (!dados) return null;
  const modo = dados.modo === 'alertar'
    ? 'Se faltar saldo, o envio segue com alerta.'
    : 'Se faltar saldo, o envio é bloqueado.';

  return (
    <div className="card block" id="quadro-saldo">
      <h3>Conferência de saldo</h3>
      <p className="hint" style={{ marginTop: 0 }}>{modo} O financeiro confere estes números, sem redigitar.</p>
      <table className="table">
        <thead>
          <tr>
            <th>Viajante</th>
            <th>Nº SDP</th>
            <th>Diárias</th>
            <th>Adiantamentos</th>
            <th>Passagens</th>
            <th>Custo</th>
          </tr>
        </thead>
        <tbody>
          {(dados.viajantes || []).map((v) => (
            <tr key={v.solicitacao || v.nome}>
              <td>{v.nome}<div className="mono">{v.numero}</div></td>
              <td className="mono">{v.sdp_number || '—'}</td>
              <td className="mono">{money(v.diarias)}</td>
              <td className="mono">{money(v.adiantamentos)}</td>
              <td className="mono">{money(v.passagens)}</td>
              <td className="mono">{money(v.custo)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p><strong>Total {dados.grupo ? `do grupo ${dados.grupo.numero}` : 'da solicitação'}:</strong> {money(dados.custo_total)}</p>
      {(dados.linhas || []).map((linha) => (
        <p key={linha.atividade || 'sem'}>
          {linha.atividade
            ? <>Atividade <span className="mono">{linha.atividade}</span>{linha.fonte ? ` · fonte ${linha.fonte}` : ''}: saldo <strong>{money(linha.saldo)}</strong> · custo desta fonte <strong>{money(linha.custo)}</strong></>
            : <>Sem atividade escolhida · custo {money(linha.custo)} (saldo não conferido)</>}
          {linha.insuficiente && <> · <strong>faltam {money(linha.falta)}</strong></>}
        </p>
      ))}
      {dados.insuficiente
        ? <div className="alert error">{dados.mensagem}</div>
        : <p style={{ color: 'var(--verde-folha)' }}>O saldo cobre o custo estimado.</p>}
    </div>
  );
}
