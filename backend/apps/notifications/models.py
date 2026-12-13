"""Avisos de e-mail configuráveis e o registro de cada envio."""
from django.db import models

from core.models import BaseModel


class AvisoEmail(BaseModel):
    """Modelo de aviso. A unidade liga, edita o texto e escolhe quem recebe."""

    class Gatilho(models.TextChoices):
        EVENTO = 'EVENTO', 'Evento'
        PRAZO = 'PRAZO', 'Prazo'

    code = models.CharField(max_length=40, unique=True, verbose_name='Código')
    name = models.CharField(max_length=120, verbose_name='Nome')
    active = models.BooleanField(default=True, verbose_name='Ligado')
    trigger = models.CharField(max_length=10, choices=Gatilho.choices, default=Gatilho.EVENTO)
    event = models.CharField(max_length=60, verbose_name='Evento')
    subject = models.CharField(max_length=200, verbose_name='Assunto')
    body = models.TextField(verbose_name='Corpo')
    to_requester = models.BooleanField(default=True, verbose_name='Solicitante')
    to_beneficiary = models.BooleanField(default=False, verbose_name='Favorecido')
    to_approver = models.BooleanField(default=False, verbose_name='Aprovador')
    to_finance = models.BooleanField(default=False, verbose_name='SOF')
    to_logistics = models.BooleanField(default=False, verbose_name='Logística (SLT)')
    copy_to = models.CharField(max_length=255, blank=True, verbose_name='Cópia fixa')
    business_days = models.PositiveIntegerField(default=2, verbose_name='Antecedência (dias úteis)')
    repeat_business_days = models.PositiveIntegerField(
        default=0, verbose_name='Repetir a cada (dias úteis)',
        help_text='Zero envia uma vez. Vale para a cobrança de prazo vencido.',
    )

    class Meta:
        db_table = 'email_notices'
        verbose_name = 'Aviso por e-mail'
        ordering = ['name']

    def __str__(self):
        return self.name


class EnvioEmail(BaseModel):
    """Cada disparo, para consulta e reenvio. A chave impede duplicidade."""

    class Status(models.TextChoices):
        SENT = 'ENVIADO', 'Enviado'
        FAILED = 'FALHA', 'Falha'

    notice = models.ForeignKey(AvisoEmail, null=True, on_delete=models.SET_NULL, related_name='dispatches')
    travel_request = models.ForeignKey(
        'travel_requests.TravelRequest', null=True, blank=True,
        on_delete=models.SET_NULL, related_name='email_dispatches',
    )
    recipient = models.EmailField(verbose_name='Destinatário')
    subject = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SENT)
    error = models.CharField(max_length=255, blank=True)
    chave = models.CharField(max_length=300, unique=True)
    reference = models.CharField(max_length=160, blank=True, verbose_name='Referência')

    class Meta:
        db_table = 'email_dispatches'
        verbose_name = 'Envio de e-mail'
        ordering = ['-created_at']
