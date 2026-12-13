"""
Fila 'Enviar ao SDP' da logística.

Com 'Aprovação no SDP' ligado (padrão), a viagem entra na fila quando o
solicitante envia, depois da conferência de saldo. A aprovação do SAGU
não abre. Cada favorecido é uma linha, porque no SDP cada um tem a sua SV.
"""
import re

from django.utils import timezone

from core.models import SystemConfig

from .models import TravelBeneficiary, TravelRequest
from .sdp_preenchimento import (
    id_linha_viajante, id_linha_viagem, normalizar_numero_sv_sdp,
)

PREFIXO_SV = 'SAGU-SV:'
PAPEL_LOGISTICA = ('SIL', 'ADMIN')
PAPEL_RESULTADO = ('SIL', 'ADMIN', 'FINANCE')
RESULTADOS = {
    'APROVADA': TravelRequest.StatusChoices.APPROVED,
    'NAO_APROVADA': TravelRequest.StatusChoices.REJECTED,
    'CANCELADA': TravelRequest.StatusChoices.CANCELLED,
    'DEVOLVIDA': TravelRequest.StatusChoices.DRAFT,
}
ROTULOS_RESULTADO = {
    'APROVADA': 'Aprovada',
    'NAO_APROVADA': 'Não aprovada',
    'CANCELADA': 'Cancelada',
    'DEVOLVIDA': 'Devolvida para reedição',
}


def _ligado(valor, padrao: bool) -> bool:
    if valor is None:
        return padrao
    return str(valor).strip().lower() in ('1', 'true', 'sim', 'on', 'ligado')


def aprovacao_no_sdp() -> bool:
    """Padrão ligado: a aprovação desta instalação acontece no SDP."""
    return _ligado(SystemConfig.get_value('APROVACAO_NO_SDP', 'true'), True)


def quem_envia_sdp() -> str:
    """LOGISTICA (padrão) ou SOLICITANTE. Algumas unidades levam a SV direto."""
    valor = (SystemConfig.get_value('QUEM_ENVIA_SDP', '') or '').strip().upper()
    if valor in ('LOGISTICA', 'SOLICITANTE'):
        return valor
    return 'SOLICITANTE' if _ligado(SystemConfig.get_value('SOLICITANTE_COPIA_SDP', 'false'), False) else 'LOGISTICA'


def solicitante_pode_copiar() -> bool:
    """No modo do próprio solicitante, ele copia e cola o número na viagem dele."""
    return quem_envia_sdp() == 'SOLICITANTE'


def definir_modo(aprovacao: bool, solicitante_copia: bool = False, quem: str | None = None):
    if quem not in ('LOGISTICA', 'SOLICITANTE'):
        quem = 'SOLICITANTE' if solicitante_copia else 'LOGISTICA'
    SystemConfig.objects.update_or_create(
        config_key='APROVACAO_NO_SDP',
        defaults={'config_value': 'true' if aprovacao else 'false', 'description': 'Aprovação no SDP'},
    )
    SystemConfig.objects.update_or_create(
        config_key='QUEM_ENVIA_SDP',
        defaults={'config_value': quem, 'description': 'Quem leva a viagem ao SDP'},
    )
    SystemConfig.objects.update_or_create(
        config_key='SOLICITANTE_COPIA_SDP',
        defaults={
            'config_value': 'true' if quem == 'SOLICITANTE' else 'false',
            'description': 'Solicitante leva a viagem ao SDP',
        },
    )


def modo_publico() -> dict:
    quem = quem_envia_sdp()
    return {
        'aprovacao_no_sdp': aprovacao_no_sdp(),
        'quem_envia_sdp': quem,
        'solicitante_copia_sdp': quem == 'SOLICITANTE',
    }


def _situacao(travel) -> str:
    if travel.status == TravelRequest.StatusChoices.AWAITING_SDP:
        return 'Enviada ao SDP – aguardando aprovação no SDP'
    return travel.get_status_display()


def _qtd(valor):
    from decimal import Decimal
    quantia = Decimal(valor or 0).quantize(Decimal('0.01'))
    return f'{quantia:.2f}'.rstrip('0').rstrip('.') or '0'


def _contexto_linha(travel, favorecido):
    """No grupo, roteiro e transporte são os do grupo; período, diárias e adiantamento são do viajante."""
    from decimal import Decimal
    from .grupo_servico import membro_de
    saida = travel.departure_date
    volta = travel.return_date
    roteiro = travel.itinerary or ''
    meio = travel.get_transport_means_display() if travel.transport_means else ''
    grupo = ''
    membro = membro_de(travel)
    if membro is not None:
        saida = membro.inicio
        volta = membro.fim
        roteiro = membro.grupo.itinerary or roteiro
        if membro.grupo.transport_means:
            meio = dict(TravelRequest.TransportMeans.choices).get(
                membro.grupo.transport_means, membro.grupo.transport_means,
            )
        grupo = membro.grupo.number or ''
    diarias = '0'
    if favorecido is not None and favorecido.daily_quantity is not None:
        diarias = _qtd(favorecido.daily_quantity)
    adiantamento = sum(
        (item.value or Decimal('0') for item in travel.advances.all()),
        Decimal('0'),
    )
    return {
        'saida': saida.isoformat() if saida else '',
        'retorno': volta.isoformat() if volta else '',
        'roteiro': roteiro,
        'meio': meio,
        'grupo': grupo,
        'diarias': diarias,
        'adiantamento': f'{adiantamento.quantize(Decimal("0.01")):.2f}',
    }


def _linha(travel, favorecido, id_linha, nome, numero, quando, enviado_por) -> dict:
    contexto = _contexto_linha(travel, favorecido)
    return {
        'id_linha': id_linha,
        'viagem_id': str(travel.id),
        'numero_sav': travel.request_number or '',
        'viajante': nome,
        'unidade': (travel.requester.unit or 'CNPMF'),
        'saida': contexto['saida'],
        'retorno': contexto['retorno'],
        'roteiro': contexto['roteiro'],
        'meio': contexto['meio'],
        'grupo': contexto['grupo'],
        'diarias': contexto['diarias'],
        'adiantamento': contexto['adiantamento'],
        'situacao': _situacao(travel),
        'status': travel.status,
        'numero_sv': numero or '',
        'registrado_em': quando.isoformat() if quando else None,
        'enviado_por': enviado_por or '',
        'sdp_resultado': travel.sdp_resultado or '',
    }


def consultar_fila(unidade='', inicio='', fim='', situacao='na_fila') -> list[dict]:
    """
    Uma linha por viajante, sem número de SV, de viagens já enviadas pelo solicitante.
    Com o modo desligado, a fila fica vazia: a aprovação é a do próprio SAGU.
    """
    if not aprovacao_no_sdp() or quem_envia_sdp() == 'SOLICITANTE':
        return []
    qs = (
        TravelRequest.objects
        .filter(status__in=[
            TravelRequest.StatusChoices.SUBMITTED,
            TravelRequest.StatusChoices.AWAITING_SDP,
        ])
        .select_related('requester', 'sv_enviado_por')
        .prefetch_related('beneficiaries', 'beneficiaries__sv_enviado_por', 'advances')
        .order_by('departure_date', 'request_number')
    )
    if unidade:
        qs = qs.filter(requester__unit__iexact=unidade.strip())
    if inicio:
        qs = qs.filter(departure_date__gte=inicio)
    if fim:
        qs = qs.filter(departure_date__lte=fim)
    linhas = []
    for travel in qs:
        pessoas = list(travel.beneficiaries.all())
        if pessoas:
            brutas = [
                _linha(
                    travel, b, id_linha_viajante(b), b.full_name, b.numero_sv_sdp,
                    b.numero_sv_sdp_em,
                    b.sv_enviado_por.full_name if b.sv_enviado_por_id else '',
                )
                for b in pessoas
            ]
        else:
            brutas = [_linha(
                travel, None, id_linha_viagem(travel), travel.requester.full_name,
                travel.numero_sv_sdp, travel.numero_sv_sdp_em,
                travel.sv_enviado_por.full_name if travel.sv_enviado_por_id else '',
            )]
        for linha in brutas:
            tem = bool(linha['numero_sv'])
            if situacao == 'na_fila' and tem:
                continue
            if situacao == 'enviada' and not tem:
                continue
            linhas.append(linha)
    return linhas


def _partes_linha(linha_id: str):
    if linha_id.startswith('viajante:'):
        return 'viajante', linha_id.split(':', 1)[1]
    if linha_id.startswith('viagem:'):
        return 'viagem', linha_id.split(':', 1)[1]
    raise ValueError('Linha desconhecida.')


def interpretar_cola(texto: str, linha_id: str) -> str:
    """
    Aceita CNPMF-000004/2026 ou SAGU-SV:<id da linha>:CNPMF-000004/2026.
    Se o id vier e for de outra linha, recusa.
    """
    bruto = (texto or '').strip()
    if not bruto:
        raise ValueError('Informe o número da SV.')
    if bruto.upper().startswith(PREFIXO_SV):
        resto = bruto[len(PREFIXO_SV):]
        achado = re.search(r'[A-Za-z]{2,12}-\d{6}/\d{4}', resto)
        if not achado:
            raise ValueError(
                'Número da SV inválido. Use o formato UNIDADE-NNNNNN/AAAA, '
                'por exemplo CNPMF-000004/2026.'
            )
        antes = resto[:achado.start()].strip(':')
        if antes and antes != linha_id:
            raise ValueError(
                'Este número foi copiado para outra viagem ou outro viajante. '
                'Cole na linha correspondente, ou cole só o número.'
            )
        return normalizar_numero_sv_sdp(achado.group(0))
    return normalizar_numero_sv_sdp(bruto)


def _viagem_completa(travel: TravelRequest) -> bool:
    pessoas = list(travel.beneficiaries.all())
    if not pessoas:
        return bool(travel.numero_sv_sdp)
    return all(pessoa.numero_sv_sdp for pessoa in pessoas)


def registrar_linha(linha_id: str, texto: str, profile):
    tipo, chave = _partes_linha(linha_id)
    numero = interpretar_cola(texto, linha_id)
    agora = timezone.now()
    if tipo == 'viajante':
        try:
            pessoa = TravelBeneficiary.objects.select_related('travel_request').get(pk=chave)
        except TravelBeneficiary.DoesNotExist as exc:
            raise ValueError('Viajante não encontrado.') from exc
        travel = pessoa.travel_request
        if pessoa.numero_sv_sdp != numero:
            pessoa.numero_sv_sdp = numero
            pessoa.numero_sv_sdp_em = agora
            pessoa.sv_enviado_por = profile
            pessoa.save(update_fields=[
                'numero_sv_sdp', 'numero_sv_sdp_em', 'sv_enviado_por', 'updated_at',
            ])
        if not travel.numero_sv_sdp:
            travel.numero_sv_sdp = numero
            travel.numero_sv_sdp_em = agora
            travel.sv_enviado_por = profile
            travel.save(update_fields=[
                'numero_sv_sdp', 'numero_sv_sdp_em', 'sv_enviado_por', 'updated_at',
            ])
    else:
        try:
            travel = TravelRequest.objects.get(pk=chave)
        except TravelRequest.DoesNotExist as exc:
            raise ValueError('Viagem não encontrada.') from exc
        if travel.beneficiaries.exists():
            raise ValueError('Esta viagem tem viajantes. Registre o número na linha de cada um.')
        if travel.numero_sv_sdp != numero:
            travel.numero_sv_sdp = numero
            travel.numero_sv_sdp_em = agora
            travel.sv_enviado_por = profile
            travel.save(update_fields=[
                'numero_sv_sdp', 'numero_sv_sdp_em', 'sv_enviado_por', 'updated_at',
            ])
    if (
        aprovacao_no_sdp()
        and travel.status == TravelRequest.StatusChoices.SUBMITTED
        and _viagem_completa(travel)
    ):
        travel.change_status(
            TravelRequest.StatusChoices.AWAITING_SDP,
            changed_by=profile,
            observation='Números de SV registrados. Aguardando aprovação no SDP.',
        )
    return travel, numero


def registrar_resultado(travel: TravelRequest, resultado: str, profile, numero_av='', numero_rt=''):
    codigo = (resultado or '').strip().upper()
    if codigo not in RESULTADOS:
        raise ValueError('Resultado inválido. Use Aprovada, Não aprovada, Cancelada ou Devolvida.')
    if travel.status != TravelRequest.StatusChoices.AWAITING_SDP:
        raise ValueError('A viagem ainda não está aguardando o resultado do SDP.')
    for rotulo, valor in (('AV', numero_av), ('RT', numero_rt)):
        if (valor or '').strip():
            normalizar_numero_sv_sdp(valor)
    travel.sdp_resultado = codigo
    travel.sdp_resultado_em = timezone.now()
    travel.sdp_resultado_por = profile
    travel.numero_av_sdp = normalizar_numero_sv_sdp(numero_av) if (numero_av or '').strip() else ''
    travel.numero_rt_sdp = normalizar_numero_sv_sdp(numero_rt) if (numero_rt or '').strip() else ''
    travel.save(update_fields=[
        'sdp_resultado', 'sdp_resultado_em', 'sdp_resultado_por',
        'numero_av_sdp', 'numero_rt_sdp', 'updated_at',
    ])
    nota = ROTULOS_RESULTADO[codigo]
    if travel.numero_av_sdp:
        nota += f' AV {travel.numero_av_sdp}'
    if travel.numero_rt_sdp:
        nota += f' RT {travel.numero_rt_sdp}'
    travel.change_status(RESULTADOS[codigo], changed_by=profile, observation=nota)
    return travel


def apos_numero_na_viagem(travel: TravelRequest, profile):
    """No modo do próprio solicitante, o número colado na viagem encerra o envio."""
    if not (travel.numero_sv_sdp or '').strip():
        return travel
    if travel.sv_enviado_por_id is None:
        travel.sv_enviado_por = profile
        travel.save(update_fields=['sv_enviado_por', 'updated_at'])
    pessoas = list(travel.beneficiaries.all())
    if len(pessoas) == 1 and not pessoas[0].numero_sv_sdp:
        pessoas[0].numero_sv_sdp = travel.numero_sv_sdp
        pessoas[0].numero_sv_sdp_em = timezone.now()
        pessoas[0].sv_enviado_por = profile
        pessoas[0].save(update_fields=[
            'numero_sv_sdp', 'numero_sv_sdp_em', 'sv_enviado_por', 'updated_at',
        ])
    if (
        aprovacao_no_sdp()
        and quem_envia_sdp() == 'SOLICITANTE'
        and travel.status == TravelRequest.StatusChoices.SUBMITTED
        and _viagem_completa(travel)
    ):
        travel.change_status(
            TravelRequest.StatusChoices.AWAITING_SDP,
            changed_by=profile,
            observation='Número da SV registrado pelo solicitante. Aguardando aprovação no SDP.',
        )
    return travel
