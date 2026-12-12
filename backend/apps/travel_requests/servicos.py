"""
Serviços do fluxo, do orçamento e das referências de integração.

O status da viagem continua sendo o do SAGU (Solicitada, Em análise, …).
O roteiro (chefia → SLT → SOF → ordenador) é dado: ApprovalRoute.
Sem roteiro padrão, a viagem segue o caminho antigo (SLT e SOF direto).
"""
import hashlib
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from .models import (
    ApprovalDecision, ApprovalRoute, ApprovalRouteStep, BudgetLine,
    BudgetMovement, IntegrationSlot, TravelRequest,
)

# Papel do UserProfile que executa cada passo do fluxo padrão da unidade.
FLUXO_CNPMF = [
    ('CHEFIA', 'Chefia imediata', 'SUPERVISOR', '', 'Autoriza a solicitação da equipe.'),
    ('SLT', 'Setor de Logística e Transporte', 'SIL', 'UNDER_REVIEW',
     'Abre o processo no SEI e cuida da frota.'),
    ('SOF', 'Setor de Orçamento e Finanças', 'FINANCE', '',
     'Confirma a cota, empenha e paga o adiantamento.'),
    ('ORDENADOR', 'Ordenador de despesa', 'DIRECTOR', 'APPROVED',
     'Autoriza a viagem (AV).'),
]


class OrcamentoInsuficiente(Exception):
    def __init__(self, linha: BudgetLine, solicitado: Decimal):
        self.linha = linha
        self.solicitado = solicitado
        self.disponivel = linha.available
        super().__init__(
            f'Saldo insuficiente em {linha.code}: disponível {self.disponivel} '
            f'e a viagem pede {solicitado}.'
        )


def garantir_fluxo_padrao() -> ApprovalRoute:
    """Cria o roteiro CNPMF se ainda não existir. Idempotente."""
    rota, criado = ApprovalRoute.objects.get_or_create(
        code='FLUXO_CNPMF',
        defaults={
            'name': 'Fluxo CNPMF (chefia, SLT, SOF, ordenador)',
            'description': (
                'Roteiro padrão da unidade. A ordem e os papéis podem ser '
                'editados no admin quando o mapeamento do SDP for incorporado.'
            ),
            'is_default': True,
            'active': True,
        },
    )
    if criado or not rota.steps.exists():
        rota.steps.all().delete()
        for ordem, (code, name, role, status, ajuda) in enumerate(FLUXO_CNPMF, start=1):
            ApprovalRouteStep.objects.create(
                route=rota, sequence=ordem, code=code, name=name,
                required_role=role, status_on_approve=status, help_text=ajuda,
            )
    if not ApprovalRoute.objects.filter(is_default=True, active=True).exclude(pk=rota.pk).exists():
        if not rota.is_default:
            rota.is_default = True
            rota.save(update_fields=['is_default', 'updated_at'])
    return rota


def rota_padrao():
    return ApprovalRoute.objects.filter(is_default=True, active=True).first()


def valor_a_reservar(travel: TravelRequest) -> Decimal:
    """Diárias, hotel, adicionais, adicional de deslocamento e outros adiantamentos."""
    total = travel.total_beneficiaries_value or Decimal('0')
    outros = sum((a.value or Decimal('0') for a in travel.advances.all()), Decimal('0'))
    if total == 0:
        total = travel.estimated_total_value or Decimal('0')
    else:
        # estimated_total_value já pode repetir diárias; os adiantamentos
        # não entram em total_beneficiaries_value.
        total = total + outros
        return total
    return total + outros


def linha_da_viagem(travel: TravelRequest):
    """Linha da atividade escolhida. Sem atividade, não há reserva."""
    if not travel.research_activity_id:
        return None
    return (
        BudgetLine.objects.filter(activity=travel.research_activity, active=True)
        .order_by('code')
        .first()
    )


def _recalcular(linha: BudgetLine):
    reservado = Decimal('0')
    consumido = Decimal('0')
    for mov in linha.movements.all():
        if mov.kind == BudgetMovement.Kind.RESERVE:
            reservado += mov.amount
        elif mov.kind == BudgetMovement.Kind.RELEASE:
            reservado -= mov.amount
        elif mov.kind == BudgetMovement.Kind.CONSUME:
            reservado -= mov.amount
            consumido += mov.amount
    linha.amount_reserved = reservado
    linha.amount_consumed = consumido
    linha.save(update_fields=['amount_reserved', 'amount_consumed', 'updated_at'])
    if linha.activity_id:
        linha.activity.balance = linha.available
        linha.activity.save(update_fields=['balance', 'updated_at'])


def _aberto(travel, linha) -> Decimal:
    agregados = travel.budget_movements.filter(line=linha).values('kind').annotate(total=Sum('amount'))
    por_tipo = {row['kind']: row['total'] for row in agregados}
    reserva = por_tipo.get(BudgetMovement.Kind.RESERVE, Decimal('0'))
    libera = por_tipo.get(BudgetMovement.Kind.RELEASE, Decimal('0'))
    consome = por_tipo.get(BudgetMovement.Kind.CONSUME, Decimal('0'))
    return reserva - libera - consome


def _lancar(travel, linha, kind, amount, note, profile):
    if amount <= 0:
        return None
    BudgetMovement.objects.create(
        line=linha, travel_request=travel, kind=kind, amount=amount,
        note=note, performed_by=profile,
    )
    _recalcular(linha)
    return linha


def reservar(travel: TravelRequest, profile=None):
    """
    Reserva o valor da viagem na linha da atividade.
    Sem linha (viagem sem ônus, patrocinador, ou atividade ainda sem envelope),
    não faz nada — o fluxo antigo continua válido.
    """
    linha = linha_da_viagem(travel)
    if linha is None:
        return None
    if _aberto(travel, linha) > 0:
        return linha
    valor = valor_a_reservar(travel)
    if valor <= 0:
        return linha
    if linha.available < valor:
        raise OrcamentoInsuficiente(linha, valor)
    _lancar(travel, linha, BudgetMovement.Kind.RESERVE, valor, 'Reserva ao solicitar', profile)
    return linha


def liberar(travel: TravelRequest, profile=None, note='Liberação'):
    """Devolve a reserva ainda em aberto. Consumo já pago não volta."""
    linha = linha_da_viagem(travel)
    if linha is None:
        return None
    aberto = _aberto(travel, linha)
    if aberto <= 0:
        return linha
    _lancar(travel, linha, BudgetMovement.Kind.RELEASE, aberto, note, profile)
    return linha


def consumir(travel: TravelRequest, profile=None, note='Consumo no pagamento do adiantamento'):
    """Transforma a reserva em consumo. O disponível não muda: já estava comprometido."""
    linha = linha_da_viagem(travel)
    if linha is None:
        return None
    aberto = _aberto(travel, linha)
    if aberto <= 0:
        return linha
    _lancar(travel, linha, BudgetMovement.Kind.CONSUME, aberto, note, profile)
    return linha


def iniciar_fluxo(travel: TravelRequest):
    """Abre a trilha do roteiro padrão. Sem roteiro, a viagem segue sem etapas."""
    if travel.approval_decisions.exists():
        return
    rota = rota_padrao()
    if rota is None:
        return
    passos = list(rota.steps.all())
    for i, passo in enumerate(passos):
        ApprovalDecision.objects.create(
            travel_request=travel,
            sequence=passo.sequence,
            step_code=passo.code,
            step_name=passo.name,
            required_role=passo.required_role,
            status_on_approve=passo.status_on_approve,
            decision=ApprovalDecision.Decision.PENDING if i == 0 else ApprovalDecision.Decision.WAITING,
        )


def etapa_pendente(travel: TravelRequest):
    return (
        travel.approval_decisions
        .filter(decision=ApprovalDecision.Decision.PENDING)
        .order_by('sequence')
        .first()
    )


def adiantamentos_em_aberto(profile) -> int:
    """Item 6, "c": viagens já encaminhadas cuja prestação ainda não foi enviada."""
    from .models import TravelRequest
    abertos = 0
    viagens = TravelRequest.objects.filter(requester=profile).exclude(
        status__in=('DRAFT', 'CANCELLED', 'CANCELLED_REQUESTER', 'REJECTED'),
    )
    for viagem in viagens:
        relatorio = getattr(viagem, 'accountability_report', None)
        if relatorio is None or relatorio.status == 'DRAFT':
            abertos += 1
    return abertos


def pode_decidir(profile, travel, etapa) -> bool:
    if profile is None or etapa is None:
        return False
    # Deliberação 17/2012, item 7.1: vedada a autoconcessão.
    if profile.id == travel.requester_id:
        return False
    if profile.profile_role == 'ADMIN':
        return True
    if profile.profile_role != etapa.required_role:
        return False
    if etapa.step_code == 'CHEFIA' and travel.requester.supervisor_id:
        return profile.id == travel.requester.supervisor_id
    return True


def _assinar(travel, profile, decisao: str) -> str:
    bruto = f'{travel.id}{profile.id}{timezone.now().isoformat()}{decisao}'
    return hashlib.sha256(bruto.encode()).hexdigest()


def _aplicar_status(travel, novo, profile, nota):
    if not novo or travel.status == novo:
        return
    if travel.can_transition_to(novo):
        travel.change_status(novo, changed_by=profile, observation=nota)


def _concluir(etapa, travel, profile, nota, decisao):
    etapa.decision = decisao
    etapa.actor = profile
    etapa.note = nota
    etapa.decided_at = timezone.now()
    etapa.signature_hash = _assinar(travel, profile, decisao)
    etapa.save()


@transaction.atomic
def decidir(travel: TravelRequest, profile, decisao: str, nota: str = ''):
    """
    Aprova ou não atende a etapa pendente.
    Aprovar abre a próxima. Não atender rejeita a viagem e libera a reserva.
    """
    etapa = (
        ApprovalDecision.objects.select_for_update()
        .filter(travel_request=travel, decision=ApprovalDecision.Decision.PENDING)
        .order_by('sequence')
        .first()
    )
    if etapa is None:
        raise ValueError('Esta viagem não tem etapa pendente.')
    if not pode_decidir(profile, travel, etapa):
        raise PermissionError('Você não atua nesta etapa.')
    if decisao not in ('APPROVED', 'REJECTED'):
        raise ValueError('Decisão inválida.')
    if decisao == 'REJECTED' and not (nota or '').strip():
        raise ValueError('Informe o motivo ao não atender.')

    _concluir(etapa, travel, profile, nota, decisao)
    if decisao == 'REJECTED':
        _aplicar_status(travel, TravelRequest.StatusChoices.REJECTED, profile, nota or 'Não atendida.')
        liberar(travel, profile, 'Liberação: viagem não atendida')
        from apps.notifications.servico import disparar
        disparar('sv_reprovada', travel, marcador='reprovada', motivo=nota)
        return etapa

    proxima = (
        ApprovalDecision.objects.select_for_update()
        .filter(travel_request=travel, decision=ApprovalDecision.Decision.WAITING)
        .order_by('sequence')
        .first()
    )
    if proxima:
        proxima.decision = ApprovalDecision.Decision.PENDING
        proxima.save(update_fields=['decision', 'updated_at'])
    _aplicar_status(travel, etapa.status_on_approve, profile, nota or etapa.step_name)
    if travel.status == TravelRequest.StatusChoices.APPROVED:
        from apps.notifications.servico import disparar
        disparar('av_autorizada', travel, marcador='aprovada')
    return etapa


def avancar_codigo(travel, profile, code: str, nota: str = '') -> bool:
    """
    Conclui a etapa pendente se o código bater (SLT ao informar o SEI,
    SOF ao informar o empenho). Devolve False quando a viagem não está
    nessa etapa — o chamador segue o caminho antigo.
    """
    etapa = etapa_pendente(travel)
    if etapa is None or etapa.step_code != code:
        return False
    decidir(travel, profile, 'APPROVED', nota)
    return True


def registrar_integracao(travel, system: str, kind: str, value: str, extra=None):
    """Guarda um identificador externo. Atualiza se o mesmo tipo já existir."""
    if value is None:
        return None
    texto = str(value).strip()
    if not texto:
        return None
    slot, _ = IntegrationSlot.objects.update_or_create(
        travel_request=travel, system=system, kind=kind,
        defaults={'value': texto, 'extra': extra or {}},
    )
    return slot


def auditar(instancia, acao, profile, request=None, antes=None, depois=None):
    """Registra na trilha imutável. O perfil vem explícito (o helper antigo lia o nome errado)."""
    from core.audit_model import AuditLog
    ip = None
    if request is not None:
        bruto = request.META.get('HTTP_X_FORWARDED_FOR') or request.META.get('REMOTE_ADDR') or ''
        ip = bruto.split(',')[0].strip() or None
    AuditLog.objects.create(
        table_name=instancia._meta.db_table,
        record_id=str(instancia.pk),
        action=acao,
        old_values=antes,
        new_values=depois,
        performed_by=profile,
        ip_address=ip,
    )
