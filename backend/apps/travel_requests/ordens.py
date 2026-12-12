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

    def listar(self, conteudo: bytes = b'', nome_arquivo: str = '') -> list[OrdemExtraida]:
        return extrair_planilha(conteudo, nome_arquivo)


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


def _valor(token: str) -> Decimal:
    token = (token or '').strip().replace('R$', '').strip()
    if ',' in token:
        token = token.replace('.', '').replace(',', '.')
    return Decimal(token).quantize(CENT, ROUND_HALF_UP)


def _data_planilha(token: str) -> date | None:
    token = (token or '').strip()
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


def _linhas_planilha(conteudo: bytes, nome_arquivo: str) -> list[dict]:
    nome = (nome_arquivo or '').lower()
    if nome.endswith('.xlsx'):
        from openpyxl import load_workbook
        livro = load_workbook(io.BytesIO(conteudo), data_only=True)
        aba = livro.active
        bruto = list(aba.iter_rows(values_only=True))
        if not bruto:
            return []
        cabecalhos = [str(c or '') for c in bruto[0]]
        return [dict(zip(cabecalhos, linha)) for linha in bruto[1:]]
    texto = conteudo.decode('utf-8-sig')
    amostra = texto.splitlines()[0] if texto.splitlines() else ''
    leitor = csv.DictReader(io.StringIO(texto), delimiter=';' if ';' in amostra else ',')
    return list(leitor)


def extrair_planilha(conteudo: bytes, nome_arquivo: str = '') -> list[OrdemExtraida]:
    ordens = []
    for linha in _linhas_planilha(conteudo, nome_arquivo):
        campos = {}
        for chave, valor in linha.items():
            campo = _cabecalho(str(chave or ''))
            if campo and campo not in campos:
                campos[campo] = '' if valor is None else str(valor).strip()
        if not campos.get('numero') or not campos.get('valor'):
            continue
        numero = campos['numero'].upper().replace(' ', '')
        if re.fullmatch(r'\d{6}', numero):
            numero = f'{date.today().year}OB{numero}'
        elif not re.fullmatch(r'20\d{2}OB\d{4,8}', numero):
            numero = re.sub(r'[^0-9A-Z]', '', numero)
        documento = somente_digitos(campos.get('documento', ''))
        try:
            valor = _valor(campos['valor'])
        except Exception:
            continue
        ordens.append(OrdemExtraida(
            numero=numero,
            data_emissao=_data_planilha(campos.get('data', '')),
            documento=documento,
            nome=campos.get('nome', '')[:200],
            valor=valor,
            observacao=campos.get('observacao', '')[:255],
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


def extrair_codigo(observacao: str) -> str:
    achado = CODIGO_RE.search(observacao or '')
    if not achado:
        return ''
    return re.sub(r'\s+', ' ', achado.group(0)).upper()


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
        amount=ordem.valor, note=ordem.observacao,
        status=LinhaImportacaoOb.Status.REGISTERED, payment=pagamento,
        permite_encerrar=permite_encerrar,
    )


def importar_ordens(conteudo: bytes, nome_arquivo: str, profile, fonte: str | None = None) -> dict:
    from apps.travel_requests.sdp_models import ImportacaoOb, LinhaImportacaoOb, PagamentoViagem
    sincronizar_pagamentos()
    fonte = fonte or fonte_pelo_arquivo(nome_arquivo)
    adaptador = fonte_ordens(fonte)
    ordens = adaptador.listar(conteudo, nome_arquivo)
    carga = ImportacaoOb.objects.create(
        source=adaptador.nome, filename=nome_arquivo or '', imported_by=profile,
    )
    encerradas = set()

    def base(ordem):
        return dict(
            importacao=carga, ob_number=ordem.numero, issued_on=ordem.data_emissao,
            document=ordem.documento, payee_name=ordem.nome, amount=ordem.valor,
            note=ordem.observacao,
        )

    for ordem in ordens:
        if PagamentoViagem.objects.filter(ob_number=ordem.numero).exists():
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.DUPLICATE, **base(ordem))
            continue
        if ordem.cancelada:
            LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.IGNORED, **base(ordem))
            continue
        if adaptador.criterio == 'cpf':
            codigo = extrair_codigo(ordem.observacao)
            if codigo:
                pag = PagamentoViagem.objects.filter(reference_code=codigo).select_related('travel_request').first()
                if pag and not pag.ob_number:
                    _registrar_e_linha(carga, ordem, pag, profile, encerradas, True)
                elif pag:
                    LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.DUPLICATE, **base(ordem))
                else:
                    LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.MISSING, **base(ordem))
                continue
            if not ordem.documento or not ordem.valor:
                LinhaImportacaoOb.objects.create(status=LinhaImportacaoOb.Status.MISSING, **base(ordem))
                continue
            livres = list(
                PagamentoViagem.objects.filter(
                    ob_number='', cpf=ordem.documento, amount=ordem.valor,
                    travel_request__in=_abertas(),
                ).select_related('travel_request')
            )
            if not livres:
                status = (
                    LinhaImportacaoOb.Status.IGNORED
                    if not PagamentoViagem.objects.filter(cpf=ordem.documento, ob_number='', travel_request__in=_abertas()).exists()
                    else LinhaImportacaoOb.Status.MISSING
                )
                LinhaImportacaoOb.objects.create(status=status, **base(ordem))
                continue
            escolhido, duvidas = _escolher(livres, ordem.data_emissao)
            if escolhido is None:
                LinhaImportacaoOb.objects.create(
                    status=LinhaImportacaoOb.Status.DOUBT,
                    candidates=[_rotulo(p) for p in duvidas], **base(ordem),
                )
                continue
            _registrar_e_linha(carga, ordem, escolhido, profile, encerradas, True)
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
