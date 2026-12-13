"""Consulta e edição dos avisos, e o registro de envios com reenvio."""
from rest_framework import serializers, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import AvisoEmail, EnvioEmail
from .servico import PADROES, reenviar


class AvisoSerializer(serializers.ModelSerializer):
    class Meta:
        model = AvisoEmail
        fields = [
            'id', 'code', 'name', 'active', 'trigger', 'event', 'subject', 'body',
            'to_requester', 'to_beneficiary', 'to_approver', 'to_finance', 'to_logistics', 'copy_to',
            'business_days', 'repeat_business_days',
        ]


class EnvioSerializer(serializers.ModelSerializer):
    aviso = serializers.CharField(source='notice.name', read_only=True)
    viagem = serializers.CharField(source='travel_request.request_number', read_only=True)

    class Meta:
        model = EnvioEmail
        fields = [
            'id', 'aviso', 'viagem', 'recipient', 'subject', 'status', 'error',
            'reference', 'created_at',
        ]


class AvisoViewSet(viewsets.ModelViewSet):
    queryset = AvisoEmail.objects.all()
    serializer_class = AvisoSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def list(self, request, *args, **kwargs):
        from .servico import garantir_avisos_padrao
        garantir_avisos_padrao()
        return super().list(request, *args, **kwargs)

    @action(detail=False, methods=['get'], url_path='eventos')
    def eventos(self, request):
        return Response([
            {'codigo': item['event'], 'nome': item['name'], 'gatilho': item['trigger']}
            for item in PADROES
        ] + [
            {'codigo': 'fase', 'nome': 'Mudança de fase da SV', 'gatilho': 'EVENTO'},
            {'codigo': 'situacao', 'nome': 'Mudança de situação', 'gatilho': 'EVENTO'},
        ])


class EnvioViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = EnvioEmail.objects.select_related('notice', 'travel_request')
    serializer_class = EnvioSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['post'], url_path='reenviar')
    def reenviar_acao(self, request, pk=None):
        novo = reenviar(self.get_object())
        return Response(self.get_serializer(novo).data, status=201)
