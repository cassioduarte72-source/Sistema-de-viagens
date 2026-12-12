/**
 * Passo a passo do favorito que preenche a tela Nova SV do SDP.
 * O mapa de rótulos vem da API e entra dentro do link arrastável.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

function hrefDoFavorito(codigo, mapa) {
  const dados = JSON.stringify(mapa)
    .replace(/\u2028/g, '\\u2028')
    .replace(/\u2029/g, '\\u2029');
  const corpo = `void function(){${codigo}\nSaguSdp.iniciar(${dados});}()`;
  return `javascript:${corpo.replace(/%/g, '%25')}`;
}

export default function PreenchimentoSdp({ onBack }) {
  const [href, setHref] = useState('');
  const [erro, setErro] = useState('');
  const [personalizado, setPersonalizado] = useState(false);

  useEffect(() => {
    let ativo = true;
    Promise.all([
      fetch('/preencher-sdp.min.js').then((r) => {
        if (!r.ok) throw new Error('min');
        return r.text();
      }),
      api.mapaRotulos(),
    ]).then(([codigo, resp]) => {
      if (!ativo) return;
      setPersonalizado(Boolean(resp.personalizado));
      setHref(hrefDoFavorito(codigo, resp.mapa));
    }).catch((e) => {
      if (ativo) setErro(firstError(e, 'Não foi possível montar o favorito. Rode o build do portal.'));
    });
    return () => { ativo = false; };
  }, []);

  return (
    <>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
        <div>
          <h1 className="page-title">Preenchimento no SDP</h1>
          <p className="page-sub">
            O SAGU monta os dados da viagem. Um favorito do navegador cola esses dados
            na tela Nova SV do SDP da Sede. Você confere e clica em Encaminhar.
          </p>
        </div>
        <button className="btn quiet" type="button" onClick={onBack}>Voltar</button>
      </div>

      {erro && <div className="alert error">{erro}</div>}

      <div className="card block">
        <h3>Passo a passo</h3>
        <ol className="passos">
          <li>No SAGU, abra a viagem e clique em <strong>Copiar para o SDP</strong>. O texto copiado começa com <span className="mono">SAGU-SDP:v1:</span>.</li>
          <li>Arraste o botão verde abaixo até a barra de favoritos do navegador. O nome pode ficar “Preencher Nova SV do SDP”. Isso se faz uma vez só.</li>
          <li>Se o navegador não deixar arrastar, clique com o botão direito no botão verde e escolha adicionar aos favoritos.</li>
          <li>Entre no SDP (<span className="mono">sistemas.sede.embrapa.br/sdp</span>) e abra a tela <strong>Nova SV</strong>. O SAGU não entra lá sozinho e não instala nada.</li>
          <li>Clique no favorito. Se o navegador pedir para ler a área de transferência, permita.</li>
          <li>Se abrir uma janela pedindo para colar, cole o texto do SAGU (Ctrl+V) e confirme.</li>
          <li>Os campos preenchidos ficam amarelos. O que o favorito não achar fica vermelho. Um quadro no canto diz quantos deu certo.</li>
          <li>Confira com calma. O favorito <strong>não</strong> clica em Encaminhar, Salvar nem em qualquer botão de envio.</li>
          <li>Quando estiver certo, você mesmo clica em <strong>Encaminhar</strong> no SDP.</li>
          <li>Copie o número da SV, no formato <span className="mono">CNPMF-000004/2026</span>, volte à viagem no SAGU e cole em “Número da SV no SDP”.</li>
        </ol>
        {href ? (
          /* O React bloqueia href="javascript:". O endereço vai direto no elemento, para o navegador aceitar o arraste até os favoritos. */
          <a className="favorito" id="favorito-sdp" draggable="true"
            ref={(el) => { if (el) el.setAttribute('href', href); }}
            onClick={(e) => e.preventDefault()}>
            Preencher Nova SV do SDP
          </a>
        ) : (
          <p className="hint">Montando o favorito…</p>
        )}
        <p className="hint" style={{ marginTop: 10 }}>
          {personalizado
            ? 'Este favorito já usa o mapa de rótulos ajustado em Configuração. Se mudar o mapa de novo, arraste o botão outra vez.'
            : 'Este favorito usa o mapa de rótulos padrão. Quem administra pode ajustar sinônimos em Configuração e arrastar o botão de novo.'}
        </p>
      </div>

      <div className="card block">
        <h3>Treinar numa página fictícia</h3>
        <p>
          Ainda não temos o HTML real da tela do SDP. Dá para treinar o favorito numa página
          de exemplo, com nomes inventados. Abra a página, copie um pacote no SAGU e clique no favorito.
        </p>
        <a className="btn ghost" href="/nova-sv-ficticia.html" target="_blank" rel="noreferrer">
          Abrir página fictícia de Nova SV
        </a>
      </div>
    </>
  );
}
