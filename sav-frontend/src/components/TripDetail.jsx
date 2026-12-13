/**
 * TripDetail.jsx — Detalhe da viagem: blocos como no SAGU (informações gerais,
 * favorecidos com totais, histórico de status) e o botão "Copiar para o SDP",
 * que copia o pacote da tela Nova SV para o botão Preencher SV.
 */
import { useEffect, useState } from 'react';
import { api, firstError } from '../api';
import RequisicaoVeiculo from './RequisicaoVeiculo';
import AutorizacaoViagem from './AutorizacaoViagem';
import QuadroSaldo from './QuadroSaldo';

const fmt = (d) => (d ? new Date(`${d}T12:00:00`).toLocaleDateString('pt-BR') : '—');
const money = (v) =>
  Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });

export default function TripDetail({ tripId, user, onBack, onPreenchimento }) {
  const [trip, setTrip] = useState(null);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const [pacote, setPacote] = useState(null);
  const [textoManual, setTextoManual] = useState('');
  const [numeroDigitado, setNumeroDigitado] = useState(null);
  const [numeroMsg, setNumeroMsg] = useState('');
  const numeroSv = numeroDigitado ?? trip?.numero_sv_sdp ?? '';
  const [acaoMsg, setAcaoMsg] = useState('');
  const [paisPassaporte, setPaisPassaporte] = useState('Portugal');
  const [sei, setSei] = useState('');
  const [seiMsg, setSeiMsg] = useState('');
  const [showAV, setShowAV] = useState(false);
  const [empenho, setEmpenho] = useState('');
  const [valor, setValor] = useState('');
  const [empenhoMsg, setEmpenhoMsg] = useState('');
  const [pagamentos, setPagamentos] = useState([]);
  const [copiadoCodigo, setCopiadoCodigo] = useState('');
  const [saldo, setSaldo] = useState(null);
  const [modo, setModo] = useState(null);
  const [resultado, setResultado] = useState('APROVADA');
  const [numeroAv, setNumeroAv] = useState('');
  const [numeroRt, setNumeroRt] = useState('');

  useEffect(() => {
    api.trip(tripId).then(setTrip).catch((e) => setError(firstError(e)));
    const papel = user?.profile_role;
    if (papel === 'FINANCE' || papel === 'ADMIN') {
      api.pagamentosOb(tripId).then(setPagamentos).catch(() => {});
    }
    api.statusHistory(tripId).then(setHistory).catch(() => {});
    api.conferenciaSaldo(tripId).then(setSaldo).catch(() => {});
    api.modoAprovacao().then(setModo).catch(() => {});
  }, [tripId]);

  // Sincroniza os campos SEI / empenho com o que está salvo na viagem
  useEffect(() => { setSei(trip?.sei_process || ''); }, [trip?.sei_process]);
  useEffect(() => {
    setEmpenho(trip?.commitment_number || '');
    setValor(trip?.committed_value != null ? String(trip.committed_value) : '');
  }, [trip?.commitment_number, trip?.committed_value]);

  async function salvarSei() {
    setSeiMsg('');
    try {
      await api.informarSei(tripId, sei.trim());
      const t = await api.trip(tripId); setTrip(t);
      setSeiMsg('SEI salvo ✓'); setTimeout(() => setSeiMsg(''), 2500);
    } catch (e) { setSeiMsg(firstError(e)); }
  }

  async function salvarEmpenho() {
    setEmpenhoMsg('');
    try {
      await api.informarEmpenho(tripId, empenho.trim(), valor || null);
      const t = await api.trip(tripId); setTrip(t);
      setEmpenhoMsg('Empenho salvo ✓'); setTimeout(() => setEmpenhoMsg(''), 2500);
    } catch (e) { setEmpenhoMsg(firstError(e)); }
  }

  async function copySdp() {
    setError('');
    try {
      const r = await api.sdpNovaSv(tripId);
      setPacote(r.payload);
      try {
        await navigator.clipboard.writeText(r.texto);
        setTextoManual('');
        setCopied(true);
        setTimeout(() => setCopied(false), 2500);
      } catch {
        setTextoManual(r.texto);
        setCopied(false);
      }
    } catch (e) { setError(firstError(e)); }
  }

  async function salvarNumero() {
    setNumeroMsg('');
    try {
      const r = await api.registrarNumeroSv(tripId, numeroSv.trim());
      setNumeroDigitado(r.numero_sv_sdp || '');
      setTrip(await api.trip(tripId));
      setNumeroMsg(r.numero_sv_sdp ? 'Número da SV registrado.' : 'Número da SV removido.');
    } catch (e) { setNumeroMsg(firstError(e)); }
  }

  async function concluirSdp() {
    try {
      await api.concluirSdp(tripId);
      const t = await api.trip(tripId);
      setTrip(t);
    } catch (e) { setError(firstError(e)); }
  }

  async function encaminhar() {
    try {
      await api.submitTrip(tripId);
      const t = await api.trip(tripId);
      setTrip(t);
    } catch (e) { setError(firstError(e)); }
  }

  const isSLT = user?.profile_role === 'SIL' || user?.profile_role === 'ADMIN';
  const isSOF = user?.profile_role === 'FINANCE' || user?.profile_role === 'ADMIN';
  const isOwner = user?.id === trip?.requester?.id;
  const aprovacaoNoSdp = modo == null || modo.aprovacao_no_sdp;
  const peloSolicitante = modo?.quem_envia_sdp === 'SOLICITANTE';
  const podeCopiar = (peloSolicitante && isOwner) || (!peloSolicitante && isSLT);
  const podeNumero = isSLT || (peloSolicitante && isOwner) || Boolean(trip?.numero_sv_sdp);

  if (error) return <div className="alert error">{error}</div>;
  if (!trip) return <div className="card empty">Carregando…</div>;
  if (showAV) return <AutorizacaoViagem trip={trip} onClose={() => setShowAV(false)} />;

  return (
    <>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <h1 className="page-title mono">{trip.request_number}</h1>
          <p className="page-sub">
            <span className="status" data-s={trip.status_display}>{trip.status_display}</span>
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          {isOwner && trip.status === 'DRAFT' && (
            <button className="btn" onClick={encaminhar}>
              {aprovacaoNoSdp ? 'Enviar solicitação' : 'Encaminhar ao SLT'}
            </button>
          )}
          <button className="btn ghost" onClick={() => setShowAV(true)}>Autorização de Viagem (AV)</button>
          {podeCopiar && (
            <button className="btn ghost" id="copiar-sdp" onClick={copySdp}>
              {copied ? 'Copiado ✓' : 'Copiar para o SDP'}
            </button>
          )}
          <button className="btn quiet" type="button" onClick={onPreenchimento}>Como preencher no SDP</button>
          {isSLT && trip.status === 'SUBMITTED' && (
            <button className="btn" onClick={concluirSdp}>Marcar como lançada no SDP</button>
          )}
          <button className="btn quiet" onClick={onBack}>Voltar</button>
        </div>
      </div>

      {(isOwner || isSOF) && <QuadroSaldo dados={saldo} />}

      <div className="card block">
        <h3>Fase, cota e passaporte</h3>
        {acaoMsg && <div className="alert warn">{acaoMsg}</div>}
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <button className="btn ghost" onClick={async () => {
            try {
              const r = await api.retornarFase(tripId);
              setAcaoMsg(`Fase atual: ${r.fase}`);
              setTrip(await api.trip(tripId));
            } catch (e) { setAcaoMsg(firstError(e)); }
          }}>Retornar à fase anterior</button>
          <button className="btn ghost" onClick={async () => {
            try {
              await api.mudarFase(tripId, 'REEDITING');
              setAcaoMsg('Viagem em reedição.');
              setTrip(await api.trip(tripId));
            } catch (e) { setAcaoMsg(firstError(e)); }
          }}>Reeditar</button>
          <button className="btn ghost" onClick={async () => {
            try {
              const cotas = await api.cotas();
              if (!cotas[0]) { setAcaoMsg('Não há cota cadastrada.'); return; }
              const r = await api.confirmarCota({
                viagem: tripId, cota: cotas[0].id, valor: '400.00',
                fonte_solicitacao: '1000000000', fonte_confirmacao: '1000000000', fonte_aprovacao: '1000000000',
              });
              setAcaoMsg(`Cota confirmada. Fase: ${r.fase || r.sdp_phase || 'atualizada'}.`);
            } catch (e) { setAcaoMsg(firstError(e)); }
          }}>Confirmar cota desta viagem</button>
        </div>
        <div style={{ display: 'flex', gap: 8, marginTop: 12, alignItems: 'end' }}>
          <div className="field"><label>País do passaporte</label>
            <input value={paisPassaporte} onChange={(e) => setPaisPassaporte(e.target.value)} />
          </div>
          <button className="btn" onClick={async () => {
            try {
              await api.criarPassaporte({
                travel_request: tripId,
                holder_name: trip.beneficiaries?.[0]?.full_name || trip.requester_name || 'Favorecido',
                destination_country: paisPassaporte,
                status: 'REQUESTED',
              });
              setAcaoMsg('Pedido de passaporte registrado.');
            } catch (e) { setAcaoMsg(firstError(e)); }
          }}>Pedir passaporte</button>
        </div>
      </div>

      {aprovacaoNoSdp && isOwner && trip.status === 'DRAFT' && (
        <div className="alert warn">A aprovação desta viagem é no SDP. Ao enviar, ela vai para a fila da logística.</div>
      )}
      {trip.status === 'AWAITING_SDP' && (isSLT || isSOF) && (
        <div className="card block">
          <h3>Resultado no SDP</h3>
          <p className="hint">A logística ou o financeiro registra o que o SDP decidiu. Com a aprovação, o SAGU segue com frota, pagamentos, prestação de contas e ordens bancárias.</p>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'end' }}>
            <div className="field"><label>Resultado</label>
              <select value={resultado} onChange={(e) => setResultado(e.target.value)}>
                <option value="APROVADA">Aprovada</option>
                <option value="NAO_APROVADA">Não aprovada</option>
                <option value="CANCELADA">Cancelada</option>
                <option value="DEVOLVIDA">Devolvida para reedição</option>
              </select>
            </div>
            <div className="field"><label>Número da AV</label>
              <input className="mono" value={numeroAv} onChange={(e) => setNumeroAv(e.target.value)} placeholder="CNPMF-000010/2026" />
            </div>
            <div className="field"><label>Número da RT</label>
              <input className="mono" value={numeroRt} onChange={(e) => setNumeroRt(e.target.value)} placeholder="CNPMF-000011/2026" />
            </div>
            <button className="btn" type="button" onClick={async () => {
              setError('');
              try {
                await api.resultadoSdp(tripId, { resultado, numero_av: numeroAv, numero_rt: numeroRt });
                setTrip(await api.trip(tripId));
              } catch (e) { setError(firstError(e)); }
            }}>Registrar resultado</button>
          </div>
        </div>
      )}

      {(pacote || textoManual) && (
        <div className="alert warn" role="status">
          <strong>{copied ? 'Copiado.' : 'Pacote pronto.'}</strong>{' '}
          Abra a tela Nova SV no SDP e clique no botão Preencher SV.
          Confira os campos amarelos. O que faltar fica vermelho. Você mesmo clica em Encaminhar.
          Depois cole o número da SV (exemplo CNPMF-000004/2026) no campo abaixo.
          {pacote?.avisos?.length > 0 && <div style={{ marginTop: 8 }}>{pacote.avisos.join(' ')}</div>}
          {textoManual && (
            <div className="field" style={{ marginTop: 10 }}>
              <label htmlFor="texto-sdp">O navegador não deixou copiar. Selecione e copie este texto:</label>
              <textarea id="texto-sdp" rows={3} readOnly value={textoManual} />
            </div>
          )}
        </div>
      )}

      <div className="blocks">
        {/* Painel de como o SLT recebe as informações para lançar no SDP */}
        <div className="card block" style={{ borderLeft: '4px solid var(--verde-folha)' }}>
          <h3>Dados para lançamento no SDP (recebidos pelo SLT)</h3>
          <dl className="kv">
            <dt>Processo SEI</dt>
            <dd>
              {isSLT ? (
                <span style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                  <input className="mono" value={sei} onChange={(e) => setSei(e.target.value)}
                    placeholder="21186.001323/2026-15" style={{ width: 210, padding: '6px 8px' }} />
                  <button className="btn ghost" onClick={salvarSei}>Salvar SEI</button>
                  {seiMsg && <span style={{ fontSize: 12.5, color: 'var(--tinta-2)' }}>{seiMsg}</span>}
                </span>
              ) : (
                <span className="mono">{trip.sei_process || '—'}</span>
              )}
            </dd>
            <dt>Empenho / Valor</dt>
            <dd>
              {isSOF ? (
                <span style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                  <input className="mono" value={empenho} onChange={(e) => setEmpenho(e.target.value)}
                    placeholder="2026NE000121" style={{ width: 155, padding: '6px 8px' }} />
                  <input value={valor} inputMode="decimal"
                    onChange={(e) => setValor(e.target.value.replace(',', '.'))}
                    placeholder="Valor (R$)" style={{ width: 120, padding: '6px 8px' }} />
                  <button className="btn ghost" onClick={salvarEmpenho}>Salvar empenho</button>
                  {empenhoMsg && <span style={{ fontSize: 12.5, color: 'var(--tinta-2)' }}>{empenhoMsg}</span>}
                </span>
              ) : (
                <span className="mono">{trip.commitment_number || '—'}
                  {trip.committed_value != null ? ` · ${money(trip.committed_value)}` : ''}</span>
              )}
            </dd>
            <dt>Favorecido</dt>
            <dd>{trip.beneficiaries[0]?.full_name || '—'}</dd>
            <dt>Meio de transporte</dt><dd>{trip.transport_means_display || '—'}</dd>
            <dt>Roteiro</dt><dd>{trip.itinerary || '—'}</dd>
            <dt>Período</dt><dd className="mono">{fmt(trip.departure_date)} a {fmt(trip.return_date)}</dd>
            <dt>Descrição</dt><dd>{trip.objective || '—'}</dd>
            {trip.retroactive_justification && (
              <><dt>Justificativa da data retroativa</dt><dd>{trip.retroactive_justification}</dd></>
            )}
            {trip.observations && (<><dt>Observações</dt><dd>{trip.observations}</dd></>)}
            <dt>Ônus</dt><dd>{trip.cost_type_display || '—'}</dd>
            {trip.research_activity_detail && (
              <><dt>Atividade (recurso)</dt>
                <dd className="mono">{trip.research_activity_detail.code} — {trip.research_activity_detail.description}
                  {' '}(saldo {money(trip.research_activity_detail.balance)})</dd></>
            )}
          </dl>

          {trip.advances?.length > 0 && (
            <>
              <h3 style={{ marginTop: 14, fontSize: 15 }}>Outros Adiantamentos</h3>
              <table className="table">
                <thead><tr><th>Natureza</th><th>Valor</th><th>Justificativa</th></tr></thead>
                <tbody>
                  {trip.advances.map((a) => (
                    <tr key={a.id}>
                      <td>{a.nature_display}</td>
                      <td className="mono">{money(a.value)}</td>
                      <td>{a.justification || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          <div className="total-bar">
            Diárias {money(trip.total_beneficiaries_value)} + Adiantamentos {money(trip.advances_total)} ={' '}
            <strong>Custo total {money(Number(trip.total_beneficiaries_value) + Number(trip.advances_total || 0))}</strong>
          </div>

          {podeNumero && <div className="field" style={{ maxWidth: 520, marginTop: 16 }}>
            <label htmlFor="numero-sv-sdp">Número da SV no SDP</label>
            <span className="hint">Depois de encaminhar no SDP, cole o número. Formato UNIDADE-NNNNNN/AAAA, exemplo CNPMF-000004/2026.</span>
            <span style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
              <input id="numero-sv-sdp" className="mono" value={numeroSv}
                onChange={(e) => setNumeroDigitado(e.target.value)} placeholder="CNPMF-000004/2026"
                style={{ maxWidth: 240 }} />
              <button className="btn" type="button" onClick={salvarNumero}>Registrar número</button>
            </span>
            {trip.numero_sv_sdp_em && (
              <span className="hint">Registrado em {new Date(trip.numero_sv_sdp_em).toLocaleString('pt-BR')}.</span>
            )}
            {numeroMsg && <span className="hint">{numeroMsg}</span>}
          </div>}
        </div>

        <div className="card block">
          <h3>Informações gerais</h3>
          <dl className="kv">
            <dt>Modalidade</dt><dd>{trip.modality || '—'}</dd>
            <dt>Roteiro</dt>
            <dd>{trip.origin_city}/{trip.origin_state} → {trip.destination_detail
              ? `${trip.destination_detail.city}/${trip.destination_detail.state}` : '—'} → {trip.origin_city}/{trip.origin_state}</dd>
            <dt>Saída</dt><dd className="mono">{fmt(trip.departure_date)} {trip.departure_time?.slice(0, 5) || ''}</dd>
            <dt>Retorno</dt><dd className="mono">{fmt(trip.return_date)} {trip.return_time?.slice(0, 5) || ''}</dd>
            <dt>Justificativa</dt><dd>{trip.objective}</dd>
            {trip.exceptionality_justification && (
              <><dt>Excepcionalidade</dt><dd>{trip.exceptionality_justification}</dd></>
            )}
            {trip.project_detail && (
              <><dt>Recurso (projeto)</dt>
                <dd>{trip.project_detail.number} — {trip.project_detail.name}</dd></>
            )}
          </dl>
        </div>

        <div className="card block">
          <h3>Favorecidos</h3>
          {trip.beneficiaries.length === 0 && <p className="lead">Nenhum favorecido incluído.</p>}
          {trip.beneficiaries.length > 0 && (
            <table className="table">
              <thead>
                <tr><th>Nome</th><th>Período</th><th>Diárias</th><th>Hotel</th><th>Adicionais</th><th>Desloc.</th><th>Total</th><th>SEI</th></tr>
              </thead>
              <tbody>
                {trip.beneficiaries.map((b) => (
                  <tr key={b.id}>
                    <td>{b.full_name}{b.is_driver ? ' · motorista' : ''}
                      <div className="hint">{b.payment_method === 'PIX'
                        ? `PIX ${b.pix_key_type}: ${b.pix_key}`
                        : 'Conta bancária'}</div>
                    </td>
                    <td className="mono">{fmt(b.start_date)} – {fmt(b.end_date)}</td>
                    <td className="mono">{b.daily_quantity} × {money(b.daily_rate)}</td>
                    <td className="mono">{money(b.hotel_value)}</td>
                    <td className="mono">{money(b.additional_value)}</td>
                    <td className="mono">{money(b.displacement_additional)}</td>
                    <td className="mono"><strong>{money(b.total_value)}</strong></td>
                    <td className="mono">{b.sei_process || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <div className="total-bar">Total geral <strong>{money(trip.total_beneficiaries_value)}</strong></div>
        </div>

        <div className="card block">
          <h3>Finalização (horários reais e odômetro)</h3>
          <p className="hint">
            Saída real: {trip.actual_departure_at ? new Date(trip.actual_departure_at).toLocaleString('pt-BR') : '—'}
            {' · '}
            Retorno real: {trip.actual_return_at ? new Date(trip.actual_return_at).toLocaleString('pt-BR') : '—'}
          </p>
          <form style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}
            onSubmit={(e) => {
              e.preventDefault();
              const f = Object.fromEntries(new FormData(e.target).entries());
              setError('');
              api.finalizarViagem(tripId, {
                actual_departure_at: f.actual_departure_at || null,
                actual_return_at: f.actual_return_at || null,
                odometer_start: f.odometer_start || null,
                odometer_end: f.odometer_end || null,
              }).then(() => api.trip(tripId).then(setTrip))
                .catch((err) => setError(firstError(err)));
            }}>
            <div className="field"><label>Saída real</label><input type="datetime-local" name="actual_departure_at" /></div>
            <div className="field"><label>Retorno real</label><input type="datetime-local" name="actual_return_at" /></div>
            <div className="field"><label>Odômetro inicial</label><input name="odometer_start" inputMode="numeric" /></div>
            <div className="field"><label>Odômetro final</label><input name="odometer_end" inputMode="numeric" /></div>
            <button className="btn ghost">Registrar finalização</button>
          </form>
        </div>

        {isSOF && pagamentos.length > 0 && (
          <div className="card block">
            <h3>Texto para o documento hábil no SIAFI</h3>
            <p className="hint">Copie e cole na observação do pagamento. O código casa a ordem bancária na importação da planilha.</p>
            {pagamentos.map((p) => (
              <div key={p.id} style={{ display: 'flex', gap: 8, alignItems: 'center', marginTop: 8, flexWrap: 'wrap' }}>
                <code>{p.texto}</code>
                <button type="button" className="btn ghost" onClick={() => {
                  navigator.clipboard.writeText(p.texto);
                  setCopiadoCodigo(p.id);
                }}>{copiadoCodigo === p.id ? 'Copiado' : 'Copiar'}</button>
              </div>
            ))}
          </div>
        )}

        {(isSOF || trip.payment_order || trip.payment_authorization) && (
          <div className="card block">
            <h3>Integração futura (sem enviar ao SIAFI)</h3>
            <p className="hint">OB {trip.payment_order || '—'} · AP {trip.payment_authorization || '—'}</p>
            {isSOF && (
              <form style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'flex-end' }}
                onSubmit={(e) => {
                  e.preventDefault();
                  const f = Object.fromEntries(new FormData(e.target).entries());
                  const slots = [
                    f.ob && { system: 'SIAFI', kind: 'OB', value: f.ob },
                    f.ap && { system: 'SIAFI', kind: 'AP', value: f.ap },
                    f.cota && { system: 'SDP', kind: 'COTA', value: f.cota },
                    f.fonte && { system: 'SDP', kind: 'FONTE_COTA', value: f.fonte },
                    f.cc && { system: 'SIAFI', kind: 'CENTRO_CUSTO', value: f.cc },
                  ].filter(Boolean);
                  api.integracao(tripId, slots)
                    .then(() => api.trip(tripId).then(setTrip))
                    .catch((err) => setError(firstError(err)));
                }}>
                <div className="field"><label>Ordem bancária (OB)</label><input name="ob" /></div>
                <div className="field"><label>Autorização de pagamento (AP)</label><input name="ap" /></div>
                <div className="field"><label>Cota</label><input name="cota" placeholder="Cota Embrapa" /></div>
                <div className="field"><label>Fonte da cota</label><input name="fonte" placeholder="1000000000" /></div>
                <div className="field"><label>Centro de custo</label><input name="cc" /></div>
                <button className="btn ghost">Guardar referências</button>
              </form>
            )}
          </div>
        )}

        <RequisicaoVeiculo tripId={tripId} user={user} />

        {history.length > 0 && (
          <div className="card block">
            <h3>Histórico de situação</h3>
            <table className="table">
              <thead><tr><th>Quando</th><th>Mudança</th><th>Por</th><th>Observação</th></tr></thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id}>
                    <td className="mono">{new Date(h.created_at).toLocaleString('pt-BR')}</td>
                    <td>{h.from_status} → {h.to_status}</td>
                    <td>{h.changed_by_name || '—'}</td>
                    <td>{h.observation || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
