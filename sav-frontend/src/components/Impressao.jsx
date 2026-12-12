/**
 * Pré-visualização de impressão da RT, da PCV, do seguro e da papeleta.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';

const FASES = {
  AWAITING_ATTEST: 'Aguardando atesto',
  AWAITING_FINANCIAL: 'Aguardando atesto financeiro',
  AWAITING_APPROVAL: 'Aguardando aprovação',
  CLOSED: 'Encerrada',
  CLOSED_REFUND: 'Encerrada com devolução',
  CLOSED_RECEIPT: 'Encerrada com recebimento',
};

const TITULOS = {
  rt: 'Requisição de transporte',
  pcv: 'Prestação de contas de viagem',
  seguro: 'Seguro de viagem',
  papeleta: 'Papeleta de serviço externo',
};

export default function Impressao({ tipo, onBack }) {
  const [doc, setDoc] = useState(null);
  const [erro, setErro] = useState('');

  useEffect(() => {
    let ativo = true;
    (async () => {
      try {
        if (tipo === 'pcv') {
          const lista = await api.pcvAnalise().catch(() => []);
          const elegiveis = await api.pcvElegiveis().catch(() => []);
          const id = lista[0]?.id || elegiveis[0]?.relatorio || elegiveis[0]?.id;
          const pcv = id ? await api.pcv(id).catch(() => null) : null;
          if (ativo) setDoc({ titulo: TITULOS.pcv, linhas: pcv ? [
            ['Viagem', pcv.trip?.request_number || '—'],
            ['Favorecido', pcv.trip?.favorecido || '—'],
            ['Relatório de viagem', pcv.report_number || '—'],
            ['Entregue', pcv.report_delivered ? 'Sim' : 'Não'],
            ['Fase', FASES[pcv.sdp_phase] || pcv.sdp_phase || pcv.status],
            ['Adiantamento', Number(pcv.advance_received || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })],
          ] : [['Aviso', 'Nenhuma prestação para imprimir.']] });
          return;
        }
        const rts = await api.listarRts();
        const rt = rts[0];
        const viagens = await api.minhasViagens();
        const viagem = viagens[0];
        if (!ativo) return;
        if (tipo === 'rt') {
          setDoc({ titulo: TITULOS.rt, linhas: rt ? [
            ['Número', rt.number],
            ['Trecho', `${rt.origin_airport} → ${rt.destination_airport}`],
            ['Voo', `${rt.airline || ''} ${rt.flight_number || ''}`],
            ['Bilhete', `${rt.ticket_status === 'CONFIRMED' ? 'Confirmado' : 'Cadastrado'} ${rt.ticket_number || ''}`],
            ['Valor', Number(rt.estimated_value || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' })],
          ] : [['Aviso', 'Nenhuma RT.']] });
        } else {
          setDoc({ titulo: TITULOS[tipo], linhas: [
            ['Viagem', viagem?.numero || '—'],
            ['Favorecido', viagem?.favorecido || '—'],
            ['Período', `${viagem?.saida || ''} a ${viagem?.retorno || ''}`],
            ['Documento', tipo === 'seguro' ? 'Apólice de exemplo' : 'Papeleta de serviço externo'],
          ] });
        }
      } catch (e) {
        if (ativo) setErro(firstError(e));
      }
    })();
    return () => { ativo = false; };
  }, [tipo]);

  return (
    <>
      <h1 className="page-title">Impressão — {TITULOS[tipo] || tipo}</h1>
      <p className="page-sub">Pré-visualização para conferência. O PDF segue em /api/v1/impressoes/{tipo}/.</p>
      {erro && <div className="alert error">{erro}</div>}
      <article className="card block" style={{ maxWidth: 720, margin: '0 auto', padding: 28 }}>
        <p className="mono" style={{ letterSpacing: 1 }}>EMBRAPA · CNPMF · SAGU</p>
        <h2>{doc?.titulo || 'Documento'}</h2>
        <table className="table">
          <tbody>
            {(doc?.linhas || []).map(([k, v]) => (
              <tr key={k}><th style={{ width: 220 }}>{k}</th><td>{v || '—'}</td></tr>
            ))}
          </tbody>
        </table>
        <p className="hint">Documento de demonstração. Não substitui a via autenticada do SDP.</p>
      </article>
      <button className="btn quiet" onClick={onBack}>Voltar aos relatórios</button>
    </>
  );
}
