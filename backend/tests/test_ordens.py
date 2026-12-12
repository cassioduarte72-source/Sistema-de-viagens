"""Importação de OBs: planilha por código ou CPF, PDF CONOB por nome."""
import io
from datetime import date
from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

from apps.travel_requests.models import Destination, StatusChange, TravelBeneficiary, TravelRequest
from apps.travel_requests.ordens import codigo_referencia, importar_ordens, parse_conob, sincronizar_pagamentos
from apps.travel_requests.sdp_models import PagamentoViagem
from apps.users.models import UserProfile
from tests.fixtures.gerar_conob import gerar

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'conob_exemplo.pdf'


def _perfil(username, papel='FINANCE'):
    user = User.objects.create_user(username=username, password='senha12345')
    return UserProfile.objects.create(
        user=user, full_name=username, email=f'{username}@embrapa.br',
        registration_number=f'MAT-{username}', profile_role=papel,
    )


def _viagem(perfil, saida, cpf, valor, nome='Maria Souza Exemplo'):
    destino = Destination.objects.create(city='Ilhéus', state='BA')
    viagem = TravelRequest.objects.create(
        requester=perfil, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
        origin_city='Cruz das Almas', origin_state='BA', destination=destino,
        departure_date=saida, return_date=saida, objective=f'Viagem {username_of(perfil)}',
        status='APPROVED', sdp_phase='APPROVED',
    )
    TravelBeneficiary.objects.create(
        travel_request=viagem, full_name=nome, cpf=cpf,
        start_date=saida, end_date=saida, daily_quantity=Decimal('1'), daily_rate=valor,
    )
    return viagem


def username_of(perfil):
    return perfil.user.username


class TestConob(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        gerar(FIXTURE)

    def test_conob_le_tela_do_siafi_e_ignora_rodape(self):
        ordens = parse_conob(FIXTURE.read_bytes() and _texto_do_pdf())
        numeros = {o.numero: o for o in ordens}
        self.assertEqual(numeros['2026OB001376'].nome, 'MARIA SOUZA EXEMPLO')
        self.assertEqual(numeros['2026OB001376'].valor, Decimal('400.00'))
        self.assertEqual(numeros['2026OB001376'].data_emissao, date(2026, 12, 10))
        self.assertTrue(numeros['2026OB001379'].cancelada)
        self.assertIn('2026OB001380', numeros)
        self.assertNotIn('PF1', ' '.join(numeros))

    def test_codigo_tem_prioridade_e_encerra(self):
        sof = _perfil('sof-cod')
        viagem = _viagem(sof, date(2026, 3, 10), '39053344705', Decimal('400.00'))
        _viagem(_perfil('outra'), date(2026, 3, 12), '39053344705', Decimal('400.00'))
        sincronizar_pagamentos()
        alvo = PagamentoViagem.objects.get(travel_request=viagem)
        self.assertTrue(alvo.reference_code.startswith('SAGU V'))
        self.assertIn(' DIA', alvo.reference_code)
        csv = (
            'Número da OB;Data de emissão;CPF/CNPJ do favorecido;Nome;Valor;Documento de origem\n'
            f'2026OB009001;10/03/2026;390.533.447-05;Maria Souza;400,00;{alvo.reference_code}\n'
        )
        resumo = importar_ordens(csv.encode(), 'tesouro.csv', sof)
        self.assertEqual(resumo['registradas'], 1)
        self.assertEqual(resumo['encerradas'], 1)
        self.assertEqual(resumo['duvidas'], 0)
        viagem.refresh_from_db()
        self.assertEqual(viagem.sdp_phase, 'CLOSED')
        self.assertTrue(StatusChange.objects.filter(travel_request=viagem).exists())
        alvo.refresh_from_db()
        self.assertEqual(alvo.ob_number, '2026OB009001')

    def test_planilha_sem_codigo_usa_cpf_e_data(self):
        sof = _perfil('sof-cpf')
        perto = _viagem(sof, date(2026, 3, 8), '39053344705', Decimal('150.00'))
        _viagem(_perfil('longe'), date(2026, 3, 20), '39053344705', Decimal('150.00'))
        csv = (
            'OB,Emissão,CPF,Favorecido,Valor\n'
            '2026OB009002,09/03/2026,39053344705,Maria Souza Exemplo,150.00\n'
        )
        resumo = importar_ordens(csv.encode(), 'tesouro.csv', sof)
        self.assertEqual(resumo['registradas'], 1)
        self.assertEqual(resumo['duvidas'], 0)
        perto.refresh_from_db()
        self.assertEqual(perto.sdp_phase, 'CLOSED')

    def test_pdf_fica_em_conferencia_e_nao_encerra_com_empate(self):
        sof = _perfil('sof-pdf')
        uma = _viagem(sof, date(2026, 12, 10), '39053344705', Decimal('400.00'))
        outra = _viagem(_perfil('gema'), date(2026, 12, 10), '39053344705', Decimal('400.00'))
        resumo = importar_ordens(FIXTURE.read_bytes(), 'conob_exemplo.pdf', sof)
        self.assertEqual(resumo['registradas'], 0)
        self.assertEqual(resumo['conferencia'], 1)
        self.assertEqual(resumo['ignoradas'], 3)
        self.assertEqual(resumo['nao_encontradas'], 1)
        uma.refresh_from_db()
        outra.refresh_from_db()
        self.assertNotEqual(uma.sdp_phase, 'CLOSED')
        cliente = APIClient()
        cliente.force_authenticate(user=sof.user)
        lista = cliente.get('/api/v1/ordens-bancarias/importacoes/')
        linha = next(item for item in lista.data[0]['linhas'] if item['ob'] == '2026OB001376')
        self.assertEqual(len(linha['candidatos']), 2)
        vinculo = cliente.post(
            f"/api/v1/ordens-bancarias/linhas/{linha['id']}/vincular/",
            {'pagamento': linha['candidatos'][0]['id']},
            format='json',
        )
        self.assertEqual(vinculo.status_code, 200, vinculo.data)
        self.assertEqual(vinculo.data['encerradas'], 0)
        PagamentoViagem.objects.get(pk=linha['candidatos'][0]['id']).travel_request.refresh_from_db()
        self.assertNotEqual(
            PagamentoViagem.objects.get(pk=linha['candidatos'][0]['id']).travel_request.sdp_phase,
            'CLOSED',
        )

    def test_api_lista_texto_para_copiar(self):
        sof = _perfil('sof-txt')
        viagem = _viagem(sof, date(2026, 6, 1), '52998224725', Decimal('80.00'), 'Paulo Lima Teste')
        cliente = APIClient()
        cliente.force_authenticate(user=sof.user)
        resposta = cliente.get(f'/api/v1/ordens-bancarias/pagamentos/?viagem={viagem.id}')
        self.assertEqual(resposta.status_code, 200)
        self.assertIn(codigo_referencia(viagem, 'DIARIAS'), resposta.data[0]['texto'])


def _texto_do_pdf():
    import pdfplumber
    with pdfplumber.open(FIXTURE) as pdf:
        return '\n'.join(pagina.extract_text() or '' for pagina in pdf.pages)
