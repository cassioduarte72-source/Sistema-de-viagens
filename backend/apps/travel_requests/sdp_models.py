"""
Documentos do SDP (v4.21.0, leitura em 11/12/2026, unidade CNPMF).

O status do SAGU continua em TravelRequest.status. A fase oficial do SDP
fica em TravelRequest.sdp_phase e nos documentos abaixo. As alçadas
(Diretor/Supervisor, Presidente, DE, DE e MAPA) existem como fases; o
mapeamento não traz o gatilho numérico de cada uma, então a escolha da
alçada é um dado (SdpApprovalRule), não uma constante inventada.

Numeração: UNIDADE-NNNNNN/AAAA (ex.: CNPMF-000004/2026), por tipo de
documento e por ano.
"""
from decimal import Decimal

from django.db import models

from core.models import BaseModel
from core.pagamentos import DadosPagamento


class DocumentSequence(BaseModel):
    """Contador por unidade, tipo e ano. Não é um documento."""
    unit = models.CharField(max_length=20, default='CNPMF', verbose_name='Unidade')
    kind = models.CharField(max_length=30, verbose_name='Tipo')
    year = models.PositiveIntegerField(verbose_name='Ano')
    last_number = models.PositiveIntegerField(default=0, verbose_name='Último número')

    class Meta:
        db_table = 'sdp_sequences'
        constraints = [
            models.UniqueConstraint(fields=['unit', 'kind', 'year'], name='uniq_seq_sdp'),
        ]


class TravelObjective(BaseModel):
    """Objetivo da viagem (lista do SDP). O catálogo é editável: a leitura trouxe só uma parte."""
    name = models.CharField(max_length=120, unique=True, verbose_name='Objetivo')
    active = models.BooleanField(default=True)
    is_example = models.BooleanField(default=False, verbose_name='Dado de exemplo')

    class Meta:
        db_table = 'sdp_objectives'
        ordering = ['name']
        verbose_name = 'Objetivo de viagem'

    def __str__(self):
        return self.name


class SdpApprovalRule(BaseModel):
    """
    Alçada condicional. `when` guarda a condição quando ela for conhecida
    (ex.: {"internacional": true}). Vazio significa: a tela existe, o gatilho
    ainda não foi mapeado — quem encaminha escolhe a alçada.
    """
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=80)
    phase = models.CharField(max_length=40, verbose_name='Fase da SV')
    priority = models.PositiveIntegerField(default=100, verbose_name='Prioridade')
    when = models.JSONField(default=dict, blank=True)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)

    class Meta:
        db_table = 'sdp_approval_rules'
        verbose_name = 'Alçada do SDP'


class SdpPhaseLog(BaseModel):
    """Histórico de fase do SDP, inclusive reedição e retorno à fase anterior."""
    travel_request = models.ForeignKey(
        'travel_requests.TravelRequest', on_delete=models.CASCADE,
        related_name='sdp_phase_logs',
    )
    document_kind = models.CharField(max_length=20, default='SV')
    from_phase = models.CharField(max_length=40, blank=True)
    to_phase = models.CharField(max_length=40)
    note = models.TextField(blank=True)
    changed_by = models.ForeignKey(
        'users.UserProfile', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='sdp_phase_logs',
    )

    class Meta:
        db_table = 'sdp_phase_logs'
        ordering = ['created_at']


class QuotaType(BaseModel):
    """Tipo de cota (ex.: Cota Embrapa, Cota Emergência)."""
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=120)
    active = models.BooleanField(default=True)
    is_example = models.BooleanField(default=False)

    class Meta:
        db_table = 'sdp_quota_types'
        verbose_name = 'Tipo de cota'

    def __str__(self):
        return self.name


class UnitQuota(BaseModel):
    """
    Cota da unidade no exercício. Saldo = inicial + remanejado + suplementado
    − bloqueado − utilizado. Relatório "Cotas por Unidade".
    """
    unit = models.CharField(max_length=20, default='CNPMF')
    quota_type = models.ForeignKey(QuotaType, on_delete=models.PROTECT, related_name='balances')
    fiscal_year = models.PositiveIntegerField()
    initial_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    reallocated = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='Remanejado')
    supplemented = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='Suplementado')
    blocked = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='Bloqueado/empenhado')
    used = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name='Utilizado')
    is_example = models.BooleanField(default=False)

    class Meta:
        db_table = 'sdp_unit_quotas'
        constraints = [
            models.UniqueConstraint(
                fields=['unit', 'quota_type', 'fiscal_year'], name='uniq_cota_unidade_ano',
            ),
        ]

    @property
    def balance(self) -> Decimal:
        return (
            (self.initial_amount or 0) + (self.reallocated or 0) + (self.supplemented or 0)
            - (self.blocked or 0) - (self.used or 0)
        )


class QuotaConfirmation(BaseModel):
    """
    Confirmar Cota. Fontes distintas por fase: solicitação, confirmação e aprovação.
    """
    class Phase(models.TextChoices):
        REQUEST = 'REQUEST', 'Solicitação'
        CONFIRMATION = 'CONFIRMATION', 'Confirmação'
        APPROVAL = 'APPROVAL', 'Aprovação'

    travel_request = models.ForeignKey(
        'travel_requests.TravelRequest', on_delete=models.CASCADE,
        related_name='quota_confirmations',
    )
    quota = models.ForeignKey(UnitQuota, null=True, blank=True, on_delete=models.PROTECT)
    phase = models.CharField(max_length=20, choices=Phase.choices, default=Phase.REQUEST)
    executing_unit = models.CharField(max_length=20, blank=True, verbose_name='Unidade executora')
    action_plan = models.CharField(max_length=40, blank=True, verbose_name='Plano de ação')
    cost_center = models.CharField(max_length=40, blank=True, verbose_name='Centro de custo')
    source_request = models.CharField(max_length=20, blank=True, verbose_name='Fonte da solicitação')
    source_confirmation = models.CharField(max_length=20, blank=True, verbose_name='Fonte da confirmação')
    source_approval = models.CharField(max_length=20, blank=True, verbose_name='Fonte da aprovação')
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    confirmed_by = models.ForeignKey(
        'users.UserProfile', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='quota_confirmations',
    )

    class Meta:
        db_table = 'sdp_quota_confirmations'
        verbose_name = 'Confirmação de cota'


class TravelAgency(DadosPagamento, BaseModel):
    """Agência de turismo. Hoje, no CNPMF, Ideias Turismo Ltda."""
    name = models.CharField(max_length=200)
    unit = models.CharField(max_length=20, default='CNPMF')
    active = models.BooleanField(default=True)
    discount_national = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, verbose_name='Desconto nacional (%)',
    )
    discount_international = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, verbose_name='Desconto internacional (%)',
    )
    is_example = models.BooleanField(default=False)
    bank_info = models.CharField(max_length=120, blank=True, verbose_name='Dados bancários')

    class Meta:
        db_table = 'sdp_agencies'
        verbose_name = 'Agência de turismo'

    def __str__(self):
        return self.name


class TaxParameter(BaseModel):
    """Cadastro antigo de alíquota. A fatura de passagens não usa retenção."""
    code = models.CharField(max_length=10, unique=True)
    name = models.CharField(max_length=40)
    rate = models.DecimalField(max_digits=6, decimal_places=3, verbose_name='Alíquota (%)')
    active = models.BooleanField(default=True)

    class Meta:
        db_table = 'sdp_tax_parameters'
        verbose_name = 'Parâmetro de imposto'


class SdpAuthorization(BaseModel):
    """Autorização de Viagem (AV), gerada quando a SV é aprovada."""

    class Status(models.TextChoices):
        APPROVED_PENDING = 'APPROVED_PENDING', 'Aprovada (pendente de solicitar pagamento)'
        PAYMENT_FULL = 'PAYMENT_FULL', 'Pagamento solicitado (total)'
        PAYMENT_PARTIAL = 'PAYMENT_PARTIAL', 'Pagamento solicitado (parcial)'
        SUSPENDED_FULL = 'SUSPENDED_FULL', 'Pagamento suspenso (total)'
        SUSPENDED_PARTIAL = 'SUSPENDED_PARTIAL', 'Pagamento suspenso (parcial)'
        CLOSED_UNPAID = 'CLOSED_UNPAID', 'Encerrada sem pagamento'
        CLOSED_PARTIAL = 'CLOSED_PARTIAL', 'Encerrada com pagamento parcial'
        CANCELLED = 'CANCELLED', 'Cancelada (sem pagamento)'

    number = models.CharField(max_length=25, unique=True, blank=True)
    travel_request = models.OneToOneField(
        'travel_requests.TravelRequest', on_delete=models.PROTECT, related_name='sdp_authorization',
    )
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.APPROVED_PENDING)

    class Meta:
        db_table = 'sdp_authorizations'
        verbose_name = 'Autorização de viagem (AV)'


class TransportRequest(BaseModel):
    """Requisição de Transporte (RT) e o bilhete da agência."""

    class Status(models.TextChoices):
        EDITING = 'EDITING', 'Em edição'
        APPROVED = 'APPROVED', 'Aprovada (pendente de cadastrar/confirmar bilhete)'
        TICKET_CONFIRMED = 'TICKET_CONFIRMED', 'Bilhete confirmado'
        CANCELLED = 'CANCELLED', 'Cancelada — sem pagamento'

    class Ticket(models.TextChoices):
        NONE = 'NONE', 'Sem bilhete'
        REGISTERED = 'REGISTERED', 'Bilhete cadastrado'
        CONFIRMED = 'CONFIRMED', 'Bilhete confirmado'

    number = models.CharField(max_length=25, unique=True, blank=True)
    travel_request = models.ForeignKey(
        'travel_requests.TravelRequest', on_delete=models.CASCADE, related_name='transport_requests',
    )
    agency = models.ForeignKey(TravelAgency, null=True, blank=True, on_delete=models.PROTECT)
    origin_airport = models.CharField(max_length=80, blank=True)
    destination_airport = models.CharField(max_length=80, blank=True)
    flight_date = models.DateField(null=True, blank=True)
    airline = models.CharField(max_length=40, blank=True, verbose_name='CIA')
    flight_number = models.CharField(max_length=20, blank=True, verbose_name='Voo')
    notes = models.TextField(blank=True)
    estimated_value = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    ticket_number = models.CharField(max_length=40, blank=True)
    ticket_status = models.CharField(max_length=12, choices=Ticket.choices, default=Ticket.NONE)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.EDITING)
    unused = models.BooleanField(default=False, verbose_name='Bilhete não utilizado')

    class Meta:
        db_table = 'sdp_transport_requests'
        verbose_name = 'Requisição de transporte (RT)'


class Invoice(BaseModel):
    """Fatura da agência."""

    class Status(models.TextChoices):
        NONE = 'NONE', 'Sem registro'
        EDITING = 'EDITING', 'Em edição'
        AUTHENTICATED = 'AUTHENTICATED', 'Autenticada'

    number = models.CharField(max_length=25, unique=True, blank=True)
    agency = models.ForeignKey(TravelAgency, on_delete=models.PROTECT, related_name='invoices')
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.EDITING)
    gross_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    requests = models.ManyToManyField(TransportRequest, blank=True, related_name='invoices')

    class Meta:
        db_table = 'sdp_invoices'
        verbose_name = 'Fatura'


class CreditRequest(BaseModel):
    """Solicitação de crédito emitida a partir da fatura."""
    number = models.CharField(max_length=25, unique=True, blank=True)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name='credit_requests')
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        db_table = 'sdp_credit_requests'
        verbose_name = 'Solicitação de crédito'


class CreditLetter(BaseModel):
    """Carta de crédito. O valor a pagar é o da fatura, sem IRRF, INSS ou ISS."""
    number = models.CharField(max_length=25, unique=True, blank=True)
    credit_request = models.OneToOneField(
        CreditRequest, on_delete=models.PROTECT, related_name='letter',
    )
    gross_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    irrf = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    inss = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    iss = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    class Meta:
        db_table = 'sdp_credit_letters'
        verbose_name = 'Carta de crédito'

    @property
    def net_amount(self) -> Decimal:
        """Valor a pagar: o valor da fatura, sem retenção."""
        return self.gross_amount or Decimal('0')


class PaymentAuthorizationDoc(DadosPagamento, BaseModel):
    """Autorização de pagamento (passagem ou diária)."""
    number = models.CharField(max_length=25, unique=True, blank=True)
    credit_letter = models.ForeignKey(
        CreditLetter, null=True, blank=True, on_delete=models.PROTECT, related_name='payment_authorizations',
    )
    travel_request = models.ForeignKey(
        'travel_requests.TravelRequest', null=True, blank=True,
        on_delete=models.PROTECT, related_name='payment_authorizations',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    authorized = models.BooleanField(default=False)

    class Meta:
        db_table = 'sdp_payment_authorizations'
        verbose_name = 'Autorização de pagamento'


class PaymentRequestDoc(DadosPagamento, BaseModel):
    """Solicitar pagamento (diárias da AV ou fatura). Pode ser excluída ou ter a suspensão desfeita."""

    class Status(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Solicitado'
        EXCLUDED = 'EXCLUDED', 'Excluído'
        SUSPENDED = 'SUSPENDED', 'Suspenso'

    authorization = models.ForeignKey(
        SdpAuthorization, null=True, blank=True, on_delete=models.CASCADE, related_name='payment_requests',
    )
    payment_authorization = models.ForeignKey(
        PaymentAuthorizationDoc, null=True, blank=True, on_delete=models.CASCADE, related_name='requests',
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    partial = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED)

    class Meta:
        db_table = 'sdp_payment_requests'
        verbose_name = 'Solicitação de pagamento'


class PassportRequest(BaseModel):
    """Pedido de passaporte vinculado à viagem internacional."""

    class Status(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Solicitado'
        ISSUED = 'ISSUED', 'Emitido'
        CANCELLED = 'CANCELLED', 'Cancelado'

    travel_request = models.ForeignKey(
        'travel_requests.TravelRequest', on_delete=models.CASCADE, related_name='passport_requests',
    )
    holder_name = models.CharField(max_length=200, verbose_name='Requerente')
    cpf = models.CharField(max_length=14, blank=True)
    destination_country = models.CharField(max_length=80, verbose_name='País')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED)
    is_example = models.BooleanField(default=False)

    class Meta:
        db_table = 'sdp_passport_requests'
        verbose_name = 'Pedido de passaporte'


class PagamentoViagem(BaseModel):
    """Parcela a pagar da viagem: adiantamento, diárias ou acerto. Recebe a OB."""

    class Kind(models.TextChoices):
        ADVANCE = 'ADIANTAMENTO', 'Adiantamento'
        DAILY = 'DIARIAS', 'Diárias'
        SETTLEMENT = 'ACERTO', 'Acerto ou reembolso'

    travel_request = models.ForeignKey(
        'travel_requests.TravelRequest', on_delete=models.CASCADE, related_name='pagamentos_ob',
    )
    beneficiary = models.ForeignKey(
        'travel_requests.TravelBeneficiary', null=True, blank=True, on_delete=models.CASCADE,
        related_name='pagamentos_ob',
    )
    kind = models.CharField(max_length=16, choices=Kind.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    cpf = models.CharField(max_length=14)
    payee_name = models.CharField(max_length=200, blank=True)
    reference_date = models.DateField(null=True, blank=True, verbose_name='Data de referência')
    ob_number = models.CharField(max_length=30, blank=True, verbose_name='Número da OB')
    ob_date = models.DateField(null=True, blank=True, verbose_name='Emissão da OB')
    reference_code = models.CharField(
        max_length=40, unique=True, null=True, blank=True,
        verbose_name='Código de referência',
        help_text='Ex.: SAGU V2026-0123 ADT. A SOF cola este código na observação do documento hábil.',
    )
    origem = models.CharField(max_length=80)

    class Meta:
        db_table = 'travel_ob_payments'
        constraints = [
            models.UniqueConstraint(fields=['origem'], name='uniq_pagamento_ob_origem'),
        ]

    def __str__(self):
        return f'{self.kind} {self.amount} {self.cpf}'


class ImportacaoOb(BaseModel):
    """Log de uma carga de ordens bancárias."""
    source = models.CharField(max_length=40, default='conob-pdf')
    filename = models.CharField(max_length=200, blank=True)
    imported_by = models.ForeignKey(
        'users.UserProfile', null=True, blank=True, on_delete=models.SET_NULL,
        related_name='importacoes_ob',
    )
    registered_count = models.PositiveIntegerField(default=0)
    closed_count = models.PositiveIntegerField(default=0)
    doubt_count = models.PositiveIntegerField(default=0)
    missing_count = models.PositiveIntegerField(default=0)
    ignored_count = models.PositiveIntegerField(default=0)
    conference_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'ob_imports'
        ordering = ['-created_at']


class LinhaImportacaoOb(BaseModel):
    """Uma OB lida na importação e o que o sistema fez com ela."""

    class Status(models.TextChoices):
        REGISTERED = 'REGISTRADA', 'Registrada'
        DOUBT = 'DUVIDA', 'Em dúvida'
        MISSING = 'NAO_ENCONTRADA', 'Não encontrada'
        IGNORED = 'IGNORADA', 'Fora do recorte'
        DUPLICATE = 'DUPLICADA', 'Já registrada'
        REVIEW = 'CONFERENCIA', 'Aguardando conferência'
        CANCELLED = 'CANCELADA', 'Cancelada'

    importacao = models.ForeignKey(ImportacaoOb, on_delete=models.CASCADE, related_name='linhas')
    ob_number = models.CharField(max_length=30, blank=True)
    issued_on = models.DateField(null=True, blank=True)
    document = models.CharField(max_length=20, blank=True)
    payee_name = models.CharField(max_length=200, blank=True)
    amount = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices)
    payment = models.ForeignKey(
        PagamentoViagem, null=True, blank=True, on_delete=models.SET_NULL, related_name='linhas',
    )
    candidates = models.JSONField(default=list, blank=True)
    permite_encerrar = models.BooleanField(
        default=True,
        help_text='Casamento por nome com mais de um candidato não encerra a viagem.',
    )

    class Meta:
        db_table = 'ob_import_lines'
        ordering = ['created_at']


class SdpRotuloMapa(BaseModel):
    """
    Mapa rótulo → campo do preenchimento assistido na tela Nova SV.
    Vazio significa: usar o arquivo padrão. A tela Configuração grava
    sinônimos e seletores aqui. O mapa entra no botão Preencher SV: depois
    de salvar, a pessoa arrasta o botão Preencher SV de novo para a barra de marcadores.
    """
    mapa = models.JSONField(default=dict, blank=True, verbose_name='Mapa')
    note = models.CharField(max_length=200, blank=True, verbose_name='Nota')

    class Meta:
        db_table = 'sdp_rotulo_mapas'
        verbose_name = 'Mapa de rótulos do SDP'
        verbose_name_plural = 'Mapas de rótulos do SDP'


class SavedReport(BaseModel):
    """Gerador de relatórios: definição salva por contexto (SV, AV, RT, PCV, Fatura, Solicitação de crédito)."""
    name = models.CharField(max_length=160)
    context = models.CharField(max_length=30)
    definition = models.JSONField(default=dict, blank=True)
    owner = models.ForeignKey(
        'users.UserProfile', null=True, blank=True, on_delete=models.SET_NULL, related_name='saved_reports',
    )
    is_example = models.BooleanField(default=False)

    class Meta:
        db_table = 'sdp_saved_reports'
        verbose_name = 'Relatório salvo'
