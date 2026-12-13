/**
 * Passo a passo do botão Preencher SV, que preenche a tela Nova SV do SDP.
 * O mapa de rótulos vem da API e entra dentro do link arrastável.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

function hrefDoBotao(codigo, mapa) {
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
      setHref(hrefDoBotao(codigo, resp.mapa));
    }).catch((e) => {
      if (ativo) setErro(firstError(e, 'Não foi possível montar o botão Preencher SV. Rode o build do portal.'));
    });
    return () => { ativo = false; };
  }, []);

  return (
    <>
      <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12 }}>
        <div>
          <h1 className="page-title">Preenchimento no SDP</h1>
          <p className="page-sub">
            O SAGU monta os dados da viagem. O botão Preencher SV cola esses dados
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
          <li>Arraste o botão Preencher SV para a barra de marcadores do navegador. Isso se faz uma vez só.</li>
          <li>Se o navegador não deixar arrastar, clique com o botão direito no botão Preencher SV e escolha adicionar aos marcadores.</li>
          <li>Entre no SDP e abra <strong>Solicitação de Viagem Nacional para Empregado</strong>. O botão reconhece a tela pelo título e pelos rótulos, não pelo endereço.</li>
          <li>No primeiro passo (nome ou empregado, com lupa), o botão Preencher SV mostra o viajante e deixa copiar o nome e a matrícula. Use a lupa e clique em Continuar. Ele não abre o popup.</li>
          <li>No formulário completo, clique de novo no botão Preencher SV. Se o navegador pedir para ler a área de transferência, permita.</li>
          <li>Se abrir uma janela pedindo para colar, cole o texto do SAGU (Ctrl+V) e confirme.</li>
          <li>Os campos preenchidos ficam amarelos. O que o botão Preencher SV não achar fica vermelho. Um quadro no canto diz quantos deu certo.</li>
          <li>Confira com calma. O botão Preencher SV <strong>não</strong> clica em Encaminhar, Salvar nem em qualquer botão de envio.</li>
          <li>Quando estiver certo, você mesmo clica em <strong>Encaminhar</strong> no SDP.</li>
          <li>Copie o número da SV, no formato <span className="mono">CNPMF-000004/2026</span>, volte à viagem no SAGU e cole em “Número da SV no SDP”.</li>
        </ol>
        {href ? (
          /* O React bloqueia href="javascript:". O endereço vai direto no elemento, para o navegador aceitar o arraste até a barra de marcadores. */
          <a className="preencher-sv" id="botao-preencher-sv" draggable="true"
            ref={(el) => { if (el) el.setAttribute('href', href); }}
            onClick={(e) => e.preventDefault()}>
            Preencher SV
          </a>
        ) : (
          <p className="hint">Montando o botão Preencher SV…</p>
        )}
        <p className="hint" style={{ marginTop: 10 }}>
          {personalizado
            ? 'Este botão Preencher SV já usa o mapa de rótulos ajustado em Configuração. Se mudar o mapa de novo, arraste o botão Preencher SV outra vez para a barra de marcadores.'
            : 'Este botão Preencher SV usa o mapa de rótulos padrão. Quem administra pode ajustar sinônimos em Configuração e arrastar o botão Preencher SV de novo para a barra de marcadores.'}
        </p>
      </div>

      <div className="card block">
        <h3>Treinar numa página fictícia</h3>
        <p>
          A página de exemplo imita a tela do SDP 4.21.0, com nomes inventados.
          Abra a página, copie um pacote no SAGU e clique no botão Preencher SV.
        </p>
        <a className="btn ghost" href="/nova-sv-ficticia.html" target="_blank" rel="noreferrer">
          Abrir página fictícia de Nova SV
        </a>
      </div>
    </>
  );
}
