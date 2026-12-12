"""
Ordens bancárias.

Fonte principal: planilha do Tesouro Gerencial (CSV ou XLSX), com CPF.
Fonte alternativa: PDF da tela CONOB do SIAFI, sem CPF, casado pelo nome.
As duas passam pelo mesmo adaptador. A API do Portal da Transparência ou do
SIAFI entra depois, no mesmo contrato.
"""
import csv
import io
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from core.pagamentos import somente_digitos

CENT = Decimal('0.01')
MESES = {
    'jan': 1, 'fev': 2, 'mar': 3, 'abr': 4, 'mai': 5, 'jun': 6,
    'jul': 7, 'ago': 8, 'set': 9, 'out': 10, 'nov': 11, 'dez': 12,
}
DATA_CONOB = re.compile(r'\b(\d{1,2})(jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)(\d{2})\b', re.I)
ANO_SIAFI = re.compile(r'SIAFI(20\d{2})', re.I)
DATA_PLANILHA = re.compile(r'\b(\d{2})/(\d{2})/(20\d{2})\b')
VALOR_BR = re.compile(r'(\d{1,3}(?:\.\d{3})*,\d{2})')


@dataclass
class OrdemExtraida:
    numero: str
    data_emissao: date | None
    documento: str
    nome: str
    valor: Decimal | None
    observacao: str
    cancelada: bool = False


class FonteOrdensBancarias:
    """Contrato da origem das OBs."""

    nome = 'nenhuma'
    criterio = 'cpf'

    def listar(self, conteudo: bytes = b'', nome_arquivo: str = '') -> list[OrdemExtraida]:
        raise NotImplementedError


class PlanilhaTesouro(FonteOrdensBancarias):
    """Exportação XLSX ou CSV do Tesouro Gerencial. Casa por CPF."""

    nome = 'planilha'
    criterio = 'cpf'
    documentos = None
    data_minima = None

    def listar(self, conteudo: bytes = b'', nome_arquivo: str = '') -> list[OrdemExtraida]:
        return extrair_planilha(conteudo, nome_arquivo, self.documentos, self.data_minima)


class ConobPdf(FonteOrdensBancarias):
    """Tela CONOB do SIAFI exportada em PDF, sem CPF. Casa por nome."""

    nome = 'conob-pdf'
    criterio = 'nome'

    def listar(self, conteudo: bytes = b'', nome_arquivo: str = '') -> list[OrdemExtraida]:
        return extrair_pdf(conteudo)


class ConobApi(FonteOrdensBancarias):
    """Lugar da API futura do Portal da Transparência ou do SIAFI. Ainda desligada."""

    nome = 'api'
    criterio = 'cpf'

    def listar(self, conteudo: bytes = b'', nome_arquivo: str = '') -> list[OrdemExtraida]:
        raise NotImplementedError('A API do SIAFI e do Portal da Transparência ainda não está ligada.')


def fonte_ordens(nome: str = 'planilha') -> FonteOrdensBancarias:
    if nome == 'api':
        return ConobApi()
    if nome == 'conob-pdf':
        return ConobPdf()
    if nome == 'planilha':
        return PlanilhaTesouro()
    return FonteOrdensBancarias()


def fonte_pelo_arquivo(nome_arquivo: str) -> str:
    nome = (nome_arquivo or '').lower()
    if nome.endswith('.pdf'):
        return 'conob-pdf'
    if nome.endswith(('.xlsx', '.csv')):
        return 'planilha'
    return 'planilha'


def _valor(token) -> Decimal:
    if isinstance(token, Decimal):
        return token.quantize(CENT, ROUND_HALF_UP)
    if isinstance(token, float):
        return Decimal(f'{token:.2f}').quantize(CENT, ROUND_HALF_UP)
    if isinstance(token, int):
        return Decimal(token).quantize(CENT, ROUND_HALF_UP)
    token = str(token or '').strip().replace('R$', '').replace(' ', '')
    if ',' in token:
        token = token.replace('.', '').replace(',', '.')
    return Decimal(token).quantize(CENT, ROUND_HALF_UP)


def _data_planilha(token) -> date | None:
    if isinstance(token, datetime):
        return token.date()
    if isinstance(token, date):
        return token
    token = str(token or '').strip()
    if not token:
        return None
    for formato in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y'):
        try:
            return datetime.strptime(token[:10], formato).date()
        except ValueError:
            continue
    achado = DATA_PLANILHA.search(token)
    if achado:
        return date(int(achado.group(3)), int(achado.group(2)), int(achado.group(1)))
    return _data_conob(token)


def _data_conob(token: str) -> date | None:
    achado = DATA_CONOB.search(token or '')
    if not achado:
        return None
    mes = MESES.get(achado.group(2).lower())
    if not mes:
        return None
    return date(2000 + int(achado.group(3)), mes, int(achado.group(1)))


def normalizar_nome(nome: str) -> str:
    texto = unicodedata.normalize('NFD', nome or '')
    texto = ''.join(c for c in texto if unicodedata.category(c) != 'Mn')
    texto = re.sub(r'[^A-Z0-9 ]', ' ', texto.upper())
    return re.sub(r'\s+', ' ', texto).strip()


def prefixo_nome(nome: str) -> str:
    return normalizar_nome(nome)[:19]


def nomes_casam(ob_nome: str, pagamento_nome: str) -> bool:
    esquerda = prefixo_nome(ob_nome)
    direita = prefixo_nome(pagamento_nome)
    if not esquerda or not direita:
        return False
    if len(esquerda) < 19 or len(direita) < 19:
        return esquerda == direita or direita.startswith(esquerda) or esquerda.startswith(direita)
    return esquerda == direita


def parse_conob(texto: str) -> list[OrdemExtraida]:
    """Lê o texto da tela CONOB. Ignora rodapé e a marca de continuação."""
    texto = texto or ''
    ano = None
    achado_ano = ANO_SIAFI.search(texto)
    if achado_ano:
        ano = int(achado_ano.group(1))
    data = _data_conob(texto)
    if data and not ano:
        ano = data.year
    ano = ano or date.today().year
    ordens = []
    for bruta in texto.splitlines():
        linha = bruta.strip()
        if not linha:
            continue
        alta = linha.upper()
        if 'CONTINUA' in alta or alta.startswith('PF1') or 'PF1=' in alta:
            continue
        if not re.match(r'\d{6}\b', linha):
            continue
        estado = ''
        if alta.endswith('SACADA') or alta.endswith('CANCELADA'):
            estado = 'CANCELADA' if alta.endswith('CANCELADA') else 'SACADA'
            miolo = linha[:linha.upper().rfind(estado)].strip()
        else:
            continue
        valor_m = VALOR_BR.search(miolo)
        if not valor_m:
            continue
        valor = _valor(valor_m.group(1))
        antes = miolo[:valor_m.start()].strip()
        tp = re.search(r'^(?P<num>\d{6})\s+(?P<nome>.*)\s+(?P<tp>1[12])(?:\s+\S+)?$', antes)
        if not tp:
            continue
        ordens.append(OrdemExtraida(
            numero=f'{ano}OB{tp.group("num")}',
            data_emissao=data,
            documento='',
            nome=tp.group('nome').strip()[:19],
            valor=valor,
            observacao='',
            cancelada=estado == 'CANCELADA',
        ))
    return ordens


def _cabecalho(nome: str) -> str:
    texto = normalizar_nome(nome).lower()
    grupos = {
        'numero': ('numero da ob', 'numero ob', 'ordem bancaria', 'nr ob', 'numero', 'ob'),
        'data': ('data de emissao', 'dt emissao', 'emissao', 'data'),
        'documento': ('cpf cnpj do favorecido', 'cpf cnpj', 'documento', 'cnpj', 'cpf'),
        'nome': ('nome do favorecido', 'favorecido', 'nome'),
        'valor': ('valor da ob', 'valor'),
        'observacao': ('documento de origem', 'observacao', 'historico'),
    }
    melhor = ('', '')
    for campo, opcoes in grupos.items():
        for opcao in opcoes:
            if texto == opcao or texto.startswith(opcao):
                if len(opcao) > len(melhor[1]):
                    melhor = (campo, opcao)
    return melhor[0]


def data_minima() -> date:
    from core.models import SystemConfig
    bruto = SystemConfig.get_value('OB_DATA_MINIMA', '') or ''
    if bruto:
        try:
            return date.fromisoformat(bruto)
        except ValueError:
            pass
    return date(date.today().year, 1, 1)


def normalizar_documento(valor) -> str:
    """CPF com 11, CNPJ com 14. Códigos de 6 ou 9 dígitos ficam como estão. O resto completa zeros."""
    if isinstance(valor, float):
        valor = str(int(valor)) if valor.is_integer() else str(valor)
    digitos = somente_digitos(str(valor or ''))
    if not digitos or len(digitos) in (6, 9, 11, 14):
        return digitos
    if len(digitos) < 11:
        return digitos.zfill(11)
    if len(digitos) < 14:
        return digitos.zfill(14)
    return digitos


def numero_curto(bruto) -> str:
    texto = re.sub(r'\s+', '', str(bruto or '')).upper()
    achado = re.search(r'(20\d{2})OB(\d{6})', texto)
    if achado:
        return f'{achado.group(1)}OB{achado.group(2)}'
    if re.fullmatch(r'\d{6}', texto):
        return f'{date.today().year}OB{texto}'
    return texto


def extrair_codigo(observacao: str) -> str:
    achado = CODIGO_RE.search(observacao or '')
    if not achado:
        return ''
    return re.sub(r'\s+', ' ', achado.group(0)).upper()


def extrair_cancelamento(observacao: str) -> str:
    achado = re.search(r'CANCELAMENTO\s+DA\s+(20\d{2}OB\d{4,8})', observacao or '', re.I)
    return achado.group(1).upper() if achado else ''


def extrair_pcvs(observacao: str) -> list[tuple[int, int]]:
    """PCV-0573/2026 e também PCV-0890 E 1008/2026."""
    achados = []
    for item in re.finditer(
        r'\bPCV\s*[-:]?\s*(\d{3,6})(?:\s+E\s+(\d{3,6}))?\s*/\s*(20\d{2})',
        observacao or '', re.I,
    ):
        ano = int(item.group(3))
        achados.append((int(item.group(1)), ano))
        if item.group(2):
            achados.append((int(item.group(2)), ano))
    return achados


def extrair_avs(observacao: str) -> list[tuple[int, int]]:
    return [
        (int(item.group(1)), int(item.group(2)))
        for item in re.finditer(r'\bAV\s*[-:]?\s*(\d{3,6})\s*/\s*(20\d{2})', observacao or '', re.I)
    ]


def extrair_sei(observacao: str) -> list[str]:
    texto = observacao or ''
    cheios = re.findall(r'\d{5}\.\d{6}/\d{4}-\d{2}', texto)
    if cheios:
        return cheios
    return re.findall(r'\d{5}\.\d{6}(?:/\d{1,4})?', texto)


def _linhas_planilha(conteudo: bytes, nome_arquivo: str) -> list[dict]:
    nome = (nome_arquivo or '').lower()
    if nome.endswith('.xlsx'):
        from openpyxl import load_workbook
        livro = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
        aba = livro.active
        bruto = aba.iter_rows(values_only=True)
        primeira = next(bruto, None)
        if not primeira:
            livro.close()
            return []
        if any('Favorecido Doc' in str(c or '') for c in primeira):
            livro.close()
            return []
        cabecalhos = [str(c or '') for c in primeira]
        linhas = [dict(zip(cabecalhos, linha)) for linha in bruto]
        livro.close()
        return linhas
    texto = conteudo.decode('utf-8-sig')
    amostra = texto.splitlines()[0] if texto.splitlines() else ''
    if 'Favorecido Doc' in texto[:2000]:
        return []
    leitor = csv.DictReader(io.StringIO(texto), delimiter=';' if ';' in amostra else ',')
    return list(leitor)


def _mapear_tesouro(cabecalho) -> dict:
    indices = {}
    for i, celula in enumerate(cabecalho):
        texto = normalizar_nome(str(celula or ''))
        if 'FAVORECIDO DOC' in texto:
            indices['documento'] = i
            indices['nome'] = i + 1
        elif 'EMISSAO' in texto and 'MES' in texto:
            indices['mes'] = i
        elif 'EMISSAO' in texto and 'DIA' in texto:
            indices['dia'] = i
        elif texto == 'DOCUMENTO':
            indices['numero'] = i
        elif 'OBSERVACAO' in texto:
            indices['observacao'] = i
        elif 'VALOR' in texto:
            indices['valor'] = i
    return indices


def _celula(linha, indice):
    if indice is None or indice >= len(linha):
        return ''
    valor = linha[indice]
    return '' if valor is None else valor


def _iter_tesouro(conteudo: bytes, documentos: set | None, minima: date):
    from openpyxl import load_workbook
    livro = load_workbook(io.BytesIO(conteudo), read_only=True, data_only=True)
    aba = livro.active
    indices = None
    for linha in aba.iter_rows(values_only=True):
        if indices is None:
            if any('Favorecido Doc' in str(c or '') for c in linha):
                indices = _mapear_tesouro(linha)
            continue
        bruto_num = _celula(linha, indices.get('numero'))
        if not bruto_num or 'OB' not in str(bruto_num).upper():
            continue
        observacao = str(_celula(linha, indices.get('observacao')) or '')
        dia = _data_planilha(_celula(linha, indices.get('dia')))
        if dia and dia < minima and not extrair_cancelamento(observacao):
            continue
        documento = normalizar_documento(_celula(linha, indices.get('documento')))
        interessante = (
            documentos is None
            or documento in documentos
            or extrair_codigo(observacao)
            or extrair_pcvs(observacao)
            or extrair_sei(observacao)
            or extrair_cancelamento(observacao)
        )
        if not interessante:
            continue
        try:
            valor = _valor(_celula(linha, indices.get('valor')))
        except Exception:
            continue
        yield OrdemExtraida(
            numero=numero_curto(bruto_num),
            data_emissao=dia,
            documento=documento,
            nome=str(_celula(linha, indices.get('nome')) or '')[:200],
            valor=valor,
            observacao=observacao[:500],
        )
    livro.close()


def extrair_planilha(conteudo: bytes, nome_arquivo: str = '', documentos: set | None = None, minima: date | None = None) -> list[OrdemExtraida]:
    nome = (nome_arquivo or '').lower()
    if nome.endswith('.xlsx'):
        amostra = conteudo
        from openpyxl import load_workbook
        livro = load_workbook(io.BytesIO(amostra), read_only=True, data_only=True)
        aba = livro.active
        tesouro = False
        for i, linha in enumerate(aba.iter_rows(values_only=True)):
            if any('Favorecido Doc' in str(c or '') for c in linha):
                tesouro = True
                break
            if i > 20:
                break
        livro.close()
        if tesouro:
            return list(_iter_tesouro(conteudo, documentos, minima or data_minima()))
    ordens = []
    for linha in _linhas_planilha(conteudo, nome_arquivo):
        campos = {}
        for chave, valor in linha.items():
            campo = _cabecalho(str(chave or ''))
            if campo and campo not in campos:
                campos[campo] = '' if valor is None else str(valor).strip()
        if not campos.get('numero') or not campos.get('valor'):
            continue
        try:
            valor = _valor(campos['valor'])
        except Exception:
            continue
        dia = _data_planilha(campos.get('data', ''))
        if dia and dia < (minima or data_minima()):
            continue
        ordens.append(OrdemExtraida(
            numero=numero_curto(campos['numero']),
            data_emissao=dia,
            documento=normalizar_documento(campos.get('documento', '')),
            nome=campos.get('nome', '')[:200],
            valor=valor,
            observacao=campos.get('observacao', '')[:500],
        ))
    return ordens


def extrair_pdf(conteudo: bytes) -> list[OrdemExtraida]:
    import pdfplumber
    pedacos = []
    with pdfplumber.open(io.BytesIO(conteudo)) as pdf:
        for pagina in pdf.pages:
            pedacos.append(pagina.extract_text() or '')
    return parse_conob('\n'.join(pedacos))


def _abertas():
    from apps.travel_requests.models import TravelRequest
    return TravelRequest.objects.exclude(
        status__in=('DRAFT', 'CANCELLED', 'CANCELLED_REQUESTER', 'REJECTED'),
    ).exclude(sdp_phase='CLOSED')


CODIGO_RE = re.compile(r'SAGU\s+V\d{4}-\d{4,}\s+[A-Z]{3}(?:-\d+)?', re.I)
SIGLA = {'ADIANTAMENTO': 'ADT', 'DIARIAS': 'DIA', 'ACERTO': 'ACE'}


def codigo_referencia(viagem, kind: str, ordem: int = 1) -> str:
    """Código curto e único, no formato SAGU V2026-0123 ADT."""
    achado = re.search(r'(20\d{2})-(\d+)', viagem.request_number or '')
    if achado:
        nucleo = f'V{achado.group(1)}-{int(achado.group(2)):04d}'
    else:
        nucleo = f'V{date.today().year}-{(ordem or 1):04d}'
    sigla = SIGLA[kind]
    if ordem > 1:
        sigla = f'{sigla}-{ordem}'
    return f'SAGU {nucleo} {sigla}'


def texto_para_siafi(pagamento) -> str:
    return (
        f'{pagamento.reference_code} — {pagamento.get_kind_display()} '
        f'de {pagamento.payee_name}, viagem {pagamento.travel_request.request_number}.'
    )


def _gravar_codigo(pagamento, ordem: int):
    if pagamento.reference_code:
        return
    pagamento.reference_code = codigo_referencia(pagamento.travel_request, pagamento.kind, ordem)
    pagamento.save(update_fields=['reference_code', 'updated_at'])


def sincronizar_pagamentos():
    """Garante uma parcela para diárias, adiantamento e acerto das viagens em aberto."""
    from apps.travel_requests.sdp_models import PagamentoViagem
    for viagem in _abertas().prefetch_related('beneficiaries', 'advances'):
        favorecidos = list(viagem.beneficiaries.all())
        for indice, favorecido in enumerate(favorecidos, start=1):
            cpf = somente_digitos(favorecido.cpf)
            if len(cpf) != 11:
                continue
            valor = (favorecido.total_value or Decimal('0')).quantize(CENT)
            if valor <= 0:
                continue
            pag, _ = PagamentoViagem.objects.get_or_create(
                origem=f'diarias:{favorecido.id}',
                defaults={
                    'travel_request': viagem,
                    'beneficiary': favorecido,
                    'kind': PagamentoViagem.Kind.DAILY,
                    'amount': valor,
                    'cpf': cpf,
                    'payee_name': favorecido.full_name,
                    'reference_date': viagem.departure_date,
                },
            )
            if not pag.ob_number and pag.amount != valor:
                pag.amount = valor
                pag.reference_date = viagem.departure_date
                pag.save(update_fields=['amount', 'reference_date', 'updated_at'])
            _gravar_codigo(pag, indice)
        cpf_viagem = ''
        nome_viagem = ''
        if favorecidos:
            cpf_viagem = somente_digitos(favorecidos[0].cpf)
            nome_viagem = favorecidos[0].full_name
        if len(cpf_viagem) == 11:
            for indice, adiantamento in enumerate(viagem.advances.all(), start=1):
                valor = (adiantamento.value or Decimal('0')).quantize(CENT)
                if valor <= 0:
                    continue
                pag, _ = PagamentoViagem.objects.get_or_create(
                    origem=f'adiantamento:{adiantamento.id}',
                    defaults={
                        'travel_request': viagem,
                        'beneficiary': favorecidos[0],
                        'kind': PagamentoViagem.Kind.ADVANCE,
                        'amount': valor,
                        'cpf': cpf_viagem,
                        'payee_name': nome_viagem,
                        'reference_date': viagem.departure_date,
                    },
                )
                _gravar_codigo(pag, indice)
        relatorio = getattr(viagem, 'accountability_report', None)
        if relatorio is not None and len(cpf_viagem) == 11:
            try:
                a_receber = relatorio.valor_a_receber
            except Exception:
                a_receber = Decimal('0')
            if a_receber and a_receber > 0:
                pag, _ = PagamentoViagem.objects.get_or_create(
                    origem=f'acerto:{viagem.id}',
                    defaults={
                        'travel_request': viagem,
                        'beneficiary': favorecidos[0],
                        'kind': PagamentoViagem.Kind.SETTLEMENT,
                        'amount': Decimal(a_receber).quantize(CENT),
                        'cpf': cpf_viagem,
                        'payee_name': nome_viagem,
                        'reference_date': viagem.return_date,
                    },
                )
                _gravar_codigo(pag, 1)


def _rotulo(pagamento) -> dict:
    return {
        'id': str(pagamento.id),
        'viagem': pagamento.travel_request.request_number,
        'tipo': pagamento.get_kind_display(),
        'valor': str(pagamento.amount),
        'data': pagamento.reference_date.isoformat() if pagamento.reference_date else '',
        'nome': pagamento.payee_name,
        'codigo': pagamento.reference_code or '',
    }


def _escolher(candidatos, data_ob):
    """Um só candidato, ou o mais próximo da emissão. Empate fica em dúvida."""
    if len(candidatos) == 1:
        return candidatos[0], []
    if not data_ob:
        return None, candidatos
    def distancia(pag):
        if not pag.reference_date:
            return 10**6
        return abs((pag.reference_date - data_ob).days)
    melhor = min(distancia(p) for p in candidatos)
    ganhadores = [p for p in candidatos if distancia(p) == melhor]
    if len(ganhadores) == 1:
        return ganhadores[0], []
    return None, ganhadores


def _encerrar_se_completo(viagem, profile):
    from apps.travel_requests.models import StatusChange
    from apps.travel_requests.sdp_models import PagamentoViagem
    parcelas = list(PagamentoViagem.objects.filter(travel_request=viagem))
    if not parcelas or any(not p.ob_number for p in parcelas):
        return False
    if viagem.sdp_phase == 'CLOSED':
        return False
    anterior = viagem.status
    viagem.status = viagem.StatusChoices.COMPLETED
    viagem.sdp_phase = 'CLOSED'
    viagem.payment_order = parcelas[-1].ob_number
    viagem.save(update_fields=['status', 'sdp_phase', 'payment_order', 'updated_at'])
    numeros = ', '.join(p.ob_number for p in parcelas)
    StatusChange.objects.create(
        travel_request=viagem,
        from_status=anterior,
        to_status=viagem.StatusChoices.COMPLETED,
        observation=f'Encerrada automaticamente: todas as parcelas têm OB ({numeros}).',
        changed_by=profile,
    )
    return True


def _textos_viagem(viagem) -> str:
    partes = [viagem.sdp_number or '', viagem.sei_process or '']
    relatorio = getattr(viagem, 'accountability_report', None)
    if relatorio is not None:
        partes.extend([relatorio.sdp_number or '', relatorio.report_number or ''])
    autorizacao = getattr(viagem, 'sdp_authorization', None)
    if autorizacao is not None:
        partes.append(autorizacao.number or '')
    return ' '.join(partes)


def _viagem_tem_numero(viagem, numero: int, ano: int, prefixo: str) -> bool:
    return re.search(
        rf'\b{prefixo}\s*[-:]?\s*0*{numero}\s*/\s*{ano}\b',
        _textos_viagem(viagem), re.I,
    ) is not None


def _viagem_tem_sei(viagem, sei: str) -> bool:
    processo = viagem.sei_process or ''
    if not processo or not sei:
        return False
    return processo == sei or processo.startswith(sei)


def _escolher_por_valor(pagamentos, valor, data_ob):
    """Devolve (parcelas, em_duvida). A soma vale quando nenhuma parcela sozinha fecha o valor."""
    if not pagamentos or valor is None:
        return [], False
    soma = sum((p.amount for p in pagamentos), Decimal('0'))
    iguais = [p for p in pagamentos if p.amount == valor]
    if not iguais and soma == valor:
        return pagamentos, False
    if len(pagamentos) > 1 and soma == valor and not iguais:
        return pagamentos, False
    if not iguais:
        return [], False
    if len(iguais) == 1:
        return iguais, False
    escolhido, duvidas = _escolher(iguais, data_ob)
    if escolhido is not None:
        return [escolhido], False
    return duvidas, True


def _pagamentos_do_cpf(documento):
    from apps.travel_requests.sdp_models import PagamentoViagem
    return list(
        PagamentoViagem.objects.filter(
            ob_number='', cpf=documento, travel_request__in=_abertas(),
        ).select_related('travel_request', 'travel_request__accountability_report', 'travel_request__sdp_authorization')
    )


def _cancelar_ob(numero: str, profile) -> set:
    """Tira a OB das parcelas, reabre a viagem se ela tinha sido encerrada e devolve os ids reabertos."""
    from apps.travel_requests.models import StatusChange
    from apps.travel_requests.sdp_models import LinhaImportacaoOb, PagamentoViagem
    parcelas = list(
        PagamentoViagem.objects.filter(ob_number=numero).select_related('travel_request')
    )
    viagens = {}
    for parcela in parcelas:
        parcela.ob_number = ''
        parcela.ob_date = None
        parcela.save(update_fields=['ob_number', 'ob_date', 'updated_at'])
        viagens[parcela.travel_request_id] = parcela.travel_request
    reabertas = set()
    for viagem in viagens.values():
        if viagem.sdp_phase != 'CLOSED' and viagem.status != viagem.StatusChoices.COMPLETED:
            StatusChange.objects.create(
                travel_request=viagem, from_status=viagem.status, to_status=viagem.status,
                observation=f'OB {numero} cancelada no SIAFI. A pendência deste pagamento foi reaberta.',
                changed_by=profile,
            )
            continue
        anterior = viagem.status
        viagem.status = viagem.StatusChoices.APPROVED
        viagem.sdp_phase = 'APPROVED'
        viagem.payment_order = ''
        viagem.save(update_fields=['status', 'sdp_phase', 'payment_order', 'updated_at'])
        StatusChange.objects.create(
            travel_request=viagem, from_status=anterior, to_status=viagem.StatusChoices.APPROVED,
            observation=f'OB {numero} cancelada no SIAFI. Viagem reaberta.',
            changed_by=profile,
        )
        reabertas.add(viagem.id)
    for linha in LinhaImportacaoOb.objects.filter(
        ob_number=numero, status=LinhaImportacaoOb.Status.REGISTERED,
    ).select_related('importacao'):
        linha.status = LinhaImportacaoOb.Status.CANCELLED
        linha.save(update_fields=['status', 'updated_at'])
        carga = linha.importacao
        if carga.registered_count:
            carga.registered_count = max(0, carga.registered_count - 1)
            carga.closed_count = max(0, carga.closed_count - len(reabertas))
            carga.save(update_fields=['registered_count', 'closed_count', 'updated_at'])
    return reabertas


def _casar_planilha(carga, ordem, profile, encerradas) -> bool:
    """Ordem: código SAGU, PCV/AV + CPF, SEI + CPF, CPF + valor + data."""
    from apps.travel_requests.sdp_models import LinhaImportacaoOb, PagamentoViagem
    observacao = ordem.observacao or ''
    codigo = extrair_codigo(observacao)
    if codigo:
        pag = PagamentoViagem.objects.filter(reference_code=codigo).select_related('travel_request').first()
        if pag and not pag.ob_number:
            _registrar_e_linha(carga, ordem, pag, profile, encerradas, True)
        elif pag:
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.DUPLICATE, **_base(carga, ordem))
        else:
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.MISSING, **_base(carga, ordem))
        return True
    pcvs = extrair_pcvs(observacao)
    avs = extrair_avs(observacao)
    seis = extrair_sei(observacao)
    if (pcvs or avs or seis) and ordem.documento and ordem.valor is not None:
        candidatos = _pagamentos_do_cpf(ordem.documento)
        if pcvs or avs:
            escolhidos = [
                p for p in candidatos
                if any(_viagem_tem_numero(p.travel_request, n, ano, 'PCV') for n, ano in pcvs)
                or any(_viagem_tem_numero(p.travel_request, n, ano, 'AV') for n, ano in avs)
            ]
            grupo, em_duvida = _escolher_por_valor(escolhidos, ordem.valor, ordem.data_emissao)
            if em_duvida:
                LinhaImportacaoOb.objects.create(
                    status=LinhaImportacaoOb.Status.DOUBT,
                    candidates=[_rotulo(p) for p in grupo], **_base(carga, ordem),
                )
                return True
            if grupo:
                _registrar_varios(carga, ordem, grupo, profile, encerradas)
                return True
        if seis:
            escolhidos = [p for p in candidatos if any(_viagem_tem_sei(p.travel_request, sei) for sei in seis)]
            grupo, em_duvida = _escolher_por_valor(escolhidos, ordem.valor, ordem.data_emissao)
            if em_duvida:
                LinhaImportacaoOb.objects.create(
                    status=LinhaImportacaoOb.Status.DOUBT,
                    candidates=[_rotulo(p) for p in grupo], **_base(carga, ordem),
                )
                return True
            if grupo:
                _registrar_varios(carga, ordem, grupo, profile, encerradas)
                return True
    if not ordem.documento or ordem.valor is None:
        LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.MISSING, **_base(carga, ordem))
        return True
    livres = list(
        PagamentoViagem.objects.filter(
            ob_number='', cpf=ordem.documento, amount=ordem.valor, travel_request__in=_abertas(),
        ).select_related('travel_request')
    )
    if not livres:
        status = (
            LinhaImportacaoOb.Status.IGNORED
            if not PagamentoViagem.objects.filter(
                cpf=ordem.documento, ob_number='', travel_request__in=_abertas(),
            ).exists()
            else LinhaImportacaoOb.Status.MISSING
        )
        LinhaImportacaoOb.objects.create(status=status, **_base(carga, ordem))
        return True
    escolhido, duvidas = _escolher(livres, ordem.data_emissao)
    if escolhido is None:
        LinhaImportacaoOb.objects.create(
            status=LinhaImportacaoOb.Status.DOUBT,
            candidates=[_rotulo(p) for p in duvidas], **_base(carga, ordem),
        )
        return True
    _registrar_e_linha(carga, ordem, escolhido, profile, encerradas, True)
    return True


def _base(carga, ordem):
    return dict(
        importacao=carga, ob_number=ordem.numero, issued_on=ordem.data_emissao,
        document=ordem.documento, payee_name=ordem.nome, amount=ordem.valor,
        note=(ordem.observacao or '')[:255],
    )


def _registrar_varios(carga, ordem, pagamentos, profile, encerradas):
    for pagamento in pagamentos:
        _registrar(pagamento, ordem)
        if _encerrar_se_completo(pagamento.travel_request, profile):
            encerradas.add(pagamento.travel_request_id)
    from apps.travel_requests.sdp_models import LinhaImportacaoOb
    LinhaImportacaoOb.objects.create(
        status=LinhaImportacaoOb.Status.REGISTERED, payment=pagamentos[0],
        permite_encerrar=True, **_base(carga, ordem),
    )


def _registrar(pagamento, ordem):
    pagamento.ob_number = ordem.numero
    pagamento.ob_date = ordem.data_emissao
    pagamento.save(update_fields=['ob_number', 'ob_date', 'updated_at'])


def _registrar_e_linha(carga, ordem, pagamento, profile, encerradas, permite_encerrar=True):
    from apps.travel_requests.sdp_models import LinhaImportacaoOb
    _registrar(pagamento, ordem)
    if permite_encerrar and _encerrar_se_completo(pagamento.travel_request, profile):
        encerradas.add(pagamento.travel_request_id)
    LinhaImportacaoOb.objects.create(
        importacao=carga, ob_number=ordem.numero, issued_on=ordem.data_emissao,
        document=ordem.documento, payee_name=ordem.nome or pagamento.payee_name,
        amount=ordem.valor, note=(ordem.observacao or '')[:255],
        status=LinhaImportacaoOb.Status.REGISTERED, payment=pagamento,
        permite_encerrar=permite_encerrar,
    )


def importar_ordens(conteudo: bytes, nome_arquivo: str, profile, fonte: str | None = None) -> dict:
    from apps.travel_requests.sdp_models import ImportacaoOb, LinhaImportacaoOb, PagamentoViagem
    sincronizar_pagamentos()
    fonte = fonte or fonte_pelo_arquivo(nome_arquivo)
    adaptador = fonte_ordens(fonte)
    if isinstance(adaptador, PlanilhaTesouro):
        adaptador.documentos = set(
            PagamentoViagem.objects.filter(ob_number='', travel_request__in=_abertas())
            .values_list('cpf', flat=True)
        )
        adaptador.data_minima = data_minima()
    ordens = adaptador.listar(conteudo, nome_arquivo)
    carga = ImportacaoOb.objects.create(
        source=adaptador.nome, filename=nome_arquivo or '', imported_by=profile,
    )
    encerradas = set()

    def base(ordem):
        return dict(
            importacao=carga, ob_number=ordem.numero, issued_on=ordem.data_emissao,
        document=ordem.documento, payee_name=ordem.nome, amount=ordem.valor,
        note=(ordem.observacao or '')[:255],
        )

    for ordem in ordens:
        if PagamentoViagem.objects.filter(ob_number=ordem.numero).exists():
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.DUPLICATE, **base(ordem))
            continue
        citada = extrair_cancelamento(ordem.observacao)
        if ordem.cancelada or citada:
            if citada:
                encerradas.difference_update(_cancelar_ob(citada, profile))
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.IGNORED, **base(ordem))
            continue
        if adaptador.criterio == 'cpf':
            if _casar_planilha(carga, ordem, profile, encerradas):
                continue
        if not ordem.valor or not ordem.nome:
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.MISSING, **base(ordem))
            continue
        abertos = list(
            PagamentoViagem.objects.filter(ob_number='', travel_request__in=_abertas())
            .select_related('travel_request')
        )
        do_nome = [p for p in abertos if nomes_casam(ordem.nome, p.payee_name)]
        if not do_nome:
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.IGNORED, **base(ordem))
            continue
        do_valor = [p for p in do_nome if p.amount == ordem.valor]
        if not do_valor:
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.MISSING, **base(ordem))
            continue
        escolhido, duvidas = _escolher(do_valor, ordem.data_emissao)
        lista = [escolhido] if escolhido is not None else duvidas
        LinhaImportacaoOb.objects.create(
            status=LinhaImportacaoOb.Status.REVIEW,
            candidates=[_rotulo(p) for p in lista],
            permite_encerrar=len(lista) == 1,
            **base(ordem),
        )
    contagem = {
        'registradas': carga.linhas.filter(status='REGISTRADA').count(),
        'encerradas': len(encerradas),
        'duvidas': carga.linhas.filter(status='DUVIDA').count(),
        'conferencia': carga.linhas.filter(status='CONFERENCIA').count(),
        'nao_encontradas': carga.linhas.filter(status='NAO_ENCONTRADA').count(),
        'ignoradas': carga.linhas.filter(status='IGNORADA').count(),
        'duplicadas': carga.linhas.filter(status='DUPLICADA').count(),
    }
    carga.registered_count = contagem['registradas']
    carga.closed_count = contagem['encerradas']
    carga.doubt_count = contagem['duvidas']
    carga.conference_count = contagem['conferencia']
    carga.missing_count = contagem['nao_encontradas']
    carga.ignored_count = contagem['ignoradas']
    carga.save()
    return {'id': str(carga.id), **contagem}


def vincular_linha(linha, pagamento, profile):
    from apps.travel_requests.sdp_models import LinhaImportacaoOb, PagamentoViagem
    if linha.status not in (LinhaImportacaoOb.Status.DOUBT, LinhaImportacaoOb.Status.REVIEW):
        raise ValueError('Só uma OB em dúvida ou em conferência pode ser vinculada à mão.')
    if PagamentoViagem.objects.filter(ob_number=linha.ob_number).exists():
        raise ValueError('Esta OB já foi registrada.')
    ids = {item['id'] for item in (linha.candidates or [])}
    if str(pagamento.id) not in ids:
        raise ValueError('Este pagamento não é um dos casamentos possíveis.')
    if pagamento.ob_number:
        raise ValueError('Este pagamento já tem OB.')
    ordem = OrdemExtraida(
        numero=linha.ob_number, data_emissao=linha.issued_on, documento=linha.document,
        nome=linha.payee_name, valor=linha.amount, observacao=linha.note,
    )
    era_conferencia = linha.status == LinhaImportacaoOb.Status.REVIEW
    _registrar(pagamento, ordem)
    encerrou = False
    if linha.permite_encerrar:
        encerrou = _encerrar_se_completo(pagamento.travel_request, profile)
    linha.status = LinhaImportacaoOb.Status.REGISTERED
    linha.payment = pagamento
    linha.save(update_fields=['status', 'payment', 'updated_at'])
    if encerrou:
        linha.importacao.closed_count += 1
    if era_conferencia:
        linha.importacao.conference_count = max(0, linha.importacao.conference_count - 1)
    else:
        linha.importacao.doubt_count = max(0, linha.importacao.doubt_count - 1)
    linha.importacao.registered_count += 1
    linha.importacao.save()
    return linha
