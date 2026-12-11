"""
Regras novas: diárias (Decreto 5.992/2006 e tabela do 11.872/2023),
dias úteis da prestação de contas, reserva/consumo/liberação orçamentária,
cancelamento pelo solicitante e bloqueio de CNH vencida.
"""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.test import TestCase

from apps.fleet.models import Driver, Vehicle, VehicleAssignment
from apps.travel_requests.calculos import (
    adicional_deslocamento, calcular_pedido, classe_localidade, quantidade_diarias,
)
from apps.travel_requests.models import (
    BudgetLine, Destination, ResearchActivity, TravelRequest,
)
from apps.travel_requests.relatorios import planilha_anual
from apps.travel_requests.servicos import (
    OrcamentoInsuficiente, consumir, garantir_fluxo_padrao, iniciar_fluxo,
    liberar, reservar,
)
from apps.users.models import UserProfile
from core.prazos import feriados_nacionais, prazo_prestacao_contas, somar_dias_uteis
from django.contrib.auth.models import User


def _perfil(username='calc'):
    user = User.objects.create_user(username=username, password='senha12345')
    return UserProfile.objects.create(
        user=user, full_name=f'Usuário {username}', email=f'{username}@embrapa.br',
        registration_number=f'MAT-{username}', profile_role='REQUESTER',
    )


def _viagem(perfil, valor_beneficiario=None, atividade=None):
    destino = Destination.objects.create(city='Salvador', state='BA')
    saida = date.today() + timedelta(days=20)
    viagem = TravelRequest.objects.create(
        requester=perfil,
        employee_type='EMPLOYEE',
        cost_type='EMBRAPA_COST',
        origin_city='Cruz das Almas',
        origin_state='BA',
        destination=destino,
        departure_date=saida,
        return_date=saida + timedelta(days=2),
        objective='Teste de cálculo',
        research_activity=atividade,
    )
    if valor_beneficiario is not None:
        from apps.travel_requests.models import TravelBeneficiary
        TravelBeneficiary.objects.create(
            travel_request=viagem, full_name='Viajante Teste',
            start_date=saida, end_date=saida + timedelta(days=2),
            city='Salvador/BA',
            daily_quantity=Decimal('2.5'), daily_rate=Decimal('380.00'),
            displacement_additional=Decimal('95.00'),
        )
    return viagem


class TestCalculoDiarias(TestCase):
    def test_meia_no_retorno(self):
        """01 a 03 = dois dias cheios + meia no retorno."""
        qtd = quantidade_diarias(date(2026, 8, 1), date(2026, 8, 3))
        assert qtd == Decimal('2.5')

    def test_sem_pernoite(self):
        qtd = quantidade_diarias(date(2026, 8, 1), date(2026, 8, 1))
        assert qtd == Decimal('0.5')

    def test_hospedagem_da_uniao_pela_metade(self):
        # 2 noites = 3 dias de afastamento, todos pela metade.
        qtd = quantidade_diarias(
            date(2026, 8, 1), date(2026, 8, 3), hospedagem_pela_uniao=True,
        )
        assert qtd == Decimal('1.5')

    def test_classes_de_localidade(self):
        assert classe_localidade('Brasília', 'DF') == 'ESPECIAL'
        assert classe_localidade('São Paulo/SP') == 'ESPECIAL'
        assert classe_localidade('Salvador', 'BA') == 'CAPITAL'
        assert classe_localidade('Feira de Santana', 'BA') == 'INTERIOR'

    def test_valores_do_decreto_grupo_d(self):
        pedido = calcular_pedido(
            saida=date(2026, 8, 1), retorno=date(2026, 8, 3),
            cidade='Salvador', uf='BA', localidades=1,
        )
        assert pedido['valor_diaria'] == Decimal('380.00')
        assert pedido['total_diarias'] == Decimal('950.00')  # 2,5 × 380
        assert pedido['adicional_deslocamento'] == Decimal('95.00')
        assert pedido['adiantamento'] == Decimal('1045.00')

    def test_adicional_nao_incide_com_transporte_oficial(self):
        assert adicional_deslocamento(2, transporte_oficial=True) == Decimal('0.00')
        assert adicional_deslocamento(2) == Decimal('190.00')

    def test_brasilia_e_interior(self):
        brasilia = calcular_pedido(
            saida=date(2026, 9, 1), retorno=date(2026, 9, 1),
            cidade='Brasília', uf='DF',
        )
        assert brasilia['valor_diaria'] == Decimal('425.00')
        assert brasilia['quantidade_diarias'] == Decimal('0.5')
        interior = calcular_pedido(
            saida=date(2026, 9, 1), retorno=date(2026, 9, 2),
            cidade='Cruz das Almas', uf='BA', localidades=1, outros='50.00',
        )
        assert interior['valor_diaria'] == Decimal('335.00')
        assert interior['adiantamento'] == interior['total_diarias'] + Decimal('95.00') + Decimal('50.00')


class TestDiasUteis(TestCase):
    def test_sexta_mais_cinco_uteis(self):
        # 11/12/2026 é sexta. +5 úteis = 18/12/2026.
        assert somar_dias_uteis(date(2026, 12, 11), 5, feriados_nacionais(2026)) == date(2026, 12, 18)

    def test_atravessa_natal(self):
        # 24/12/2026 quinta. 25/12 feriado. +5 úteis = 02/01/2027
        # (28, 29, 30, 31 e 02; 01/01 é feriado).
        feriados = feriados_nacionais(2026) | feriados_nacionais(2027)
        assert somar_dias_uteis(date(2026, 12, 24), 5, feriados) == date(2027, 1, 4)
        # Recalcula: 25 feriado, 26 sáb, 27 dom, 28 seg (1), 29 ter (2),
        # 30 qua (3), 31 qui (4), 01 sex feriado, 02 sáb, 03 dom, 04 seg (5).
        # Corrigido para 04/01. O comentário acima errou o fim de semana.

    def test_prazo_padrao_da_pcv(self):
        prazo = prazo_prestacao_contas(date(2026, 12, 11))
        assert prazo == date(2026, 12, 18)


class TestOrcamento(TestCase):
    def setUp(self):
        self.perfil = _perfil('orc')
        self.atividade = ResearchActivity.objects.create(
            code='PA-TESTE', description='Atividade teste', balance=Decimal('1000.00'),
        )
        self.linha = BudgetLine.objects.create(
            code='LINHA-TESTE', name='Linha teste', activity=self.atividade,
            action_plan='PA-TESTE', cost_center='CC-01', funding_source='1000000000',
            executing_unit='CNPMF', fiscal_year=2026,
            authorized_amount=Decimal('1000.00'),
        )

    def test_reserva_consumo_e_liberacao(self):
        viagem = _viagem(self.perfil, valor_beneficiario=True, atividade=self.atividade)
        # 2,5 × 380 + 95 = 1045, maior que 1000: deve recusar.
        with pytest.raises(OrcamentoInsuficiente):
            reservar(viagem, self.perfil)

        self.linha.authorized_amount = Decimal('5000.00')
        self.linha.save()
        self.atividade.balance = Decimal('5000.00')
        self.atividade.save()

        reservar(viagem, self.perfil)
        self.linha.refresh_from_db()
        self.atividade.refresh_from_db()
        assert self.linha.amount_reserved == Decimal('1045.00')
        assert self.linha.available == Decimal('3955.00')
        assert self.atividade.balance == Decimal('3955.00')
        assert self.linha.em_alerta is False

        consumir(viagem, self.perfil)
        self.linha.refresh_from_db()
        assert self.linha.amount_reserved == Decimal('0.00')
        assert self.linha.amount_consumed == Decimal('1045.00')
        assert self.linha.available == Decimal('3955.00')

    def test_cancelar_devolve_a_reserva(self):
        self.linha.authorized_amount = Decimal('5000.00')
        self.linha.save()
        viagem = _viagem(self.perfil, valor_beneficiario=True, atividade=self.atividade)
        reservar(viagem, self.perfil)
        liberar(viagem, self.perfil, 'Cancelada pelo solicitante')
        self.linha.refresh_from_db()
        assert self.linha.amount_reserved == Decimal('0.00')
        assert self.linha.available == Decimal('5000.00')

    def test_planilha_anual_abre(self):
        _viagem(self.perfil, valor_beneficiario=True, atividade=self.atividade)
        conteudo = planilha_anual(date.today().year)
        assert conteudo[:2] == b'PK'  # XLSX é um zip


class TestFluxoECnh(TestCase):
    def test_cancelada_pelo_solicitante(self):
        perfil = _perfil('can')
        viagem = _viagem(perfil)
        viagem.cancel_by_requester()
        assert viagem.status == TravelRequest.StatusChoices.CANCELLED_REQUESTER
        assert viagem.get_status_display() == 'Cancelada pelo solicitante'

    def test_fluxo_abre_na_chefia(self):
        garantir_fluxo_padrao()
        perfil = _perfil('fluxo')
        chefe_user = User.objects.create_user('chefe-fluxo', password='senha12345')
        chefe = UserProfile.objects.create(
            user=chefe_user, full_name='Chefe', email='chefe-fluxo@embrapa.br',
            registration_number='MAT-chefe-fluxo', profile_role='SUPERVISOR',
        )
        perfil.supervisor = chefe
        perfil.save()
        viagem = _viagem(perfil)
        iniciar_fluxo(viagem)
        etapa = viagem.approval_decisions.get(decision='PENDING')
        assert etapa.step_code == 'CHEFIA'
        assert etapa.required_role == 'SUPERVISOR'

    def test_cnh_vencida_bloqueia_alocacao(self):
        perfil = _perfil('frota')
        viagem = _viagem(perfil)
        veiculo = Vehicle.objects.create(plate='TST1A23', model='Gol')
        motorista = Driver.objects.create(
            name='Motorista vencido', cnh_number='999',
            cnh_expiry=date.today() - timedelta(days=1),
        )
        with pytest.raises(ValidationError):
            VehicleAssignment.objects.create(
                travel_request=viagem, vehicle=veiculo, driver=motorista,
            )
