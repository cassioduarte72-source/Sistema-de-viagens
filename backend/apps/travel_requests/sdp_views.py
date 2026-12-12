"""Endpoints do SDP: fase da SV, cota, numeração e relatórios salvos."""
from decimal import Decimal, InvalidOperation

from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.users.serializers import validar_pix
from .models import TravelRequest
from .sdp_models import (
    CreditLetter, CreditRequest, Invoice, PaymentAuthorizationDoc, PaymentRequestDoc,
    QuotaType, SavedReport, TaxParameter, TransportRequest, TravelAgency,
    TravelObjective, UnitQuota,
)
from .sdp_servico import (
    ROTULOS_SV, confirmar_cota, executar_relatorio, mudar_fase_sv,
    proximo_numero, retornar_fase_anterior,
)


class SdpViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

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
            for p in TaxParameter.objects.filter(active=True)
        ])

    @action(detail=False, methods=['get'], url_path='relatorios-salvos')
    def relatorios(self, request):
        return Response([
            {'id': str(r.id), 'nome': r.name, 'contexto': r.context, 'exemplo': r.is_example}
            for r in SavedReport.objects.all()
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


class PaymentAuthorizationViewSet(viewsets.ModelViewSet):
    """Autorização de pagamento, com conta bancária ou PIX do favorecido, fornecedor ou agência."""
    queryset = PaymentAuthorizationDoc.objects.all()
    serializer_class = PaymentAuthorizationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['travel_request', 'payment_method']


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


class InvoiceViewSet(viewsets.ModelViewSet):
    queryset = Invoice.objects.select_related('agency')
    serializer_class = type('InvoiceSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': Invoice, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]


class CreditRequestViewSet(viewsets.ModelViewSet):
    queryset = CreditRequest.objects.select_related('invoice')
    serializer_class = type('CreditRequestSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': CreditRequest, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]


class CreditLetterViewSet(viewsets.ModelViewSet):
    queryset = CreditLetter.objects.select_related('credit_request')
    serializer_class = type('CreditLetterSerializer', (serializers.ModelSerializer,), {
        'Meta': type('Meta', (), {'model': CreditLetter, 'fields': '__all__'}),
    })
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        from .sdp_servico import preencher_carta
        carta = serializer.save()
        preencher_carta(carta)


class PaymentRequestViewSet(viewsets.ModelViewSet):
    """Solicitação de pagamento, com a mesma forma (conta ou PIX) da autorização."""
    queryset = PaymentRequestDoc.objects.all()
    serializer_class = PaymentRequestSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['authorization', 'payment_method', 'status']
