"""Avisos por e-mail: evento, prazo, idempotência e modelo desligado."""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase

from apps.notifications.models import AvisoEmail, EnvioEmail
from apps.notifications.servico import disparar, processar_prazos, subtrair_dias_uteis
from apps.travel_requests.models import Destination, TravelRequest
from apps.travel_requests.sdp_models import TransportRequest
from apps.users.models import UserProfile
from core.prazos import prazo_prestacao_contas, somar_dias_uteis


def _perfil(username='aviso'):
    user = User.objects.create_user(username=username, password='senha12345')
    return UserProfile.objects.create(
        user=user, full_name='Ana Viajante', email=f'{username}@embrapa.br',
        registration_number=f'MAT-{username}',
    )


def _viagem(perfil, retorno):
    destino = Destination.objects.create(city='Ilhéus', state='BA')
    return TravelRequest.objects.create(
        requester=perfil, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
        origin_city='Cruz das Almas', origin_state='BA', destination=destino,
        departure_date=retorno - timedelta(days=2), return_date=retorno,
        objective='Viagem do aviso', status='APPROVED', is_example=True,
    )


class TestAvisos(TestCase):
    def test_evento_confirma_bilhete(self):
        perfil = _perfil()
        viagem = _viagem(perfil, date.today() + timedelta(days=20))
        AvisoEmail.objects.create(
            code='bilhete_confirmado', name='Bilhete', trigger='EVENTO', event='bilhete_confirmado',
            subject='[SAGU] Bilhete {numero_viagem}', body='Olá {nome}, destino {destino}.',
            to_requester=True,
        )
        TransportRequest.objects.create(
            travel_request=viagem, number='CNPMF-000777/2026',
            ticket_status='CONFIRMED', status='TICKET_CONFIRMED',
            origin_airport='SSA', destination_airport='IOS', estimated_value=Decimal('500.00'),
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(viagem.request_number, mail.outbox[0].subject)
        self.assertEqual(mail.outbox[0].to, ['aviso@embrapa.br'])
        self.assertIn('Ilhéus', mail.outbox[0].body)

    def test_aviso_desligado_nao_envia(self):
        perfil = _perfil('aviso2')
        viagem = _viagem(perfil, date.today() + timedelta(days=20))
        AvisoEmail.objects.create(
            code='bilhete_confirmado', name='Bilhete', trigger='EVENTO', event='bilhete_confirmado',
            subject='[SAGU] Bilhete {numero_viagem}', body='Olá {nome}.',
            to_requester=True, active=False,
        )
        TransportRequest.objects.create(
            travel_request=viagem, number='CNPMF-000778/2026',
            ticket_status='CONFIRMED', status='TICKET_CONFIRMED',
        )
        disparar('bilhete_confirmado', viagem, marcador='manual')
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(EnvioEmail.objects.count(), 0)

    def test_lembrete_de_prazo_e_idempotente(self):
        perfil = _perfil('aviso3')
        hoje = date(2026, 6, 8)
        prazo = somar_dias_uteis(hoje, 2)
        retorno = subtrair_dias_uteis(prazo, 5)
        self.assertEqual(prazo_prestacao_contas(retorno), prazo)
        _viagem(perfil, retorno)
        AvisoEmail.objects.create(
            code='pcv_lembrete', name='Lembrete', trigger='PRAZO', event='pcv_lembrete',
            subject='[SAGU] PCV {numero_viagem} até {prazo_pcv}', body='Prazo {prazo_pcv}.',
            to_requester=True, business_days=2,
        )
        self.assertEqual(processar_prazos(hoje), 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(processar_prazos(hoje), 0)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(EnvioEmail.objects.count(), 1)
