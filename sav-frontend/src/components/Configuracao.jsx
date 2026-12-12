/**
 * Configuração do SDP: objetivos de viagem, valores de diárias e SIRH.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

export default function Configuracao() {
  const [diarias, setDiarias] = useState([]);
  const [objetivos, setObjetivos] = useState([]);
  const [novo, setNovo] = useState('');
  const [sirh, setSirh] = useState(null);
  const [msg, setMsg] = useState('');
  const [erro, setErro] = useState('');
  const [politica, setPolitica] = useState(null);

  function carregar() {
    api.diariasConfig().then(setDiarias).catch((e) => setErro(firstError(e)));
    api.objetivos().then(setObjetivos).catch(() => {});
    api.sirh().then(setSirh).catch(() => {});
    api.politicaSaldo().then(setPolitica).catch(() => {});
  }
  useEffect(carregar, []);

  async function salvarDiarias() {
    const body = {};
    diarias.forEach((d) => { body[d.chave] = d.valor; });
    try {
      setDiarias(await api.salvarDiarias(body));
      setMsg('Valores de diárias atualizados.');
    } catch (e) { setErro(firstError(e)); }
  }

  async function incluirObjetivo() {
    if (!novo.trim()) return;
    try {
      await api.criarObjetivo(novo.trim());
      setNovo('');
      setObjetivos(await api.objetivos());
    } catch (e) { setErro(firstError(e)); }
  }

  return (
    <>
      <h1 className="page-title">Configuração</h1>
      <p className="page-sub">Objetivos de viagem, tabela de diárias e importação do SIRH.</p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}
      <div className="card block">
        <h3>Objetivos de viagem</h3>
        <ul>{objetivos.map((o) => <li key={o.id}>{o.name}</li>)}</ul>
        <div style={{ display: 'flex', gap: 8 }}>
          <input value={novo} onChange={(e) => setNovo(e.target.value)} placeholder="Novo objetivo" />
          <button className="btn" onClick={incluirObjetivo}>Incluir objetivo</button>
        </div>
      </div>
      <div className="card block">
        <h3>Valores de diárias</h3>
        {diarias.map((d, i) => (
          <div className="field" key={d.chave} style={{ maxWidth: 360 }}>
            <label>{d.rotulo}</label>
            <input value={d.valor} onChange={(e) => {
              const copia = [...diarias];
              copia[i] = { ...d, valor: e.target.value };
              setDiarias(copia);
            }} />
          </div>
        ))}
        <button className="btn" onClick={salvarDiarias}>Salvar diárias</button>
      </div>
      <div className="card block">
        <h3>SIRH</h3>
        <p>{sirh?.observacao}</p>
        <table className="table">
          <thead><tr><th>Nome</th><th>Matrícula</th><th>Cargo</th></tr></thead>
          <tbody>
            {(sirh?.empregados || []).map((e) => (
              <tr key={e.matricula}><td>{e.nome}</td><td className="mono">{e.matricula}</td><td>{e.cargo}</td></tr>
            ))}
          </tbody>
        </table>
        <button className="btn" onClick={() => api.importarSirh().then((r) => setMsg(`SIRH (mock): ${r.importados} empregado(s) novo(s).`)).catch((e) => setErro(firstError(e)))}>
          Importar mock do SIRH
        </button>
        <label className="btn ghost" style={{ marginLeft: 8 }}>
          Importar planilha
          <input type="file" hidden accept=".csv,.txt" onChange={(e) => {
            const arquivo = e.target.files?.[0];
            if (arquivo) api.importarSirhArquivo(arquivo).then((r) => setMsg(`Planilha: ${r.recebidos} linha(s).`)).catch((err) => setErro(firstError(err)));
          }} />
        </label>
      </div>
      {politica && (
        <div className="card block">
          <h3>Saldo insuficiente na solicitação</h3>
          <p>Hoje: <strong>{politica.rotulo}</strong>. Vale para o quadro de saldo da viagem e do grupo.</p>
          <div style={{ display: 'flex', gap: 8 }}>
            <button className="btn ghost" type="button" onClick={() => api.salvarPoliticaSaldo('bloquear').then(setPolitica).catch((e) => setErro(firstError(e)))}>Bloquear o envio</button>
            <button className="btn ghost" type="button" onClick={() => api.salvarPoliticaSaldo('alertar').then(setPolitica).catch((e) => setErro(firstError(e)))}>Só alertar</button>
          </div>
        </div>
      )}
    </>
  );
}
