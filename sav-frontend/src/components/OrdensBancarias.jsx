/**
 * Pagamentos da viagem e importação de ordens bancárias pela SOF.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const money = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
const SITUACAO = {
  REGISTRADA: 'Registrada',
  DUVIDA: 'Em dúvida',
  NAO_ENCONTRADA: 'Não encontrada',
  IGNORADA: 'Fora do recorte',
  DUPLICADA: 'Já registrada',
  CONFERENCIA: 'Aguardando conferência',
  CANCELADA: 'Cancelada',
};

export default function OrdensBancarias() {
  const [fonte, setFonte] = useState(null);
  const [pagamentos, setPagamentos] = useState([]);
  const [resumo, setResumo] = useState(null);
  const [historico, setHistorico] = useState([]);
  const [erro, setErro] = useState('');
  const [escolha, setEscolha] = useState({});
  const [copiado, setCopiado] = useState('');

  function carregar() {
    api.ordensFonte().then(setFonte).catch((e) => setErro(firstError(e)));
    api.pagamentosOb().then(setPagamentos).catch(() => {});
    api.ordensImportacoes().then(setHistorico).catch(() => {});
  }
  useEffect(carregar, []);

  async function enviar(arquivo) {
    if (!arquivo) return;
    setErro('');
    try {
      const carga = await api.importarConob(arquivo);
      setResumo(carga);
      setPagamentos(await api.pagamentosOb());
      setHistorico(await api.ordensImportacoes());
    } catch (e) { setErro(firstError(e)); }
  }

  async function vincular(linha) {
    const pagamento = escolha[linha.id] || linha.candidatos[0]?.id;
    if (!pagamento) return;
    try {
      const carga = await api.vincularOb(linha.id, pagamento);
      setResumo(carga);
      setPagamentos(await api.pagamentosOb());
      setHistorico(await api.ordensImportacoes());
    } catch (e) { setErro(firstError(e)); }
  }

  const linhas = resumo?.linhas || [];
  const conferencia = linhas.filter((l) => l.situacao === 'CONFERENCIA');

  return (
    <>
      <h1 className="page-title">Ordens bancárias</h1>
      <p className="page-sub">{fonte?.aviso}</p>
      {erro && <div className="alert error">{erro}</div>}
      <div className="card block">
        <h3>Texto para colar no SIAFI</h3>
        <p className="hint">Cada pagamento tem um código. Copie o texto e cole na observação do documento hábil.</p>
        <table className="table">
          <thead><tr><th>Viagem</th><th>Tipo</th><th>Valor</th><th>Texto</th><th></th></tr></thead>
          <tbody>
            {pagamentos.map((p) => (
              <tr key={p.id}>
                <td className="mono">{p.viagem}</td>
                <td>{p.tipo}</td>
                <td className="mono">{money(p.valor)}</td>
                <td><code>{p.texto}</code></td>
                <td>
                  <button className="btn ghost" onClick={() => {
                    navigator.clipboard.writeText(p.texto);
                    setCopiado(p.id);
                  }}>{copiado === p.id ? 'Copiado' : 'Copiar'}</button>
                </td>
              </tr>
            ))}
            {pagamentos.length === 0 && <tr><td colSpan={5}>Nenhum pagamento em aberto.</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="card block">
        <h3>Importar</h3>
        <p className="hint">Planilha do Tesouro Gerencial (CSV ou XLSX) ou PDF da tela CONOB.</p>
        <label className="btn">
          Escolher arquivo
          <input type="file" hidden accept=".pdf,.csv,.xlsx,application/pdf" onChange={(e) => enviar(e.target.files?.[0])} />
        </label>
      </div>
      {resumo && (
        <div className="card block">
          <h3>Resumo da importação</h3>
          <p>
            Registradas: <strong>{resumo.registradas}</strong>.
            Viagens encerradas: <strong>{resumo.encerradas}</strong>.
            Em conferência: <strong>{resumo.conferencia}</strong>.
            Em dúvida: <strong>{resumo.duvidas}</strong>.
            Não encontradas: <strong>{resumo.nao_encontradas}</strong>.
          </p>
          {conferencia.length > 0 && <h3>Conferência pelo nome</h3>}
          <table className="table">
            <thead><tr><th>OB</th><th>Favorecido</th><th>Valor</th><th>Situação</th><th></th></tr></thead>
            <tbody>
              {linhas.map((linha) => (
                <tr key={linha.id}>
                  <td className="mono">{linha.ob}</td>
                  <td>{linha.nome || linha.documento}</td>
                  <td className="mono">{linha.valor ? money(linha.valor) : '—'}</td>
                  <td>{SITUACAO[linha.situacao] || linha.situacao}</td>
                  <td>
                    {(linha.situacao === 'DUVIDA' || linha.situacao === 'CONFERENCIA') && (
                      <span style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                        <select value={escolha[linha.id] || linha.candidatos[0]?.id || ''} onChange={(e) => setEscolha({ ...escolha, [linha.id]: e.target.value })}>
                          {linha.candidatos.map((c) => (
                            <option key={c.id} value={c.id}>{c.viagem} · {c.tipo} · {c.codigo}</option>
                          ))}
                        </select>
                        <button className="btn ghost" onClick={() => vincular(linha)}>
                          {linha.situacao === 'CONFERENCIA' ? 'Confirmar' : 'Vincular'}
                        </button>
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="card block">
        <h3>Importações anteriores</h3>
        <table className="table">
          <thead><tr><th>Quando</th><th>Arquivo</th><th>Registradas</th><th>Encerradas</th><th>Conferência</th><th>Dúvidas</th></tr></thead>
          <tbody>
            {historico.map((carga) => (
              <tr key={carga.id}>
                <td className="mono">{new Date(carga.quando).toLocaleString('pt-BR')}</td>
                <td>{carga.arquivo}</td>
                <td>{carga.registradas}</td>
                <td>{carga.encerradas}</td>
                <td>{carga.conferencia}</td>
                <td>{carga.duvidas}</td>
              </tr>
            ))}
            {historico.length === 0 && <tr><td colSpan={6}>Nenhuma importação ainda.</td></tr>}
          </tbody>
        </table>
      </div>
    </>
  );
}
