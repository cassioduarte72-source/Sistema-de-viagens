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
from apps.travel_requests.ordens import (
    codigo_referencia, extrair_planilha, extrair_pcvs, extrair_sei, importar_ordens,
    parse_conob, sincronizar_pagamentos,
)
from apps.travel_requests.sdp_models import LinhaImportacaoOb, PagamentoViagem
from apps.users.models import UserProfile
from tests.fixtures.gerar_conob import gerar
from tests.fixtures.gerar_tesouro import gerar as gerar_tesouro

FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'conob_exemplo.pdf'
FIXTURE_TESOURO = Path(__file__).resolve().parent / 'fixtures' / 'tesouro_exemplo.xlsx'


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
        gerar_tesouro(FIXTURE_TESOURO)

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

    def test_planilha_tesouro_pcv_sei_soma_e_cancelamento(self):
        from openpyxl import Workbook
        sof = _perfil('sof-tesouro')
        primeira = _viagem(sof, date(2026, 11, 15), '03905334470', Decimal('100.00'))
        segunda = _viagem(_perfil('sof-tesouro-2'), date(2026, 11, 18), '03905334470', Decimal('50.00'))
        from apps.accountability.models import AccountabilityReport
        AccountabilityReport.objects.create(
            travel_request=primeira, submitted_by=sof, status='APPROVED',
            sdp_number='PCV-0890/2026', advance_received=Decimal('100.00'),
        )
        AccountabilityReport.objects.create(
            travel_request=segunda, submitted_by=sof, status='APPROVED',
            sdp_number='PCV-1008/2026', advance_received=Decimal('50.00'),
        )
        com_codigo = _viagem(_perfil('sof-cod-ob'), date(2026, 11, 22), '52998224725', Decimal('80.00'), 'Paulo Lima Teste')
        com_sei = _viagem(_perfil('sof-sei'), date(2026, 11, 20), '15350946056', Decimal('80.00'), 'Helena Dias Exemplo')
        com_sei.sei_process = '21186.000101/2026-11'
        com_sei.save(update_fields=['sei_process'])
        sincronizar_pagamentos()
        codigo = PagamentoViagem.objects.get(travel_request=com_codigo).reference_code
        livro = Workbook()
        aba = livro.active
        aba.title = '135014EMBRAPACNPMF'
        aba.append(['01 - DOCUMENTOS CNPMF'])
        aba.append(['Filtro do relatorio:'])
        aba.append(['({Emitente - UG} = 135014:EMBRAPA/CNPMF) E ({Doc - Tipo} = OB:ORDEM BANCARIA)'])
        aba.append(['Paginas: 1'])
        for _ in range(4):
            aba.append([''])
        aba.append([
            'Emissao - Mes', 'Emissao - Dia', 'Favorecido Doc.', None,
            'Documento', 'Doc - Observacao', 'Doc - Valor',
        ])
        aba.append(['DEZ/2008', '01/12/2008', '39053344705', 'Maria Souza Exemplo',
                    '135014132032008OB000001', 'PAGAMENTO ANTIGO', '100'])
        aba.append(['NOV/2026', '20/11/2026', 3905334470, 'Maria Souza Exemplo',
                    '135014132032026OB001501',
                    'PGTO DA DESPESA REFERENTE REEMBOLSO, CONFORME PCV-0890 E 1008/2026, PERIODO DE 15/11 E 18/11.',
                    '150'])
        aba.append(['NOV/2026', '21/11/2026', '15350946056', 'Helena Dias Exemplo',
                    '135014132032026OB001502',
                    'PAGAMENTO DA DESPESA, SEI 21186.000101/202',
                    '80'])
        aba.append(['NOV/2026', '22/11/2026', '52998224725', 'Paulo Lima Teste',
                    '135014132032026OB001503',
                    f'OBSERVACAO {codigo}',
                    '1'])
        aba.append(['NOV/2026', '23/11/2026', '52998224725', 'Paulo Lima Teste',
                    '135014132032026OB001504',
                    '08 - CANCELAMENTO DA 2026OB001503 NAO SACADA HA MAIS DE 7 DIAS',
                    '1'])
        buf = io.BytesIO()
        livro.save(buf)
        resumo = importar_ordens(buf.getvalue(), 'tesouro.xlsx', sof)
        self.assertEqual(resumo['registradas'], 2)
        self.assertEqual(resumo['encerradas'], 3)
        self.assertEqual(
            LinhaImportacaoOb.objects.get(ob_number='2026OB001503').status,
            LinhaImportacaoOb.Status.CANCELLED,
        )
        self.assertEqual(PagamentoViagem.objects.get(travel_request=primeira).ob_number, '2026OB001501')
        self.assertEqual(PagamentoViagem.objects.get(travel_request=segunda).ob_number, '2026OB001501')
        primeira.refresh_from_db()
        self.assertEqual(primeira.sdp_phase, 'CLOSED')
        self.assertEqual(PagamentoViagem.objects.get(travel_request=com_sei).ob_number, '2026OB001502')
        cancelada = PagamentoViagem.objects.get(travel_request=com_codigo)
        self.assertEqual(cancelada.ob_number, '')
        com_codigo.refresh_from_db()
        self.assertEqual(com_codigo.sdp_phase, 'APPROVED')
        self.assertTrue(StatusChange.objects.filter(travel_request=com_codigo, to_status='APPROVED').exists())
        self.assertFalse(PagamentoViagem.objects.filter(ob_number='2026OB001504').exists())
        self.assertFalse(PagamentoViagem.objects.filter(ob_number='2008OB000001').exists())

    def test_pcv_com_valor_diferente_cai_no_cpf(self):
        from apps.accountability.models import AccountabilityReport
        sof = _perfil('sof-queda')
        da_pcv = _viagem(sof, date(2026, 4, 2), '39053344705', Decimal('200.00'))
        do_valor = _viagem(_perfil('sof-queda-2'), date(2026, 4, 3), '39053344705', Decimal('40.00'))
        AccountabilityReport.objects.create(
            travel_request=da_pcv, submitted_by=sof, status='APPROVED',
            sdp_number='PCV-0101/2026', advance_received=Decimal('200.00'),
        )
        csv = (
            'OB,Emissão,CPF,Favorecido,Valor,Observação\n'
            '2026OB009010,03/04/2026,39053344705,Maria Souza Exemplo,40.00,CONFORME PCV-0101/2026\n'
        )
        resumo = importar_ordens(csv.encode(), 'queda.csv', sof)
        self.assertEqual(resumo['registradas'], 1)
        self.assertEqual(PagamentoViagem.objects.get(travel_request=da_pcv).ob_number, '')
        self.assertEqual(PagamentoViagem.objects.get(travel_request=do_valor).ob_number, '2026OB009010')

    def test_empate_de_data_fica_em_duvida(self):
        sof = _perfil('sof-empate')
        uma = _viagem(sof, date(2026, 5, 10), '39053344705', Decimal('70.00'))
        outra = _viagem(_perfil('sof-empate-2'), date(2026, 5, 10), '39053344705', Decimal('70.00'))
        csv = (
            'OB,Emissão,CPF,Favorecido,Valor\n'
            '2026OB009011,10/05/2026,39053344705,Maria Souza Exemplo,70.00\n'
        )
        resumo = importar_ordens(csv.encode(), 'empate.csv', sof)
        self.assertEqual(resumo['registradas'], 0)
        self.assertEqual(resumo['duvidas'], 1)
        self.assertEqual(PagamentoViagem.objects.get(travel_request=uma).ob_number, '')
        self.assertEqual(PagamentoViagem.objects.get(travel_request=outra).ob_number, '')

    def test_planilha_tesouro_le_layout_real(self):
        ordens = {
            item.numero: item
            for item in extrair_planilha(FIXTURE_TESOURO.read_bytes(), 'tesouro.xlsx', minima=date(2026, 1, 1))
        }
        self.assertNotIn('2008OB000099', ordens)
        self.assertEqual(ordens['2026OB001384'].valor, Decimal('2343.21'))
        self.assertEqual(ordens['2026OB001384'].documento, '39053344705')
        self.assertEqual(ordens['2026OB001384'].nome, 'Ana Costa Ficticia')
        self.assertEqual(ordens['2026OB001384'].data_emissao, date(2026, 12, 10))
        self.assertEqual(extrair_pcvs(ordens['2026OB001384'].observacao), [(573, 2026)])
        self.assertEqual(ordens['2026OB001385'].valor, Decimal('64.00'))
        self.assertEqual(ordens['2026OB001386'].valor, Decimal('6901.20'))
        self.assertEqual(ordens['2026OB001386'].documento, '11222333000181')
        self.assertEqual(ordens['2026OB001387'].documento, '03905334470')
        self.assertEqual(ordens['2026OB001388'].documento, '135014')
        self.assertEqual(ordens['2026OB001389'].documento, '135014001')
        self.assertEqual(extrair_pcvs(ordens['2026OB001390'].observacao), [(890, 2026), (1008, 2026)])
        self.assertEqual(extrair_sei(ordens['2026OB001391'].observacao), ['21186.000101/202'])
        self.assertIn('2007OB902093', ordens['2026OB001392'].observacao)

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
