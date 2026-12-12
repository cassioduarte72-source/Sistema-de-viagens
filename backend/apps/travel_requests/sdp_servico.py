"""
Regras do SDP que não cabem no modelo: numeração, fases, cotas, impostos e relatórios salvos.

Fases da SV (mapeamento de 11/12/2026). Loops: reedição, retorno à fase anterior
e complementação (outra SV apontando para a original).
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from .sdp_models import (
    CreditLetter, DocumentSequence, QuotaConfirmation, SdpPhaseLog,
    TaxParameter, UnitQuota,
)

CENT = Decimal('0.01')

# Fases da solicitação de viagem.
FASES_SV = (
    'EDITING', 'REEDITING', 'AWAITING_QUOTA', 'AWAITING_DOCUMENT',
    'AWAITING_APPROVAL', 'AWAITING_COMPLEMENT', 'AWAITING_DIRECTOR',
    'AWAITING_PRESIDENT', 'AWAITING_DE_MAPA', 'AWAITING_DE',
    'APPROVED', 'NOT_APPROVED', 'CANCELLED', 'CLOSED',
)
ROTULOS_SV = {
    'EDITING': 'Em edição',
    'REEDITING': 'Em reedição',
    'AWAITING_QUOTA': 'Aguardando confirmação de cota',
    'AWAITING_DOCUMENT': 'Aguardando atestar documento',
    'AWAITING_APPROVAL': 'Aguardando aprovação',
    'AWAITING_COMPLEMENT': 'Aguardando registro de dados complementares',
    'AWAITING_DIRECTOR': 'Aguardando aprovação do diretor/supervisor',
    'AWAITING_PRESIDENT': 'Aguardando aprovação do presidente',
    'AWAITING_DE_MAPA': 'Aguardando aprovação da DE e do MAPA',
    'AWAITING_DE': 'Aguardando aprovação da DE',
    'APPROVED': 'Aprovada (pendente de pagamento e/ou bilhete)',
    'NOT_APPROVED': 'Não aprovada',
    'CANCELLED': 'Cancelada',
    'CLOSED': 'Fechada',
}

# De cada fase, o que o mapeamento permite. Reedição e cancelamento são loops.
TRANSICOES_SV = {
    'EDITING': ['AWAITING_QUOTA', 'CANCELLED'],
    'REEDITING': ['AWAITING_QUOTA', 'CANCELLED'],
    '': ['EDITING', 'AWAITING_QUOTA'],
    'AWAITING_QUOTA': [
        'AWAITING_DOCUMENT', 'AWAITING_DIRECTOR', 'AWAITING_PRESIDENT',
        'AWAITING_DE', 'AWAITING_DE_MAPA', 'AWAITING_APPROVAL', 'REEDITING', 'CANCELLED',
    ],
    'AWAITING_DOCUMENT': ['AWAITING_DIRECTOR', 'AWAITING_APPROVAL', 'REEDITING', 'CANCELLED'],
    'AWAITING_COMPLEMENT': ['AWAITING_APPROVAL', 'REEDITING', 'CANCELLED'],
    'AWAITING_APPROVAL': ['APPROVED', 'NOT_APPROVED', 'REEDITING', 'AWAITING_COMPLEMENT'],
    'AWAITING_DIRECTOR': ['APPROVED', 'NOT_APPROVED', 'REEDITING', 'AWAITING_QUOTA'],
    'AWAITING_PRESIDENT': ['APPROVED', 'NOT_APPROVED', 'REEDITING'],
    'AWAITING_DE': ['APPROVED', 'NOT_APPROVED', 'REEDITING'],
    'AWAITING_DE_MAPA': ['APPROVED', 'NOT_APPROVED', 'REEDITING'],
    'APPROVED': ['CLOSED', 'CANCELLED', 'REEDITING'],
    'NOT_APPROVED': ['REEDITING'],
    'CANCELLED': [],
    'CLOSED': [],
}

FASES_PCV = (
    'NO_RECORD', 'EDITING', 'REEDITING', 'AWAITING_ATTEST',
    'AWAITING_FINANCIAL', 'AWAITING_APPROVAL', 'APPROVED_PENDING_CLOSE',
    'CLOSED', 'CLOSED_RECEIPT', 'CLOSED_REFUND',
)
TRANSICOES_PCV = {
    '': ['EDITING'],
    'NO_RECORD': ['EDITING'],
    'EDITING': ['AWAITING_ATTEST', 'REEDITING'],
    'REEDITING': ['AWAITING_ATTEST'],
    'AWAITING_ATTEST': ['AWAITING_FINANCIAL', 'REEDITING'],
    'AWAITING_FINANCIAL': ['AWAITING_APPROVAL', 'REEDITING'],
    'AWAITING_APPROVAL': ['APPROVED_PENDING_CLOSE', 'REEDITING'],
    'APPROVED_PENDING_CLOSE': ['CLOSED', 'CLOSED_RECEIPT', 'CLOSED_REFUND'],
    'CLOSED': [],
    'CLOSED_RECEIPT': [],
    'CLOSED_REFUND': [],
}


def proximo_numero(kind: str, unit: str = 'CNPMF', year: int | None = None) -> str:
    """CNPMF-000004/2026. Um contador por tipo, unidade e ano."""
    year = year or timezone.now().year
    with transaction.atomic():
        seq, _ = DocumentSequence.objects.select_for_update().get_or_create(
            unit=unit, kind=kind, year=year, defaults={'last_number': 0},
        )
        seq.last_number += 1
        seq.save(update_fields=['last_number', 'updated_at'])
        return f'{unit}-{seq.last_number:06d}/{year}'


def pode_transicionar(fase_atual: str, nova: str, tabela: dict) -> bool:
    return nova in tabela.get(fase_atual or '', [])


def mudar_fase_sv(travel, nova: str, profile=None, note=''):
    atual = travel.sdp_phase or ''
    if not pode_transicionar(atual, nova, TRANSICOES_SV):
        raise ValueError(f'Transição de SV inválida: {atual or "—"} → {nova}.')
    SdpPhaseLog.objects.create(
        travel_request=travel, document_kind='SV',
        from_phase=atual, to_phase=nova, note=note, changed_by=profile,
    )
    travel.sdp_phase = nova
    travel.save(update_fields=['sdp_phase', 'updated_at'])
    if profile and getattr(travel.requester, 'email', ''):
        from django.core.mail import send_mail
        from django.conf import settings
        send_mail(
            subject=f'[SAGU] Viagem {travel.request_number} — {ROTULOS_SV.get(nova, nova)}',
            message=(
                f'Prezado(a) {travel.requester.full_name},\n\n'
                f'A solicitação {travel.request_number} mudou para '
                f'{ROTULOS_SV.get(nova, nova)}.\n{note}\n\n'
                f'Acesse o SAGU: {settings.FRONTEND_URL}\n'
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[travel.requester.email],
            fail_silently=True,
        )
    return travel


def fase_anterior(travel) -> str:
    ultimo = travel.sdp_phase_logs.order_by('-created_at').first()
    if ultimo is None or not ultimo.from_phase:
        raise ValueError('Não há fase anterior para retornar.')
    return ultimo.from_phase


def retornar_fase_anterior(travel, profile=None, note=''):
    """Loop do SDP: Retornar para a fase anterior."""
    anterior = fase_anterior(travel)
    # O retorno é explícito: grava mesmo que a tabela de avanço não liste o caminho de volta.
    SdpPhaseLog.objects.create(
        travel_request=travel, document_kind='SV',
        from_phase=travel.sdp_phase, to_phase=anterior,
        note=note or 'Retorno à fase anterior', changed_by=profile,
    )
    travel.sdp_phase = anterior
    travel.save(update_fields=['sdp_phase', 'updated_at'])
    return travel


def confirmar_cota(travel, quota: UnitQuota, amount: Decimal, profile, **fontes):
    """
    Confirma a cota e bloqueia o valor (coluna Bloqueado/Empenhado).
    A fonte pode mudar entre solicitação, confirmação e aprovação.
    """
    amount = Decimal(amount).quantize(CENT, rounding=ROUND_HALF_UP)
    if quota.balance < amount:
        raise ValueError(
            f'Saldo de cota insuficiente: {quota.balance} disponível, pedido {amount}.'
        )
    quota.blocked = (quota.blocked or 0) + amount
    quota.save(update_fields=['blocked', 'updated_at'])
    conf = QuotaConfirmation.objects.create(
        travel_request=travel, quota=quota, phase=QuotaConfirmation.Phase.CONFIRMATION,
        amount=amount, confirmed_by=profile, **fontes,
    )
    fase = travel.sdp_phase or ''
    if fase in ('', 'EDITING', 'REEDITING'):
        mudar_fase_sv(travel, 'AWAITING_QUOTA', profile, 'Cota lançada')
    if travel.sdp_phase == 'AWAITING_QUOTA':
        # Alçada padrão do CNPMF enquanto o gatilho de cada alçada não chega no mapeamento.
        from .alcadas import escolher_fase
        fase = escolher_fase(travel)
        mudar_fase_sv(
            travel, fase, profile,
            'Cota confirmada. Alçada escolhida pelas regras configuradas.',
        )
    return conf


def utilizar_cota(quota: UnitQuota, amount: Decimal):
    """No pagamento, o bloqueio vira utilização."""
    amount = Decimal(amount).quantize(CENT, rounding=ROUND_HALF_UP)
    if (quota.blocked or 0) < amount:
        raise ValueError('Não há valor bloqueado suficiente para utilizar.')
    quota.blocked -= amount
    quota.used = (quota.used or 0) + amount
    quota.save(update_fields=['blocked', 'used', 'updated_at'])
    return quota


def calcular_retencoes(bruto: Decimal) -> dict:
    """Aplica as alíquotas ativas (IRRF, INSS, ISS) sobre o valor bruto da carta."""
    bruto = Decimal(bruto).quantize(CENT, rounding=ROUND_HALF_UP)
    saida = {'gross': bruto}
    total = Decimal('0')
    for imposto in TaxParameter.objects.filter(active=True):
        valor = (bruto * (imposto.rate or 0) / Decimal('100')).quantize(CENT, rounding=ROUND_HALF_UP)
        saida[imposto.code.lower()] = valor
        total += valor
    saida['net'] = (bruto - total).quantize(CENT)
    return saida


def preencher_carta(carta: CreditLetter) -> CreditLetter:
    ret = calcular_retencoes(carta.gross_amount)
    carta.irrf = ret.get('irrf', Decimal('0'))
    carta.inss = ret.get('inss', Decimal('0'))
    carta.iss = ret.get('iss', Decimal('0'))
    carta.save(update_fields=['irrf', 'inss', 'iss', 'updated_at'])
    return carta


def executar_relatorio(saved) -> list:
    """
    Executa uma definição salva. Duas formas, as do exemplo do SDP:
    - {"metrica": "diarias_por_empregado"}
    - {"metrica": "abastecimento_por_pcv"}
    Outras métricas devolvem a própria definição, para o catálogo crescer sem migração.
    """
    from apps.fleet.models import Fueling
    from apps.travel_requests.models import TravelBeneficiary
    metrica = (saved.definition or {}).get('metrica')
    if metrica == 'diarias_por_empregado':
        baldes = {}
        for b in TravelBeneficiary.objects.exclude(travel_request__status__in=('DRAFT', 'CANCELLED', 'CANCELLED_REQUESTER', 'REJECTED')):
            chave = b.full_name
            item = baldes.setdefault(chave, {'favorecido': chave, 'diarias': Decimal('0'), 'viagens': set()})
            item['diarias'] += b.daily_quantity or 0
            item['viagens'].add(b.travel_request_id)
        return [
            {'favorecido': k, 'diarias': str(v['diarias']), 'viagens': len(v['viagens'])}
            for k, v in sorted(baldes.items())
        ]
    if metrica == 'abastecimento_por_pcv':
        linhas = []
        for ab in Fueling.objects.select_related('travel_request', 'vehicle').exclude(travel_request__isnull=True):
            linhas.append({
                'viagem': ab.travel_request.request_number,
                'veiculo': ab.vehicle.plate,
                'litros': str(ab.liters),
                'valor': str(ab.total_value),
            })
        return linhas
    return [{'aviso': 'Métrica ainda não implementada.', 'definicao': saved.definition}]
