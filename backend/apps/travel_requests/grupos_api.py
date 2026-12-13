"""API do grupo de viagem, da programação da frota e da conferência de saldo."""
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from .grupo_servico import (
    GrupoErro, adicionar_viajante, alocar_veiculo, apresentar, atualizar_periodo,
    avisar_logistica, conferencia, criar_grupo, definir_modo_saldo, modo_saldo,
    pendente, retirar_viajante,
)
from .grupos import GrupoViagem


def _erro(exc: GrupoErro):
    return Response({'error': exc.mensagem, 'alerta': exc.alerta}, status=400)


def _pode_ver_todos(perfil) -> bool:
    return perfil.profile_role in ('ADMIN', 'SIL', 'FINANCE', 'DIRECTOR', 'SUPERVISOR')


def _grupos_de(perfil):
    qs = GrupoViagem.objects.select_related('destination', 'created_by')
    if _pode_ver_todos(perfil):
        return qs
    return qs.filter(created_by=perfil)


class GrupoViagemViewSet(ViewSet):
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def list(self, request):
        grupos = _grupos_de(request.user.profile)
        return Response([apresentar(g) for g in grupos])

    def retrieve(self, request, pk=None):
        grupo = _grupos_de(request.user.profile).filter(pk=pk).first()
        if grupo is None:
            return Response({'error': 'Grupo não encontrado.'}, status=404)
        return Response(apresentar(grupo))

    def create(self, request):
        try:
            grupo = criar_grupo(request.user.profile, request.data)
        except GrupoErro as exc:
            return _erro(exc)
        avisar_logistica(
            grupo,
            'Nova viagem em grupo para programar um veículo.',
            marcador='criado',
        )
        return Response(apresentar(grupo), status=201)

    def partial_update(self, request, pk=None):
        grupo = _grupos_de(request.user.profile).filter(pk=pk).first()
        if grupo is None:
            return Response({'error': 'Grupo não encontrado.'}, status=404)
        if grupo.created_by_id != request.user.profile.id and request.user.profile.profile_role not in (
            'ADMIN', 'SIL', 'FINANCE',
        ):
            return Response({'error': 'Você não pode alterar este grupo.'}, status=403)
        try:
            atualizar_periodo(grupo, request.data)
        except GrupoErro as exc:
            return _erro(exc)
        grupo.refresh_from_db()
        return Response(apresentar(grupo))

    @action(detail=True, methods=['post'], url_path='viajantes')
    def viajantes(self, request, pk=None):
        grupo = _grupos_de(request.user.profile).filter(pk=pk).first()
        if grupo is None:
            return Response({'error': 'Grupo não encontrado.'}, status=404)
        try:
            adicionar_viajante(grupo, request.user.profile, request.data)
        except GrupoErro as exc:
            return _erro(exc)
        return Response(apresentar(grupo), status=201)

    @action(detail=True, methods=['post'], url_path='retirar')
    def retirar(self, request, pk=None):
        grupo = _grupos_de(request.user.profile).filter(pk=pk).first()
        if grupo is None:
            return Response({'error': 'Grupo não encontrado.'}, status=404)
        try:
            retirar_viajante(grupo, request.data.get('membro'))
        except GrupoErro as exc:
            return _erro(exc)
        return Response(apresentar(grupo))

    @action(detail=True, methods=['post'], url_path='vincular')
    def vincular(self, request, pk=None):
        grupo = _grupos_de(request.user.profile).filter(pk=pk).first()
        if grupo is None:
            return Response({'error': 'Grupo não encontrado.'}, status=404)
        ids = request.data.get('solicitacoes') or []
        if not ids:
            return Response({'error': 'Escolha ao menos uma solicitação.'}, status=400)
        try:
            for identificador in ids:
                adicionar_viajante(grupo, request.user.profile, {'solicitacao': identificador})
        except GrupoErro as exc:
            return _erro(exc)
        return Response(apresentar(grupo))

    @action(detail=False, methods=['get'], url_path='pendentes')
    def pendentes(self, request):
        papel = request.user.profile.profile_role
        if papel not in ('SIL', 'ADMIN', 'FINANCE'):
            return Response({'error': 'Painel restrito à logística e ao financeiro.'}, status=403)
        lista = []
        for grupo in GrupoViagem.objects.select_related('destination').order_by('departure_date'):
            if pendente(grupo):
                lista.append(apresentar(grupo))
        return Response(lista)

    @action(detail=True, methods=['post'], url_path='alocar')
    def alocar(self, request, pk=None):
        from apps.fleet.models import Driver, Vehicle
        grupo = GrupoViagem.objects.filter(pk=pk).first()
        if grupo is None:
            return Response({'error': 'Grupo não encontrado.'}, status=404)
        vehicle = Vehicle.objects.filter(pk=request.data.get('vehicle')).first()
        if vehicle is None:
            return Response({'error': 'Escolha o veículo.'}, status=400)
        driver = None
        if request.data.get('driver'):
            driver = Driver.objects.filter(pk=request.data.get('driver')).first()
            if driver is None:
                return Response({'error': 'Motorista não encontrado.'}, status=400)
        try:
            alocar_veiculo(grupo, request.user.profile, vehicle, driver)
        except GrupoErro as exc:
            return _erro(exc)
        return Response(apresentar(grupo))

    @action(detail=False, methods=['get'], url_path='conferencia')
    def conferencia_viagem(self, request):
        from .models import TravelRequest
        viagem = TravelRequest.objects.filter(pk=request.query_params.get('viagem')).first()
        if viagem is None:
            return Response({'error': 'Solicitação não encontrada.'}, status=404)
        perfil = request.user.profile
        if perfil.profile_role not in ('ADMIN', 'SIL', 'FINANCE', 'DIRECTOR', 'SUPERVISOR'):
            if viagem.requester_id != perfil.id:
                return Response({'error': 'Sem acesso a esta solicitação.'}, status=403)
        return Response(conferencia(viagem))

    @action(detail=False, methods=['get', 'put'], url_path='politica-saldo')
    def politica(self, request):
        if request.method == 'PUT':
            if request.user.profile.profile_role not in ('ADMIN', 'FINANCE'):
                return Response({'error': 'Só o financeiro ou o administrador muda esta regra.'}, status=403)
            modo = definir_modo_saldo(request.data.get('modo'))
        else:
            modo = modo_saldo()
        return Response({
            'modo': modo,
            'rotulo': 'Bloquear o envio' if modo == 'bloquear' else 'Só alertar',
        })
