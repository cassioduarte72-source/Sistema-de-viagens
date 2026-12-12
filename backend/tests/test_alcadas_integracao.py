"""Alçadas configuráveis, conciliação por arquivo e SEI mock desligado por padrão."""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase, override_settings

from apps.travel_requests.alcadas import escolher_fase
from apps.travel_requests.integracoes import SeiDesligado, SeiMock, SaguArquivo, cliente_sei, conciliar
from apps.travel_requests.models import Destination, TravelRequest
from apps.travel_requests.sdp_models import SdpApprovalRule
from apps.users.models import UserProfile
from django.contrib.auth.models import User


def _viagem(**extra):
    user = User.objects.create_user(extra.pop('username', 'alc'), password='senha12345')
    perfil = UserProfile.objects.create(
        user=user, full_name='Ana', email='ana@embrapa.br', registration_number=f"M-{user.username}",
    )
    destino = Destination.objects.create(
        city=extra.pop('city', 'Salvador'), state='BA',
        is_international=extra.pop('internacional', False),
    )
    saida = date.today() + timedelta(days=extra.pop('dias', 20))
    return TravelRequest.objects.create(
        requester=perfil, employee_type='EMPLOYEE',
        cost_type=extra.pop('cost_type', 'EMBRAPA_COST'),
        origin_city='Cruz das Almas', origin_state='BA', destination=destino,
        departure_date=saida, return_date=saida + timedelta(days=2),
        objective='Alçada', **extra,
    )


class TestAlcadas(TestCase):
    def test_sem_regra_vai_ao_diretor(self):
        assert escolher_fase(_viagem()) == 'AWAITING_DIRECTOR'

    def test_internacional_usa_a_regra(self):
        SdpApprovalRule.objects.create(
            code='INT', name='Internacional', phase='AWAITING_DE_MAPA',
            priority=10, when={'internacional': True},
        )
        assert escolher_fase(_viagem(username='alc2', internacional=True, city='Lisboa')) == 'AWAITING_DE_MAPA'


class TestConector(TestCase):
    def test_csv_e_conciliacao(self):
        viagem = _viagem(username='alc3')
        viagem.commitment_number = '2026NE000121'
        viagem.committed_value = Decimal('1600.00')
        viagem.save()
        texto = 'atividade;empenho;ap;valor\n10.1;2026NE000121;2026AP1;1600.00\n10.2;2026NE999999;2026AP2;50.00\n'
        linhas = SaguArquivo().importar_lancamentos(texto.encode(), 'sagu.csv')
        quadro = conciliar(linhas)
        por_empenho = {l['empenho']: l['situacao'] for l in quadro}
        assert por_empenho['2026NE000121'] == 'conferido'
        assert por_empenho['2026NE999999'] == 'so_sagu'

    def test_sei_desligado_por_padrao(self):
        assert isinstance(cliente_sei(), SeiDesligado)
        simulado = SeiMock().gerar_procedimento(_viagem(username='alc4'))
        assert simulado['operacao'] == 'gerarProcedimento'
        assert simulado['numero'].startswith('21186.')

    @override_settings(SEI_HABILITADO=True)
    def test_sei_habilitado_usa_mock(self):
        assert isinstance(cliente_sei(), SeiMock)
