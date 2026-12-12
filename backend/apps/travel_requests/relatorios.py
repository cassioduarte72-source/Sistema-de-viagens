"""
Consultas do painel e a planilha anual (o SAGU exporta o ano em XLSX).

Gasto considerado: valor empenhado quando houver; senão o custo calculado
da viagem (favorecidos + outros adiantamentos). Viagens canceladas ficam de fora.
"""
from datetime import date
from decimal import Decimal
from io import BytesIO

from django.db.models import Q
from openpyxl import Workbook
from openpyxl.styles import Font

from core.prazos import prazo_prestacao_contas
from .models import TravelRequest


SEM_GASTO = (
    TravelRequest.StatusChoices.DRAFT,
    TravelRequest.StatusChoices.CANCELLED,
    TravelRequest.StatusChoices.CANCELLED_REQUESTER,
    TravelRequest.StatusChoices.REJECTED,
)
SEM_PCV = SEM_GASTO


def custo_viagem(travel: TravelRequest) -> Decimal:
    if travel.committed_value:
        return travel.committed_value
    return (travel.total_beneficiaries_value or Decimal('0')) + sum(
        (a.value or Decimal('0') for a in travel.advances.all()), Decimal('0'),
    )


def _base(inicio=None, fim=None):
    qs = (
        TravelRequest.objects
        .exclude(status__in=SEM_GASTO)
        .select_related('requester', 'research_activity', 'destination', 'project', 'sponsor')
        .prefetch_related('beneficiaries', 'advances', 'fuelings')
    )
    if inicio:
        qs = qs.filter(departure_date__gte=inicio)
    if fim:
        qs = qs.filter(departure_date__lte=fim)
    return qs


def gastos(agrupar: str, inicio=None, fim=None):
    """agrupar: atividade | pessoa | periodo (mês)."""
    baldes = {}
    for viagem in _base(inicio, fim):
        valor = custo_viagem(viagem)
        if agrupar == 'pessoa':
            chave = viagem.requester.full_name
        elif agrupar == 'periodo':
            chave = viagem.departure_date.strftime('%Y-%m') if viagem.departure_date else '—'
        else:
            ativ = viagem.research_activity
            chave = f'{ativ.code} — {ativ.description}' if ativ else 'Sem atividade'
        item = baldes.setdefault(chave, {'chave': chave, 'viagens': 0, 'valor': Decimal('0')})
        item['viagens'] += 1
        item['valor'] += valor
    linhas = sorted(baldes.values(), key=lambda r: r['valor'], reverse=True)
    for linha in linhas:
        linha['valor'] = str(linha['valor'])
    return linhas


def pcv_pendentes(hoje: date | None = None):
    """Viagens cujo prazo de prestação de contas já corre e a PCV não foi enviada."""
    hoje = hoje or date.today()
    ok = ('SUBMITTED', 'UNDER_REVIEW', 'APPROVED', 'CLOSED')
    linhas = []
    qs = (
        TravelRequest.objects
        .exclude(status__in=SEM_PCV)
        .filter(return_date__isnull=False, return_date__lte=hoje)
        .select_related('requester')
        .prefetch_related('beneficiaries')
    )
    for viagem in qs:
        relatorio = getattr(viagem, 'accountability_report', None)
        if relatorio is not None and relatorio.status in ok:
            continue
        prazo = prazo_prestacao_contas(
            viagem.return_date, outra_unidade=bool(viagem.funded_by_other_unit),
        )
        linhas.append({
            'id': str(viagem.id),
            'numero': viagem.request_number,
            'solicitante': viagem.requester.full_name,
            'retorno': viagem.return_date.isoformat(),
            'prazo': prazo.isoformat() if prazo else None,
            'vencida': bool(prazo and hoje > prazo),
            'exemplo': viagem.is_example,
        })
    linhas.sort(key=lambda r: (not r['vencida'], r['prazo'] or ''))
    return linhas


def painel(hoje: date | None = None):
    from apps.fleet.models import Driver
    hoje = hoje or date.today()
    from datetime import timedelta
    pendentes = pcv_pendentes(hoje)
    cnh = []
    for motorista in Driver.objects.filter(active=True):
        if motorista.cnh_alert != 'OK':
            cnh.append({
                'nome': motorista.name,
                'validade': motorista.cnh_expiry.isoformat(),
                'alerta': motorista.cnh_alert,
                'exemplo': motorista.is_example,
            })
    from .models import BudgetLine
    alertas = []
    for linha in BudgetLine.objects.filter(active=True):
        if linha.em_alerta:
            alertas.append({
                'codigo': linha.code,
                'nome': linha.name,
                'disponivel': str(linha.available),
                'autorizado': str(linha.authorized_amount),
                'exemplo': linha.is_example,
            })
    por_status = {}
    for viagem in TravelRequest.objects.all():
        por_status[viagem.status] = por_status.get(viagem.status, 0) + 1
    return {
        'hoje': hoje.isoformat(),
        'viagens_por_status': por_status,
        'pcv_pendentes': len(pendentes),
        'pcv_vencidas': sum(1 for p in pendentes if p['vencida']),
        'cnh_em_alerta': cnh,
        'orcamento_em_alerta': alertas,
        'gastos_por_atividade': gastos('atividade'),
    }


def planilha_anual(ano: int) -> bytes:
    """XLSX no espírito do relatório anual do SAGU."""
    inicio, fim = date(ano, 1, 1), date(ano, 12, 31)
    viagens = (
        TravelRequest.objects
        .filter(Q(departure_date__year=ano) | Q(return_date__year=ano))
        .select_related('requester', 'destination', 'project', 'sponsor', 'research_activity')
        .prefetch_related('beneficiaries', 'advances', 'vehicle_assignments__vehicle', 'vehicle_assignments__driver', 'fuelings')
        .order_by('departure_date')
    )
    livro = Workbook()
    aba = livro.active
    aba.title = f'Viagens {ano}'
    cabecalho = [
        'Número', 'Situação', 'Solicitante', 'Favorecidos', 'Motorista entre favorecidos',
        'Saída', 'Retorno', 'Roteiro', 'Ônus', 'Projeto / patrocinador',
        'Atividade', 'Empenho', 'Processo SEI', 'OB', 'AP',
        'Diárias e adicionais (R$)', 'Outros adiantamentos (R$)', 'Combustível (R$)',
        'Valor considerado (R$)', 'Veículo',
        'Forma de pagamento', 'Tipo chave PIX', 'Chave PIX', 'Titular PIX', 'Documento do titular',
        'Exemplo',
    ]
    aba.append(cabecalho)
    for celula in aba[1]:
        celula.font = Font(bold=True)
    for viagem in viagens:
        favorecidos = list(viagem.beneficiaries.all())
        nomes = ', '.join(b.full_name for b in favorecidos) or viagem.requester.full_name
        motorista = ', '.join(b.full_name for b in favorecidos if b.is_driver)
        recurso = ''
        if viagem.project_id:
            recurso = f'{viagem.project.number} — {viagem.project.name}'
        elif viagem.sponsor_id:
            recurso = f'{viagem.sponsor.name} ({viagem.sponsor.document})'
        atividade = ''
        if viagem.research_activity_id:
            atividade = viagem.research_activity.code
        alocacoes = list(viagem.vehicle_assignments.all())
        veiculos = ', '.join(
            f'{a.vehicle.plate}' + (f' / {a.driver.name}' if a.driver_id else '')
            for a in alocacoes
        )
        combustivel = sum((f.total_value or Decimal('0') for f in viagem.fuelings.all()), Decimal('0'))
        pagador = next((b for b in favorecidos if b.payment_method == 'PIX'), favorecidos[0] if favorecidos else None)
        diarias = viagem.total_beneficiaries_value or Decimal('0')
        outros = sum((a.value or Decimal('0') for a in viagem.advances.all()), Decimal('0'))
        aba.append([
            viagem.request_number,
            viagem.get_status_display(),
            viagem.requester.full_name,
            nomes,
            motorista,
            viagem.departure_date.isoformat() if viagem.departure_date else '',
            viagem.return_date.isoformat() if viagem.return_date else '',
            viagem.itinerary or (str(viagem.destination) if viagem.destination_id else ''),
            viagem.get_cost_type_display(),
            recurso,
            atividade,
            viagem.commitment_number,
            viagem.sei_process,
            viagem.payment_order,
            viagem.payment_authorization,
            float(diarias),
            float(outros),
            float(combustivel),
            float(custo_viagem(viagem)),
            veiculos,
            pagador.get_payment_method_display() if pagador else '',
            pagador.get_pix_key_type_display() if pagador and pagador.pix_key_type else '',
            pagador.pix_key if pagador else '',
            pagador.pix_holder_name if pagador else '',
            pagador.pix_holder_document if pagador else '',
            'sim' if viagem.is_example else '',
        ])
    for coluna in aba.columns:
        aba.column_dimensions[coluna[0].column_letter].width = 22
    buffer = BytesIO()
    livro.save(buffer)
    return buffer.getvalue()


from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

PAPEIS_RELATORIO = ('FINANCE', 'ADMIN', 'DIRECTOR', 'SIL', 'SUPERVISOR')


class RelatorioViewSet(viewsets.ViewSet):
    """Painel, gastos e a planilha anual. Leitura para SOF, ordenador, SLT e chefia."""
    permission_classes = [IsAuthenticated]

    def _negar(self, request):
        if request.user.profile.profile_role not in PAPEIS_RELATORIO:
            return Response({'detail': 'Relatórios restritos à gestão da viagem.'}, status=status.HTTP_403_FORBIDDEN)
        return None

    def _periodo(self, request):
        inicio = request.query_params.get('inicio') or None
        fim = request.query_params.get('fim') or None
        try:
            inicio = date.fromisoformat(inicio) if inicio else None
            fim = date.fromisoformat(fim) if fim else None
        except ValueError:
            return None, None, Response({'error': 'Datas no formato AAAA-MM-DD.'}, status=400)
        return inicio, fim, None

    @action(detail=False, methods=['get'], url_path='painel')
    def painel_acao(self, request):
        negado = self._negar(request)
        if negado:
            return negado
        return Response(painel())

    @action(detail=False, methods=['get'], url_path='gastos')
    def gastos_acao(self, request):
        negado = self._negar(request)
        if negado:
            return negado
        agrupar = request.query_params.get('agrupar', 'atividade')
        if agrupar not in ('atividade', 'pessoa', 'periodo'):
            return Response({'error': 'agrupar: atividade, pessoa ou periodo.'}, status=400)
        inicio, fim, erro = self._periodo(request)
        if erro:
            return erro
        return Response(gastos(agrupar, inicio, fim))

    @action(detail=False, methods=['get'], url_path='tributos')
    def tributos(self, request):
        """Relatório de tributos por colaborador, com as alíquotas cadastradas."""
        negado = self._negar(request)
        if negado:
            return negado
        from decimal import Decimal
        from apps.travel_requests.models import TravelBeneficiary
        from apps.travel_requests.sdp_models import TaxParameter
        taxas = list(TaxParameter.objects.filter(active=True, code='IRRF').order_by('code'))
        baldes = {}
        for b in TravelBeneficiary.objects.exclude(
            travel_request__status__in=('DRAFT', 'CANCELLED', 'CANCELLED_REQUESTER', 'REJECTED'),
        ):
            item = baldes.setdefault(b.full_name, {'colaborador': b.full_name, 'base': Decimal('0')})
            item['base'] += b.total_value or 0
        linhas = []
        for nome, item in sorted(baldes.items()):
            tributos = {}
            for taxa in taxas:
                tributos[taxa.code] = str((item['base'] * (taxa.rate or 0) / Decimal('100')).quantize(Decimal('0.01')))
            linhas.append({'colaborador': nome, 'base': str(item['base'].quantize(Decimal('0.01'))), 'tributos': tributos})
        return Response({
            'aliquotas': [{'codigo': t.code, 'nome': t.name, 'aliquota': str(t.rate)} for t in taxas],
            'linhas': linhas,
        })

    @action(detail=False, methods=['get'], url_path='pcv-pendentes')
    def pcv_acao(self, request):
        negado = self._negar(request)
        if negado:
            return negado
        return Response(pcv_pendentes())

    @action(detail=False, methods=['get'], url_path='anual')
    def anual(self, request):
        negado = self._negar(request)
        if negado:
            return negado
        from django.http import HttpResponse
        try:
            ano = int(request.query_params.get('ano') or date.today().year)
        except ValueError:
            return Response({'error': 'Ano inválido.'}, status=400)
        conteudo = planilha_anual(ano)
        resp = HttpResponse(
            conteudo,
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        resp['Content-Disposition'] = f'attachment; filename="viagens-{ano}.xlsx"'
        return resp
