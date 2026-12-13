"""Payload da tela Nova SV, mapeamento de objetivos e o número colado do SDP."""
import base64
import json
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.travel_requests.models import (
    ApprovalDecision, BudgetLine, Destination, FlightTicket, ResearchActivity,
    TravelAdvance, TravelBeneficiary, TravelRequest,
)
from apps.travel_requests.sdp_models import TravelObjective
from apps.travel_requests.fila_sdp import definir_modo
from apps.travel_requests.sdp_preenchimento import (
    AVISO_OBJETIVO, OBJETIVOS_SDP, PREFIXO, formatar_quantidade, mapear_objetivo,
    montar_payload_nova_sv, normalizar_numero_sv_sdp, registrar_numero_sv_sdp,
    restaurar_mapa_rotulos, salvar_mapa_rotulos, texto_area_transferencia,
)
from apps.users.models import UserProfile


class TestMapeamentoObjetivo(SimpleTestCase):
    def test_casa_pelo_texto_livre_sem_inventar_nome(self):
        casos = {
            'Participação em congresso de fruticultura': 'Congresso',
            'Curso de capacitação em Lisboa': 'Curso/treinamento/palestra',
            'Dia de campo no Recôncavo': 'Dia-de-campo',
            'Conferência': 'Conferência',
            'consultoria e assessoria ao grupo': 'Consultoria/assessoria',
            'Participar de concurso interno': 'Concurso',
        }
        for texto, esperado in casos.items():
            nome, aviso = mapear_objetivo(texto, catalogo=OBJETIVOS_SDP)
            assert nome == esperado, texto
            assert aviso == ''

    def test_objetivo_cadastrado_vence_o_texto_livre(self):
        nome, aviso = mapear_objetivo(
            'texto qualquer da descrição',
            nome_cadastrado='Feira',
            catalogo=OBJETIVOS_SDP,
        )
        assert nome == 'Feira'
        assert aviso == ''

    def test_sem_casamento_nao_inventa_opcao(self):
        nome, aviso = mapear_objetivo(
            'Almoço de confraternização da equipe de exemplo',
            catalogo=OBJETIVOS_SDP,
        )
        assert nome == ''
        assert aviso == AVISO_OBJETIVO

    def test_quantidade_em_passos_de_meio(self):
        assert formatar_quantidade(Decimal('2.5')) == '2,5'
        assert formatar_quantidade(Decimal('2')) == '2'
        assert formatar_quantidade(Decimal('2.3')) == '2,5'
        assert formatar_quantidade(Decimal('2.2')) == '2'
        assert formatar_quantidade(Decimal('0.5')) == '0,5'
        assert formatar_quantidade(None) == ''

    def test_numero_no_formato_da_sv(self):
        assert normalizar_numero_sv_sdp('cnpmf-000004/2026') == 'CNPMF-000004/2026'
        assert normalizar_numero_sv_sdp('  ') == ''
        for ruim in ('CNPMF-4/2026', 'CNPMF-000004-2026', '000004/2026', 'CNPMF-000004/26'):
            try:
                normalizar_numero_sv_sdp(ruim)
            except ValueError as exc:
                assert 'UNIDADE-NNNNNN/AAAA' in str(exc)
            else:
                raise AssertionError(ruim)


def _pessoa(username, papel, nome, matricula):
    user = User.objects.create_user(username=username, password='senha12345')
    return UserProfile.objects.create(
        user=user, full_name=nome, email=f'{username}@exemplo.test',
        registration_number=matricula, profile_role=papel, unit='CNPMF',
    )


def _viagem(perfil, **extra):
    destino = extra.pop('destination', None) or Destination.objects.create(city='Salvador', state='BA')
    saida = date(2026, 4, 15)
    dados = dict(
        requester=perfil, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
        origin_city='Cruz das Almas', origin_state='BA', destination=destino,
        departure_date=saida, return_date=saida + timedelta(days=2),
        objective='Participação em congresso de fruticultura',
        itinerary='Cruz das Almas - Salvador',
        observations='Levar amostras fictícias.',
        transport_means='AIR',
        exceptionality_justification='Meia diária no deslocamento.',
    )
    dados.update(extra)
    return TravelRequest.objects.create(**dados)


class TestPayloadNovaSv(TestCase):
    def test_payload_com_dados_ficticios(self):
        dono = _pessoa('marina', 'REQUESTER', 'Marina Costa Exemplo', 'MAT-9001')
        _pessoa('helena', 'DIRECTOR', 'Helena Ordenadora Exemplo', 'MAT-8001')
        paulo = _pessoa('paulo', 'DIRECTOR', 'Paulo Ordenador Exemplo', 'MAT-8002')
        atividade = ResearchActivity.objects.create(
            code='PA-ATIV', description='Atividade fictícia', responsible='Marina Costa Exemplo',
        )
        BudgetLine.objects.create(
            code='BL-EX', name='Linha fictícia', activity=atividade,
            executing_unit='UEXE', action_plan='PA-01', cost_center='CC-77',
            funding_source='0100',
        )
        viagem = _viagem(
            dono, research_activity=atividade,
            retroactive_justification='Data fictícia anterior a hoje.',
        )
        ApprovalDecision.objects.create(
            travel_request=viagem, sequence=4, step_code='ORD', step_name='Ordenador',
            required_role='DIRECTOR', decision='APPROVED', actor=paulo,
            decided_at=timezone.now(),
        )
        TravelBeneficiary.objects.create(
            travel_request=viagem, beneficiary_type='EMPLOYEE',
            full_name='Marina Costa Exemplo', registration_number='MAT-9001',
            cpf='11144477735', city='Salvador/BA',
            start_date=viagem.departure_date, end_date=viagem.return_date,
            daily_quantity=Decimal('2.5'), daily_rate=Decimal('160.00'),
        )
        TravelAdvance.objects.create(
            travel_request=viagem, nature='LODGING', value=Decimal('350.00'),
            justification='Hotel fictício',
        )
        FlightTicket.objects.create(
            travel_request=viagem, origin='SSA', destination='BSB',
            flight_date=viagem.departure_date,
        )
        payload = montar_payload_nova_sv(viagem)
        campos = payload['campos']
        assert campos['tipo_viagem'] == 'Nacional'
        assert campos['tipo_favorecido'] == 'Empregado'
        assert campos['onus'] == 'Ônus da Embrapa'
        assert campos['unidade_gestora'] == 'CNPMF'
        assert campos['matricula'] == 'MAT-9001'
        assert campos['cpf'] == '111.444.777-35'
        assert campos['nome_favorecido'] == 'Marina Costa Exemplo'
        assert campos['objetivo'] == 'Congresso'
        assert campos['descricao'] == 'Participação em congresso de fruticultura'
        assert campos['ordenador'] == 'Paulo Ordenador Exemplo'
        assert campos['unidade_executora'] == 'UEXE'
        assert campos['plano_acao'] == 'PA-01'
        assert campos['centro_custo'] == 'CC-77'
        assert campos['fonte_recurso'] == '0100'
        assert campos['meio_transporte'] == 'Aéreo'
        assert campos['periodo_inicio'] == '2026-04-15'
        assert campos['periodo_fim'] == '2026-04-17'
        assert campos['roteiro'] == 'Cruz das Almas - Salvador'
        assert 'amostras fictícias' in campos['observacoes']
        assert 'Data fictícia anterior a hoje.' in campos['observacoes']
        assert payload['avisos'] == []
        assert payload['diarias'][0]['quantidade'] == '2,5'
        assert payload['diarias'][0]['localidade'] == 'Salvador/BA'
        assert payload['diarias'][0]['justificativa'] == 'Meia diária no deslocamento.'
        assert payload['adiantamentos'][0] == {
            'natureza': 'Hospedagem',
            'justificativa': 'Hotel fictício',
            'valor': '350,00',
        }
        assert payload['trechos'][0]['origem'] == 'SSA'
        assert payload['trechos'][0]['destino'] == 'BSB'
        assert payload['trechos'][0]['data'] == '2026-04-15'
        assert payload['diarias'][0]['valor_base'] == '160,00'
        assert payload['objetivos'] == [{'descricao': 'Congresso'}]
        texto = texto_area_transferencia(payload)
        assert texto.startswith(PREFIXO)
        cru = json.loads(base64.b64decode(texto[len(PREFIXO):]))
        assert cru['campos']['objetivo'] == 'Congresso'

    def test_colaborador_estrangeiro_sem_onus_e_objetivo_cadastravel(self):
        dono = _pessoa('jean', 'REQUESTER', 'Jean Dupont Exemplo', 'MAT-7001')
        fora = Destination.objects.create(city='Lisboa', country='Portugal', is_international=True)
        objetivo = TravelObjective.objects.create(name='Visita técnica de exemplo')
        viagem = _viagem(
            dono, destination=fora, cost_type='NO_ONUS', travel_objective=objetivo,
            objective='Almoço de confraternização da equipe de exemplo',
            transport_means='', needs_flights=True,
        )
        TravelBeneficiary.objects.create(
            travel_request=viagem, beneficiary_type='COLLAB_FOREIGN',
            full_name='Jean Dupont Exemplo', passport='XS1234567', cpf='',
            start_date=viagem.departure_date, end_date=viagem.return_date,
            daily_quantity=Decimal('1.2'), daily_rate=Decimal('200.00'),
        )
        payload = montar_payload_nova_sv(viagem)
        assert payload['campos']['tipo_viagem'] == 'Internacional'
        assert payload['campos']['tipo_favorecido'] == 'Colaborador Estrangeiro'
        assert payload['campos']['onus'] == 'Sem Ônus'
        assert payload['campos']['passaporte'] == 'XS1234567'
        assert payload['campos']['cpf'] == ''
        assert payload['campos']['objetivo'] == 'Visita técnica de exemplo'
        assert payload['campos']['meio_transporte'] == 'Aéreo'
        assert payload['diarias'][0]['quantidade'] == '1'

    def test_objetivo_solto_vira_aviso_na_observacao(self):
        dono = _pessoa('solto', 'REQUESTER', 'Solicitante Exemplo', 'MAT-6001')
        viagem = _viagem(dono, objective='Almoço de confraternização da equipe de exemplo')
        payload = montar_payload_nova_sv(viagem)
        assert payload['campos']['objetivo'] == ''
        assert AVISO_OBJETIVO in payload['avisos']
        assert any('retroativa' in aviso for aviso in payload['avisos'])
        assert AVISO_OBJETIVO in payload['campos']['observacoes']
        assert 'amostras fictícias' in payload['campos']['observacoes']

    def test_rotulo_de_meio_configuravel(self):
        from apps.travel_requests.meios_sdp import definir_rotulos
        dono = _pessoa('meio', 'REQUESTER', 'Meio Exemplo', 'MAT-6100')
        definir_rotulos({'COMPANY': 'Veiculo da empresa'})
        viagem = _viagem(dono, transport_means='COMPANY')
        payload = montar_payload_nova_sv(viagem)
        assert payload['campos']['meio_transporte'] == 'Veiculo da empresa'


class TestNumeroSvApi(TestCase):
    def setUp(self):
        self.dono = _pessoa('dono', 'REQUESTER', 'Dono Exemplo', 'MAT-5001')
        self.slt = _pessoa('slt', 'SIL', 'SLT Exemplo', 'MAT-5002')
        self.outro = _pessoa('outro', 'REQUESTER', 'Outro Exemplo', 'MAT-5003')
        self.admin = _pessoa('admin', 'ADMIN', 'Admin Exemplo', 'MAT-5004')
        self.viagem = _viagem(self.dono)
        self.client = APIClient()

    def test_endpoint_devolve_o_texto_e_grava_o_numero(self):
        definir_modo(True, True)
        self.client.force_authenticate(user=self.dono.user)
        resposta = self.client.get(f'/api/v1/travel-requests/{self.viagem.id}/sdp-nova-sv/')
        assert resposta.status_code == 200
        assert resposta.data['texto'].startswith(PREFIXO)
        assert resposta.data['payload']['campos']['descricao'].startswith('Participação')

        ruim = self.client.post(
            f'/api/v1/travel-requests/{self.viagem.id}/numero-sv-sdp/',
            {'numero_sv_sdp': 'CNPMF-4/2026'}, format='json',
        )
        assert ruim.status_code == 400

        ok = self.client.post(
            f'/api/v1/travel-requests/{self.viagem.id}/numero-sv-sdp/',
            {'numero_sv_sdp': 'cnpmf-000004/2026'}, format='json',
        )
        assert ok.status_code == 200
        assert ok.data['numero_sv_sdp'] == 'CNPMF-000004/2026'
        assert ok.data['numero_sv_sdp_em']
        self.viagem.refresh_from_db()
        primeiro = self.viagem.numero_sv_sdp_em

        self.client.force_authenticate(user=self.slt.user)
        de_novo = self.client.post(
            f'/api/v1/travel-requests/{self.viagem.id}/numero-sv-sdp/',
            {'numero_sv_sdp': 'CNPMF-000009/2026'}, format='json',
        )
        assert de_novo.status_code == 200
        self.viagem.refresh_from_db()
        assert self.viagem.numero_sv_sdp == 'CNPMF-000009/2026'
        assert self.viagem.numero_sv_sdp_em > primeiro

        self.client.force_authenticate(user=self.outro.user)
        negado = self.client.post(
            f'/api/v1/travel-requests/{self.viagem.id}/numero-sv-sdp/',
            {'numero_sv_sdp': 'CNPMF-000001/2026'}, format='json',
        )
        assert negado.status_code in (403, 404)

        self.client.force_authenticate(user=self.dono.user)
        patch = self.client.patch(
            f'/api/v1/travel-requests/{self.viagem.id}/',
            {'numero_sv_sdp': ''}, format='json',
        )
        assert patch.status_code == 200
        self.viagem.refresh_from_db()
        assert self.viagem.numero_sv_sdp == ''
        assert self.viagem.numero_sv_sdp_em is None

    def test_mapa_de_rotulos_so_quem_configura(self):
        self.client.force_authenticate(user=self.dono.user)
        leitura = self.client.get('/api/v1/sdp/mapa-rotulos/')
        assert leitura.status_code == 200
        assert 'meio_transporte' in leitura.data['mapa']['campos']
        assert leitura.data['personalizado'] is False
        bloqueado = self.client.put(
            '/api/v1/sdp/mapa-rotulos/',
            {'mapa': {'campos': {'objetivo': ['Finalidade']}, 'grupos': {}}},
            format='json',
        )
        assert bloqueado.status_code == 403

        self.client.force_authenticate(user=self.admin.user)
        salvo = self.client.put(
            '/api/v1/sdp/mapa-rotulos/',
            {'mapa': {'campos': {'objetivo': ['Finalidade', {'rotulos': ['x']}]}, 'grupos': {}}},
            format='json',
        )
        assert salvo.status_code == 400

        mapa = leitura.data['mapa']
        mapa['campos']['objetivo'] = ['Finalidade']
        mapa['seletores'] = {'matricula': 'input[name=matricula]'}
        ok = self.client.put('/api/v1/sdp/mapa-rotulos/', {'mapa': mapa}, format='json')
        assert ok.status_code == 200
        assert ok.data['personalizado'] is True
        assert ok.data['mapa']['campos']['objetivo'] == ['Finalidade']
        assert ok.data['mapa']['seletores']['matricula'] == 'input[name=matricula]'
        assert 'meio_transporte' in ok.data['mapa']['campos']

        restaurado = self.client.post('/api/v1/sdp/restaurar-mapa-rotulos/', {}, format='json')
        assert restaurado.status_code == 200
        assert restaurado.data['personalizado'] is False
        assert restaurado.data['mapa']['campos']['meio_transporte'] == ['Meio de Transporte', 'Meio de transporte']

    def test_registrar_igual_nao_move_a_data(self):
        self.viagem.numero_sv_sdp = 'CNPMF-000004/2026'
        self.viagem.numero_sv_sdp_em = timezone.now()
        self.viagem.save()
        self.viagem.refresh_from_db()
        antes = self.viagem.numero_sv_sdp_em
        registrar_numero_sv_sdp(self.viagem, 'CNPMF-000004/2026')
        self.viagem.refresh_from_db()
        assert self.viagem.numero_sv_sdp_em == antes
        salvar_mapa_rotulos({'campos': {'roteiro': ['Itinerário']}, 'grupos': {}})
        restaurar_mapa_rotulos()
