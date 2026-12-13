"""
Regras do grupo de viagem: quem viaja junto, o veículo único e o saldo.

Reaproveita solicitação, favorecido, adiantamento, passagem, atividade
orçamentária e a requisição de veículo que a frota já usa.
"""
from datetime import date, datetime, time
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import ObjectDoesNotExist

from core.models import SystemConfig

from .grupos import VIAGEM_COM_VEICULO, GrupoMembro, GrupoViagem

CHAVE_SALDO = 'SALDO_INSUFICIENTE'
INATIVAS = ('REJECTED', 'CANCELLED', 'CANCELLED_REQUESTER')


class GrupoErro(Exception):
    """Erro mostrado ao solicitante. `alerta` marca o caso da pessoa em dois grupos."""

    def __init__(self, mensagem, alerta=False):
        self.mensagem = mensagem
        self.alerta = alerta
        super().__init__(mensagem)


class SaldoInsuficiente(Exception):
    def __init__(self, conferencia):
        self.conferencia = conferencia
        super().__init__(conferencia.get('mensagem') or 'Saldo insuficiente.')


def _dinheiro(valor):
    if valor is None or valor == '':
        return Decimal('0.00')
    texto = str(valor).strip().replace(' ', '')
    if ',' in texto and '.' in texto:
        texto = texto.replace('.', '').replace(',', '.')
    elif ',' in texto:
        texto = texto.replace(',', '.')
    return Decimal(texto).quantize(Decimal('0.01'))


def _data(valor):
    if not valor:
        return None
    if isinstance(valor, datetime):
        return valor.date()
    if isinstance(valor, date):
        return valor
    return date.fromisoformat(str(valor)[:10])


def _hora(valor):
    if not valor:
        return None
    if isinstance(valor, time):
        return valor
    texto = str(valor).strip()
    if len(texto) == 5:
        texto += ':00'
    return datetime.strptime(texto, '%H:%M:%S').time()


def _digitos(texto):
    return ''.join(c for c in (texto or '') if c.isdigit())


def _nome(texto):
    return ' '.join((texto or '').strip().lower().split())


def modo_saldo() -> str:
    valor = (SystemConfig.get_value(CHAVE_SALDO, 'bloquear') or 'bloquear').strip().lower()
    return 'alertar' if valor == 'alertar' else 'bloquear'


def definir_modo_saldo(modo: str) -> str:
    modo = 'alertar' if (modo or '').strip().lower() == 'alertar' else 'bloquear'
    SystemConfig.objects.update_or_create(
        config_key=CHAVE_SALDO,
        defaults={
            'config_value': modo,
            'description': 'Quando o saldo não cobre o custo: bloquear o envio ou só alertar.',
        },
    )
    return modo


def membro_de(travel):
    if travel is None or not getattr(travel, 'pk', None):
        return None
    try:
        return travel.grupo_membro
    except ObjectDoesNotExist:
        return None


def grupo_id(travel):
    membro = membro_de(travel)
    return membro.grupo_id if membro else None


def mesmo_grupo(uma, outra) -> bool:
    gid = grupo_id(uma)
    return bool(gid and gid == grupo_id(outra))


def janela_ocupacao(travel):
    """Do primeiro embarque ao último retorno. Sem grupo, usa a própria viagem."""
    if travel is None:
        return None, None
    membro = membro_de(travel)
    if membro is None:
        return travel.departure_date, travel.return_date
    grupo = membro.grupo
    inicios = [grupo.departure_date]
    fins = [grupo.return_date]
    for item in grupo.membros.all():
        inicios.append(item.inicio)
        fins.append(item.fim)
    return min(d for d in inicios if d), max(d for d in fins if d)


def _chaves_de_viajante(dados, travel=None):
    """Identidade da pessoa: perfil, CPF ou, na falta dos dois, o nome."""
    perfis, cpfs, nomes = set(), set(), set()
    if dados:
        if dados.get('profile'):
            perfis.add(str(dados['profile']))
        cpf = _digitos(dados.get('cpf'))
        if cpf:
            cpfs.add(cpf)
        if dados.get('full_name'):
            nomes.add(_nome(dados['full_name']))
    if travel is not None:
        for favorecido in travel.beneficiaries.all():
            if favorecido.profile_id:
                perfis.add(str(favorecido.profile_id))
            cpf = _digitos(favorecido.cpf)
            if cpf:
                cpfs.add(cpf)
            if favorecido.full_name:
                nomes.add(_nome(favorecido.full_name))
        if not perfis and not cpfs and not nomes and travel.requester_id:
            perfis.add(str(travel.requester_id))
            nomes.add(_nome(travel.requester.full_name))
    return perfis, cpfs, nomes


def _mesma_pessoa(a, b) -> bool:
    pa, ca, na = a
    pb, cb, nb = b
    if pa and pb and pa & pb:
        return True
    if ca and cb:
        return bool(ca & cb)
    return bool(na and nb and na & nb)


def _sobrepoe(a1, a2, b1, b2) -> bool:
    if not all([a1, a2, b1, b2]):
        return False
    return a1 <= b2 and b1 <= a2


def _cruza_grupo(inicio, fim, grupo) -> bool:
    return _sobrepoe(inicio, fim, grupo.departure_date, grupo.return_date)


def _fmt(dia):
    return dia.strftime('%d/%m/%Y') if dia else '—'


def _moeda(valor):
    texto = f'{Decimal(valor):,.2f}'
    return 'R$ ' + texto.replace(',', 'X').replace('.', ',').replace('X', '.')


def _q(valor):
    return Decimal(valor or 0).quantize(Decimal('0.01'))


def _partes(travel):
    """Diárias (e adicionais do favorecido), adiantamentos e passagens estimadas."""
    diarias = _q(travel.total_beneficiaries_value)
    outras = Decimal('0.00')
    if diarias == 0:
        diarias = _q(travel.estimated_daily_total)
        outras = _q(travel.other_expenses_value)
    adiantamentos = _q(sum((a.value or Decimal('0') for a in travel.advances.all()), Decimal('0')))
    passagens = _q(sum((t.estimated_value or Decimal('0') for t in travel.tickets.all()), Decimal('0')))
    return {
        'diarias': diarias,
        'adiantamentos': _q(adiantamentos + outras),
        'passagens': passagens,
        'custo': _q(diarias + outras + adiantamentos + passagens),
    }


def _saldo_atividade(atividade):
    if atividade is None:
        return None, '', ''
    from .models import BudgetLine
    linha = (
        BudgetLine.objects.filter(activity=atividade, active=True).order_by('code').first()
    )
    if linha is not None:
        return linha.available, linha.funding_source or '', atividade.code
    if atividade.balance is None:
        return None, '', atividade.code
    return atividade.balance, '', atividade.code


def _nome_viajante(travel):
    favorecido = travel.beneficiaries.order_by('created_at').first()
    if favorecido:
        return favorecido.full_name
    return travel.requester.full_name


def conferencia(travel=None, grupo=None):
    """Saldo da atividade contra o custo estimado, com o total do grupo."""
    if grupo is None and travel is not None:
        membro = membro_de(travel)
        grupo = membro.grupo if membro else None
    if grupo is not None:
        viagens = [m.travel_request for m in grupo.membros.select_related(
            'travel_request', 'travel_request__research_activity', 'travel_request__requester',
        )]
    elif travel is not None:
        viagens = [travel]
    else:
        viagens = []

    viajantes = []
    por_atividade = {}
    total = Decimal('0')
    for viagem in viagens:
        partes = _partes(viagem)
        total += partes['custo']
        atividade = viagem.research_activity
        saldo, fonte, codigo = _saldo_atividade(atividade)
        chave = str(atividade.id) if atividade else ''
        bloco = por_atividade.setdefault(chave, {
            'atividade': codigo,
            'titulo': atividade.description if atividade else '',
            'fonte': fonte,
            'saldo': saldo,
            'custo': Decimal('0'),
            'sem_atividade': atividade is None,
        })
        bloco['custo'] += partes['custo']
        viajantes.append({
            'nome': _nome_viajante(viagem),
            'solicitacao': str(viagem.id),
            'numero': viagem.request_number,
            'sdp_number': viagem.sdp_number or '',
            'pagamento': viagem.payment_order or '',
            'diarias': str(partes['diarias']),
            'adiantamentos': str(partes['adiantamentos']),
            'passagens': str(partes['passagens']),
            'custo': str(partes['custo']),
            'atividade': codigo,
            'saldo': None if saldo is None else str(saldo),
        })

    linhas = []
    mensagens = []
    insuficiente = False
    for bloco in por_atividade.values():
        if bloco['sem_atividade']:
            linhas.append({
                'atividade': '',
                'titulo': 'Sem atividade escolhida',
                'fonte': '',
                'saldo': None,
                'custo': str(bloco['custo']),
                'falta': '0.00',
                'insuficiente': False,
            })
            continue
        saldo = bloco['saldo']
        custo = bloco['custo']
        falta = Decimal('0')
        estoura = saldo is not None and custo > saldo
        if estoura:
            insuficiente = True
            falta = custo - saldo
            fonte = f" (fonte {bloco['fonte']})" if bloco['fonte'] else ''
            mensagens.append(
                f"Atividade {bloco['atividade']}{fonte}: "
                f"saldo {_moeda(saldo)} e o custo estimado é {_moeda(custo)}."
            )
        linhas.append({
            'atividade': bloco['atividade'],
            'titulo': bloco['titulo'],
            'fonte': bloco['fonte'],
            'saldo': None if saldo is None else str(saldo),
            'custo': str(custo),
            'falta': str(falta),
            'insuficiente': estoura,
        })

    modo = modo_saldo()
    mensagem = ''
    if insuficiente:
        quem = f"o grupo {grupo.number}" if grupo and grupo.number else 'esta solicitação'
        mensagem = (
            f"Falta saldo para {quem}. "
            + ' '.join(mensagens)
            + f" Total estimado: {_moeda(total)} (diárias, adiantamentos e passagens)."
        )
        if modo == 'alertar':
            mensagem += ' O envio segue, com este alerta, para o setor financeiro conferir.'
        else:
            mensagem += ' O envio fica bloqueado até ajustar o valor ou a atividade.'

    return {
        'modo': modo,
        'insuficiente': insuficiente,
        'mensagem': mensagem,
        'custo_total': str(total),
        'grupo': None if grupo is None else {
            'id': str(grupo.id),
            'numero': grupo.number,
        },
        'linhas': linhas,
        'viajantes': viajantes,
    }


def preparar_envio(travel):
    """
    Antes de reservar o orçamento no envio.
    No modo bloquear, impede o envio. No modo alertar, devolve o aviso.
    """
    quadro = conferencia(travel)
    if not quadro['insuficiente']:
        return None
    if quadro['modo'] == 'alertar':
        return quadro
    raise SaldoInsuficiente(quadro)


def _destino(dados):
    from .models import Destination
    if dados.get('destination'):
        return Destination.objects.get(pk=dados['destination'])
    cidade = (dados.get('destination_city') or '').strip()
    if not cidade:
        raise GrupoErro('Informe o destino da viagem.')
    uf = (dados.get('destination_state') or '').strip().upper()[:2]
    destino, _ = Destination.objects.get_or_create(
        city=cidade, state=uf, defaults={'country': 'Brasil'},
    )
    return destino


def _periodo_proposto(dados, grupo):
    inicio = _data(dados.get('departure_date')) or grupo.departure_date
    fim = _data(dados.get('return_date')) or grupo.return_date
    if fim < inicio:
        raise GrupoErro('A volta própria precisa ser no mesmo dia da ida ou depois.')
    if not _cruza_grupo(inicio, fim, grupo):
        raise GrupoErro(
            'A ida e a volta próprias não cruzam o período do grupo. '
            'Ajuste as datas ou crie outra viagem.'
        )
    return inicio, fim


def _avisar_sobreposicao(chaves, inicio, fim, ignorar_viagem=None):
    consulta = (
        GrupoMembro.objects
        .exclude(travel_request__status__in=INATIVAS)
        .select_related('grupo', 'travel_request', 'travel_request__requester')
        .prefetch_related('travel_request__beneficiaries')
    )
    if ignorar_viagem is not None:
        consulta = consulta.exclude(travel_request=ignorar_viagem)
    for membro in consulta:
        outras = _chaves_de_viajante(None, membro.travel_request)
        if not _mesma_pessoa(chaves, outras):
            continue
        if not _sobrepoe(inicio, fim, membro.inicio, membro.fim):
            continue
        nome = next(iter(chaves[2]), None) or _nome_viajante(membro.travel_request)
        raise GrupoErro(
            f'{nome.title() if nome.islower() else (nome or "Esta pessoa")} já está no grupo '
            f'{membro.grupo.number} de {_fmt(membro.inicio)} a {_fmt(membro.fim)}, '
            f'período que cruza com esta viagem. A mesma pessoa não pode estar '
            f'em dois grupos ao mesmo tempo.',
            alerta=True,
        )


def _aviso_periodo(membro):
    if not membro.periodo_divergente:
        return ''
    return (
        f'{_nome_viajante(membro.travel_request)} tem período próprio: '
        f'{_fmt(membro.inicio)} a {_fmt(membro.fim)}. '
        f'O grupo vai de {_fmt(membro.grupo.departure_date)} a {_fmt(membro.grupo.return_date)}.'
    )


def _datas_proprias(dados, grupo):
    """Guarda só o que foge do período do grupo. O resto acompanha o grupo."""
    ida = _data(dados.get('departure_date')) if dados else None
    volta = _data(dados.get('return_date')) if dados else None
    propria_ida = ida if ida and ida != grupo.departure_date else None
    propria_volta = volta if volta and volta != grupo.return_date else None
    return propria_ida, propria_volta


def _aplicar_compartilhado(grupo, travel, membro, manter_datas=False):
    travel.origin_city = grupo.origin_city
    travel.origin_state = grupo.origin_state
    travel.destination = grupo.destination
    travel.itinerary = grupo.itinerary
    travel.transport_means = grupo.transport_means or travel.transport_means
    travel.trip_type = grupo.trip_type or travel.trip_type
    if grupo.departure_time:
        travel.departure_time = grupo.departure_time
    if grupo.return_time:
        travel.return_time = grupo.return_time
    if not manter_datas:
        travel.departure_date = membro.inicio
        travel.return_date = membro.fim
    if not travel.objective:
        travel.objective = grupo.objective
    travel.save()
    for favorecido in travel.beneficiaries.all():
        favorecido.start_date = travel.departure_date
        favorecido.end_date = travel.return_date
        favorecido.save(update_fields=['start_date', 'end_date', 'updated_at'])


def _criar_solicitacao(grupo, dados, autor):
    from .models import FlightTicket, TravelAdvance, TravelBeneficiary, TravelRequest
    inicio, fim = _periodo_proposto(dados, grupo)
    atividade = None
    if dados.get('research_activity'):
        from .models import ResearchActivity
        atividade = ResearchActivity.objects.filter(pk=dados['research_activity']).first()
        if atividade is None:
            raise GrupoErro('Atividade orçamentária não encontrada.')
    qtd = _dinheiro(dados.get('daily_quantity') or '0')
    taxa = _dinheiro(dados.get('daily_rate') or '0')
    viagem = TravelRequest.objects.create(
        requester=autor,
        employee_type=autor.employee_type or 'EMPLOYEE',
        cost_type='EMBRAPA_COST' if atividade else 'NO_ONUS',
        origin_city=grupo.origin_city,
        origin_state=grupo.origin_state,
        destination=grupo.destination,
        itinerary=grupo.itinerary,
        transport_means=grupo.transport_means,
        trip_type=grupo.trip_type,
        departure_date=inicio,
        return_date=fim,
        departure_time=grupo.departure_time,
        return_time=grupo.return_time,
        objective=grupo.objective,
        research_activity=atividade,
        needs_daily_allowance=qtd > 0,
        daily_quantity=qtd or None,
        estimated_daily_total=(qtd * taxa) if qtd else None,
        needs_flights=_dinheiro(dados.get('estimated_ticket') or '0') > 0,
        sdp_number=(dados.get('sdp_number') or '')[:25],
        payment_order=(dados.get('payment_order') or '')[:30],
        is_example=grupo.is_example,
        status='DRAFT',
    )
    TravelBeneficiary.objects.create(
        travel_request=viagem,
        beneficiary_type='EMPLOYEE',
        full_name=(dados.get('full_name') or autor.full_name).strip(),
        cpf=(dados.get('cpf') or '')[:14],
        email=(dados.get('email') or '')[:254],
        registration_number=(dados.get('registration_number') or '')[:30],
        start_date=inicio,
        end_date=fim,
        city=grupo.destination.city if grupo.destination_id else '',
        daily_quantity=qtd,
        daily_rate=taxa,
        is_driver=bool(dados.get('conduz')),
    )
    for item in dados.get('advances') or []:
        valor = _dinheiro(item.get('value'))
        if valor <= 0:
            continue
        TravelAdvance.objects.create(
            travel_request=viagem,
            nature=item.get('nature') or 'PROVEN_EXPENSES',
            value=valor,
            justification=item.get('justification') or '',
        )
    passagem = _dinheiro(dados.get('estimated_ticket') or '0')
    if passagem > 0:
        FlightTicket.objects.create(
            travel_request=viagem,
            origin=grupo.origin_city,
            destination=grupo.destination.city if grupo.destination_id else grupo.itinerary[:120],
            flight_date=inicio,
            estimated_value=passagem,
            notes='Estimativa informada na abertura do grupo.',
        )
    return viagem


def _vincular_existente(grupo, dados, autor):
    from .models import TravelRequest
    viagem = TravelRequest.objects.filter(pk=dados.get('solicitacao')).first()
    if viagem is None:
        raise GrupoErro('Solicitação para vincular não encontrada.')
    if viagem.status in INATIVAS:
        raise GrupoErro(f'{viagem.request_number} está cancelada ou não atendida.')
    papel = autor.profile_role
    if papel not in ('ADMIN', 'SIL', 'FINANCE') and viagem.requester_id != autor.id:
        raise GrupoErro('Só é possível vincular uma solicitação que você mesmo abriu.')
    if GrupoMembro.objects.filter(travel_request=viagem).exclude(grupo=grupo).exists():
        raise GrupoErro(f'{viagem.request_number} já pertence a outro grupo.')
    if GrupoMembro.objects.filter(grupo=grupo, travel_request=viagem).exists():
        raise GrupoErro(f'{viagem.request_number} já está neste grupo.')
    inicio, fim = viagem.departure_date, viagem.return_date
    if not _cruza_grupo(inicio, fim, grupo):
        raise GrupoErro(
            f'{viagem.request_number} ({_fmt(inicio)} a {_fmt(fim)}) não cruza o período do grupo.'
        )
    chaves = _chaves_de_viajante(None, viagem)
    _avisar_sobreposicao(chaves, inicio, fim)
    propria_ida = inicio if inicio != grupo.departure_date else None
    propria_volta = fim if fim != grupo.return_date else None
    return viagem, propria_ida, propria_volta


def _gravar_membro(grupo, dados, autor):
    if dados.get('solicitacao'):
        viagem, ida, volta = _vincular_existente(grupo, dados, autor)
        manter_datas = True
    else:
        nome = (dados.get('full_name') or '').strip()
        if not nome:
            raise GrupoErro('Informe o nome de cada viajante.')
        inicio, fim = _periodo_proposto(dados, grupo)
        _avisar_sobreposicao(_chaves_de_viajante(dados), inicio, fim)
        viagem = _criar_solicitacao(grupo, dados, autor)
        ida, volta = _datas_proprias(dados, grupo)
        manter_datas = False
    membro = GrupoMembro.objects.create(
        grupo=grupo,
        travel_request=viagem,
        departure_date=ida,
        return_date=volta,
        conduz=bool(dados.get('conduz')),
    )
    _aplicar_compartilhado(grupo, viagem, membro, manter_datas=manter_datas)
    return membro


def _texto_passageiros(grupo):
    linhas = []
    for membro in grupo.membros.select_related('travel_request'):
        nome = _nome_viajante(membro.travel_request)
        extra = ' (condutor)' if membro.conduz else ''
        if membro.periodo_divergente:
            extra += f' — período próprio {_fmt(membro.inicio)} a {_fmt(membro.fim)}'
        linhas.append(f'{nome}{extra}')
    return '\n'.join(linhas)


def _sincronizar_requisicao(grupo):
    """Uma requisição para o grupo quando o transporte é veículo da empresa."""
    from apps.fleet.models import VehicleRequisition
    atual = (
        grupo.requisicoes.exclude(status=VehicleRequisition.Status.CANCELLED)
        .order_by('-created_at')
        .first()
    )
    if not grupo.veiculo_da_empresa:
        if atual and atual.status == VehicleRequisition.Status.REQUESTED:
            atual.cancel()
        return None
    ancora = grupo.membros.select_related('travel_request').order_by('created_at').first()
    if ancora is None:
        if atual and atual.status == VehicleRequisition.Status.REQUESTED:
            atual.cancel()
        return None
    viajantes = grupo.membros.count()
    pede_motorista = grupo.trip_type == 'EMBRAPA_WITH_SLT'
    lugares = viajantes + (1 if pede_motorista else 0)
    condutor = ''
    for membro in grupo.membros.select_related('travel_request'):
        if membro.conduz:
            condutor = _nome_viajante(membro.travel_request)
            break
    campos = dict(
        route=(grupo.itinerary or '')[:255],
        objective=grupo.objective,
        passengers=_texto_passageiros(grupo),
        seats_needed=lugares,
        conductor_name=condutor,
        needs_driver=pede_motorista,
        requester_is_driver=bool(condutor) and not pede_motorista,
    )
    if atual is None:
        atual = VehicleRequisition.objects.create(
            travel_request=ancora.travel_request,
            requester=grupo.created_by,
            grupo=grupo,
            **campos,
        )
        return atual
    for chave, valor in campos.items():
        setattr(atual, chave, valor)
    if atual.travel_request_id != ancora.travel_request_id and atual.assignment_id is None:
        atual.travel_request = ancora.travel_request
    atual.save()
    return atual


def _motivo(grupo, frase):
    req = grupo.requisicoes.order_by('-created_at').first()
    lugares = req.seats_needed if req and req.seats_needed else grupo.membros.count()
    return (
        f'{frase} Grupo {grupo.number}. Roteiro: {grupo.itinerary or "—"}. '
        f'Período {_fmt(grupo.departure_date)} a {_fmt(grupo.return_date)}. '
        f'Passageiros ({lugares} lugares):\n{_texto_passageiros(grupo) or "—"}'
    )


def submeter_restante_do_grupo(travel, profile):
    """Enviar um viajante do grupo também envia os colegas que ainda estão em rascunho."""
    membro = membro_de(travel)
    if membro is None:
        return
    from .fila_sdp import aprovacao_no_sdp
    from .models import TravelAuthorization
    from .servicos import OrcamentoInsuficiente, iniciar_fluxo, reservar
    for outro in membro.grupo.membros.exclude(pk=membro.pk).select_related('travel_request'):
        viagem = outro.travel_request
        if not viagem.can_be_submitted:
            continue
        aviso = preparar_envio(viagem)
        try:
            reservar(viagem, profile)
        except OrcamentoInsuficiente:
            if not (aviso and aviso.get('modo') == 'alertar'):
                raise
        viagem.submit()
        if not aprovacao_no_sdp():
            iniciar_fluxo(viagem)
            TravelAuthorization.objects.create(
                travel_request=viagem,
                authorizer=viagem.requester.supervisor or viagem.requester,
                authorization_level=1,
                decision=TravelAuthorization.DecisionChoices.PENDING,
            )


def avisar_logistica(grupo, frase, marcador):
    """E-mail configurável. Não envia quando o SMTP não está configurado."""
    from apps.notifications.servico import disparar, garantir_avisos_padrao, smtp_configurado
    garantir_avisos_padrao()
    if not smtp_configurado():
        return []
    if not grupo.veiculo_da_empresa:
        return []
    ancora = grupo.membros.select_related('travel_request').order_by('created_at').first()
    if ancora is None:
        return []
    return disparar(
        'grupo_logistica', ancora.travel_request,
        marcador=marcador, motivo=_motivo(grupo, frase),
    )


def _validar_cabecalho(dados):
    saida = _data(dados.get('departure_date'))
    volta = _data(dados.get('return_date'))
    if not saida or not volta:
        raise GrupoErro('Informe a saída e o retorno do grupo.')
    if volta < saida:
        raise GrupoErro('O retorno do grupo precisa ser no mesmo dia da saída ou depois.')
    if not (dados.get('itinerary') or '').strip() and not (dados.get('destination_city') or dados.get('destination')):
        raise GrupoErro('Informe o roteiro ou o destino.')
    viajantes = dados.get('viajantes') or []
    if len(viajantes) < 1:
        raise GrupoErro('Inclua pelo menos um viajante.')
    return saida, volta


@transaction.atomic
def criar_grupo(autor, dados):
    saida, volta = _validar_cabecalho(dados)
    destino = _destino(dados)
    objetivo = (dados.get('objective') or '').strip()
    if not objetivo:
        raise GrupoErro('Informe o objetivo da viagem.')
    grupo = GrupoViagem.objects.create(
        created_by=autor,
        origin_city=(dados.get('origin_city') or 'Cruz das Almas').strip(),
        origin_state=(dados.get('origin_state') or 'BA').strip().upper()[:2],
        destination=destino,
        itinerary=(dados.get('itinerary') or '').strip() or f'{dados.get("origin_city") or "Origem"} — {destino.city}',
        departure_date=saida,
        return_date=volta,
        departure_time=_hora(dados.get('departure_time')),
        return_time=_hora(dados.get('return_time')),
        transport_means=(dados.get('transport_means') or '').strip(),
        trip_type=(dados.get('trip_type') or '').strip(),
        objective=objetivo,
        is_example=bool(dados.get('is_example')) or objetivo.startswith('[EXEMPLO]'),
    )
    if grupo.trip_type in VIAGEM_COM_VEICULO and not grupo.transport_means:
        grupo.transport_means = 'ROAD'
        grupo.save(update_fields=['transport_means', 'updated_at'])
    for item in dados.get('viajantes') or []:
        _gravar_membro(grupo, item, autor)
    _sincronizar_requisicao(grupo)
    return grupo


def adicionar_viajante(grupo, autor, dados):
    with transaction.atomic():
        membro = _gravar_membro(grupo, dados, autor)
        _sincronizar_requisicao(grupo)
    avisar_logistica(
        grupo,
        f'{_nome_viajante(membro.travel_request)} entrou no grupo.',
        marcador=f'entrou-{membro.id}',
    )
    return membro


def retirar_viajante(grupo, membro_id):
    membro = grupo.membros.filter(pk=membro_id).select_related('travel_request').first()
    if membro is None:
        raise GrupoErro('Viajante não encontrado neste grupo.')
    nome = _nome_viajante(membro.travel_request)
    with transaction.atomic():
        membro.delete()
        if grupo.membros.exists():
            _sincronizar_requisicao(grupo)
        else:
            from apps.fleet.models import VehicleRequisition
            for req in grupo.requisicoes.filter(status=VehicleRequisition.Status.REQUESTED):
                req.cancel()
    if grupo.membros.exists():
        avisar_logistica(grupo, f'{nome} saiu do grupo.', marcador=f'saiu-{membro_id}')
    return nome


def atualizar_periodo(grupo, dados):
    saida = _data(dados.get('departure_date')) or grupo.departure_date
    volta = _data(dados.get('return_date')) or grupo.return_date
    if volta < saida:
        raise GrupoErro('O retorno do grupo precisa ser no mesmo dia da saída ou depois.')
    with transaction.atomic():
        grupo.departure_date = saida
        grupo.return_date = volta
        if 'departure_time' in dados:
            grupo.departure_time = _hora(dados.get('departure_time'))
        if 'return_time' in dados:
            grupo.return_time = _hora(dados.get('return_time'))
        if dados.get('itinerary'):
            grupo.itinerary = dados['itinerary'].strip()
        grupo.save()
        for membro in grupo.membros.select_related('travel_request'):
            if not _cruza_grupo(membro.inicio, membro.fim, grupo):
                raise GrupoErro(
                    f'O novo período não cobre a ida e a volta de {_nome_viajante(membro.travel_request)}.'
                )
            _avisar_sobreposicao(
                _chaves_de_viajante(None, membro.travel_request),
                membro.inicio, membro.fim, ignorar_viagem=membro.travel_request,
            )
            if not membro.periodo_divergente:
                _aplicar_compartilhado(grupo, membro.travel_request, membro, manter_datas=False)
            else:
                _aplicar_compartilhado(grupo, membro.travel_request, membro, manter_datas=True)
        _sincronizar_requisicao(grupo)
    avisar_logistica(grupo, 'O período ou o roteiro do grupo mudou.', marcador=f'periodo-{saida}-{volta}')
    return grupo


def alocar_veiculo(grupo, autor, vehicle, driver=None):
    from apps.fleet.models import VehicleRequisition
    if autor.profile_role not in ('SIL', 'ADMIN'):
        raise GrupoErro('Só a logística (SLT) programa o veículo do grupo.')
    if not grupo.veiculo_da_empresa:
        raise GrupoErro('Este grupo não usa veículo da empresa.')
    req = _sincronizar_requisicao(grupo)
    if req is None:
        raise GrupoErro('Não há requisição de veículo para este grupo.')
    if not vehicle.active:
        raise GrupoErro(f'O veículo {vehicle.plate} está inativo.')
    lugares = req.seats_needed or grupo.membros.count()
    if vehicle.seats and lugares > vehicle.seats:
        raise GrupoErro(
            f'O veículo {vehicle.plate} tem {vehicle.seats} lugares e o grupo precisa de {lugares}.'
        )
    if req.needs_driver and driver is None:
        raise GrupoErro('Informe o motorista do SLT. Nenhum viajante foi indicado como condutor da frota.')
    if req.status == VehicleRequisition.Status.RESERVED:
        raise GrupoErro('Este grupo já tem veículo reservado.')
    if req.status not in (
        VehicleRequisition.Status.REQUESTED, VehicleRequisition.Status.AT_SIL,
    ):
        raise GrupoErro('A requisição não está pendente de programação.')
    try:
        with transaction.atomic():
            if req.status == VehicleRequisition.Status.REQUESTED:
                req.send_to_slt()
            req.reserve(vehicle, driver, notes=f'Grupo {grupo.number}')
    except DjangoValidationError as exc:
        detalhe = exc.message_dict if hasattr(exc, 'message_dict') else None
        if detalhe:
            texto = ' '.join(
                m for mensagens in detalhe.values() for m in (
                    mensagens if isinstance(mensagens, (list, tuple)) else [mensagens]
                )
            )
        else:
            texto = ' '.join(getattr(exc, 'messages', []) or [str(exc)])
        raise GrupoErro(texto or 'Não foi possível reservar o veículo.')
    return req


def apresentar(grupo):
    from apps.fleet.models import VehicleRequisition
    membros = []
    avisos = []
    for membro in grupo.membros.select_related(
        'travel_request', 'travel_request__destination', 'travel_request__research_activity',
    ).prefetch_related('travel_request__beneficiaries', 'travel_request__advances', 'travel_request__tickets'):
        aviso = _aviso_periodo(membro)
        if aviso:
            avisos.append(aviso)
        viagem = membro.travel_request
        membros.append({
            'id': str(membro.id),
            'solicitacao': str(viagem.id),
            'numero': viagem.request_number,
            'nome': _nome_viajante(viagem),
            'sdp_number': viagem.sdp_number or '',
            'pagamento': viagem.payment_order or '',
            'saida': membro.inicio.isoformat() if membro.inicio else None,
            'retorno': membro.fim.isoformat() if membro.fim else None,
            'periodo_divergente': membro.periodo_divergente,
            'aviso': aviso,
            'conduz': membro.conduz,
            'status': viagem.status,
        })
    req = (
        grupo.requisicoes.exclude(status=VehicleRequisition.Status.CANCELLED)
        .select_related('assignment__vehicle', 'assignment__driver')
        .order_by('-created_at')
        .first()
    )
    requisicao = None
    if req is not None:
        alocacao = None
        if req.assignment_id:
            alocacao = {
                'veiculo': str(req.assignment.vehicle),
                'motorista': str(req.assignment.driver) if req.assignment.driver_id else '',
            }
        requisicao = {
            'id': str(req.id),
            'numero': req.number,
            'status': req.status,
            'status_rotulo': req.get_status_display(),
            'passageiros': req.passengers,
            'lugares': req.seats_needed,
            'condutor': req.conductor_name,
            'precisa_motorista': req.needs_driver,
            'trajeto': req.route,
            'alocacao': alocacao,
        }
    quadro = conferencia(grupo=grupo)
    return {
        'id': str(grupo.id),
        'numero': grupo.number,
        'objetivo': grupo.objective,
        'roteiro': grupo.itinerary,
        'origem': grupo.origin_city,
        'destino': str(grupo.destination) if grupo.destination_id else '',
        'saida': grupo.departure_date.isoformat(),
        'retorno': grupo.return_date.isoformat(),
        'hora_saida': grupo.departure_time.strftime('%H:%M') if grupo.departure_time else '',
        'hora_retorno': grupo.return_time.strftime('%H:%M') if grupo.return_time else '',
        'meio': grupo.transport_means,
        'tipo': grupo.trip_type,
        'veiculo_da_empresa': grupo.veiculo_da_empresa,
        'exemplo': grupo.is_example,
        'viajantes': membros,
        'avisos': avisos,
        'requisicao': requisicao,
        'conferencia': quadro,
    }


def pendente(grupo) -> bool:
    from apps.fleet.models import VehicleRequisition
    if not grupo.veiculo_da_empresa or not grupo.membros.exists():
        return False
    req = grupo.requisicoes.exclude(status=VehicleRequisition.Status.CANCELLED).order_by('-created_at').first()
    if req is None:
        return True
    return req.status in (
        VehicleRequisition.Status.REQUESTED,
        VehicleRequisition.Status.AT_SIL,
        VehicleRequisition.Status.CHADM_REVIEW,
    )
