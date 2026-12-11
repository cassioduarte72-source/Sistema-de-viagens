"""
checar_prazos — rotina diária de prazos da Prestação de Contas (PCV) e da CNH.

Prazo da PCV = fim da viagem + N dias úteis (PCV_DEADLINE_DAYS=5,
PCV_DEADLINE_MODE=uteis). PCV_DEADLINE_MODE=corridos volta ao calendário
corrido, se a unidade assim definir.
- Falta 1 dia para o vencimento → e-mail ao solicitante/envolvidos com link.
- 1 dia (ou mais) após o vencimento sem prestar contas → bloqueia o CPF do
  favorecido (inadimplente): ele não pode ser incluído em nova viagem até regularizar.
- CNH que vence em 30 dias, ou que vence no dia, avisa o SLT.

Em produção, agendar via Celery Beat (diário). Em desenvolvimento/simulação,
rodar manualmente:  python manage.py checar_prazos
Use --hoje AAAA-MM-DD para simular a checagem em outra data.
"""
from datetime import date, timedelta
from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand

from core.prazos import prazo_prestacao_contas
from apps.fleet.models import Driver
from apps.travel_requests.models import TravelRequest
from apps.users.models import UserProfile, Favorecido

# Status de PCV que contam como "prestou contas" (não é mais inadimplente)
PCV_OK = ('SUBMITTED', 'UNDER_REVIEW', 'APPROVED', 'CLOSED')
# Status de viagem que não geram obrigação de PCV
SEM_PCV = ('DRAFT', 'CANCELLED', 'CANCELLED_REQUESTER', 'REJECTED')


class Command(BaseCommand):
    help = 'Verifica prazos da PCV: avisa 1 dia antes e bloqueia inadimplentes 1 dia após.'

    def add_arguments(self, parser):
        parser.add_argument('--hoje', help='Simula a checagem nesta data (AAAA-MM-DD).')

    def handle(self, *args, **options):
        hoje = date.fromisoformat(options['hoje']) if options.get('hoje') else date.today()

        avisados = bloqueados = cnh_avisos = 0
        trips = (
            TravelRequest.objects
            .exclude(status__in=SEM_PCV)
            .select_related('requester')
            .prefetch_related('beneficiaries')
        )
        for t in trips:
            if not t.return_date:
                continue
            vencimento = prazo_prestacao_contas(
                t.return_date, outra_unidade=bool(getattr(t, 'funded_by_other_unit', False)),
            )
            pcv = t.accountability_report if hasattr(t, 'accountability_report') else None
            if pcv and pcv.status in PCV_OK:
                continue  # já prestou contas

            if hoje == vencimento - timedelta(days=1):
                self._avisar(t, vencimento)
                avisados += 1
            if hoje >= vencimento + timedelta(days=1):
                bloqueados += self._bloquear(t, vencimento)

        cnh_avisos = self._avisar_cnh(hoje)
        self.stdout.write(self.style.SUCCESS(
            f'checar_prazos ({hoje}): avisos enviados={avisados} | '
            f'CPFs bloqueados={bloqueados} | CNH={cnh_avisos}'
        ))

    def _destinatarios(self, t):
        dests = [t.requester.email] + [b.email for b in t.beneficiaries.all() if b.email]
        return list({d for d in dests if d})

    def _avisar(self, t, vencimento):
        dests = self._destinatarios(t)
        if not dests:
            return
        send_mail(
            subject=f'[SAV Embrapa] Falta 1 dia — Prestação de Contas {t.request_number}',
            message=(
                'Prezado(a),\n\n'
                f'Falta 1 dia para o fim do prazo da prestação de contas da viagem '
                f'{t.request_number} (retorno em {t.return_date}; prazo até {vencimento}).\n\n'
                f'Insira os documentos comprobatórios no SAV (Prestação de Contas): '
                f'{settings.FRONTEND_URL}\n\n'
                'Após o prazo, o CPF ficará bloqueado para novas viagens até a regularização.\n\n'
                'Atenciosamente,\nSistema de Autorização de Viagens — Embrapa'
            ),
            from_email=settings.DEFAULT_FROM_EMAIL, recipient_list=dests, fail_silently=True,
        )

    def _bloquear(self, t, vencimento):
        n = 0
        motivo = f'PCV pendente da viagem {t.request_number} (prazo venceu em {vencimento}).'
        for b in t.beneficiaries.all():
            if b.cpf:
                n += Favorecido.objects.filter(cpf=b.cpf, blocked=False).update(
                    blocked=True, blocked_reason=motivo,
                )
        return n

    def _avisar_cnh(self, hoje):
        """Avisa o SLT no dia em que a CNH entra na janela de 30 dias e no dia do vencimento."""
        destinatarios = list(
            UserProfile.objects.filter(profile_role__in=('SIL', 'ADMIN'), is_active=True)
            .values_list('email', flat=True)
        )
        destinatarios = [d for d in destinatarios if d]
        if not destinatarios:
            return 0
        n = 0
        for motorista in Driver.objects.filter(active=True):
            falta = (motorista.cnh_expiry - hoje).days
            if falta not in (30, 0):
                continue
            texto = (
                'vence hoje' if falta == 0
                else f'vence em {motorista.cnh_expiry:%d/%m/%Y} (faltam 30 dias)'
            )
            send_mail(
                subject=f'[SAV Embrapa] CNH de {motorista.name} {texto}',
                message=(
                    'Prezados,\n\n'
                    f'A CNH de {motorista.name} ({motorista.cnh_number}) {texto}.\n'
                    'Viagem com saída depois do vencimento não pode reservar este motorista.\n\n'
                    f'Acesse o SAV: {settings.FRONTEND_URL}\n\n'
                    'Atenciosamente,\nSistema de Autorização de Viagens — Embrapa'
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=destinatarios,
                fail_silently=True,
            )
            n += 1
        return n
