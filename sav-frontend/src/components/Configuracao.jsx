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
  const [mapaTexto, setMapaTexto] = useState('');
  const [mapaPersonalizado, setMapaPersonalizado] = useState(false);
  const [modo, setModo] = useState({ aprovacao_no_sdp: true, solicitante_copia_sdp: false });
  const [meios, setMeios] = useState([]);

  function carregar() {
    api.diariasConfig().then(setDiarias).catch((e) => setErro(firstError(e)));
    api.objetivos().then(setObjetivos).catch(() => {});
    api.sirh().then(setSirh).catch(() => {});
    api.politicaSaldo().then(setPolitica).catch(() => {});
    api.mapaRotulos().then((r) => {
      setMapaTexto(JSON.stringify(r.mapa, null, 2));
      setMapaPersonalizado(Boolean(r.personalizado));
    }).catch(() => {});
    api.modoAprovacao().then(setModo).catch(() => {});
    api.meiosTransporte().then((r) => setMeios(r.meios || [])).catch(() => {});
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

  async function salvarMapa() {
    setErro('');
    let mapa;
    try {
      mapa = JSON.parse(mapaTexto);
    } catch {
      setErro('O mapa não é um JSON válido.');
      return;
    }
    try {
      const r = await api.salvarMapaRotulos(mapa);
      setMapaTexto(JSON.stringify(r.mapa, null, 2));
      setMapaPersonalizado(Boolean(r.personalizado));
      setMsg('Mapa de rótulos salvo. Na página Preenchimento no SDP, arraste de novo o botão Preencher SV para a barra de marcadores.');
    } catch (e) { setErro(firstError(e)); }
  }

  async function restaurarMapa() {
    setErro('');
    try {
      const r = await api.restaurarMapaRotulos();
      setMapaTexto(JSON.stringify(r.mapa, null, 2));
      setMapaPersonalizado(false);
      setMsg('Mapa de rótulos voltou ao padrão. Arraste de novo o botão Preencher SV para a barra de marcadores.');
    } catch (e) { setErro(firstError(e)); }
  }

  return (
    <>
      <h1 className="page-title">Configuração</h1>
      <p className="page-sub">Objetivos de viagem, tabela de diárias, rótulos do SDP e importação do SIRH.</p>
      {erro && <div className="alert error">{erro}</div>}
      {msg && <div className="alert warn">{msg}</div>}
      <div className="card block">
        <h3>Aprovação no SDP</h3>
        <p className="hint">
          Ligado (padrão): o solicitante envia a viagem e a logística coloca no SDP.
          A chefia do SAGU não aprova essas viagens. Desligado: a aprovação volta a ser a do próprio SAGU.
        </p>
        <label style={{ display: 'block', marginBottom: 8 }}>
          <input type="checkbox" checked={!!modo.aprovacao_no_sdp}
            onChange={(e) => setModo((atual) => ({ ...atual, aprovacao_no_sdp: e.target.checked }))} />
          {' '}Aprovação no SDP
        </label>
        <div className="field" style={{ maxWidth: 420, margin: '10px 0' }}>
          <label htmlFor="quem-envia-sdp">Quem leva a viagem ao SDP</label>
          <select id="quem-envia-sdp" value={modo.quem_envia_sdp || 'LOGISTICA'}
            onChange={(e) => setModo((atual) => ({
              ...atual,
              quem_envia_sdp: e.target.value,
              solicitante_copia_sdp: e.target.value === 'SOLICITANTE',
            }))}>
            <option value="LOGISTICA">Logística (fila Enviar ao SDP)</option>
            <option value="SOLICITANTE">Próprio solicitante</option>
          </select>
          <span className="hint">No segundo modo, o solicitante copia os dados e cola o número na viagem dele. A aprovação continua no SDP.</span>
        </div>
        <div className="field" style={{ maxWidth: 420, margin: '10px 0' }}>
          <span className="hint">Rótulos que o botão Preencher SV procura no campo Meio de Transporte. A comparação ignora acento e maiúsculas.</span>
          {meios.filter((item) => item.value !== 'RIVER_ROAD').map((item) => (
            <label key={item.value} style={{ display: 'block', marginTop: 6 }}>
              {item.value}
              <input value={item.label} onChange={(e) => setMeios((lista) => lista.map((atual) => (
                atual.value === item.value ? { ...atual, label: e.target.value } : atual
              )))} />
            </label>
          ))}
          <button className="btn ghost" type="button" style={{ marginTop: 8 }} onClick={() => {
            const rotulos = {};
            meios.forEach((item) => { rotulos[item.value] = item.label; });
            api.salvarMeiosTransporte(rotulos)
              .then((r) => { setMeios(r.meios || []); setMsg('Meios de transporte atualizados.'); })
              .catch((e) => setErro(firstError(e)));
          }}>Salvar meios</button>
        </div>
        <button className="btn" type="button" onClick={() => api.salvarModoAprovacao(modo)
          .then((r) => { setModo(r); setMsg('Modo de aprovação atualizado.'); })
          .catch((e) => setErro(firstError(e)))}>
          Salvar modo
        </button>
      </div>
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
        <h3>Rótulos da tela Nova SV</h3>
        <p className="hint">
          Cada campo lista os textos que o botão Preencher SV procura na tela do SDP
          (rótulo, célula anterior, placeholder ou title).
          Em <span className="mono">seletores</span> dá para colocar um seletor CSS quando o HTML real for conhecido,
          por exemplo <span className="mono">input[name=matricula]</span>.
          Lista vazia desliga o campo. {mapaPersonalizado ? 'Há um mapa personalizado.' : 'Está no mapa padrão.'}
          {' '}Depois de salvar, abra Preenchimento no SDP e arraste de novo o botão Preencher SV para a barra de marcadores.
        </p>
        <div className="field">
          <label htmlFor="mapa-rotulos">Mapa (JSON)</label>
          <textarea id="mapa-rotulos" rows={16} className="mono" value={mapaTexto}
            onChange={(e) => setMapaTexto(e.target.value)} spellCheck={false} />
        </div>
        <button className="btn" type="button" onClick={salvarMapa}>Salvar mapa</button>
        <button className="btn ghost" type="button" style={{ marginLeft: 8 }} onClick={restaurarMapa}>
          Restaurar padrão
        </button>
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
