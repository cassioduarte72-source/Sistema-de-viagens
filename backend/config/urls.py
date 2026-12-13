"""config/urls.py — Rotas da API v1 do SAV."""
from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.users.views import me, favorecidos_search
from apps.travel_requests.views import (
    TravelRequestViewSet,
    TravelAuthorizationViewSet,
    DestinationViewSet,
)
from apps.accountability.views import AccountabilityReportViewSet, ExpenseItemViewSet
from apps.travel_requests.views import research_activities_search
from apps.travel_requests.views import (
    TravelBeneficiaryViewSet, BudgetAllocationViewSet,
    ResearchProjectViewSet, FundingAgencyViewSet,
)
from apps.fleet.views import (
    VehicleViewSet, DriverViewSet, VehicleAssignmentViewSet,
    VehicleRequisitionViewSet, FuelingViewSet, MaintenanceViewSet,
)
from apps.travel_requests.views import (
    SponsorViewSet, ResourceLineViewSet, FlightTicketViewSet, AdvanceViewSet,
)
from apps.travel_requests.relatorios import RelatorioViewSet
from apps.travel_requests.ordens_views import (
    ordens_fonte, ordens_importacoes, ordens_importar, ordens_pagamentos, ordens_vincular,
)
from apps.travel_requests.integracao_views import (
    avaliar_alcada, imprimir, sagu_conciliar, sagu_saldo, sagu_status, sei_gerar, sei_status,
    sirh_importar, sirh_status,
)
from apps.travel_requests.sdp_views import (
    AgencyViewSet, CreditLetterViewSet, CreditRequestViewSet, InvoiceViewSet,
    ObjectiveViewSet, PassportViewSet, PaymentAuthorizationViewSet, PaymentRequestViewSet,
    SdpViewSet, TaxParameterViewSet, TransportViewSet,
)
from apps.users.views import FavorecidoViewSet, FornecedorViewSet
from apps.notifications.views import AvisoViewSet, EnvioViewSet
from apps.travel_requests.grupos_api import GrupoViagemViewSet
from apps.fleet.views import FuelingViewSet

router = DefaultRouter()
router.register(r'travel-requests', TravelRequestViewSet, basename='travel-request')
router.register(r'authorizations', TravelAuthorizationViewSet, basename='authorization')
router.register(r'destinations', DestinationViewSet, basename='destination')
router.register(r'accountability', AccountabilityReportViewSet, basename='accountability')
router.register(r'expense-items', ExpenseItemViewSet, basename='expense-item')
router.register(r'beneficiaries', TravelBeneficiaryViewSet, basename='beneficiary')
router.register(r'budget-allocations', BudgetAllocationViewSet, basename='budget-allocation')
router.register(r'projects', ResearchProjectViewSet, basename='project')
router.register(r'funding-agencies', FundingAgencyViewSet, basename='funding-agency')
router.register(r'fleet/vehicles', VehicleViewSet, basename='vehicle')
router.register(r'fleet/drivers', DriverViewSet, basename='driver')
router.register(r'fleet/assignments', VehicleAssignmentViewSet, basename='assignment')
router.register(r'fleet/requisitions', VehicleRequisitionViewSet, basename='requisition')
router.register(r'sponsors', SponsorViewSet, basename='sponsor')
router.register(r'resource-lines', ResourceLineViewSet, basename='resource-line')
router.register(r'tickets', FlightTicketViewSet, basename='ticket')
router.register(r'advances', AdvanceViewSet, basename='advance')
router.register(r'relatorios', RelatorioViewSet, basename='relatorio')
router.register(r'sdp', SdpViewSet, basename='sdp')
router.register(r'agencias', AgencyViewSet, basename='agencia')
router.register(r'objetivos', ObjectiveViewSet, basename='objetivo')
router.register(r'requisicoes-transporte', TransportViewSet, basename='rt')
router.register(r'faturas', InvoiceViewSet, basename='fatura')
router.register(r'solicitacoes-credito', CreditRequestViewSet, basename='credito')
router.register(r'cartas-credito', CreditLetterViewSet, basename='carta')
router.register(r'autorizacoes-pagamento', PaymentAuthorizationViewSet, basename='autorizacao-pagamento')
router.register(r'solicitacoes-pagamento', PaymentRequestViewSet, basename='solicitacao-pagamento')
router.register(r'favorecidos-cadastro', FavorecidoViewSet, basename='favorecido')
router.register(r'fornecedores', FornecedorViewSet, basename='fornecedor')
router.register(r'fleet/abastecimentos', FuelingViewSet, basename='fueling')
router.register(r'fleet/manutencoes', MaintenanceViewSet, basename='manutencao')
router.register(r'impostos', TaxParameterViewSet, basename='imposto')
router.register(r'passaportes', PassportViewSet, basename='passaporte')
router.register(r'avisos', AvisoViewSet, basename='aviso')
router.register(r'envios', EnvioViewSet, basename='envio')
router.register(r'grupos', GrupoViagemViewSet, basename='grupo')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/auth/token/', TokenObtainPairView.as_view(), name='token_obtain'),
    path('api/v1/auth/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/v1/users/me/', me, name='users-me'),
    path('api/v1/impressoes/<str:tipo>/<uuid:pk>/', imprimir, name='imprimir'),
    path('api/v1/integracoes/sagu/', sagu_status, name='sagu-status'),
    path('api/v1/integracoes/sagu/saldo/', sagu_saldo, name='sagu-saldo'),
    path('api/v1/integracoes/sagu/conciliar/', sagu_conciliar, name='sagu-conciliar'),
    path('api/v1/integracoes/sei/', sei_status, name='sei-status'),
    path('api/v1/integracoes/sei/gerar/', sei_gerar, name='sei-gerar'),
    path('api/v1/integracoes/alcada/', avaliar_alcada, name='alcada'),
    path('api/v1/integracoes/sirh/', sirh_status, name='sirh-status'),
    path('api/v1/integracoes/sirh/importar/', sirh_importar, name='sirh-importar'),
    path('api/v1/ordens-bancarias/fonte/', ordens_fonte, name='ordens-fonte'),
    path('api/v1/ordens-bancarias/pagamentos/', ordens_pagamentos, name='ordens-pagamentos'),
    path('api/v1/ordens-bancarias/importacoes/', ordens_importacoes, name='ordens-importacoes'),
    path('api/v1/ordens-bancarias/importar/', ordens_importar, name='ordens-importar'),
    path('api/v1/ordens-bancarias/linhas/<uuid:linha_id>/vincular/', ordens_vincular, name='ordens-vincular'),
    path('api/v1/favorecidos/', favorecidos_search, name='favorecidos-search'),
    path('api/v1/atividades-pesquisa/', research_activities_search, name='atividades-pesquisa'),
    path('api/v1/', include(router.urls)),
]

from django.conf import settings
from django.conf.urls.static import static

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
