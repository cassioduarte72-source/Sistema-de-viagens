from django.contrib import admin
from .models import (
    TravelRequest, TravelAuthorization, Destination, ResearchActivity, TravelAdvance,
    ApprovalRoute, ApprovalRouteStep, BudgetLine, BudgetMovement, IntegrationSlot,
    ResearchProject, Sponsor, GrupoViagem, GrupoMembro,
)


class ApprovalRouteStepInline(admin.TabularInline):
    model = ApprovalRouteStep
    extra = 0


@admin.register(ApprovalRoute)
class ApprovalRouteAdmin(admin.ModelAdmin):
    list_display = ('code', 'name', 'is_default', 'active')
    inlines = [ApprovalRouteStepInline]


@admin.register(BudgetLine)
class BudgetLineAdmin(admin.ModelAdmin):
    list_display = (
        'code', 'funding_source', 'cost_center', 'authorized_amount',
        'amount_reserved', 'amount_consumed', 'is_example', 'active',
    )
    list_filter = ('is_example', 'active', 'fiscal_year')


@admin.register(BudgetMovement)
class BudgetMovementAdmin(admin.ModelAdmin):
    list_display = ('line', 'travel_request', 'kind', 'amount', 'created_at')
    list_filter = ('kind',)


@admin.register(IntegrationSlot)
class IntegrationSlotAdmin(admin.ModelAdmin):
    list_display = ('travel_request', 'system', 'kind', 'value')
    list_filter = ('system', 'kind')


@admin.register(ResearchProject)
class ResearchProjectAdmin(admin.ModelAdmin):
    list_display = ('number', 'name', 'responsible', 'is_external', 'start_date', 'end_date', 'is_example')


@admin.register(Sponsor)
class SponsorAdmin(admin.ModelAdmin):
    list_display = ('name', 'document', 'active', 'is_example')


@admin.register(ResearchActivity)
class ResearchActivityAdmin(admin.ModelAdmin):
    list_display = ('code', 'description', 'responsible', 'balance', 'active')
    list_filter = ('active',)
    search_fields = ('code', 'description', 'responsible')


@admin.register(TravelAdvance)
class TravelAdvanceAdmin(admin.ModelAdmin):
    list_display = ('travel_request', 'nature', 'value')
    list_filter = ('nature',)


class GrupoMembroInline(admin.TabularInline):
    model = GrupoMembro
    extra = 0
    raw_id_fields = ('travel_request',)


@admin.register(GrupoViagem)
class GrupoViagemAdmin(admin.ModelAdmin):
    list_display = ('number', 'itinerary', 'departure_date', 'return_date', 'trip_type', 'is_example')
    inlines = [GrupoMembroInline]


@admin.register(TravelRequest)
class TravelRequestAdmin(admin.ModelAdmin):
    list_display = ('request_number', 'requester', 'destination', 'departure_date', 'status', 'estimated_daily_total')
    list_filter = ('status', 'employee_type', 'cost_type')
    search_fields = ('request_number', 'requester__full_name', 'destination__city', 'numero_sv_sdp')
    date_hierarchy = 'departure_date'
    readonly_fields = ('request_number', 'submitted_at')


@admin.register(TravelAuthorization)
class TravelAuthorizationAdmin(admin.ModelAdmin):
    list_display = ('travel_request', 'authorizer', 'authorization_level', 'decision', 'authorized_at')
    list_filter = ('decision', 'authorization_level')
    readonly_fields = ('digital_signature_hash', 'ip_address', 'user_agent')


@admin.register(Destination)
class DestinationAdmin(admin.ModelAdmin):
    list_display = ('city', 'state', 'country', 'is_international', 'daily_rate_override')
    list_filter = ('is_international', 'state')
    search_fields = ('city',)
