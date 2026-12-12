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
from django.core.management.base import BaseCommand

from core.prazos import prazo_prestacao_contas
from apps.travel_requests.models import TravelRequest
from apps.users.models import Favorecido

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

        bloqueados = 0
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

            if hoje >= vencimento + timedelta(days=1):
                bloqueados += self._bloquear(t, vencimento)

        from apps.notifications.servico import processar_prazos
        avisados = processar_prazos(hoje)
        self.stdout.write(self.style.SUCCESS(
            f'checar_prazos ({hoje}): avisos enviados={avisados} | '
            f'CPFs bloqueados={bloqueados}'
        ))

    def _bloquear(self, t, vencimento):
        n = 0
        motivo = f'PCV pendente da viagem {t.request_number} (prazo venceu em {vencimento}).'
        for b in t.beneficiaries.all():
            if b.cpf:
                n += Favorecido.objects.filter(cpf=b.cpf, blocked=False).update(
                    blocked=True, blocked_reason=motivo,
                )
        return n
