"""
Payload da tela Nova SV do SDP legado e o mapa de rótulos do botão Preencher SV.

O SDP da Sede não tem API. O SAGU monta os dados; a pessoa copia um texto
`SAGU-SDP:v1:<base64>` e o botão Preencher SV preenche a tela. Ela
mesma clica em Encaminhar e cola o número da SV de volta.
"""
import base64
import copy
import json
import re
import unicodedata
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from django.utils import timezone

from apps.users.models import UserProfile

from .models import TravelRequest
from .sdp_models import SdpRotuloMapa, TravelObjective

PREFIXO = 'SAGU-SDP:v1:'
PADRAO_NUMERO_SV = re.compile(r'^[A-Z]{2,12}-\d{6}/\d{4}$')
CAMINHO_MAPA = Path(__file__).resolve().parent / 'mapa_rotulos_sdp.json'

# Nomes que o mapeamento de 11/12/2026 citou. O catálogo do SDP tem cerca
# de 56; o restante entra em TravelObjective (Configuração), sem inventar nome.
OBJETIVOS_SDP = (
    'Campanha',
    'Colheita',
    'Comemoração',
    'Concurso',
    'Condução de veículo',
    'Conferência',
    'Congresso',
    'Consultoria/assessoria',
    'Curso/treinamento/palestra',
    'Dia-de-campo',
    'Estágio',
    'Exposição',
    'Feira',
    'Fórum',
    'Inauguração',
)

# Palavra no texto livre do SAGU → nome conhecido do SDP. A mais específica vem antes.
REGRAS_OBJETIVO = (
    ('dia de campo', 'Dia-de-campo'),
    ('consultoria', 'Consultoria/assessoria'),
    ('assessoria', 'Consultoria/assessoria'),
    ('treinamento', 'Curso/treinamento/palestra'),
    ('capacitacao', 'Curso/treinamento/palestra'),
    ('palestra', 'Curso/treinamento/palestra'),
    ('workshop', 'Curso/treinamento/palestra'),
    ('oficina', 'Curso/treinamento/palestra'),
    ('curso', 'Curso/treinamento/palestra'),
    ('congresso', 'Congresso'),
    ('simposio', 'Congresso'),
    ('conferencia', 'Conferência'),
    ('colheita', 'Colheita'),
    ('campanha', 'Campanha'),
    ('comemoracao', 'Comemoração'),
    ('aniversario', 'Comemoração'),
    ('concurso', 'Concurso'),
    ('conducao de veiculo', 'Condução de veículo'),
    ('motorista', 'Condução de veículo'),
    ('estagio', 'Estágio'),
    ('exposicao', 'Exposição'),
    ('mostra', 'Exposição'),
    ('feira', 'Feira'),
    ('forum', 'Fórum'),
    ('inauguracao', 'Inauguração'),
)

AVISO_OBJETIVO = (
    'O objetivo do SAGU não casou com um nome da lista do SDP. '
    'Escolha o objetivo na tela do SDP.'
)

TIPO_FAVORECIDO = {
    'EMPLOYEE': 'Empregado',
    'COLLABORATOR': 'Colaborador Brasileiro',
    'COLLAB_BR': 'Colaborador Brasileiro',
    'COLLAB_FOREIGN': 'Colaborador Estrangeiro',
    'RELEASED': 'Colaborador Brasileiro',
    'SPONSORED': 'Colaborador Brasileiro',
    'EXTERNAL': 'Colaborador Brasileiro',
}

ONUS_EMBRAPA = {TravelRequest.CostType.EMBRAPA_COST}


def chave_texto(texto: str) -> str:
    """Minúsculas, sem acento, só letras e números separados por espaço."""
    base = unicodedata.normalize('NFD', texto or '')
    base = ''.join(c for c in base if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9]+', ' ', base.lower()).strip()


def _contem(texto_chave: str, frase_chave: str) -> bool:
    if not frase_chave or not texto_chave:
        return False
    return f' {frase_chave} ' in f' {texto_chave} '


def catalogo_objetivos() -> list[str]:
    nomes = list(OBJETIVOS_SDP)
    for nome in TravelObjective.objects.filter(active=True).values_list('name', flat=True):
        if nome and nome not in nomes:
            nomes.append(nome)
    return nomes


def mapear_objetivo(texto: str, nome_cadastrado: str = '', catalogo=None) -> tuple[str, str]:
    """
    Devolve (nome no SDP, aviso). Aviso vazio quando houve casamento.
    Não inventa nome fora do catálogo conhecido ou cadastrado.
    """
    nomes = list(catalogo) if catalogo is not None else catalogo_objetivos()
    por_chave = {}
    for nome in nomes:
        por_chave.setdefault(chave_texto(nome), nome)

    cadastrado = (nome_cadastrado or '').strip()
    if cadastrado and chave_texto(cadastrado) in por_chave:
        return por_chave[chave_texto(cadastrado)], ''

    bruto = (texto or '').strip()
    if bruto and chave_texto(bruto) in por_chave:
        return por_chave[chave_texto(bruto)], ''

    texto_chave = chave_texto(bruto or cadastrado)
    melhor = ''
    melhor_nome = ''
    for nome in nomes:
        frase = chave_texto(nome)
        if _contem(texto_chave, frase) and len(frase) > len(melhor):
            melhor = frase
            melhor_nome = nome
    if melhor_nome:
        return melhor_nome, ''

    for palavra, destino in REGRAS_OBJETIVO:
        if not _contem(texto_chave, chave_texto(palavra)):
            continue
        if destino in nomes or chave_texto(destino) in por_chave:
            return por_chave.get(chave_texto(destino), destino), ''
    return '', AVISO_OBJETIVO


def normalizar_numero_sv_sdp(valor) -> str:
    texto = (valor or '').strip().upper()
    if not texto:
        return ''
    if not PADRAO_NUMERO_SV.match(texto):
        raise ValueError(
            'Número da SV inválido. Use o formato UNIDADE-NNNNNN/AAAA, '
            'por exemplo CNPMF-000004/2026.'
        )
    return texto


def registrar_numero_sv_sdp(travel: TravelRequest, valor) -> TravelRequest:
    numero = normalizar_numero_sv_sdp(valor)
    if numero == (travel.numero_sv_sdp or ''):
        return travel
    travel.numero_sv_sdp = numero
    travel.numero_sv_sdp_em = timezone.now() if numero else None
    travel.save(update_fields=['numero_sv_sdp', 'numero_sv_sdp_em', 'updated_at'])
    return travel


def formatar_quantidade(valor) -> str:
    """Quantidade de diárias em passos de 0,5. Vazio se não houver valor."""
    if valor is None or valor == '':
        return ''
    q = Decimal(str(valor))
    if q < 0:
        q = Decimal('0')
    passos = (q * 2).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    q = (passos / Decimal('2')).quantize(Decimal('0.1'))
    if q == q.to_integral():
        return str(int(q))
    return f'{q:.1f}'.replace('.', ',')


def formatar_valor(valor) -> str:
    if valor is None or valor == '':
        return ''
    q = Decimal(str(valor)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return f'{q:.2f}'.replace('.', ',')


def formatar_cpf(cpf: str) -> str:
    digitos = re.sub(r'\D', '', cpf or '')
    if len(digitos) != 11:
        return (cpf or '').strip()
    return f'{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}'


def _iso(data) -> str:
    return data.isoformat() if data else ''


def _br(data) -> str:
    return data.strftime('%d/%m/%Y') if data else ''


def _primeiro(*valores) -> str:
    for valor in valores:
        if valor is None:
            continue
        texto = str(valor).strip()
        if texto:
            return texto
    return ''


def _tipo_favorecido(travel, favorecido) -> str:
    if favorecido is not None:
        return TIPO_FAVORECIDO.get(favorecido.beneficiary_type, 'Empregado')
    return TIPO_FAVORECIDO.get(travel.employee_type, 'Empregado')


def _onus(travel) -> str:
    if travel.cost_type in ONUS_EMBRAPA:
        return 'Ônus da Embrapa'
    return 'Sem Ônus'


def _meio(travel) -> str:
    if travel.transport_means:
        from .meios_sdp import rotulo_meio
        return rotulo_meio(travel.transport_means) or travel.get_transport_means_display()
    if travel.trip_type == TravelRequest.TripType.AIR or travel.needs_flights:
        return 'Aéreo'
    if travel.trip_type in (
        TravelRequest.TripType.PRIVATE_VEHICLE,
        TravelRequest.TripType.RENTED_OR_TAXI,
        TravelRequest.TripType.EMBRAPA_WITH_SLT,
        TravelRequest.TripType.EMBRAPA_NO_SLT,
        TravelRequest.TripType.CARGO_OUT,
    ):
        return 'Rodoviário'
    return ''


def _ordenador(travel) -> str:
    decisao = (
        travel.approval_decisions
        .filter(required_role='DIRECTOR', decision='APPROVED')
        .select_related('actor')
        .order_by('-decided_at', '-created_at')
        .first()
    )
    if decisao is not None and decisao.actor_id:
        return decisao.actor.full_name
    diretor = (
        UserProfile.objects.filter(profile_role='DIRECTOR', is_active=True)
        .order_by('full_name')
        .first()
    )
    return diretor.full_name if diretor else ''


def _custo(travel) -> tuple[str, str, str, str]:
    conf = travel.quota_confirmations.order_by('-created_at').first()
    linha = None
    if travel.research_activity_id:
        linha = travel.research_activity.budget_lines.filter(active=True).order_by('code').first()
    orcamento = None
    favorecido = travel.beneficiaries.order_by('created_at').first()
    if favorecido is not None:
        orcamento = getattr(favorecido, 'budget', None)
    unidade = _primeiro(
        getattr(conf, 'executing_unit', ''),
        getattr(linha, 'executing_unit', ''),
        getattr(travel.requester, 'unit', ''),
        'CNPMF',
    )
    plano = _primeiro(
        getattr(conf, 'action_plan', ''),
        getattr(linha, 'action_plan', ''),
        travel.research_activity.code if travel.research_activity_id else '',
        travel.project_code,
    )
    centro = _primeiro(
        getattr(conf, 'cost_center', ''),
        getattr(linha, 'cost_center', ''),
    )
    fonte = _primeiro(
        getattr(conf, 'source_confirmation', '') or getattr(conf, 'source_request', ''),
        getattr(linha, 'funding_source', ''),
        getattr(orcamento, 'funding_source', '') if orcamento is not None else '',
        travel.funding_source,
    )
    return unidade, plano, centro, fonte


def _localidade(travel, favorecido) -> str:
    if favorecido is not None and favorecido.city:
        return favorecido.city
    if travel.destination_id:
        return str(travel.destination)
    return ''


def _diarias(travel, favorecidos) -> list[dict]:
    justificativa = (travel.exceptionality_justification or '').strip()
    linhas = []
    for favorecido in favorecidos:
        if not favorecido.daily_quantity:
            continue
        inicio = favorecido.start_date
        fim = favorecido.end_date
        linhas.append({
            'localidade': _localidade(travel, favorecido),
            'periodo_inicio': _iso(inicio),
            'periodo_fim': _iso(fim),
            'periodo': _primeiro(f'{_br(inicio)} a {_br(fim)}' if inicio and fim else ''),
            'quantidade': formatar_quantidade(favorecido.daily_quantity),
            'valor_base': formatar_valor(favorecido.daily_rate),
            'fator': _fator(favorecido.daily_factor),
            'justificativa': justificativa,
        })
    if linhas or not travel.daily_quantity:
        return linhas
    return [{
        'localidade': _localidade(travel, None),
        'periodo_inicio': _iso(travel.departure_date),
        'periodo_fim': _iso(travel.return_date),
        'periodo': f'{_br(travel.departure_date)} a {_br(travel.return_date)}',
        'quantidade': formatar_quantidade(travel.daily_quantity),
        'valor_base': '',
        'fator': '',
        'justificativa': justificativa,
    }]


def _fator(valor) -> str:
    if valor is None or valor == '':
        return ''
    texto = formatar_quantidade(valor)
    return texto or ''


def _trechos(travel, favorecido=None) -> list[dict]:
    from django.db.models import Q
    vistos = set()
    trechos = []

    def acrescentar(origem, destino, data, cia='', voo='', observacao='', valor=''):
        chave = (origem or '', destino or '', _iso(data), cia or '', voo or '')
        if chave in vistos or not (origem or destino):
            return
        vistos.add(chave)
        trechos.append({
            'origem': origem or '',
            'destino': destino or '',
            'data': _iso(data),
            'cia': cia or '',
            'voo': voo or '',
            'observacao': observacao or '',
            'valor': formatar_valor(valor) if valor not in (None, '') else '',
        })

    bilhetes = travel.tickets.all()
    if favorecido is not None:
        bilhetes = bilhetes.filter(Q(beneficiary=favorecido) | Q(beneficiary__isnull=True))
    for trecho in bilhetes.order_by('flight_date', 'created_at'):
        acrescentar(
            trecho.origin, trecho.destination, trecho.flight_date,
            getattr(trecho, 'airline', ''), getattr(trecho, 'flight_number', ''),
            trecho.notes, trecho.estimated_value,
        )
    if favorecido is None:
        for rt in travel.transport_requests.order_by('flight_date', 'created_at'):
            acrescentar(rt.origin_airport, rt.destination_airport, rt.flight_date)
    return trechos


def _valor_bt(travel, favorecidos) -> str:
    from decimal import Decimal
    total = Decimal('0')
    achou = False
    bilhetes = travel.tickets.all()
    if len(favorecidos) == 1:
        from django.db.models import Q
        bilhetes = bilhetes.filter(Q(beneficiary=favorecidos[0]) | Q(beneficiary__isnull=True))
    for trecho in bilhetes:
        if trecho.estimated_value is not None:
            total += trecho.estimated_value
            achou = True
    return formatar_valor(total) if achou else ''


def _roteiro(travel) -> str:
    if travel.itinerary:
        return travel.itinerary
    destino = str(travel.destination) if travel.destination_id else ''
    origem = '/'.join(p for p in (travel.origin_city, travel.origin_state) if p)
    if origem and destino:
        return f'{origem} - {destino}'
    return origem or destino


def id_linha_viagem(travel: TravelRequest) -> str:
    return f'viagem:{travel.id}'


def id_linha_viajante(favorecido) -> str:
    return f'viajante:{favorecido.id}'


def montar_payload_nova_sv(travel: TravelRequest, favorecido=None) -> dict:
    """JSON dos campos da tela Nova SV. Datas em AAAA-MM-DD; o botão Preencher SV mostra DD/MM/AAAA."""
    todos = list(travel.beneficiaries.order_by('created_at'))
    if favorecido is not None:
        favorecidos = [favorecido]
        id_linha = id_linha_viajante(favorecido)
    else:
        favorecidos = todos
        id_linha = id_linha_viajante(todos[0]) if len(todos) == 1 else id_linha_viagem(travel)
    principal = favorecidos[0] if favorecidos else None
    cadastrado = travel.travel_objective.name if travel.travel_objective_id else ''
    objetivo, aviso = mapear_objetivo(travel.objective or '', cadastrado)
    unidade, plano, centro, fonte = _custo(travel)
    partes = []
    if (travel.observations or '').strip():
        partes.append(travel.observations.strip())
    retroativa = (getattr(travel, 'retroactive_justification', '') or '').strip()
    if retroativa and retroativa not in partes:
        partes.append(retroativa)
    observacoes = '\n'.join(partes)
    avisos = []
    if (
        travel.departure_date
        and travel.departure_date < timezone.localdate()
        and not retroativa
    ):
        avisos.append(
            'A data de ida é anterior a hoje e o SAGU não tem justificativa de viagem retroativa.'
        )
    if aviso:
        avisos.append(aviso)
        observacoes = f'{observacoes}\n{aviso}'.strip() if observacoes else aviso

    internacional = bool(travel.destination_id and travel.destination.is_international)
    return {
        'versao': 'v1',
        'viagem_id': str(travel.id),
        'id_linha': id_linha,
        'numero_sav': travel.request_number or '',
        'campos': {
            'tipo_viagem': 'Internacional' if internacional else 'Nacional',
            'tipo_favorecido': _tipo_favorecido(travel, principal),
            'onus': _onus(travel),
            'unidade_gestora': _primeiro(getattr(travel.requester, 'unit', ''), 'CNPMF'),
            'matricula': _primeiro(
                getattr(principal, 'registration_number', ''),
                travel.requester.registration_number,
            ),
            'cpf': formatar_cpf(getattr(principal, 'cpf', '') or ''),
            'passaporte': (getattr(principal, 'passport', '') or '').strip(),
            'nome_favorecido': _primeiro(
                getattr(principal, 'full_name', ''),
                travel.requester.full_name,
            ),
            'objetivo': objetivo,
            'ordenador': _ordenador(travel),
            'unidade_executora': unidade,
            'plano_acao': plano,
            'centro_custo': centro,
            'fonte_recurso': fonte,
            'meio_transporte': _meio(travel) or 'Aéreo',
            'valor_estimado_bt': _valor_bt(travel, favorecidos),
            'periodo_inicio': _iso(travel.departure_date),
            'periodo_fim': _iso(travel.return_date),
            'roteiro': _roteiro(travel),
            'descricao': (travel.objective or '').strip(),
            'observacoes': observacoes,
        },
        'objetivos': [{'descricao': objetivo}] if objetivo else [],
        'diarias': _diarias(travel, favorecidos),
        'adiantamentos': [
            {
                'natureza': item.get_nature_display(),
                'justificativa': (item.justification or '').strip(),
                'valor': formatar_valor(item.value),
            }
            for item in travel.advances.order_by('created_at')
        ],
        'trechos': _trechos(travel, favorecido if favorecido is not None else None),
        'avisos': avisos,
    }


def texto_area_transferencia(payload: dict) -> str:
    bruto = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    return PREFIXO + base64.b64encode(bruto).decode('ascii')


def mapa_padrao() -> dict:
    with CAMINHO_MAPA.open(encoding='utf-8') as arquivo:
        return json.load(arquivo)


def _mesclar(padrao: dict, salvo: dict) -> dict:
    resultado = copy.deepcopy(padrao)
    if isinstance(salvo.get('campos'), dict):
        resultado.setdefault('campos', {}).update(salvo['campos'])
    if isinstance(salvo.get('grupos'), dict):
        resultado.setdefault('grupos', {})
        for nome, grupo in salvo['grupos'].items():
            if not isinstance(grupo, dict) or nome not in resultado['grupos']:
                resultado['grupos'][nome] = grupo
                continue
            atual = resultado['grupos'][nome]
            if 'ancoras' in grupo:
                atual['ancoras'] = grupo['ancoras']
            if isinstance(grupo.get('colunas'), dict):
                atual.setdefault('colunas', {}).update(grupo['colunas'])
    if isinstance(salvo.get('seletores'), dict):
        resultado.setdefault('seletores', {}).update(salvo['seletores'])
    return resultado


def mapa_efetivo() -> tuple[dict, bool]:
    padrao = mapa_padrao()
    salvo = SdpRotuloMapa.objects.order_by('-updated_at').first()
    if salvo is None or not salvo.mapa:
        return padrao, False
    return _mesclar(padrao, salvo.mapa), True


def _validar_spec(spec, nome: str):
    if isinstance(spec, list):
        if not all(isinstance(item, str) and item.strip() for item in spec):
            raise ValueError(f'{nome}: os rótulos precisam ser textos. Lista vazia desliga o campo.')
        return
    if isinstance(spec, dict):
        rotulos = spec.get('rotulos', [])
        seletor = spec.get('seletor', '')
        if not isinstance(rotulos, list) or not all(isinstance(item, str) for item in rotulos):
            raise ValueError(f'{nome}: "rotulos" precisa ser uma lista de textos.')
        if not isinstance(seletor, str):
            raise ValueError(f'{nome}: "seletor" precisa ser um texto.')
        return
    raise ValueError(f'{nome}: use uma lista de rótulos ou um objeto com rotulos e seletor.')


def validar_mapa(mapa) -> dict:
    if not isinstance(mapa, dict):
        raise ValueError('O mapa precisa ser um objeto JSON.')
    campos = mapa.get('campos', {})
    grupos = mapa.get('grupos', {})
    if not isinstance(campos, dict) or not isinstance(grupos, dict):
        raise ValueError('Use as chaves "campos" e "grupos".')
    for chave, spec in campos.items():
        _validar_spec(spec, chave)
    for nome, grupo in grupos.items():
        if not isinstance(grupo, dict):
            raise ValueError(f'Grupo {nome} inválido.')
        ancoras = grupo.get('ancoras', [])
        if not isinstance(ancoras, list) or not all(isinstance(item, str) and item.strip() for item in ancoras):
            raise ValueError(f'Âncoras do grupo {nome} devem ser uma lista de textos.')
        colunas = grupo.get('colunas', {})
        if not isinstance(colunas, dict):
            raise ValueError(f'Colunas do grupo {nome} inválidas.')
        for coluna, spec in colunas.items():
            _validar_spec(spec, f'{nome}.{coluna}')
    seletores = mapa.get('seletores', {})
    if seletores and not isinstance(seletores, dict):
        raise ValueError('"seletores" precisa ser um objeto.')
    if isinstance(seletores, dict):
        for chave, seletor in seletores.items():
            if not isinstance(seletor, str):
                raise ValueError(f'Seletor de {chave} precisa ser um texto.')
    return mapa


def salvar_mapa_rotulos(mapa) -> dict:
    limpo = validar_mapa(mapa)
    registro = SdpRotuloMapa.objects.order_by('-updated_at').first()
    if registro is None:
        SdpRotuloMapa.objects.create(mapa=limpo)
    else:
        registro.mapa = limpo
        registro.save(update_fields=['mapa', 'updated_at'])
    return mapa_efetivo()[0]


def restaurar_mapa_rotulos() -> dict:
    SdpRotuloMapa.objects.all().delete()
    return mapa_padrao()


def resposta_mapa() -> dict:
    mapa, personalizado = mapa_efetivo()
    return {'mapa': mapa, 'padrao': mapa_padrao(), 'personalizado': personalizado}
