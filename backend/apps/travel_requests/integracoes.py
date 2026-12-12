"""
Conectores do SAGU (orçamento) e do SEI.

Não há API pública do SAGU: o conector real futuro entra no mesmo contrato
de SaguOrcamento. Hoje existem o mock e a leitura de CSV/XLSX exportado.
O SEI WebService (SeiWS) fica atrás de SeiCliente. O mock é o único
implementado. SEI_HABILITADO vem desligado.
"""
import csv
import io
from decimal import Decimal

from django.conf import settings


class SaguOrcamento:
    """Contrato: saldo, reserva, baixa e importação de empenho/AP."""

    nome = 'nenhum'

    def consultar_saldo(self, codigo_atividade: str) -> dict:
        raise NotImplementedError

    def reservar(self, codigo_atividade: str, valor, referencia: str) -> dict:
        raise NotImplementedError

    def baixar(self, codigo_atividade: str, valor, referencia: str) -> dict:
        raise NotImplementedError

    def importar_lancamentos(self, conteudo: bytes, nome: str = '') -> list:
        raise NotImplementedError


class SaguMock(SaguOrcamento):
    """Saldos fictícios, sem rede. Serve para demonstração e teste."""

    nome = 'mock'

    def consultar_saldo(self, codigo_atividade: str) -> dict:
        return {
            'conector': self.nome,
            'atividade': codigo_atividade,
            'plano': codigo_atividade,
            'centro_custo': 'CC-CNPMF-EXEMPLO',
            'saldo': '10000.00',
            'fonte': 'mock',
        }

    def reservar(self, codigo_atividade: str, valor, referencia: str) -> dict:
        return {'conector': self.nome, 'acao': 'reservar', 'atividade': codigo_atividade,
                'valor': str(valor), 'referencia': referencia}

    def baixar(self, codigo_atividade: str, valor, referencia: str) -> dict:
        return {'conector': self.nome, 'acao': 'baixar', 'atividade': codigo_atividade,
                'valor': str(valor), 'referencia': referencia}

    def importar_lancamentos(self, conteudo: bytes, nome: str = '') -> list:
        return [{
            'atividade': '10.25.11.001.00.03.008',
            'plano': '10.25.11.001.00.03',
            'centro_custo': 'CC-CNPMF',
            'saldo': '15230.50',
            'empenho': '2026NE000121',
            'ap': '2026AP000045',
            'valor': '1600.00',
            'conector': self.nome,
        }]


class SaguArquivo(SaguOrcamento):
    """Lê exportação CSV ou XLSX do SAGU. Colunas: atividade, plano, centro_custo, saldo, empenho, ap, valor."""

    nome = 'arquivo'

    def consultar_saldo(self, codigo_atividade: str) -> dict:
        return {
            'conector': self.nome,
            'atividade': codigo_atividade,
            'aviso': 'Consulta de saldo por arquivo exige importar a planilha na conciliação.',
        }

    def reservar(self, codigo_atividade: str, valor, referencia: str) -> dict:
        return {'conector': self.nome, 'acao': 'reservar-local', 'atividade': codigo_atividade,
                'valor': str(valor), 'referencia': referencia,
                'aviso': 'A reserva no SAGU real depende de API ainda inexistente. O lançamento local foi feito.'}

    def baixar(self, codigo_atividade: str, valor, referencia: str) -> dict:
        return self.reservar(codigo_atividade, valor, referencia) | {'acao': 'baixar-local'}

    def importar_lancamentos(self, conteudo: bytes, nome: str = '') -> list:
        nome = (nome or '').lower()
        if nome.endswith('.xlsx'):
            return _ler_xlsx(conteudo)
        return _ler_csv(conteudo)


def _ler_csv(conteudo: bytes) -> list:
    texto = conteudo.decode('utf-8-sig')
    leitor = csv.DictReader(io.StringIO(texto), delimiter=';' if ';' in texto.splitlines()[0] else ',')
    return [_linha(row) for row in leitor]


def _ler_xlsx(conteudo: bytes) -> list:
    from openpyxl import load_workbook
    livro = load_workbook(io.BytesIO(conteudo), data_only=True)
    aba = livro.active
    linhas = list(aba.iter_rows(values_only=True))
    if not linhas:
        return []
    cabecalho = [str(c or '').strip().lower() for c in linhas[0]]
    saida = []
    for bruta in linhas[1:]:
        row = {cabecalho[i]: bruta[i] for i in range(min(len(cabecalho), len(bruta)))}
        saida.append(_linha(row))
    return saida


def _linha(row: dict) -> dict:
    def pega(*nomes):
        for nome in nomes:
            if nome in row and row[nome] not in (None, ''):
                return row[nome]
        return ''
    return {
        'atividade': str(pega('atividade', 'codigo', 'código')),
        'plano': str(pega('plano', 'plano_acao', 'plano de ação')),
        'centro_custo': str(pega('centro_custo', 'centro de custo', 'cc')),
        'saldo': str(pega('saldo', 'valor_saldo') or '0'),
        'empenho': str(pega('empenho', 'ne')),
        'ap': str(pega('ap', 'autorizacao', 'autorização')),
        'valor': str(pega('valor') or '0'),
        'conector': 'arquivo',
    }


def conector_sagu(nome: str | None = None) -> SaguOrcamento:
    nome = nome or getattr(settings, 'SAGU_CONECTOR', 'nenhum')
    if nome == 'mock':
        return SaguMock()
    if nome == 'arquivo':
        return SaguArquivo()
    return SaguOrcamento()


def conciliar(lancamentos: list) -> list:
    """Compara empenhos importados com os gravados nas viagens."""
    from .models import TravelRequest
    locais = {
        v.commitment_number: v
        for v in TravelRequest.objects.exclude(commitment_number='')
    }
    vistos = set()
    linhas = []
    for item in lancamentos:
        empenho = item.get('empenho') or ''
        vistos.add(empenho)
        local = locais.get(empenho)
        valor_sagu = Decimal(str(item.get('valor') or '0').replace(',', '.'))
        valor_local = local.committed_value if local and local.committed_value is not None else None
        if local is None:
            situacao = 'so_sagu'
        elif valor_local is None or valor_local != valor_sagu:
            situacao = 'divergente'
        else:
            situacao = 'conferido'
        linhas.append({
            **item,
            'valor_local': str(valor_local) if valor_local is not None else '',
            'viagem': local.request_number if local else '',
            'situacao': situacao,
        })
    for empenho, local in locais.items():
        if empenho not in vistos:
            linhas.append({
                'atividade': '', 'empenho': empenho, 'ap': local.payment_authorization,
                'valor': '', 'valor_local': str(local.committed_value or ''),
                'viagem': local.request_number, 'situacao': 'so_local', 'conector': 'local',
            })
    return linhas


class SeiDesligado:
    nome = 'desligado'
    habilitado = False

    def gerar_procedimento(self, viagem) -> dict:
        return {'habilitado': False, 'aviso': 'Integração SEI desligada (SEI_HABILITADO=false).'}

    def incluir_documento(self, numero, nome, conteudo: bytes) -> dict:
        return {'habilitado': False, 'aviso': 'Integração SEI desligada.'}

    def consultar_procedimento(self, numero: str) -> dict:
        return {'habilitado': False, 'numero': numero}


class SeiMock(SeiDesligado):
    """Simula o SeiWS (gerarProcedimento, incluirDocumento, consultarProcedimento). Sem SOAP."""

    nome = 'mock'
    habilitado = True

    def gerar_procedimento(self, viagem) -> dict:
        ano = viagem.departure_date.year if viagem.departure_date else 2026
        numero = f'21186.{str(viagem.id).replace("-", "")[:6]}/{ano}-01'
        return {
            'habilitado': True, 'conector': 'mock',
            'operacao': 'gerarProcedimento',
            'numero': numero,
            'idProcedimento': numero,
        }

    def incluir_documento(self, numero, nome, conteudo: bytes) -> dict:
        return {
            'habilitado': True, 'conector': 'mock',
            'operacao': 'incluirDocumento',
            'numero': numero, 'documento': nome, 'bytes': len(conteudo or b''),
        }

    def consultar_procedimento(self, numero: str) -> dict:
        return {
            'habilitado': True, 'conector': 'mock',
            'operacao': 'consultarProcedimento',
            'numero': numero, 'situacao': 'Aberto (simulado)',
        }


def cliente_sei(forcar_mock: bool = False):
    if forcar_mock:
        return SeiMock()
    if getattr(settings, 'SEI_HABILITADO', False):
        # Ponto da API real: trocar SeiMock por um cliente SOAP de gerarProcedimento,
        # incluirDocumento e consultarProcedimento quando houver credencial do SEI.
        return SeiMock()
    return SeiDesligado()
