/**
 * App.jsx — casca do portal SAV: autenticação, barra lateral e navegação
 * entre Minhas Viagens, o assistente de solicitação e o detalhe da viagem.
 */
import { useEffect, useState } from 'react';
import { api } from './api';
import Login from './components/Login';
import MinhasViagens from './components/MinhasViagens';
import SolicitacaoViagem from './components/SolicitacaoViagem';
import TripDetail from './components/TripDetail';
import CaixaSLT from './components/CaixaSLT';
import CaixaSOF from './components/CaixaSOF';
import PrestacaoContas from './components/PrestacaoContas';
import AnalisePCV from './components/AnalisePCV';
import CaixaChefia from './components/CaixaChefia';
import AgendaFrota from './components/AgendaFrota';
import Cadastros from './components/Cadastros';
import Painel from './components/Painel';
import Passagens from './components/Passagens';
import ConciliacaoSagu from './components/ConciliacaoSagu';
import IntegracaoSei from './components/IntegracaoSei';
import Relatorios from './components/Relatorios';
import Configuracao from './components/Configuracao';
import Alcadas from './components/Alcadas';
import Manutencao from './components/Manutencao';
import OrdensBancarias from './components/OrdensBancarias';
import Impressao from './components/Impressao';
import Notificacoes from './components/Notificacoes';
import Envios from './components/Envios';
import GrupoViagem from './components/GrupoViagem';
import PainelLogistica from './components/PainelLogistica';
import PreenchimentoSdp from './components/PreenchimentoSdp';
import FilaEnviarSdp from './components/FilaEnviarSdp';

export default function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(api.hasSession());
  const [view, setView] = useState({ name: 'mine' });
  const [toast, setToast] = useState('');

  // Página inicial conforme o papel: SLT → Caixa SLT; SOF → Caixa SOF; demais → Minhas viagens
  const telaInicial = (u) => {
    if (u?.profile_role === 'SIL') return { name: 'slt' };
    if (u?.profile_role === 'FINANCE') return { name: 'sof' };
    return { name: 'mine' };
  };
  function entrar(u) { setUser(u); setView(telaInicial(u)); }

  useEffect(() => {
    if (!api.hasSession()) return;
    api.me().then(entrar).catch(() => api.logout()).finally(() => setChecking(false));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (checking) return null;
  if (!user) return <Login onLogin={entrar} />;

  function logout() { api.logout(); setUser(null); setView({ name: 'mine' }); }
  function flash(msg) { setToast(msg); setTimeout(() => setToast(''), 4000); }

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand">SAGU<small>Solicitação de Viagens e Gestão de Frotas · CNPMF</small></div>
        <nav>
          <button className={`navlink ${view.name === 'mine' ? 'active' : ''}`}
            onClick={() => setView({ name: 'mine' })}>Minhas viagens</button>
          <button className={`navlink ${view.name === 'wizard' ? 'active' : ''}`}
            onClick={() => setView({ name: 'wizard' })}>Solicitar viagem</button>
          <button className={`navlink ${view.name === 'grupo' ? 'active' : ''}`}
            onClick={() => setView({ name: 'grupo' })}>Viagem em grupo</button>
          <button className={`navlink ${view.name === 'sdp-preencher' ? 'active' : ''}`}
            onClick={() => setView({ name: 'sdp-preencher' })}>Preenchimento no SDP</button>
          <button className={`navlink ${view.name === 'pcv' ? 'active' : ''}`}
            onClick={() => setView({ name: 'pcv' })}>Prestação de contas</button>
          {(user.profile_role === 'SIL' || user.profile_role === 'ADMIN') && (
            <button className={`navlink ${view.name === 'slt' ? 'active' : ''}`}
              onClick={() => setView({ name: 'slt' })}>Caixa do SLT</button>
          )}
          {(user.profile_role === 'SIL' || user.profile_role === 'ADMIN') && (
            <button className={`navlink ${view.name === 'fila-sdp' ? 'active' : ''}`}
              onClick={() => setView({ name: 'fila-sdp' })}>Enviar ao SDP</button>
          )}
          {(user.profile_role === 'FINANCE' || user.profile_role === 'ADMIN') && (
            <button className={`navlink ${view.name === 'sof' ? 'active' : ''}`}
              onClick={() => setView({ name: 'sof' })}>Caixa do SOF</button>
          )}
          {(user.profile_role === 'FINANCE' || user.profile_role === 'ADMIN') && (
            <button className={`navlink ${view.name === 'analise-pcv' ? 'active' : ''}`}
              onClick={() => setView({ name: 'analise-pcv' })}>Análise de PCV</button>
          )}
          {['SUPERVISOR', 'DIRECTOR', 'ADMIN', 'SIL', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'caixa' ? 'active' : ''}`}
              onClick={() => setView({ name: 'caixa' })}>Caixa de aprovação</button>
          )}
          {['SIL', 'ADMIN', 'CHADM', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'agenda' ? 'active' : ''}`}
              onClick={() => setView({ name: 'agenda' })}>Agenda da frota</button>
          )}
          {['SIL', 'ADMIN', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'logistica' ? 'active' : ''}`}
              onClick={() => setView({ name: 'logistica' })}>Painel da logística</button>
          )}
          {['ADMIN', 'SIL', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'cadastros' ? 'active' : ''}`}
              onClick={() => setView({ name: 'cadastros' })}>Cadastros</button>
          )}
          {['FINANCE', 'ADMIN', 'DIRECTOR', 'SIL', 'SUPERVISOR'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'painel' ? 'active' : ''}`}
              onClick={() => setView({ name: 'painel' })}>Painel</button>
          )}
          {['FINANCE', 'ADMIN', 'SIL'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'passagens' ? 'active' : ''}`}
              onClick={() => setView({ name: 'passagens' })}>Passagens e faturas</button>
          )}
          {['FINANCE', 'ADMIN'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'conciliacao' ? 'active' : ''}`}
              onClick={() => setView({ name: 'conciliacao' })}>Conciliação SAGU</button>
          )}
          {['FINANCE', 'ADMIN'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'ordens' ? 'active' : ''}`}
              onClick={() => setView({ name: 'ordens' })}>Ordens bancárias</button>
          )}
          {['ADMIN', 'SIL', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'sei' ? 'active' : ''}`}
              onClick={() => setView({ name: 'sei' })}>Integração SEI</button>
          )}
          {['FINANCE', 'ADMIN', 'DIRECTOR', 'SIL', 'SUPERVISOR'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'relatorios' ? 'active' : ''}`}
              onClick={() => setView({ name: 'relatorios' })}>Relatórios</button>
          )}
          {['ADMIN', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'configuracao' ? 'active' : ''}`}
              onClick={() => setView({ name: 'configuracao' })}>Configuração</button>
          )}
          {['ADMIN', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'notificacoes' ? 'active' : ''}`}
              onClick={() => setView({ name: 'notificacoes' })}>Notificações</button>
          )}
          {['ADMIN', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'envios' ? 'active' : ''}`}
              onClick={() => setView({ name: 'envios' })}>Envios de e-mail</button>
          )}
          {['ADMIN', 'FINANCE', 'DIRECTOR'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'alcadas' ? 'active' : ''}`}
              onClick={() => setView({ name: 'alcadas' })}>Alçadas</button>
          )}
          {['SIL', 'ADMIN', 'CHADM', 'FINANCE'].includes(user.profile_role) && (
            <button className={`navlink ${view.name === 'manutencao' ? 'active' : ''}`}
              onClick={() => setView({ name: 'manutencao' })}>Manutenção</button>
          )}
        </nav>
        <div className="spacer" />
        <div className="userbox">
          <strong>{user.full_name}</strong>
          {user.registration_number}
          <div style={{ marginTop: 10 }}>
            <button className="navlink" onClick={logout}>Sair</button>
          </div>
        </div>
      </aside>

      <main className="main">
        {toast && <div className="alert warn" role="status">{toast}</div>}
        {view.name === 'mine' && (
          <MinhasViagens
            onNew={() => setView({ name: 'wizard' })}
            onOpen={(id) => setView({ name: 'detail', id })}
          />
        )}
        {view.name === 'wizard' && (
          <SolicitacaoViagem
            user={user}
            onCancel={() => setView({ name: 'mine' })}
            onDone={(id, submitted) => {
              flash(submitted
                ? 'Solicitação encaminhada ao SLT para lançamento no SDP.'
                : 'Rascunho salvo. Encaminhe quando estiver pronto.');
              setView({ name: 'detail', id });
            }}
          />
        )}
        {view.name === 'slt' && (
          <CaixaSLT onOpen={(id) => setView({ name: 'detail', id, from: 'slt' })} />
        )}
        {view.name === 'sof' && (
          <CaixaSOF onOpen={(id) => setView({ name: 'detail', id, from: 'sof' })} />
        )}
        {view.name === 'pcv' && <PrestacaoContas />}
        {view.name === 'analise-pcv' && <AnalisePCV />}
        {view.name === 'caixa' && (
          <CaixaChefia onOpen={(id) => setView({ name: 'detail', id, from: 'caixa' })} />
        )}
        {view.name === 'agenda' && <AgendaFrota />}
        {view.name === 'grupo' && <GrupoViagem user={user} />}
        {view.name === 'logistica' && <PainelLogistica user={user} />}
        {view.name === 'cadastros' && <Cadastros />}
        {view.name === 'painel' && <Painel />}
        {view.name === 'passagens' && <Passagens />}
        {view.name === 'conciliacao' && <ConciliacaoSagu />}
        {view.name === 'sei' && (
          <IntegracaoSei onOpen={(id) => setView({ name: 'detail', id, from: 'sei' })} />
        )}
        {view.name === 'relatorios' && (
          <Relatorios onImpressao={(tipo) => setView({ name: 'impressao', tipo })} />
        )}
        {view.name === 'configuracao' && <Configuracao />}
        {view.name === 'sdp-preencher' && (
          <PreenchimentoSdp onBack={() => setView({ name: 'mine' })} />
        )}
        {view.name === 'fila-sdp' && <FilaEnviarSdp />}
        {view.name === 'notificacoes' && (
          <Notificacoes onEnvios={() => setView({ name: 'envios' })} />
        )}
        {view.name === 'envios' && <Envios />}
        {view.name === 'alcadas' && <Alcadas />}
        {view.name === 'manutencao' && <Manutencao />}
        {view.name === 'ordens' && <OrdensBancarias />}
        {view.name === 'impressao' && (
          <Impressao tipo={view.tipo} onBack={() => setView({ name: 'relatorios' })} />
        )}
        {view.name === 'detail' && (
          <TripDetail key={view.id} tripId={view.id} user={user}
            onPreenchimento={() => setView({ name: 'sdp-preencher' })}
            onBack={() => setView({ name: ['slt', 'sof', 'caixa'].includes(view.from) ? view.from : 'mine' })} />
        )}
      </main>
    </div>
  );
}
