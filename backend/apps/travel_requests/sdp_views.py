"""Endpoints do SDP: fase da SV, cota, numeração e relatórios salvos."""
from decimal import Decimal, InvalidOperation

from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.users.serializers import validar_pix
from .models import TravelRequest
from .sdp_models import (
    CreditLetter, CreditRequest, Invoice, PassportRequest, PaymentAuthorizationDoc,
    PaymentRequestDoc, QuotaType, SavedReport, TaxParameter, TransportRequest,
    TravelAgency, TravelObjective, UnitQuota,
)
from .sdp_servico import (
    ROTULOS_SV, confirmar_cota, executar_relatorio, mudar_fase_sv,
    proximo_numero, retornar_fase_anterior,
)


class SdpViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get', 'put'], url_path='mapa-rotulos')
    def mapa_rotulos(self, request):
        from .sdp_preenchimento import resposta_mapa, salvar_mapa_rotulos
        if request.method == 'PUT':
            if request.user.profile.profile_role not in ('ADMIN', 'FINANCE'):
                return Response(
                    {'detail': 'Acesso restrito à configuração.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            try:
                salvar_mapa_rotulos(request.data.get('mapa'))
            except ValueError as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(resposta_mapa())

    @action(detail=False, methods=['post'], url_path='restaurar-mapa-rotulos')
    def restaurar_mapa(self, request):
        from .sdp_preenchimento import resposta_mapa, restaurar_mapa_rotulos
        if request.user.profile.profile_role not in ('ADMIN', 'FINANCE'):
            return Response(
                {'detail': 'Acesso restrito à configuração.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        restaurar_mapa_rotulos()
        return Response(resposta_mapa())

    @action(detail=False, methods=['get', 'put'], url_path='modo-aprovacao')
    def modo_aprovacao(self, request):
        from .fila_sdp import definir_modo, modo_publico
        if request.method == 'PUT':
            if request.user.profile.profile_role not in ('ADMIN', 'FINANCE'):
                return Response(
                    {'detail': 'Acesso restrito à configuração.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            dados = request.data or {}
            definir_modo(
                bool(dados.get('aprovacao_no_sdp', True)),
                bool(dados.get('solicitante_copia_sdp', False)),
                dados.get('quem_envia_sdp'),
            )
        return Response(modo_publico())

    @action(detail=False, methods=['get', 'put'], url_path='meios-transporte')
    def meios_transporte(self, request):
        from .meios_sdp import definir_rotulos, opcoes_meio, PADRAO
        if request.method == 'PUT':
            if request.user.profile.profile_role not in ('ADMIN', 'FINANCE'):
                return Response(
                    {'detail': 'Acesso restrito à configuração.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            try:
                opcoes = definir_rotulos(request.data.get('rotulos') or {})
            except ValueError as exc:
                return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        else:
            opcoes = opcoes_meio()
        return Response({
            'meios': opcoes,
            'padrao': [{'value': codigo, 'label': rotulo} for codigo, rotulo in PADRAO],
        })

    @action(detail=False, methods=['get'], url_path='fila-envio')
    def fila_envio(self, request):
        from .fila_sdp import PAPEL_LOGISTICA, consultar_fila, modo_publico
        if request.user.profile.profile_role not in PAPEL_LOGISTICA:
            return Response(
                {'detail': 'A fila é da logística.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        linhas = consultar_fila(
            unidade=request.query_params.get('unidade') or '',
            inicio=request.query_params.get('inicio') or '',
            fim=request.query_params.get('fim') or '',
            situacao=request.query_params.get('situacao') or 'na_fila',
        )
        return Response({'modo': modo_publico(), 'linhas': linhas})

    @action(detail=False, methods=['post'], url_path='registrar-fila')
    def registrar_fila(self, request):
        from .fila_sdp import PAPEL_LOGISTICA, registrar_linha
        if request.user.profile.profile_role not in PAPEL_LOGISTICA:
            return Response(
                {'detail': 'A fila é da logística.'},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            travel, numero = registrar_linha(
                request.data.get('linha') or '',
                request.data.get('texto') or request.data.get('numero') or '',
                request.user.profile,
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'numero_sv': numero,
            'status': travel.status,
            'viagem_id': str(travel.id),
        })

    @action(detail=False, methods=['get'], url_path='fases')
    def fases(self, request):
        return Response([{'codigo': k, 'rotulo': v} for k, v in ROTULOS_SV.items()])

    @action(detail=False, methods=['post'], url_path='numero')
    def numero(self, request):
        tipo = (request.data.get('tipo') or 'SV').upper()
        unidade = request.data.get('unidade') or 'CNPMF'
        return Response({'numero': proximo_numero(tipo, unidade)})

    @action(detail=False, methods=['post'], url_path='fase')
    def fase(self, request):
        viagem = TravelRequest.objects.get(pk=request.data.get('viagem'))
        try:
            mudar_fase_sv(
                viagem, request.data.get('fase') or '',
                request.user.profile, request.data.get('observacao') or '',
            )
        except (ValueError, TravelRequest.DoesNotExist) as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({'fase': viagem.sdp_phase, 'rotulo': ROTULOS_SV.get(viagem.sdp_phase, viagem.sdp_phase)})

    @action(detail=False, methods=['post'], url_path='retornar-fase')
    def retornar(self, request):
        viagem = TravelRequest.objects.get(pk=request.data.get('viagem'))
        try:
            retornar_fase_anterior(viagem, request.user.profile, request.data.get('observacao') or '')
        except ValueError as exc:
            return Response({'error': str(exc)}, status=400)
        return Response({'fase': viagem.sdp_phase})

    @action(detail=False, methods=['get', 'put'], url_path='diarias')
    def diarias(self, request):
        from core.models import SystemConfig
        chaves = {
            'DAILY_RATE_I_CAPITAL': ('160.00', 'Categoria I, capital e DF'),
            'DAILY_RATE_I_INTERIOR': ('128.00', 'Categoria I, interior'),
            'DAILY_RATE_II_IV_CAPITAL': ('640.00', 'Categorias II a IV, teto capital'),
            'DAILY_RATE_II_IV_INTERIOR': ('512.00', 'Categorias II a IV, teto interior'),
            'DAILY_RATE_INTERNATIONAL': ('200.00', 'Diária internacional'),
        }
        if request.method == 'PUT':
            for chave, valor in (request.data or {}).items():
                if chave not in chaves:
                    continue
                SystemConfig.objects.update_or_create(
                    config_key=chave,
                    defaults={'config_value': str(valor), 'description': chaves[chave][1]},
                )
        return Response([
            {
                'chave': chave,
                'rotulo': rotulo,
                'valor': SystemConfig.get_value(chave, padrao),
            }
            for chave, (padrao, rotulo) in chaves.items()
        ])

    @action(detail=False, methods=['get'], url_path='cotas')
    def cotas(self, request):
        linhas = []
        for cota in UnitQuota.objects.select_related('quota_type'):
            linhas.append({
                'id': str(cota.id),
                'unidade': cota.unit,
                'tipo': cota.quota_type.name,
                'exercicio': cota.fiscal_year,
                'inicial': str(cota.initial_amount),
                'remanejado': str(cota.reallocated),
                'suplementado': str(cota.supplemented),
                'bloqueado': str(cota.blocked),
                'utilizado': str(cota.used),
                'saldo': str(cota.balance),
                'exemplo': cota.is_example,
            })
        return Response(linhas)

    @action(detail=False, methods=['post'], url_path='confirmar-cota')
    def confirmar(self, request):
        try:
            viagem = TravelRequest.objects.get(pk=request.data['viagem'])
            cota = UnitQuota.objects.get(pk=request.data['cota'])
            valor = Decimal(str(request.data.get('valor') or '0'))
        except (KeyError, TravelRequest.DoesNotExist, UnitQuota.DoesNotExist, InvalidOperation) as exc:
            return Response({'error': str(exc)}, status=400)
        try:
            conf = confirmar_cota(
                viagem, cota, valor, request.user.profile,
                executing_unit=request.data.get('unidade_executora') or 'CNPMF',
                action_plan=request.data.get('plano_acao') or '',
                cost_center=request.data.get('centro_custo') or '',
                source_request=request.data.get('fonte_solicitacao') or '',
                source_confirmation=request.data.get('fonte_confirmacao') or '',
                source_approval=request.data.get('fonte_aprovacao') or '',
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=400)
        return Response({'id': str(conf.id), 'fase': viagem.sdp_phase, 'saldo': str(cota.balance)})

    @action(detail=False, methods=['get'], url_path='impostos')
    def impostos(self, request):
        return Response([
            {'codigo': p.code, 'nome': p.name, 'aliquota': str(p.rate)}
            for p in TaxParameter.objects.none()
        ])

    @action(detail=False, methods=['get', 'post'], url_path='relatorios-salvos')
    def relatorios(self, request):
        if request.method == 'POST':
            salvo = SavedReport.objects.create(
                name=request.data.get('nome') or 'Relatório',
                context=request.data.get('contexto') or 'SV',
                definition=request.data.get('definicao') or {'metrica': 'diarias_por_empregado'},
                owner=request.user.profile,
            )
            return Response({'id': str(salvo.id), 'nome': salvo.name}, status=201)
        return Response([
            {'id': str(r.id), 'nome': r.name, 'contexto': r.context, 'exemplo': r.is_example}
            for r in SavedReport.objects.all()
        ])

    @action(detail=False, methods=['get', 'post'], url_path='regras')
    def regras(self, request):
        from .sdp_models import SdpApprovalRule
        if request.method == 'POST':
            regra = SdpApprovalRule.objects.create(
                code=request.data.get('codigo') or f'ALC-{SdpApprovalRule.objects.count() + 1:03d}',
                name=request.data.get('nome') or 'Alçada',
                phase=request.data.get('fase') or 'AWAITING_DIRECTOR',
                priority=int(request.data.get('prioridade') or 100),
                when=request.data.get('quando') or {},
                description=request.data.get('descricao') or '',
            )
            return Response({'id': str(regra.id), 'codigo': regra.code}, status=201)
        return Response([
            {
                'id': str(r.id), 'codigo': r.code, 'nome': r.name, 'fase': r.phase,
                'prioridade': r.priority, 'quando': r.when, 'ativa': r.active,
            }
            for r in SdpApprovalRule.objects.order_by('priority')
        ])

    @action(detail=True, methods=['get'], url_path='executar')
    def executar(self, request, pk=None):
        try:
            salvo = SavedReport.objects.get(pk=pk)
        except SavedReport.DoesNotExist:
            return Response({'error': 'Relatório não encontrado.'}, status=404)
        return Response({'nome': salvo.name, 'linhas': executar_relatorio(salvo)})

    @action(detail=False, methods=['get'], url_path='tipos-cota')
    def tipos(self, request):
        return Response([
            {'id': str(t.id), 'codigo': t.code, 'nome': t.name}
            for t in QuotaType.objects.filter(active=True)
        ])


class _PixSerializer(serializers.ModelSerializer):
    def validate(self, data):
        data = super().validate(data)
        return validar_pix(self, data)


class AgencySerializer(_PixSerializer):
    class Meta:
        model = TravelAgency
        fields = '__all__'


class PaymentAuthorizationSerializer(_PixSerializer):
    class Meta:
        model = PaymentAuthorizationDoc
        fields = '__all__'


class PaymentRequestSerializer(_PixSerializer):
    class Meta:
        model = PaymentRequestDoc
        fields = '__all__'


class AgencyViewSet(viewsets.ModelViewSet):
    queryset = TravelAgency.objects.all().order_by('name')
    serializer_class = AgencySerializer
    permission_classes = [IsAuthenticated]


class TaxParameterViewSet(viewsets.ModelViewSet):
    queryset = TaxParameter.objects.exclude(code__in=('IRRF', 'INSS', 'ISS'))
    serializer_class = type('TaxSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': TaxParameter, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]
    pagination_class = None


class PassportViewSet(viewsets.ModelViewSet):
    queryset = PassportRequest.objects.select_related('travel_request')
    serializer_class = type('PassportSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': PassportRequest, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]
    filterset_fields = ['travel_request', 'status']


class PaymentAuthorizationViewSet(viewsets.ModelViewSet):
    """Autorização de pagamento, com conta bancária ou PIX do favorecido, fornecedor ou agência."""
    queryset = PaymentAuthorizationDoc.objects.all()
    serializer_class = PaymentAuthorizationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['travel_request', 'payment_method']

    def perform_create(self, serializer):
        _com_numero(serializer, 'AUTORIZACAO')


class ObjectiveViewSet(viewsets.ModelViewSet):
    queryset = TravelObjective.objects.filter(active=True).order_by('name')
    serializer_class = type('ObjectiveSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': TravelObjective, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]
    pagination_class = None


class TransportViewSet(viewsets.ModelViewSet):
    queryset = TransportRequest.objects.select_related('agency', 'travel_request')
    serializer_class = type('TransportSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': TransportRequest, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]
    filterset_fields = ['travel_request', 'status', 'ticket_status']

    def perform_create(self, serializer):
        from .sdp_servico import proximo_numero
        serializer.save(number=serializer.validated_data.get('number') or proximo_numero('RT'))

    @action(detail=True, methods=['post'], url_path='desfazer-confirmacao')
    def desfazer(self, request, pk=None):
        rt = self.get_object()
        rt.ticket_status = 'REGISTERED'
        rt.status = 'APPROVED'
        rt.save(update_fields=['ticket_status', 'status', 'updated_at'])
        return Response(self.get_serializer(rt).data)


def _com_numero(serializer, tipo):
    from .sdp_servico import proximo_numero
    numero = serializer.validated_data.get('number') or proximo_numero(tipo)
    return serializer.save(number=numero)


class InvoiceViewSet(viewsets.ModelViewSet):
    queryset = Invoice.objects.select_related('agency')
    serializer_class = type('InvoiceSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': Invoice, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        _com_numero(serializer, 'FATURA')


class CreditRequestViewSet(viewsets.ModelViewSet):
    queryset = CreditRequest.objects.select_related('invoice')
    serializer_class = type('CreditRequestSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': CreditRequest, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        _com_numero(serializer, 'CREDITO')


class CreditLetterViewSet(viewsets.ModelViewSet):
    queryset = CreditLetter.objects.select_related('credit_request')
    serializer_class = type('CreditLetterSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': CreditLetter, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        from .sdp_servico import preencher_carta
        carta = _com_numero(serializer, 'CARTA')
        preencher_carta(carta)


class PaymentRequestViewSet(viewsets.ModelViewSet):
    """Solicitação de pagamento, com a mesma forma (conta ou PIX) da autorização."""
    queryset = PaymentRequestDoc.objects.all()
    serializer_class = PaymentRequestSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['authorization', 'payment_method', 'status']

    @action(detail=True, methods=['post'], url_path='excluir')
    def excluir(self, request, pk=None):
        item = self.get_object()
        item.status = 'EXCLUDED'
        item.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(item).data)

    @action(detail=True, methods=['post'], url_path='suspender')
    def suspender(self, request, pk=None):
        item = self.get_object()
        item.status = 'SUSPENDED'
        item.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(item).data)

    @action(detail=True, methods=['post'], url_path='desfazer-suspensao')
    def desfazer_suspensao(self, request, pk=None):
        item = self.get_object()
        if item.status != 'SUSPENDED':
            return Response({'error': 'A solicitação não está suspensa.'}, status=400)
        item.status = 'REQUESTED'
        item.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(item).data)
