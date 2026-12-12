"""
apps/notifications/tasks.py — Tarefas assíncronas Celery para e-mails e alertas.

Todas as notificações são enviadas fora do ciclo de requisição HTTP
para não impactar a performance da API.
"""

import logging
from celery import shared_task
from django.core.mail import send_mail
from django.conf import settings
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def notify_approval_required(self, travel_request_id: str):
    """
    Notifica o supervisor que há uma solicitação aguardando aprovação.
    Reenvia até 3 vezes em caso de falha.
    """
    try:
        from apps.travel_requests.models import TravelRequest
        travel = TravelRequest.objects.select_related(
            'requester', 'requester__supervisor', 'destination'
        ).get(id=travel_request_id)

        supervisor = travel.requester.supervisor
        if not supervisor:
            logger.warning(f'Solicitação {travel.request_number} sem supervisor definido.')
            return

        subject = f'[SAV Embrapa] Solicitação de Viagem Aguardando Aprovação — {travel.request_number}'
        message = (
            f'Prezado(a) {supervisor.full_name},\n\n'
            f'A solicitação de viagem {travel.request_number} de {travel.requester.full_name} '
            f'para {travel.destination} ({travel.departure_date} a {travel.return_date}) '
            f'aguarda sua aprovação.\n\n'
            f'Acesse o SAV para analisar: {settings.FRONTEND_URL}/approvals\n\n'
            f'Atenciosamente,\nSistema de Autorização de Viagens — Embrapa'
        )

        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[supervisor.email],
            fail_silently=False,
        )
        logger.info(f'Notificação enviada para {supervisor.email} — {travel.request_number}')

    except Exception as exc:
        logger.error(f'Erro ao notificar supervisor: {exc}', exc_info=True)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def notify_decision_made(self, travel_request_id: str, decision: str):
    """
    Notifica o solicitante sobre a decisão (aprovação ou rejeição) da sua viagem.
    """
    try:
        from apps.travel_requests.models import TravelRequest, TravelAuthorization
        travel = TravelRequest.objects.select_related(
            'requester', 'destination'
        ).get(id=travel_request_id)

        from apps.notifications.servico import disparar
        if decision == 'APPROVED':
            disparar('av_autorizada', travel, marcador='aprovada')
        else:
            motivo = ''
            auth = travel.authorizations.filter(
                decision=TravelAuthorization.DecisionChoices.REJECTED
            ).last()
            if auth:
                motivo = auth.justification
            disparar('sv_reprovada', travel, marcador='reprovada', motivo=motivo)

    except Exception as exc:
        logger.error(f'Erro ao notificar solicitante: {exc}', exc_info=True)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def notify_av_ready(self, travel_request_id: str):
    """
    E-mail 'AV pronta' disparado quando o SLT informa o SEI — enviado ao
    solicitante e aos envolvidos (favorecidos com e-mail).
    TEXTO-BASE: o texto padrão definitivo será fornecido depois.
    """
    try:
        from apps.travel_requests.models import TravelRequest
        travel = TravelRequest.objects.select_related('requester').get(id=travel_request_id)
        from apps.notifications.servico import disparar
        disparar('av_autorizada', travel, marcador='aprovada')
        logger.info(f'Aviso de AV conferido — {travel.request_number}')
    except Exception as exc:
        logger.error(f'Erro ao notificar AV pronta: {exc}', exc_info=True)
        raise self.retry(exc=exc)


@shared_task
def notify_pending_accountability():
    """Tarefa periódica. Usa os avisos de prazo configurados e não repete o mesmo ciclo."""
    from apps.notifications.servico import processar_prazos
    count = processar_prazos()
    logger.info(f'Avisos por prazo enviados: {count}')
    return count


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def notify_status_changed(self, travel_request_id: str, new_status: str, observation: str = ''):
    """
    E-mail opcional da tela 'Alterar Status' (botão 'Salvar e Enviar E-mail' do SAGU):
    informa ao solicitante a mudança de situação da viagem, com a observação.
    """
    try:
        from apps.travel_requests.models import TravelRequest
        travel = TravelRequest.objects.select_related('requester', 'destination').get(
            id=travel_request_id
        )
        from apps.notifications.servico import disparar
        if new_status == 'APPROVED':
            disparar('av_autorizada', travel, marcador='aprovada')
        elif new_status == 'REJECTED':
            disparar('sv_reprovada', travel, marcador='reprovada', motivo=observation)
        else:
            disparar(f'situacao:{new_status}', travel, marcador=new_status, motivo=observation)
    except Exception as exc:
        logger.error(f'Erro ao notificar mudança de status: {exc}', exc_info=True)
        raise self.retry(exc=exc)
