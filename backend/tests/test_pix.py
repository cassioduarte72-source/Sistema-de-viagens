"""Forma de pagamento: conta bancária ou PIX, com validação da chave."""
from decimal import Decimal
from io import BytesIO

import pytest
from django.contrib.auth.models import User
from django.test import TestCase
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.travel_requests.models import Destination, TravelBeneficiary, TravelRequest
from apps.travel_requests.relatorios import planilha_anual
from apps.users.models import UserProfile
from core.pagamentos import PixInvalido, cpf_valido, validar_chave, validar_dados_pagamento
from datetime import date, timedelta


CPF = '39053344705'
CNPJ = '11222333000181'


class TestFormatoPix(TestCase):
    def test_cpf_e_cnpj_conhecidos(self):
        assert cpf_valido(CPF)
        assert validar_chave('CPF', '390.533.447-05') == CPF
        assert validar_chave('CNPJ', '11.222.333/0001-81') == CNPJ

    def test_rejeita_cpf_invalido(self):
        with pytest.raises(PixInvalido):
            validar_chave('CPF', '111.111.111-11')

    def test_email_telefone_e_aleatoria(self):
        assert validar_chave('EMAIL', 'Sof@Embrapa.BR') == 'sof@embrapa.br'
        assert validar_chave('PHONE', '(71) 99999-8888') == '+5571999998888'
        chave = '123e4567-e89b-12d3-a456-426614174000'
        assert validar_chave('RANDOM', chave) == chave

    def test_telefone_curto_e_email_sem_arroba(self):
        with pytest.raises(PixInvalido):
            validar_chave('PHONE', '99998888')
        with pytest.raises(PixInvalido):
            validar_chave('EMAIL', 'sem-arroba')

    def test_pix_exige_titular(self):
        with pytest.raises(PixInvalido) as erro:
            validar_dados_pagamento({
                'payment_method': 'PIX', 'pix_key_type': 'EMAIL',
                'pix_key': 'a@b.co', 'pix_holder_name': '',
                'pix_holder_document': CPF,
            })
        assert erro.value.campo == 'pix_holder_name'

    def test_conta_bancaria_nao_exige_chave(self):
        dados = validar_dados_pagamento({'payment_method': 'BANK'})
        assert dados['payment_method'] == 'BANK'


class TestApiPix(TestCase):
    def setUp(self):
        user = User.objects.create_user('pixsof', password='Sf@123456')
        UserProfile.objects.create(
            user=user, full_name='SOF PIX', email='pixsof@embrapa.br',
            registration_number='MAT-PIX', profile_role='FINANCE',
        )
        self.client_api = APIClient()
        token = self.client_api.post('/api/v1/auth/token/', {'username': 'pixsof', 'password': 'Sf@123456'})
        self.client_api.credentials(HTTP_AUTHORIZATION=f"Bearer {token.json()['access']}")

    def test_favorecido_e_fornecedor_e_agencia(self):
        pessoa = self.client_api.post('/api/v1/favorecidos-cadastro/', {
            'full_name': 'Colaborador PIX', 'person_type': 'COLLABORATOR',
            'payment_method': 'PIX', 'pix_key_type': 'EMAIL', 'pix_key': 'viagem@embrapa.br',
            'pix_holder_name': 'Colaborador PIX', 'pix_holder_document': CPF,
        }, format='json')
        assert pessoa.status_code == 201, pessoa.content
        ruim = self.client_api.post('/api/v1/fornecedores/', {
            'name': 'Oficina', 'payment_method': 'PIX', 'pix_key_type': 'CNPJ',
            'pix_key': '00000000000000', 'pix_holder_name': 'Oficina',
            'pix_holder_document': CNPJ,
        }, format='json')
        assert ruim.status_code == 400
        agencia = self.client_api.post('/api/v1/agencias/', {
            'name': 'Ideias Turismo', 'payment_method': 'PIX', 'pix_key_type': 'CNPJ',
            'pix_key': CNPJ, 'pix_holder_name': 'Ideias Turismo Ltda',
            'pix_holder_document': CNPJ,
        }, format='json')
        assert agencia.status_code == 201, agencia.content

    def test_autorizacao_de_pagamento_grava_pix(self):
        destino = Destination.objects.create(city='Salvador', state='BA')
        perfil = UserProfile.objects.get(registration_number='MAT-PIX')
        saida = date.today() + timedelta(days=20)
        viagem = TravelRequest.objects.create(
            requester=perfil, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
            origin_city='Cruz das Almas', origin_state='BA', destination=destino,
            departure_date=saida, return_date=saida + timedelta(days=2), objective='PIX',
        )
        resposta = self.client_api.post('/api/v1/autorizacoes-pagamento/', {
            'travel_request': str(viagem.id), 'amount': '160.00',
            'payment_method': 'PIX', 'pix_key_type': 'PHONE', 'pix_key': '+5571988887777',
            'pix_holder_name': 'Viajante', 'pix_holder_document': CPF,
        }, format='json')
        assert resposta.status_code == 201, resposta.content
        assert resposta.json()['pix_key'] == '+5571988887777'
        pedido = self.client_api.post('/api/v1/solicitacoes-pagamento/', {
            'payment_authorization': resposta.json()['id'], 'amount': '160.00',
            'payment_method': 'PIX', 'pix_key_type': 'PHONE', 'pix_key': '71988887777',
            'pix_holder_name': 'Viajante', 'pix_holder_document': CPF,
        }, format='json')
        assert pedido.status_code == 201, pedido.content
        assert pedido.json()['pix_key'] == '+5571988887777'

    def test_planilha_traz_a_chave(self):
        destino = Destination.objects.create(city='Salvador', state='BA')
        perfil = UserProfile.objects.get(registration_number='MAT-PIX')
        saida = date(date.today().year, 6, 10)
        viagem = TravelRequest.objects.create(
            requester=perfil, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
            origin_city='Cruz das Almas', origin_state='BA', destination=destino,
            departure_date=saida, return_date=saida + timedelta(days=2),
            objective='Planilha PIX', status='APPROVED',
        )
        TravelBeneficiary.objects.create(
            travel_request=viagem, full_name='Viajante PIX',
            start_date=saida, end_date=saida + timedelta(days=2),
            daily_quantity=Decimal('2.5'), daily_rate=Decimal('160.00'),
            payment_method='PIX', pix_key_type='EMAIL', pix_key='viajante@embrapa.br',
            pix_holder_name='Viajante PIX', pix_holder_document=CPF,
        )
        livro = load_workbook(BytesIO(planilha_anual(saida.year)))
        aba = livro.active
        cabecalho = [c.value for c in aba[1]]
        assert 'Chave PIX' in cabecalho
        coluna = cabecalho.index('Chave PIX') + 1
        chaves = [aba.cell(row, coluna).value for row in range(2, aba.max_row + 1)]
        assert 'viajante@embrapa.br' in chaves
