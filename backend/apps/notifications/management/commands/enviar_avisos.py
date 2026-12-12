"""Dispara lembretes e cobranças. Pode rodar todo dia: não reenvia o mesmo ciclo."""
from datetime import date

from django.core.management.base import BaseCommand

from apps.notifications.servico import garantir_avisos_padrao, processar_prazos


class Command(BaseCommand):
    help = 'Envia avisos por prazo (PCV e CNH). Idempotente no mesmo ciclo.'

    def add_arguments(self, parser):
        parser.add_argument('--hoje', help='Simula o dia do disparo (AAAA-MM-DD).')

    def handle(self, *args, **options):
        hoje = date.fromisoformat(options['hoje']) if options.get('hoje') else date.today()
        garantir_avisos_padrao()
        total = processar_prazos(hoje)
        self.stdout.write(self.style.SUCCESS(f'enviar_avisos ({hoje}): {total} envio(s).'))
