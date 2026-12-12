"""Documentos, fases, cotas e impostos do SDP (mapeamento de 11/12/2026)."""
from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import User
from django.test import TestCase

from apps.travel_requests.models import Destination, TravelRequest
from apps.travel_requests.sdp_models import (
    CreditLetter, CreditRequest, Invoice, QuotaType, SavedReport, TaxParameter,
    TravelAgency, UnitQuota,
)
from apps.travel_requests.sdp_servico import (
    calcular_retencoes, confirmar_cota, executar_relatorio, mudar_fase_sv,
    preencher_carta, proximo_numero, retornar_fase_anterior,
)
from apps.users.models import UserProfile


def _perfil(username='sdp'):
    user = User.objects.create_user(username=username, password='senha12345')
    return UserProfile.objects.create(
        user=user, full_name='Usuário SDP', email=f'{username}@embrapa.br',
        registration_number=f'MAT-{username}',
    )


def _viagem(perfil):
    destino = Destination.objects.create(city='Salvador', state='BA')
    saida = date.today() + timedelta(days=20)
    return TravelRequest.objects.create(
        requester=perfil, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
        origin_city='Cruz das Almas', origin_state='BA', destination=destino,
        departure_date=saida, return_date=saida + timedelta(days=2),
        objective='Teste SDP',
    )


class TestNumeracaoEFases(TestCase):
    def test_numero_por_unidade_e_tipo(self):
        primeiro = proximo_numero('SV', 'CNPMF', 2026)
        segundo = proximo_numero('SV', 'CNPMF', 2026)
        outro = proximo_numero('AV', 'CNPMF', 2026)
        assert primeiro == 'CNPMF-000001/2026'
        assert segundo == 'CNPMF-000002/2026'
        assert outro == 'CNPMF-000001/2026'

    def test_reedicao_e_retorno(self):
        perfil = _perfil('fase')
        viagem = _viagem(perfil)
        mudar_fase_sv(viagem, 'AWAITING_QUOTA', perfil)
        mudar_fase_sv(viagem, 'AWAITING_DIRECTOR', perfil, 'Cota ok')
        with pytest.raises(ValueError):
            mudar_fase_sv(viagem, 'CLOSED', perfil)
        mudar_fase_sv(viagem, 'REEDITING', perfil, 'Corrigir roteiro')
        retornar_fase_anterior(viagem, perfil)
        assert viagem.sdp_phase == 'AWAITING_DIRECTOR'

    def test_complementacao_aponta_para_a_sv_original(self):
        perfil = _perfil('comp')
        original = _viagem(perfil)
        original.sdp_number = proximo_numero('SV')
        original.save()
        complemento = _viagem(perfil)
        complemento.complement_of = original
        complemento.sdp_phase = 'EDITING'
        complemento.save()
        assert original.complements.get().id == complemento.id


class TestCotasEImpostos(TestCase):
    def test_saldo_e_bloqueio(self):
        perfil = _perfil('cota')
        tipo = QuotaType.objects.create(code='EMERGENCIA', name='Cota Emergência')
        cota = UnitQuota.objects.create(
            quota_type=tipo, fiscal_year=2026, initial_amount=Decimal('1000.00'),
            reallocated=Decimal('100.00'), supplemented=Decimal('50.00'),
        )
        assert cota.balance == Decimal('1150.00')
        viagem = _viagem(perfil)
        confirmar_cota(
            viagem, cota, Decimal('200.00'), perfil,
            source_request='0100000000', source_confirmation='0100000000',
        )
        cota.refresh_from_db()
        assert cota.blocked == Decimal('200.00')
        assert cota.balance == Decimal('950.00')
        assert viagem.sdp_phase == 'AWAITING_DIRECTOR'
        with pytest.raises(ValueError):
            confirmar_cota(viagem, cota, Decimal('9999.00'), perfil)

    def test_retencoes_parametrizadas(self):
        TaxParameter.objects.create(code='IRRF', name='IRRF', rate=Decimal('1.500'))
        TaxParameter.objects.create(code='INSS', name='INSS', rate=Decimal('11.000'))
        TaxParameter.objects.create(code='ISS', name='ISS', rate=Decimal('5.000'))
        ret = calcular_retencoes(Decimal('1000.00'))
        assert ret['irrf'] == Decimal('15.00')
        assert 'inss' not in ret
        assert 'iss' not in ret
        assert ret['net'] == Decimal('1000.00')
        agencia = TravelAgency.objects.create(name='IDEIAS TURISMO LTDA')
        fatura = Invoice.objects.create(agency=agencia, gross_amount=Decimal('1000.00'))
        pedido = CreditRequest.objects.create(invoice=fatura, amount=Decimal('1000.00'), number='CNPMF-000001/2026')
        carta = CreditLetter.objects.create(
            credit_request=pedido, gross_amount=Decimal('1000.00'), number='CNPMF-000002/2026',
            inss=Decimal('110.00'), iss=Decimal('50.00'),
        )
        preencher_carta(carta)
        assert carta.irrf == Decimal('15.00')
        assert carta.inss == Decimal('0')
        assert carta.iss == Decimal('0')
        assert carta.net_amount == Decimal('1000.00')

    def test_relatorio_salvo_de_diarias(self):
        perfil = _perfil('rel')
        viagem = _viagem(perfil)
        from apps.travel_requests.models import TravelBeneficiary
        viagem.status = 'APPROVED'
        viagem.save()
        TravelBeneficiary.objects.create(
            travel_request=viagem, full_name='Ana Exemplo',
            start_date=viagem.departure_date, end_date=viagem.return_date,
            daily_quantity=Decimal('2.5'), daily_rate=Decimal('160.00'),
        )
        salvo = SavedReport.objects.create(
            name='Nr diárias por empregado', context='SV',
            definition={'metrica': 'diarias_por_empregado'}, is_example=True,
        )
        linhas = executar_relatorio(salvo)
        assert linhas[0]['favorecido'] == 'Ana Exemplo'
        assert Decimal(linhas[0]['diarias']) == Decimal('2.5')
