"""
apps/travel_requests/views.py — ViewSets com permissões por objeto e filtros.

Implementa o fluxo completo de uma solicitação: criação, edição, envio e aprovação.
Usuários só acessam suas próprias solicitações (exceto papéis autorizados).
"""

import hashlib
from datetime import datetime
from django.db.models import Q
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from django.utils import timezone
from django.db import transaction

from core.audit import log_audit
from apps.notifications.tasks import notify_approval_required, notify_decision_made
from .models import TravelRequest, TravelAuthorization, Destination, ResearchActivity
from .serializers import (
    TravelRequestListSerializer,
    TravelRequestDetailSerializer,
    TravelAuthorizationSerializer,
    DestinationSerializer,
    ResearchActivitySerializer,
)
from .filters import TravelRequestFilter
from .sagu_actions import (
    TravelRequestSaguActionsMixin, WizardActionsMixin,
    FINANCE_ROLES, SAGU_STATUS_LABELS,
)
from .permissions import TravelRequestPermission


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def research_activities_search(request):
    """
    Busca de atividades de pesquisa / Plano de Ação por código ou descrição.
    Usado pelos campos 'Plano de Ação' / 'Objetivos da Viagem'. Mín. 2 caracteres.
    """
    q = request.query_params.get('q', '').strip()
    responsavel = request.query_params.get('responsavel', '').strip()
    qs = ResearchActivity.objects.filter(active=True)
    if responsavel:
        # Atividades no nome do responsável (ex.: as do solicitante, quando Com Ônus)
        qs = qs.filter(responsible__icontains=responsavel)
    if len(q) >= 2:
        qs = qs.filter(Q(code__icontains=q) | Q(description__icontains=q))
    return Response(ResearchActivitySerializer(qs[:50], many=True).data)


class TravelRequestViewSet(TravelRequestSaguActionsMixin, WizardActionsMixin, viewsets.ModelViewSet):
    """
    CRUD completo de solicitações de viagem com controle de acesso por objeto.

    Regras de acesso:
    - REQUESTER: vê apenas suas próprias solicitações
    - SUPERVISOR: vê solicitações de sua equipe
    - TRAVEL_ANALYST/FINANCE/ADMIN: vê todas as solicitações
    """
    permission_classes = [IsAuthenticated, TravelRequestPermission]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_class = TravelRequestFilter
    search_fields = [
        'request_number', 'requester__full_name', 'destination__city', 'objective',
        'numero_sv_sdp',
    ]
    ordering_fields = ['created_at', 'departure_date', 'status', 'estimated_daily_total']
    ordering = ['-created_at']

    def get_queryset(self):
        """Filtra queryset conforme o perfil do usuário logado."""
        user_profile = self.request.user.profile
        role = user_profile.profile_role

        if role in ['TRAVEL_ANALYST', 'FINANCE', 'ADMIN', 'SIL']:
            # Acesso total (SIL/SLT precisa ver as solicitações encaminhadas)
            return TravelRequest.objects.select_related(
                'requester', 'destination'
            ).all()
        elif role == 'SUPERVISOR':
            # Vê suas próprias + as de sua equipe
            subordinate_ids = user_profile.subordinates.values_list('id', flat=True)
            return TravelRequest.objects.select_related(
                'requester', 'destination'
            ).filter(
                requester__in=[user_profile.id, *subordinate_ids]
            )
        else:
            # Empregado geral: só as viagens em que participa —
            # solicitadas POR ele (requester) ou PARA ele (favorecido, por nome)
            return TravelRequest.objects.select_related(
                'requester', 'destination'
            ).filter(
                Q(requester=user_profile)
                | Q(beneficiaries__full_name=user_profile.full_name)
            ).distinct()

    def get_serializer_class(self):
        if self.action == 'list':
            return TravelRequestListSerializer
        return TravelRequestDetailSerializer

    @action(detail=True, methods=['post'], url_path='submit')
    def submit(self, request, pk=None):
        """
        Envia a solicitação para aprovação.
        Transição de status: DRAFT → SUBMITTED.
        Dispara e-mail de notificação para o supervisor via Celery.
        """
        travel_request = self.get_object()

        if not travel_request.can_be_submitted:
            return Response(
                {'error': 'Solicitação não pode ser enviada no estado atual.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        from .fila_sdp import aprovacao_no_sdp
        from .servicos import OrcamentoInsuficiente, adiantamentos_em_aberto, iniciar_fluxo, reservar
        if adiantamentos_em_aberto(request.user.profile) >= 3:
            return Response(
                {'error': (
                    'Há 3 prestações de contas pendentes. A Deliberação 17/2012, '
                    'item 6, "c", veda nova viagem até regularizar.'
                )},
                status=status.HTTP_400_BAD_REQUEST,
            )
        from .grupo_servico import SaldoInsuficiente, preparar_envio
        aviso_saldo = None
        try:
            with transaction.atomic():
                aviso_saldo = preparar_envio(travel_request)
                try:
                    reservar(travel_request, request.user.profile)
                except OrcamentoInsuficiente:
                    if not (aviso_saldo and aviso_saldo.get('modo') == 'alertar'):
                        raise
                travel_request.submit()
                from .grupo_servico import submeter_restante_do_grupo
                submeter_restante_do_grupo(travel_request, request.user.profile)
                # Modo ligado: a aprovação é no SDP. A fila da logística recebe
                # a viagem agora, sem abrir chefia nem ordenador no SAGU.
                if not aprovacao_no_sdp():
                    iniciar_fluxo(travel_request)
                    TravelAuthorization.objects.create(
                        travel_request=travel_request,
                        authorizer=travel_request.requester.supervisor or travel_request.requester,
                        authorization_level=1,
                        decision=TravelAuthorization.DecisionChoices.PENDING,
                    )
        except OrcamentoInsuficiente as exc:
            return Response(
                {
                    'error': str(exc),
                    'disponivel': str(exc.disponivel),
                    'solicitado': str(exc.solicitado),
                    'linha': exc.linha.code,
                    'alerta_saldo': True,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except SaldoInsuficiente as exc:
            return Response(
                {
                    'error': str(exc),
                    'alerta_saldo': True,
                    'conferencia': exc.conferencia,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

            # Fluxo direto ao SLT: as requisições de veículo (Solicitadas)
            # acompanham a viagem e ficam disponíveis para o SLT reservar.
            from apps.fleet.models import VehicleRequisition
            for req in travel_request.vehicle_requisitions.filter(
                status=VehicleRequisition.Status.REQUESTED
            ):
                req.send_to_slt()

        if not aprovacao_no_sdp() and travel_request.requester.supervisor:
            notify_approval_required.delay(str(travel_request.id))

        dados = TravelRequestDetailSerializer(travel_request, context={'request': request}).data
        if aviso_saldo:
            dados = dict(dados)
            dados['alerta_saldo'] = True
            dados['conferencia'] = aviso_saldo
        return Response(dados)

    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel(self, request, pk=None):
        """Cancela a solicitação. Apenas o próprio solicitante pode cancelar."""
        travel_request = self.get_object()

        from .servicos import auditar, liberar
        try:
            with transaction.atomic():
                travel_request.cancel_by_requester()
                liberar(travel_request, request.user.profile, 'Cancelada pelo solicitante')
                auditar(
                    travel_request, 'CANCEL', request.user.profile, request,
                    depois={'status': travel_request.status},
                )
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(
            TravelRequestDetailSerializer(travel_request, context={'request': request}).data
        )

    def update(self, request, *args, **kwargs):
        """Edição permitida apenas em solicitações com status DRAFT."""
        travel_request = self.get_object()
        if not travel_request.can_be_edited:
            return Response(
                {'error': 'Apenas solicitações em rascunho podem ser editadas.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        return super().update(request, *args, **kwargs)

    @action(detail=False, methods=['get'], url_path='tabela-diarias')
    def tabela_diarias(self, request):
        """Valores vigentes para o formulário não duplicar a tabela no frontend."""
        from .calculos import tabela_publica
        return Response(tabela_publica())

    @action(detail=False, methods=['post'], url_path='calcular')
    def calcular(self, request):
        """Calcula diárias, meia diária, adicional e adiantamento sem gravar."""
        from datetime import date as date_cls
        from .calculos import calcular_pedido
        dados = request.data
        try:
            saida = date_cls.fromisoformat(dados.get('departure_date') or dados.get('saida'))
            retorno = date_cls.fromisoformat(dados.get('return_date') or dados.get('retorno'))
        except (TypeError, ValueError):
            return Response(
                {'error': 'Informe departure_date e return_date no formato AAAA-MM-DD.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            resultado = calcular_pedido(
                saida=saida,
                retorno=retorno,
                cidade=dados.get('city') or dados.get('cidade') or '',
                uf=dados.get('state') or dados.get('uf') or '',
                internacional=bool(dados.get('is_international') or dados.get('internacional')),
                sem_pernoite=bool(dados.get('sem_pernoite')),
                limitrofe=bool(dados.get('limitrofe')),
                categoria=dados.get('categoria') or dados.get('rate_category') or 'I',
                valor_informado=dados.get('valor_diaria') or dados.get('daily_rate'),
                em_dobro=bool(dados.get('em_dobro')),
                hotel=dados.get('hotel') or 0,
                adicionais=dados.get('adicionais') or 0,
                outros=dados.get('outros') or 0,
                deslocamento_comprovado=dados.get('deslocamento_comprovado') or 0,
                adiantamento_excepcional=bool(dados.get('adiantamento_excepcional')),
            )
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({k: (str(v) if not isinstance(v, (bool, str)) else v) for k, v in resultado.items()})

    @action(detail=False, methods=['get'], url_path='minha-caixa')
    def minha_caixa(self, request):
        """Etapas pendentes do papel do usuário (chefia ou ordenador, e os demais)."""
        from .models import ApprovalDecision
        from .servicos import pode_decidir
        perfil = request.user.profile
        pendentes = (
            ApprovalDecision.objects
            .filter(decision=ApprovalDecision.Decision.PENDING)
            .select_related('travel_request', 'travel_request__requester', 'travel_request__destination')
            .order_by('sequence')
        )
        linhas = []
        for etapa in pendentes:
            viagem = etapa.travel_request
            if not pode_decidir(perfil, viagem, etapa):
                continue
            linhas.append({
                'id': str(viagem.id),
                'numero': viagem.request_number,
                'solicitante': viagem.requester.full_name,
                'roteiro': viagem.itinerary or str(viagem.destination or '—'),
                'saida': viagem.departure_date,
                'retorno': viagem.return_date,
                'etapa': etapa.step_name,
                'etapa_codigo': etapa.step_code,
                'status': viagem.status,
                'exemplo': viagem.is_example,
            })
        return Response(linhas)

    @action(detail=True, methods=['post'], url_path='decidir')
    def decidir_etapa(self, request, pk=None):
        """Aprova ou não atende a etapa pendente da viagem."""
        from .servicos import auditar, decidir
        from apps.notifications.tasks import notify_status_changed
        viagem = self.get_object()
        decisao = request.data.get('decision') or request.data.get('decisao')
        nota = request.data.get('note') or request.data.get('observacao') or ''
        try:
            etapa = decidir(viagem, request.user.profile, decisao, nota)
        except PermissionError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_403_FORBIDDEN)
        except ValueError as exc:
            return Response({'error': str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        auditar(
            viagem,
            'APPROVE' if decisao == 'APPROVED' else 'REJECT',
            request.user.profile, request,
            depois={'etapa': etapa.step_code, 'decisao': decisao, 'status': viagem.status},
        )
        if request.data.get('send_email', True):
            notify_status_changed.delay(str(viagem.id), viagem.status, nota or etapa.step_name)
        viagem.refresh_from_db()
        return Response(TravelRequestDetailSerializer(viagem, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='finalizar')
    def finalizar(self, request, pk=None):
        """
        Finalização do SAGU: horários reais e, se houver veículo, odômetro
        inicial e final. Pode ser chamada mesmo depois do empenho.
        """
        from django.utils import timezone as dj_tz
        from django.utils.dateparse import parse_datetime
        viagem = self.get_object()
        saida = parse_datetime(request.data.get('actual_departure_at') or '')
        retorno = parse_datetime(request.data.get('actual_return_at') or '')
        if request.data.get('actual_departure_at') and saida is None:
            return Response(
                {'actual_departure_at': 'Use data e hora ISO (AAAA-MM-DDTHH:MM).'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if request.data.get('actual_return_at') and retorno is None:
            return Response(
                {'actual_return_at': 'Use data e hora ISO (AAAA-MM-DDTHH:MM).'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if saida and dj_tz.is_naive(saida):
            saida = dj_tz.make_aware(saida)
        if retorno and dj_tz.is_naive(retorno):
            retorno = dj_tz.make_aware(retorno)
        if saida and retorno and retorno < saida:
            return Response(
                {'actual_return_at': 'O retorno real não pode ser anterior à saída real.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if saida:
            viagem.actual_departure_at = saida
        if retorno:
            viagem.actual_return_at = retorno
        odo_ini = request.data.get('odometer_start')
        odo_fim = request.data.get('odometer_end')
        requisicao = None
        req_id = request.data.get('requisition_id')
        if req_id or odo_ini or odo_fim:
            qs = viagem.vehicle_requisitions.all()
            requisicao = qs.filter(pk=req_id).first() if req_id else qs.order_by('-created_at').first()
            if requisicao is None and (odo_ini or odo_fim):
                return Response(
                    {'requisition_id': 'Não há requisição de veículo para lançar o odômetro.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        if requisicao and (odo_ini not in (None, '') or odo_fim not in (None, '')):
            try:
                if odo_ini not in (None, ''):
                    requisicao.odometer_start = int(odo_ini)
                if odo_fim not in (None, ''):
                    requisicao.odometer_end = int(odo_fim)
            except (TypeError, ValueError):
                return Response({'odometer_end': 'Odômetro deve ser um número inteiro.'}, status=400)
            if (
                requisicao.odometer_start is not None
                and requisicao.odometer_end is not None
                and requisicao.odometer_end < requisicao.odometer_start
            ):
                return Response(
                    {'odometer_end': 'O odômetro final não pode ser menor que o inicial.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if requisicao.odometer_start is not None and requisicao.odometer_end is not None:
                requisicao.actual_km = requisicao.odometer_end - requisicao.odometer_start
            requisicao.save()
        viagem.save(update_fields=['actual_departure_at', 'actual_return_at', 'updated_at'])
        if viagem.can_transition_to(TravelRequest.StatusChoices.COMPLETED):
            viagem.change_status(
                TravelRequest.StatusChoices.COMPLETED,
                changed_by=request.user.profile,
                observation='Finalizada com horários reais.',
            )
        return Response(TravelRequestDetailSerializer(viagem, context={'request': request}).data)

    @action(detail=True, methods=['post'], url_path='integracao')
    def integracao(self, request, pk=None):
        """
        Grava identificadores de SEI/SIAFI/SAGU/SDP sem chamar esses sistemas.
        Corpo: {system, kind, value} ou {slots: [{system, kind, value}, ...]}.
        OB e AP também atualizam as colunas da viagem.
        """
        from .servicos import registrar_integracao
        perfil = request.user.profile
        if perfil.profile_role not in ('FINANCE', 'SIL', 'ADMIN', 'DIRECTOR'):
            return Response({'error': 'Sem permissão para lançar integração.'}, status=403)
        viagem = self.get_object()
        slots = request.data.get('slots')
        if not slots:
            slots = [request.data]
        gravados = []
        for slot in slots:
            system = (slot.get('system') or '').strip().upper()
            kind = (slot.get('kind') or '').strip().upper()
            value = slot.get('value') or ''
            if not system or not kind:
                return Response({'error': 'Cada item precisa de system e kind.'}, status=400)
            obj = registrar_integracao(viagem, system, kind, value, slot.get('extra'))
            if obj:
                gravados.append({'system': obj.system, 'kind': obj.kind, 'value': obj.value})
            if kind == 'OB':
                viagem.payment_order = str(value)
            if kind == 'AP':
                viagem.payment_authorization = str(value)
        viagem.save(update_fields=['payment_order', 'payment_authorization', 'updated_at'])
        return Response({'slots': gravados, 'payment_order': viagem.payment_order,
                         'payment_authorization': viagem.payment_authorization})


class TravelAuthorizationViewSet(viewsets.ReadOnlyModelViewSet):
    """
    Endpoints para aprovação e rejeição de solicitações.
    Apenas supervisores, diretores e admins têm acesso.
    """
    serializer_class = TravelAuthorizationSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user_profile = self.request.user.profile
        return TravelAuthorization.objects.filter(
            authorizer=user_profile,
            decision=TravelAuthorization.DecisionChoices.PENDING,
        ).select_related('travel_request', 'travel_request__requester')

    @action(detail=False, methods=['get'], url_path='pending')
    def pending(self, request):
        """Lista solicitações pendentes de aprovação do usuário logado."""
        qs = self.get_queryset()
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='approve')
    def approve(self, request, pk=None):
        """
        Aprova uma solicitação com assinatura eletrônica SHA-256.
        Hash = SHA256(travel_request_id + authorizer_id + timestamp + 'APPROVED')
        """
        authorization = self.get_object()
        from .servicos import decidir, etapa_pendente
        if etapa_pendente(authorization.travel_request):
            try:
                decidir(authorization.travel_request, request.user.profile, 'APPROVED', '')
            except (PermissionError, ValueError) as exc:
                codigo = status.HTTP_403_FORBIDDEN if isinstance(exc, PermissionError) else status.HTTP_400_BAD_REQUEST
                return Response({'error': str(exc)}, status=codigo)
            notify_decision_made.delay(str(authorization.travel_request_id), 'APPROVED')
            return Response({'message': 'Etapa aprovada.', 'status': authorization.travel_request.status})

        with transaction.atomic():
            now = timezone.now()
            sig_input = (
                f"{authorization.travel_request_id}"
                f"{authorization.authorizer_id}"
                f"{now.isoformat()}"
                f"APPROVED"
            )
            signature = hashlib.sha256(sig_input.encode()).hexdigest()

            authorization.decision = TravelAuthorization.DecisionChoices.APPROVED
            authorization.digital_signature_hash = signature
            authorization.authorized_at = now
            authorization.ip_address = self._get_client_ip(request)
            authorization.user_agent = request.META.get('HTTP_USER_AGENT', '')
            authorization.save()

            # Atualiza status da solicitação
            travel_request = authorization.travel_request
            travel_request.status = TravelRequest.StatusChoices.APPROVED
            travel_request.save()

        # Notifica solicitante sobre aprovação
        notify_decision_made.delay(str(travel_request.id), 'APPROVED')

        return Response({'message': 'Solicitação aprovada com sucesso.', 'signature': signature})

    @action(detail=True, methods=['post'], url_path='reject')
    def reject(self, request, pk=None):
        """Rejeita a solicitação. Justificativa é obrigatória."""
        authorization = self.get_object()
        justification = request.data.get('justification', '').strip()

        if not justification:
            return Response(
                {'error': 'Justificativa é obrigatória ao rejeitar.'},
                status=status.HTTP_400_BAD_REQUEST
            )
        from .servicos import decidir, etapa_pendente
        if etapa_pendente(authorization.travel_request):
            try:
                decidir(authorization.travel_request, request.user.profile, 'REJECTED', justification)
            except (PermissionError, ValueError) as exc:
                codigo = status.HTTP_403_FORBIDDEN if isinstance(exc, PermissionError) else status.HTTP_400_BAD_REQUEST
                return Response({'error': str(exc)}, status=codigo)
            notify_decision_made.delay(str(authorization.travel_request_id), 'REJECTED')
            return Response({'message': 'Solicitação não atendida.'})

        with transaction.atomic():
            now = timezone.now()
            sig_input = (
                f"{authorization.travel_request_id}"
                f"{authorization.authorizer_id}"
                f"{now.isoformat()}"
                f"REJECTED"
            )
            signature = hashlib.sha256(sig_input.encode()).hexdigest()

            authorization.decision = TravelAuthorization.DecisionChoices.REJECTED
            authorization.justification = justification
            authorization.digital_signature_hash = signature
            authorization.authorized_at = now
            authorization.ip_address = self._get_client_ip(request)
            authorization.save()

            travel_request = authorization.travel_request
            travel_request.status = TravelRequest.StatusChoices.REJECTED
            travel_request.save()

        notify_decision_made.delay(str(travel_request.id), 'REJECTED')

        return Response({'message': 'Solicitação rejeitada.', 'signature': signature})

    @action(detail=True, methods=['get'], url_path='history')
    def history(self, request, pk=None):
        """Histórico completo de autorizações de uma solicitação."""
        authorization = self.get_object()
        history = TravelAuthorization.objects.filter(
            travel_request=authorization.travel_request
        ).order_by('created_at')
        serializer = self.get_serializer(history, many=True)
        return Response(serializer.data)

    def _get_client_ip(self, request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            return x_forwarded_for.split(',')[0].strip()
        return request.META.get('REMOTE_ADDR')


class DestinationViewSet(viewsets.ReadOnlyModelViewSet):
    """Endpoint de destinos para autocomplete no formulário."""
    queryset = Destination.objects.filter()
    serializer_class = DestinationSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['city', 'state', 'country']
    pagination_class = None  # Retorna todos para uso em autocomplete


# ═══════════════════════════════════════════════════════════════════════════
# Endpoints de paridade SAGU
# ═══════════════════════════════════════════════════════════════════════════
from .models import (
    TravelBeneficiary, BudgetAllocation, ResearchProject, FundingAgency,
)
from .serializers import (
    TravelBeneficiarySerializer, BudgetAllocationSerializer,
    ResearchProjectSerializer, FundingAgencySerializer, StatusChangeSerializer,
)

class TravelBeneficiaryViewSet(viewsets.ModelViewSet):
    """Favorecidos da viagem (bloco 'Favorecidos' do SAGU)."""
    serializer_class = TravelBeneficiarySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['travel_request', 'beneficiary_type']

    def get_queryset(self):
        profile = self.request.user.profile
        qs = TravelBeneficiary.objects.select_related(
            'travel_request', 'profile', 'budget',
        )
        if profile.profile_role in FINANCE_ROLES or profile.is_approver:
            return qs
        return qs.filter(travel_request__requester=profile)

    def perform_create(self, serializer):
        travel = serializer.validated_data['travel_request']
        profile = self.request.user.profile
        is_owner = travel.requester_id == profile.id
        if not (is_owner or profile.profile_role in FINANCE_ROLES):
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Apenas o solicitante ou o SOF podem incluir favorecidos.')
        if not travel.can_be_edited and profile.profile_role not in FINANCE_ROLES:
            from rest_framework.exceptions import ValidationError
            raise ValidationError('Favorecidos só podem ser incluídos com a viagem em rascunho.')
        serializer.save()


class BudgetAllocationViewSet(viewsets.ModelViewSet):
    """Bloco financeiro por favorecido — escrita restrita ao SOF."""
    serializer_class = BudgetAllocationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['beneficiary']

    def get_queryset(self):
        return BudgetAllocation.objects.select_related(
            'beneficiary', 'beneficiary__travel_request',
        )

    def _check_finance(self):
        if self.request.user.profile.profile_role not in FINANCE_ROLES:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Apenas o setor financeiro registra dados orçamentários.')

    def perform_create(self, serializer):
        self._check_finance()
        serializer.save()

    def perform_update(self, serializer):
        self._check_finance()
        serializer.save()


class ResearchProjectViewSet(viewsets.ModelViewSet):
    queryset = ResearchProject.objects.select_related('funding_agency')
    serializer_class = ResearchProjectSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['active', 'funding_agency']
    search_fields = ['number', 'name', 'responsible']


class FundingAgencyViewSet(viewsets.ModelViewSet):
    queryset = FundingAgency.objects.all()
    serializer_class = FundingAgencySerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['active']


# ═══════════════════════════════════════════════════════════════════════════
# Wizard do solicitante ('Minhas Viagens' / 'Solicitar Viagem' do SAGU)
# ═══════════════════════════════════════════════════════════════════════════
from core.models import SystemConfig
from .models import Sponsor, ResourceLine, FlightTicket, TravelAdvance
from .serializers import (
    SponsorSerializer, ResourceLineSerializer, FlightTicketSerializer,
    TravelAdvanceSerializer,
)


class SponsorViewSet(viewsets.ModelViewSet):
    queryset = Sponsor.objects.all()
    serializer_class = SponsorSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['active']


class ResourceLineViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = ResourceLine.objects.filter(active=True)
    serializer_class = ResourceLineSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None


class FlightTicketViewSet(viewsets.ModelViewSet):
    """Seção 'Passagens' da viagem aérea (separada das diárias)."""
    serializer_class = FlightTicketSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['travel_request', 'beneficiary']

    def get_queryset(self):
        profile = self.request.user.profile
        qs = FlightTicket.objects.select_related('travel_request', 'beneficiary')
        if profile.profile_role in FINANCE_ROLES or profile.is_approver:
            return qs
        return qs.filter(travel_request__requester=profile)


class AdvanceViewSet(viewsets.ModelViewSet):
    """Bloco 'Outros Adiantamentos' da viagem (natureza, valor, justificativa)."""
    serializer_class = TravelAdvanceSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['travel_request', 'nature']

    def get_queryset(self):
        profile = self.request.user.profile
        qs = TravelAdvance.objects.select_related('travel_request')
        if profile.profile_role in FINANCE_ROLES or profile.is_approver:
            return qs
        return qs.filter(travel_request__requester=profile)
