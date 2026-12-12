"""Grupo de viagem, requisição única de veículo e conferência de saldo.

Todos os nomes, CPFs e valores são fictícios.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.fleet.models import Driver, Vehicle, VehicleAssignment, VehicleRequisition
from apps.notifications.models import AvisoEmail, EnvioEmail
from apps.travel_requests.grupo_servico import definir_modo_saldo
from apps.travel_requests.models import (
    BudgetLine, Destination, FlightTicket, GrupoViagem, ResearchActivity,
    TravelAdvance, TravelBeneficiary, TravelRequest,
)
from apps.users.models import UserProfile


def _pessoa(username, papel='REQUESTER', nome='Solicitante Exemplo'):
    user = User.objects.create_user(username, password='senha12345')
    return UserProfile.objects.create(
        user=user, full_name=nome, email=f'{username}@exemplo.test',
        registration_number=f'MAT-{username}', profile_role=papel,
        employee_type='EMPLOYEE',
    )


def _cliente(perfil):
    # Não passa pelo login: a suíte inteira estoura o limite de 30 anônimos/minuto.
    cliente = APIClient()
    cliente.force_authenticate(user=perfil.user)
    return cliente


def _periodo(offset=80):
    saida = date.today() + timedelta(days=offset)
    while saida.weekday() != 1:
        saida += timedelta(days=1)
    return saida, saida + timedelta(days=2)


def _atividade(codigo='PA-GRUPO', saldo='10000.00'):
    atividade = ResearchActivity.objects.create(
        code=codigo, description='Atividade fictícia do grupo', balance=Decimal(saldo),
        responsible='Solicitante Exemplo', is_example=True,
    )
    BudgetLine.objects.create(
        code=f'LINHA-{codigo}', name='Linha fictícia', activity=atividade,
        funding_source='1000000000', authorized_amount=Decimal(saldo),
        fiscal_year=2026, is_example=True,
    )
    return atividade


def _viajante(nome, cpf, atividade=None, **extra):
    dados = {
        'full_name': nome, 'cpf': cpf, 'email': 'pessoa@exemplo.test',
        'daily_quantity': '2.5', 'daily_rate': '100.00',
        'advances': [{'nature': 'URBAN_TRANSPORT', 'value': '50.00'}],
        'estimated_ticket': '0',
    }
    if atividade is not None:
        dados['research_activity'] = str(atividade.id)
    dados.update(extra)
    return dados


def _corpo(saida, volta, viajantes, **extra):
    dados = {
        'origin_city': 'Cruz das Almas', 'origin_state': 'BA',
        'destination_city': 'Itabuna', 'destination_state': 'BA',
        'itinerary': 'Cruz das Almas — Itabuna',
        'departure_date': saida.isoformat(), 'return_date': volta.isoformat(),
        'departure_time': '08:00', 'return_time': '18:00',
        'trip_type': 'EMBRAPA_NO_SLT', 'transport_means': 'ROAD',
        'objective': 'Viagem fictícia de teste', 'is_example': True,
        'viajantes': viajantes,
    }
    dados.update(extra)
    return dados


class TestGrupoViagem(TestCase):
    def setUp(self):
        self.autor = _pessoa('autor', nome='André Lima Exemplo')
        self.sil = _pessoa('logistica', papel='SIL', nome='Logística Exemplo')
        self.cliente = _cliente(self.autor)
        self.cliente_sil = _cliente(self.sil)
        self.atividade = _atividade()
        self.saida, self.volta = _periodo()

    def _criar(self, viajantes=None, **extra):
        pessoas = viajantes or [
            _viajante('André Lima Exemplo', '900.000.001-75', self.atividade, conduz=True),
            _viajante('Helena Costa Exemplo', '900.000.002-56', self.atividade),
        ]
        return self.cliente.post(
            '/api/v1/grupos/', _corpo(self.saida, self.volta, pessoas, **extra), format='json',
        )

    def test_cria_grupo_com_uma_requisicao_e_dados_individuais(self):
        resposta = self._criar(viajantes=[
            _viajante(
                'André Lima Exemplo', '900.000.001-75', self.atividade, conduz=True,
                sdp_number='CNPMF-000111/2026',
            ),
            _viajante(
                'Helena Costa Exemplo', '900.000.002-56', self.atividade,
                sdp_number='CNPMF-000222/2026', payment_order='2026OB000111',
                estimated_ticket='80.00',
            ),
        ])
        self.assertEqual(resposta.status_code, 201, resposta.content)
        corpo = resposta.json()
        self.assertTrue(corpo['numero'].startswith('GV-'))
        self.assertEqual(len(corpo['viajantes']), 2)
        numeros = {v['sdp_number'] for v in corpo['viajantes']}
        self.assertEqual(numeros, {'CNPMF-000111/2026', 'CNPMF-000222/2026'})
        self.assertEqual(GrupoViagem.objects.count(), 1)
        self.assertEqual(TravelRequest.objects.count(), 2)
        self.assertEqual(VehicleRequisition.objects.filter(grupo__isnull=False).count(), 1)
        req = VehicleRequisition.objects.get(grupo__isnull=False)
        self.assertEqual(req.seats_needed, 2)
        self.assertIn('André Lima Exemplo (condutor)', req.passengers)
        self.assertIn('Helena Costa Exemplo', req.passengers)
        self.assertEqual(req.conductor_name, 'André Lima Exemplo')
        self.assertFalse(req.needs_driver)
        colega = TravelRequest.objects.get(sdp_number='CNPMF-000222/2026')
        self.assertEqual(colega.payment_order, '2026OB000111')
        self.assertEqual(colega.tickets.count(), 1)
        self.assertEqual(colega.advances.count(), 1)
        self.assertEqual(corpo['conferencia']['viajantes'][0]['diarias'], '250.00')

    def test_periodo_proprio_gera_aviso_e_nao_bloqueia(self):
        volta_cedo = (self.volta - timedelta(days=1)).isoformat()
        resposta = self._criar(viajantes=[
            _viajante('André Lima Exemplo', '900.000.001-75', self.atividade, conduz=True),
            _viajante(
                'Helena Costa Exemplo', '900.000.002-56', self.atividade, return_date=volta_cedo,
            ),
        ])
        self.assertEqual(resposta.status_code, 201, resposta.content)
        corpo = resposta.json()
        self.assertTrue(any('período próprio' in a for a in corpo['avisos']))
        divergente = [v for v in corpo['viajantes'] if v['periodo_divergente']]
        self.assertEqual(len(divergente), 1)
        self.assertEqual(divergente[0]['retorno'], volta_cedo)

    def test_mesma_pessoa_em_periodos_sobrepostos_alerta(self):
        primeiro = self._criar()
        self.assertEqual(primeiro.status_code, 201, primeiro.content)
        repetido = self._criar(viajantes=[
            _viajante('Paula Nunes Exemplo', '900.000.012-28', self.atividade, conduz=True),
            _viajante('Helena Costa Exemplo', '900.000.002-56', self.atividade),
        ])
        self.assertEqual(repetido.status_code, 400, repetido.content)
        self.assertTrue(repetido.json()['alerta'])
        self.assertIn('dois grupos', repetido.json()['error'])

    def test_periodos_sem_sobreposicao_permite(self):
        self.assertEqual(self._criar().status_code, 201)
        longe = _periodo(160)
        resposta = self.cliente.post('/api/v1/grupos/', _corpo(longe[0], longe[1], [
            _viajante('André Lima Exemplo', '900.000.001-75', self.atividade, conduz=True),
            _viajante('Helena Costa Exemplo', '900.000.002-56', self.atividade),
        ]), format='json')
        self.assertEqual(resposta.status_code, 201, resposta.content)
        self.assertEqual(GrupoViagem.objects.count(), 2)

    def test_vincular_preserva_sdp_ob_e_avisa_periodo(self):
        destino = Destination.objects.create(city='Valença', state='BA')
        def solta(sdp, ob, volta):
            viagem = TravelRequest.objects.create(
                requester=self.autor, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
                origin_city='Cruz das Almas', origin_state='BA', destination=destino,
                departure_date=self.saida, return_date=volta,
                objective='Solicitação fictícia já aberta', itinerary='roteiro antigo',
                sdp_number=sdp, payment_order=ob, is_example=True,
                research_activity=self.atividade,
            )
            TravelBeneficiary.objects.create(
                travel_request=viagem, full_name=f'Pessoa {sdp}',
                cpf='900.000.014-90' if sdp.endswith('301/2026') else '900.000.015-70',
                start_date=self.saida, end_date=volta, daily_quantity=1, daily_rate=80,
            )
            TravelAdvance.objects.create(
                travel_request=viagem, nature='LODGING', value=Decimal('30.00'),
            )
            return viagem
        uma = solta('CNPMF-000301/2026', '2026OB000301', self.volta)
        outra = solta('CNPMF-000302/2026', '2026OB000302', self.volta - timedelta(days=1))
        resposta = self.cliente.post('/api/v1/grupos/', _corpo(self.saida, self.volta, [
            {'solicitacao': str(uma.id)},
            {'solicitacao': str(outra.id), 'conduz': True},
        ]), format='json')
        self.assertEqual(resposta.status_code, 201, resposta.content)
        uma.refresh_from_db()
        outra.refresh_from_db()
        self.assertEqual(uma.sdp_number, 'CNPMF-000301/2026')
        self.assertEqual(uma.payment_order, '2026OB000301')
        self.assertEqual(outra.payment_order, '2026OB000302')
        self.assertEqual(uma.itinerary, 'Cruz das Almas — Itabuna')
        self.assertEqual(uma.advances.count(), 1)
        self.assertEqual(uma.departure_date, self.saida)
        self.assertTrue(resposta.json()['avisos'])

    def test_logistica_recusa_capacidade_e_conflito_e_aceita_quando_cabe(self):
        criado = self._criar().json()
        pequeno = Vehicle.objects.create(plate='EXA0A00', model='Carro pequeno', seats=1, is_example=True)
        grande = Vehicle.objects.create(plate='EXB1B11', model='Carro grande', seats=5, is_example=True)
        apertado = self.cliente_sil.post(
            f"/api/v1/grupos/{criado['id']}/alocar/",
            {'vehicle': str(pequeno.id)}, format='json',
        )
        self.assertEqual(apertado.status_code, 400, apertado.content)
        self.assertIn('lugares', apertado.json()['error'])

        outra = TravelRequest.objects.create(
            requester=self.autor, employee_type='EMPLOYEE', cost_type='NO_ONUS',
            origin_city='Cruz das Almas', destination=Destination.objects.create(city='Mutuípe', state='BA'),
            departure_date=self.saida, return_date=self.volta, objective='Outra viagem fictícia',
            is_example=True,
        )
        VehicleAssignment.objects.create(travel_request=outra, vehicle=grande)
        conflito = self.cliente_sil.post(
            f"/api/v1/grupos/{criado['id']}/alocar/",
            {'vehicle': str(grande.id)}, format='json',
        )
        self.assertEqual(conflito.status_code, 400, conflito.content)
        self.assertIn('já alocado', conflito.json()['error'])

        livre = Vehicle.objects.create(plate='EXC2C22', model='Carro livre', seats=4, is_example=True)
        ok = self.cliente_sil.post(
            f"/api/v1/grupos/{criado['id']}/alocar/",
            {'vehicle': str(livre.id)}, format='json',
        )
        self.assertEqual(ok.status_code, 200, ok.content)
        self.assertEqual(ok.json()['requisicao']['status'], 'RESERVED')
        self.assertEqual(VehicleRequisition.objects.filter(grupo_id=criado['id']).count(), 1)
        self.assertEqual(
            VehicleAssignment.objects.filter(travel_request__grupo_membro__grupo_id=criado['id']).count(),
            1,
        )

    def test_painel_lista_grupo_pendente(self):
        self._criar()
        painel = self.cliente_sil.get('/api/v1/grupos/pendentes/')
        self.assertEqual(painel.status_code, 200, painel.content)
        self.assertEqual(len(painel.json()), 1)
        self.assertEqual(painel.json()[0]['requisicao']['lugares'], 2)

    def test_email_fica_desligado_sem_smtp_e_avisa_saida_quando_configurado(self):
        with override_settings(EMAIL_HOST=''):
            resposta = self._criar()
            self.assertEqual(resposta.status_code, 201, resposta.content)
            self.assertEqual(len(mail.outbox), 0)
            self.assertEqual(EnvioEmail.objects.count(), 0)
        grupo_id = resposta.json()['id']
        membro = resposta.json()['viajantes'][1]['id']
        with override_settings(EMAIL_HOST='smtp.exemplo.test'):
            saida = self.cliente.post(
                f'/api/v1/grupos/{grupo_id}/retirar/', {'membro': membro}, format='json',
            )
            self.assertEqual(saida.status_code, 200, saida.content)
            self.assertEqual(len(mail.outbox), 1)
            self.assertIn('saiu do grupo', mail.outbox[0].body)
            self.assertEqual(mail.outbox[0].to, ['logistica@exemplo.test'])
            aviso = AvisoEmail.objects.get(code='grupo_logistica')
            aviso.active = False
            aviso.save(update_fields=['active', 'updated_at'])
            novo = self.cliente.post(f'/api/v1/grupos/{grupo_id}/viajantes/', {
                'full_name': 'Igor Ramos Exemplo', 'cpf': '900.000.013-09',
                'daily_quantity': '1', 'daily_rate': '100.00',
                'research_activity': str(self.atividade.id),
            }, format='json')
            self.assertEqual(novo.status_code, 201, novo.content)
            self.assertEqual(len(mail.outbox), 1)

    def test_saldo_bloqueia_ou_so_alerta(self):
        curta = _atividade('PA-CURTA', '100.00')
        criado = self._criar(viajantes=[
            _viajante('André Lima Exemplo', '900.000.001-75', curta, conduz=True, daily_rate='200.00'),
            _viajante('Helena Costa Exemplo', '900.000.002-56', curta, daily_rate='200.00'),
        ])
        self.assertEqual(criado.status_code, 201, criado.content)
        quadro = criado.json()['conferencia']
        self.assertTrue(quadro['insuficiente'])
        self.assertEqual(quadro['modo'], 'bloquear')
        self.assertGreater(Decimal(quadro['custo_total']), Decimal('100'))
        viagem_id = criado.json()['viajantes'][0]['solicitacao']
        bloqueio = self.cliente.post(f'/api/v1/travel-requests/{viagem_id}/submit/')
        self.assertEqual(bloqueio.status_code, 400, bloqueio.content)
        self.assertIn('Falta saldo', bloqueio.json()['error'])
        self.assertEqual(TravelRequest.objects.get(pk=viagem_id).status, 'DRAFT')

        definir_modo_saldo('alertar')
        aviso = self.cliente.post(f'/api/v1/travel-requests/{viagem_id}/submit/')
        self.assertEqual(aviso.status_code, 200, aviso.content)
        self.assertTrue(aviso.json()['alerta_saldo'])
        self.assertEqual(TravelRequest.objects.get(pk=viagem_id).status, 'SUBMITTED')

    def test_periodo_que_nao_cruza_o_grupo_e_recusado(self):
        resposta = self._criar(viajantes=[
            _viajante('André Lima Exemplo', '900.000.001-75', self.atividade, conduz=True),
            _viajante(
                'Helena Costa Exemplo', '900.000.002-56', self.atividade,
                departure_date=(self.volta + timedelta(days=10)).isoformat(),
                return_date=(self.volta + timedelta(days=12)).isoformat(),
            ),
        ])
        self.assertEqual(resposta.status_code, 400, resposta.content)
        self.assertIn('não cruzam', resposta.json()['error'])
