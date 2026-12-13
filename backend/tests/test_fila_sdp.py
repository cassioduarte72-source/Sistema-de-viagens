"""Fila da logística: envio ao SDP assim que o solicitante envia, uma SV por viajante."""
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from apps.travel_requests.fila_sdp import definir_modo
from apps.travel_requests.models import TravelBeneficiary, TravelRequest
from apps.travel_requests.servicos import garantir_fluxo_padrao
from apps.users.models import UserProfile


def _pessoa(username, papel, nome, matricula):
    user = User.objects.create_user(username=username, password='senha12345')
    return UserProfile.objects.create(
        user=user, full_name=nome, email=f'{username}@exemplo.test',
        registration_number=matricula, profile_role=papel, unit='CNPMF',
    )


def _viagem(perfil, status='DRAFT'):
    saida = date(2026, 6, 10)
    return TravelRequest.objects.create(
        requester=perfil, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
        origin_city='Cruz das Almas', origin_state='BA',
        departure_date=saida, return_date=saida + timedelta(days=2),
        objective='Participação em congresso de fruticultura',
        itinerary='Cruz das Almas - Salvador', status=status,
    )


def _viajante(viagem, nome, matricula, cpf):
    return TravelBeneficiary.objects.create(
        travel_request=viagem, full_name=nome, registration_number=matricula, cpf=cpf,
        beneficiary_type='EMPLOYEE',
        start_date=viagem.departure_date, end_date=viagem.return_date,
    )


class TestFilaEnviarSdp(TestCase):
    def setUp(self):
        self.dono = _pessoa('andre', 'REQUESTER', 'André Lima Exemplo', '900001')
        self.logistica = _pessoa('rita', 'SIL', 'Rita Logística Exemplo', '900010')
        self.financeiro = _pessoa('luciene', 'FINANCE', 'Luciene Financeiro Exemplo', '900011')
        self.client = APIClient()
        definir_modo(True, False)

    def _enviada(self):
        viagem = _viagem(self.dono, 'SUBMITTED')
        um = _viajante(viagem, 'Viajante Um Exemplo', '900001', '900.000.001-75')
        dois = _viajante(viagem, 'Viajante Dois Exemplo', '900003', '900.000.003-37')
        return viagem, um, dois

    def test_envio_nao_abre_aprovacao_do_sagu(self):
        viagem = _viagem(self.dono)
        self.client.force_authenticate(user=self.dono.user)
        resposta = self.client.post(f'/api/v1/travel-requests/{viagem.id}/submit/')
        assert resposta.status_code == 200
        viagem.refresh_from_db()
        assert viagem.status == 'SUBMITTED'
        assert viagem.approval_decisions.count() == 0

    def test_modo_desligado_abre_a_aprovacao_do_sagu(self):
        definir_modo(False, False)
        garantir_fluxo_padrao()
        viagem = _viagem(self.dono)
        self.client.force_authenticate(user=self.dono.user)
        resposta = self.client.post(f'/api/v1/travel-requests/{viagem.id}/submit/')
        assert resposta.status_code == 200
        assert viagem.approval_decisions.filter(decision='PENDING').exists()

    def test_fila_e_uma_linha_por_viajante_e_confere_o_id(self):
        viagem, um, dois = self._enviada()
        aprovada = _viagem(self.dono, 'APPROVED')
        _viajante(aprovada, 'Já Aprovado Exemplo', '900004', '900.000.004-18')

        self.client.force_authenticate(user=self.dono.user)
        assert self.client.get('/api/v1/sdp/fila-envio/').status_code == 403

        self.client.force_authenticate(user=self.logistica.user)
        fila = self.client.get('/api/v1/sdp/fila-envio/')
        assert fila.status_code == 200
        ids = {linha['id_linha'] for linha in fila.data['linhas']}
        assert f'viajante:{um.id}' in ids
        assert f'viajante:{dois.id}' in ids
        assert all(linha['viagem_id'] != str(aprovada.id) for linha in fila.data['linhas'])

        errado = self.client.post('/api/v1/sdp/registrar-fila/', {
            'linha': f'viajante:{um.id}',
            'texto': f'SAGU-SV:viajante:{dois.id}:CNPMF-000004/2026',
        }, format='json')
        assert errado.status_code == 400

        certo = self.client.post('/api/v1/sdp/registrar-fila/', {
            'linha': f'viajante:{um.id}',
            'texto': f'SAGU-SV:viajante:{um.id}:cnpmf-000004/2026',
        }, format='json')
        assert certo.status_code == 200
        assert certo.data['status'] == 'SUBMITTED'
        um.refresh_from_db()
        assert um.numero_sv_sdp == 'CNPMF-000004/2026'
        assert um.sv_enviado_por_id == self.logistica.id
        assert um.numero_sv_sdp_em is not None

        segundo = self.client.post('/api/v1/sdp/registrar-fila/', {
            'linha': f'viajante:{dois.id}',
            'texto': 'CNPMF-000005/2026',
        }, format='json')
        assert segundo.status_code == 200
        assert segundo.data['status'] == 'AWAITING_SDP'
        viagem.refresh_from_db()
        assert viagem.status == 'AWAITING_SDP'

        vazia = self.client.get('/api/v1/sdp/fila-envio/?situacao=na_fila')
        assert all(linha['viagem_id'] != str(viagem.id) for linha in vazia.data['linhas'])

        resultado = self.client.post(f'/api/v1/travel-requests/{viagem.id}/resultado-sdp/', {
            'resultado': 'APROVADA',
            'numero_av': 'CNPMF-000010/2026',
            'numero_rt': 'CNPMF-000011/2026',
        }, format='json')
        assert resultado.status_code == 200
        assert resultado.data['status'] == 'APPROVED'
        viagem.refresh_from_db()
        assert viagem.numero_av_sdp == 'CNPMF-000010/2026'
        assert viagem.numero_rt_sdp == 'CNPMF-000011/2026'

    def test_devolvida_volta_a_rascunho(self):
        viagem, um, outro = self._enviada()
        self.client.force_authenticate(user=self.financeiro.user)
        assert self.client.post('/api/v1/sdp/registrar-fila/', {
            'linha': f'viajante:{um.id}', 'texto': 'CNPMF-000006/2026',
        }, format='json').status_code == 403

        self.client.force_authenticate(user=self.logistica.user)
        self.client.post('/api/v1/sdp/registrar-fila/', {
            'linha': f'viajante:{um.id}', 'texto': 'CNPMF-000006/2026',
        }, format='json')
        self.client.post('/api/v1/sdp/registrar-fila/', {
            'linha': f'viajante:{outro.id}', 'texto': 'CNPMF-000008/2026',
        }, format='json')
        self.client.force_authenticate(user=self.financeiro.user)
        resposta = self.client.post(f'/api/v1/travel-requests/{viagem.id}/resultado-sdp/', {
            'resultado': 'DEVOLVIDA',
        }, format='json')
        assert resposta.status_code == 200
        viagem.refresh_from_db()
        assert viagem.status == 'DRAFT'
        assert viagem.sdp_resultado == 'DEVOLVIDA'

    def test_modo_do_solicitante_esvazia_a_fila(self):
        self._enviada()
        definir_modo(True, quem='SOLICITANTE')
        self.client.force_authenticate(user=self.logistica.user)
        fila = self.client.get('/api/v1/sdp/fila-envio/')
        assert fila.data['linhas'] == []
        assert fila.data['modo']['quem_envia_sdp'] == 'SOLICITANTE'

    def test_filtro_de_unidade(self):
        viagem, _um, _dois = self._enviada()
        viagem.requester.unit = 'OUTRA'
        viagem.requester.save()
        self.client.force_authenticate(user=self.logistica.user)
        so_cnpmf = self.client.get('/api/v1/sdp/fila-envio/?unidade=CNPMF')
        assert so_cnpmf.data['linhas'] == []
        outra = self.client.get('/api/v1/sdp/fila-envio/?unidade=OUTRA')
        assert len(outra.data['linhas']) == 2
