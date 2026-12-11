"""apps/users/views.py — Endpoints de perfil do usuário autenticado."""
from django.db.models import Q
from rest_framework import viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Favorecido, Fornecedor
from .serializers import UserProfileDetailSerializer, FavorecidoSerializer, FornecedorSerializer


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def me(request):
    """Retorna o perfil completo do usuário logado (usado pelo frontend após login)."""
    return Response(UserProfileDetailSerializer(request.user.profile).data)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def favorecidos_search(request):
    """
    Busca de favorecidos por nome ou matrícula (representa o banco do SAGU).
    Usado pelo campo 'Favorecido' da solicitação. Exige ao menos 2 caracteres.
    """
    q = request.query_params.get('q', '').strip()
    tipo = request.query_params.get('tipo', '').strip()  # EMPLOYEE | COLLABORATOR
    if len(q) < 2:
        return Response([])
    qs = Favorecido.objects.filter(active=True)
    tipos = (
        Favorecido.PersonType.EMPLOYEE,
        Favorecido.PersonType.COLLABORATOR,
        Favorecido.PersonType.RELEASED,
    )
    if tipo in tipos:
        qs = qs.filter(person_type=tipo)
    qs = qs.filter(
        Q(full_name__icontains=q) | Q(registration_number__icontains=q)
    )[:20]
    return Response(FavorecidoSerializer(qs, many=True).data)


class FavorecidoViewSet(viewsets.ModelViewSet):
    """
    Cadastro de empregados, colaboradores e usuários liberados.
    A busca rápida continua em /favorecidos/. Aqui o SLT e o admin mantêm a lista.
    """
    serializer_class = FavorecidoSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['person_type', 'active', 'blocked', 'is_example']
    search_fields = ['full_name', 'registration_number', 'cpf']

    def get_queryset(self):
        return Favorecido.objects.all().order_by('full_name')

    def _exige_cadastro(self):
        if self.request.user.profile.profile_role not in ('ADMIN', 'SIL', 'FINANCE'):
            raise PermissionDenied('Cadastro de pessoas restrito ao SLT, ao SOF e ao administrador.')

    def perform_create(self, serializer):
        self._exige_cadastro()
        serializer.save()

    def perform_update(self, serializer):
        self._exige_cadastro()
        serializer.save()

    def perform_destroy(self, instance):
        self._exige_cadastro()
        instance.delete()


class FornecedorViewSet(viewsets.ModelViewSet):
    """Fornecedores com conta bancária ou PIX."""
    serializer_class = FornecedorSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['active', 'payment_method', 'is_example']

    def get_queryset(self):
        return Fornecedor.objects.all().order_by('name')

    def _exige_cadastro(self):
        if self.request.user.profile.profile_role not in ('ADMIN', 'SIL', 'FINANCE'):
            raise PermissionDenied('Cadastro de fornecedores restrito ao SLT, ao SOF e ao administrador.')

    def perform_create(self, serializer):
        self._exige_cadastro()
        serializer.save()

    def perform_update(self, serializer):
        self._exige_cadastro()
        serializer.save()

    def perform_destroy(self, instance):
        self._exige_cadastro()
        instance.delete()
