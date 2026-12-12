"""Gestos de tela que fecham o checklist do SDP: cópia, SIRH e tributos."""
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient

from apps.travel_requests.models import Destination, TravelBeneficiary, TravelRequest
from apps.travel_requests.sdp_models import TaxParameter, TransportRequest
from apps.users.models import Favorecido, UserProfile
from datetime import date, timedelta


def _perfil():
    user = User.objects.create_user(username='gesto', password='senha12345')
    return UserProfile.objects.create(
        user=user, full_name='Gestor Teste', email='gesto@embrapa.br',
        registration_number='MAT-GESTO', profile_role='ADMIN',
    )


class TestGestos(TestCase):
    def setUp(self):
        self.perfil = _perfil()
        self.client = APIClient()
        self.client.force_authenticate(user=self.perfil.user)
        destino = Destination.objects.create(city='Salvador', state='BA')
        saida = date.today() + timedelta(days=20)
        self.viagem = TravelRequest.objects.create(
            requester=self.perfil, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
            origin_city='Cruz das Almas', origin_state='BA', destination=destino,
            departure_date=saida, return_date=saida + timedelta(days=2),
            objective='Viagem original', status='APPROVED',
        )
        TravelBeneficiary.objects.create(
            travel_request=self.viagem, full_name='Maria Colaboradora',
            beneficiary_type='COLLABORATOR', rate_category='I',
            start_date=saida, end_date=saida + timedelta(days=2),
            daily_quantity=Decimal('2.5'), daily_rate=Decimal('160.00'),
        )

    def test_copiar_e_complementar(self):
        copia = self.client.post(f'/api/v1/travel-requests/{self.viagem.id}/copiar/')
        self.assertEqual(copia.status_code, 201)
        nova = TravelRequest.objects.get(pk=copia.data['id'])
        self.assertNotEqual(nova.request_number, self.viagem.request_number)
        self.assertEqual(nova.status, 'DRAFT')
        self.assertEqual(nova.beneficiaries.count(), 1)
        comp = self.client.post(f'/api/v1/travel-requests/{self.viagem.id}/complementar/')
        self.assertEqual(comp.status_code, 201)
        self.assertEqual(
            TravelRequest.objects.get(pk=comp.data['id']).complement_of_id,
            self.viagem.id,
        )

    def test_desfazer_bilhete_e_tributos_e_sirh(self):
        rt = TransportRequest.objects.create(
            travel_request=self.viagem, number='CNPMF-000099/2026',
            ticket_status='CONFIRMED', status='TICKET_CONFIRMED',
        )
        resp = self.client.post(f'/api/v1/requisicoes-transporte/{rt.id}/desfazer-confirmacao/')
        self.assertEqual(resp.status_code, 200)
        rt.refresh_from_db()
        self.assertEqual(rt.ticket_status, 'REGISTERED')
        TaxParameter.objects.create(code='IRRF', name='IRRF', rate=Decimal('1.500'))
        trib = self.client.get('/api/v1/relatorios/tributos/')
        self.assertEqual(trib.status_code, 200)
        self.assertEqual(trib.data['aliquotas'], [])
        self.assertFalse(trib.data['retencao'])
        self.assertEqual(trib.data['linhas'][0]['colaborador'], 'Maria Colaboradora')
        self.assertEqual(trib.data['linhas'][0]['tributos'], {})
        sirh = self.client.post('/api/v1/integracoes/sirh/importar/', {}, format='json')
        self.assertEqual(sirh.status_code, 200)
        self.assertGreater(sirh.data['recebidos'], 0)
        self.assertTrue(Favorecido.objects.filter(registration_number='CNPMF-001').exists())
