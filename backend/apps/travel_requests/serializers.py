"""
apps/travel_requests/serializers.py — Serializers com validação de regras de negócio.

Toda validação de diárias e fluxo de status ocorre aqui,
nunca apenas no frontend (segurança e consistência).
"""

from datetime import date
from decimal import Decimal
from rest_framework import serializers
from django.utils import timezone
from core.models import SystemConfig
from apps.users.serializers import UserProfileSummarySerializer
from .models import TravelRequest, TravelAuthorization, Destination


class DestinationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Destination
        fields = '__all__'


class TravelRequestListSerializer(serializers.ModelSerializer):
    """Serializer enxuto para listagens — evita over-fetching."""
    requester_name = serializers.CharField(source='requester.full_name', read_only=True)
    destination_label = serializers.CharField(source='destination.__str__', read_only=True)
    total_days = serializers.IntegerField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    has_vehicle = serializers.SerializerMethodField()

    def get_has_vehicle(self, obj):
        return obj.vehicle_requisitions.exists()

    class Meta:
        model = TravelRequest
        fields = [
            'id', 'request_number', 'requester_name', 'destination_label',
            'departure_date', 'return_date', 'total_days', 'status',
            'status_display', 'employee_type', 'cost_type',
            'estimated_daily_total', 'needs_flights', 'has_vehicle', 'created_at',
        ]


class TravelRequestDetailSerializer(serializers.ModelSerializer):
    """Serializer completo para criação, edição e visualização de detalhes."""
    requester = UserProfileSummarySerializer(read_only=True)
    destination_detail = DestinationSerializer(source='destination', read_only=True)
    total_days = serializers.IntegerField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    can_be_edited = serializers.BooleanField(read_only=True)
    beneficiaries = serializers.SerializerMethodField()
    total_beneficiaries_value = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True,
    )
    project_detail = serializers.SerializerMethodField()
    advances = serializers.SerializerMethodField()
    advances_total = serializers.SerializerMethodField()
    research_activity_detail = serializers.SerializerMethodField()
    transport_means_display = serializers.CharField(source='get_transport_means_display', read_only=True)
    cost_type_display = serializers.CharField(source='get_cost_type_display', read_only=True)

    def get_beneficiaries(self, obj):
        return TravelBeneficiarySerializer(obj.beneficiaries.all(), many=True).data

    def get_project_detail(self, obj):
        if obj.project_id:
            return ResearchProjectSerializer(obj.project).data
        return None

    def get_advances(self, obj):
        return TravelAdvanceSerializer(obj.advances.all(), many=True).data

    def get_advances_total(self, obj):
        from decimal import Decimal
        return str(sum((a.value for a in obj.advances.all()), Decimal('0.00')))

    def get_research_activity_detail(self, obj):
        if obj.research_activity_id:
            return ResearchActivitySerializer(obj.research_activity).data
        return None

    class Meta:
        model = TravelRequest
        fields = '__all__'
        read_only_fields = [
            'id', 'request_number', 'status', 'submitted_at',
            'employee_type',  # desnormalizado do perfil do solicitante no create()
            'estimated_daily_total',  # calculado no backend, nunca aceito do cliente
            'created_at', 'updated_at',
            'numero_sv_sdp_em',  # gravado no servidor quando o número muda
        ]

    def validate(self, data):
        """
        Valida regras de negócio da solicitação de viagem:
        1. Data de retorno deve ser após a data de saída
        2. Antecedência mínima de envio (configurável)
        3. Se sem ônus Embrapa, fonte de recursos é obrigatória
        4. Se solicita diárias, quantidade deve ser informada
        """
        departure = data.get('departure_date')
        return_date = data.get('return_date')
        cost_type = data.get('cost_type')
        needs_daily = data.get('needs_daily_allowance', False)
        daily_qty = data.get('daily_quantity')

        # Regra 1: datas consistentes
        if departure and return_date and return_date < departure:
            raise serializers.ValidationError(
                {'return_date': 'Data de retorno deve ser igual ou posterior à data de saída.'}
            )

        # Regra 2: antecedência mínima (padrão: 3 dias úteis)
        if departure:
            min_advance = int(SystemConfig.get_value('MIN_ADVANCE_DAYS', '3'))
            delta = (departure - date.today()).days
            if delta < min_advance:
                raise serializers.ValidationError(
                    {'departure_date': f'A viagem deve ser solicitada com pelo menos {min_advance} dias de antecedência.'}
                )

        # Regra 3: campos condicionais por fonte de custeio (passo 1 do wizard)
        if cost_type == TravelRequest.CostType.NO_EMBRAPA_COST:  # legado
            if not data.get('funding_source'):
                raise serializers.ValidationError(
                    {'funding_source': 'Informe a fonte de recursos para viagens sem ônus Embrapa.'}
                )
        if cost_type == TravelRequest.CostType.EXTERNAL_PROJECT and not data.get('project'):
            raise serializers.ValidationError(
                {'project': 'Selecione o projeto externo que custeará a viagem.'}
            )
        if cost_type == TravelRequest.CostType.SPONSOR and not data.get('sponsor'):
            raise serializers.ValidationError(
                {'sponsor': 'Selecione o patrocinador que custeará a viagem.'}
            )

        # Deliberação 17/2012, item 2: passagem aérea com menos de 10 dias.
        # Item 4: início em sexta, sábado ou feriado, ou término em domingo,
        # segunda ou feriado.
        if departure:
            from core.prazos import feriados_configurados
            justificativa = (data.get('exceptionality_justification') or '').strip()
            aerea = (
                data.get('trip_type') == 'AIR'
                or data.get('transport_means') in ('AIR', 'AIR_ROAD')
                or data.get('needs_flights')
            )
            minimo_aereo = int(SystemConfig.get_value('MIN_AIR_ADVANCE_DAYS', '10'))
            if aerea and (departure - date.today()).days < minimo_aereo and not justificativa:
                raise serializers.ValidationError({
                    'exceptionality_justification': (
                        f'Passagem aérea com menos de {minimo_aereo} dias de '
                        f'antecedência exige justificativa (Deliberação 17/2012, item 2).'
                    )
                })
            feriados = feriados_configurados({departure.year, (return_date or departure).year})
            inicio_excepcional = departure.weekday() in (4, 5) or departure in feriados
            fim_excepcional = bool(
                return_date and (return_date.weekday() in (6, 0) or return_date in feriados)
            )
            if (inicio_excepcional or fim_excepcional) and not justificativa:
                raise serializers.ValidationError({
                    'exceptionality_justification': (
                        'Viagem que começa em sexta, sábado ou feriado, ou termina '
                        'em domingo, segunda ou feriado, exige justificativa '
                        '(Deliberação 17/2012, item 4).'
                    )
                })

        # Regra 4: quantidade de diárias obrigatória se solicitadas
        if needs_daily and not daily_qty:
            raise serializers.ValidationError(
                {'daily_quantity': 'Informe a quantidade de diárias solicitadas.'}
            )

        return data

    def validate_daily_quantity(self, value):
        """Diárias devem ser positivas e no máximo 0.5 de fração (meia diária)."""
        if value is not None:
            if value <= 0:
                raise serializers.ValidationError('Quantidade de diárias deve ser positiva.')
            # Verifica se a fração é válida (inteiro ou .5)
            remainder = value % Decimal('0.5')
            if remainder != 0:
                raise serializers.ValidationError(
                    'Diárias devem ser em quantidades inteiras ou meias (ex: 1, 1.5, 2).'
                )
        return value

    def validate_numero_sv_sdp(self, value):
        from .sdp_preenchimento import normalizar_numero_sv_sdp
        try:
            return normalizar_numero_sv_sdp(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc

    def update(self, instance, validated_data):
        if 'numero_sv_sdp' in validated_data and validated_data['numero_sv_sdp'] != (instance.numero_sv_sdp or ''):
            instance.numero_sv_sdp_em = timezone.now() if validated_data['numero_sv_sdp'] else None
        return super().update(instance, validated_data)

    def create(self, validated_data):
        """
        Ao criar, herda o employee_type do perfil do solicitante
        e calcula o total estimado de diárias automaticamente.
        """
        request = self.context['request']
        user_profile = request.user.profile
        validated_data['requester'] = user_profile
        # Desnormaliza tipo do funcionário do perfil
        validated_data['employee_type'] = user_profile.employee_type

        # Calcula total de diárias automaticamente (validação no backend)
        if validated_data.get('needs_daily_allowance') and validated_data.get('daily_quantity'):
            dest = validated_data.get('destination')
            rate = self._get_daily_rate(dest, validated_data.get('employee_type'))
            validated_data['estimated_daily_total'] = (
                Decimal(str(rate)) * validated_data['daily_quantity']
            )

        return super().create(validated_data)

    def _get_daily_rate(self, destination, employee_type):
        """
        Busca a taxa de diária aplicável:
        1. Tenta override do destino específico
        2. Verifica se é internacional
        3. Usa configuração global
        """
        if destination and destination.daily_rate_override:
            return destination.daily_rate_override
        if destination and destination.is_international:
            return Decimal(SystemConfig.get_value('DAILY_RATE_INTERNATIONAL', '1200.00'))
        return Decimal(SystemConfig.get_value('DAILY_RATE_NATIONAL', '756.02'))


class TravelAuthorizationSerializer(serializers.ModelSerializer):
    """Serializer para aprovação/rejeição com validação da assinatura eletrônica."""
    authorizer_name = serializers.CharField(source='authorizer.full_name', read_only=True)
    decision_display = serializers.CharField(source='get_decision_display', read_only=True)

    class Meta:
        model = TravelAuthorization
        fields = [
            'id', 'travel_request', 'authorizer', 'authorizer_name',
            'authorization_level', 'decision', 'decision_display',
            'justification', 'digital_signature_hash', 'authorized_at',
            'ip_address',
        ]
        read_only_fields = ['id', 'digital_signature_hash', 'authorized_at', 'ip_address']

    def validate(self, data):
        """Justificativa é obrigatória quando a decisão é REJECTED."""
        if data.get('decision') == TravelAuthorization.DecisionChoices.REJECTED:
            if not data.get('justification', '').strip():
                raise serializers.ValidationError(
                    {'justification': 'Justificativa é obrigatória ao rejeitar uma solicitação.'}
                )
        return data


# ═══════════════════════════════════════════════════════════════════════════
# Serializers de paridade SAGU
# ═══════════════════════════════════════════════════════════════════════════
import re
from .models import (
    TravelBeneficiary, BudgetAllocation, ResearchProject,
    FundingAgency, StatusChange, ResearchActivity,
)

SEI_PATTERN = re.compile(r'^\d{5}\.\d{6}/\d{4}-\d{2}$')


class FundingAgencySerializer(serializers.ModelSerializer):
    class Meta:
        model = FundingAgency
        fields = '__all__'


class ResearchProjectSerializer(serializers.ModelSerializer):
    funding_agency_label = serializers.CharField(
        source='funding_agency.__str__', read_only=True,
    )

    class Meta:
        model = ResearchProject
        fields = '__all__'


class BudgetAllocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = BudgetAllocation
        fields = '__all__'


class ResearchActivitySerializer(serializers.ModelSerializer):
    orcamento = serializers.SerializerMethodField()

    class Meta:
        model = ResearchActivity
        fields = [
            'id', 'code', 'description', 'responsible',
            'start_date', 'end_date', 'balance', 'is_example', 'orcamento',
        ]

    def get_orcamento(self, obj):
        linha = obj.budget_lines.filter(active=True).order_by('code').first()
        if linha is None:
            return None
        return {
            'codigo': linha.code,
            'disponivel': str(linha.available),
            'autorizado': str(linha.authorized_amount),
            'reservado': str(linha.amount_reserved),
            'consumido': str(linha.amount_consumed),
            'fonte': linha.funding_source,
            'centro_custo': linha.cost_center,
            'plano_acao': linha.action_plan,
            'unidade_executora': linha.executing_unit,
            'alerta': linha.em_alerta,
            'exemplo': linha.is_example,
        }


class TravelBeneficiarySerializer(serializers.ModelSerializer):
    total_value = serializers.DecimalField(
        max_digits=12, decimal_places=2, read_only=True,
    )
    budget = BudgetAllocationSerializer(read_only=True)

    class Meta:
        model = TravelBeneficiary
        fields = '__all__'

    def validate_sei_process(self, value):
        if value and not SEI_PATTERN.match(value):
            raise serializers.ValidationError(
                'Formato inválido. Use NNNNN.NNNNNN/NNNN-NN (ex.: 21158.000123/2026-45).'
            )
        return value

    def validate_daily_quantity(self, value):
        from decimal import Decimal
        if value and value % Decimal('0.5') != 0:
            raise serializers.ValidationError(
                'Diárias devem ser em quantidades inteiras ou meias (ex.: 1, 1.5, 3.5).'
            )
        return value

    def validate(self, data):
        start, end = data.get('start_date'), data.get('end_date')
        if start and end and end < start:
            raise serializers.ValidationError(
                {'end_date': 'Fim do período deve ser igual ou posterior ao início.'}
            )
        # Bloqueio por inadimplência: CPF com PCV vencida não pode nova viagem
        cpf = (data.get('cpf') or '').strip()
        if cpf:
            from apps.users.models import Favorecido
            bloqueado = Favorecido.objects.filter(cpf=cpf, blocked=True).first()
            if bloqueado:
                raise serializers.ValidationError({
                    'cpf': (
                        f'{bloqueado.full_name} está com o CPF bloqueado por prestação '
                        f'de contas pendente. Regularize antes de solicitar nova viagem.'
                    )
                })
        self._validar_diaria_embrapa(data)
        from apps.users.serializers import validar_pix
        return validar_pix(self, data)

    def _validar_diaria_embrapa(self, data):
        """Tabela de 01/05/2025 e teto de hospedagem. Linha incompleta (sem valor) passa."""
        from .calculos import TetoEstourado, classe_localidade, pernoites, validar_hotel, valor_diaria
        taxa = data.get('daily_rate')
        hotel = data.get('hotel_value') or 0
        if not taxa and not hotel:
            return
        categoria = data.get('rate_category') or 'I'
        classe = classe_localidade(data.get('city') or '', '')
        inicio, fim = data.get('start_date'), data.get('end_date')
        try:
            if taxa:
                valor_diaria(categoria, classe, taxa)
            if inicio and fim:
                validar_hotel(hotel, classe, pernoites(inicio, fim))
        except TetoEstourado as exc:
            raise serializers.ValidationError({'daily_rate': str(exc)})


class StatusChangeSerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(
        source='changed_by.full_name', read_only=True,
    )

    class Meta:
        model = StatusChange
        fields = '__all__'
        read_only_fields = ['id', 'from_status', 'email_sent', 'created_at']


# ═══════════════════════════════════════════════════════════════════════════
# Serializers do wizard (portal do solicitante)
# ═══════════════════════════════════════════════════════════════════════════
from .models import Sponsor, ResourceLine, FlightTicket, TravelAdvance


class TravelAdvanceSerializer(serializers.ModelSerializer):
    nature_display = serializers.CharField(source='get_nature_display', read_only=True)

    class Meta:
        model = TravelAdvance
        fields = '__all__'


class SponsorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sponsor
        fields = '__all__'


class ResourceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = ResourceLine
        fields = '__all__'


class FlightTicketSerializer(serializers.ModelSerializer):
    class Meta:
        model = FlightTicket
        fields = '__all__'

    def validate(self, data):
        beneficiary = data.get('beneficiary')
        travel = data.get('travel_request')
        if beneficiary and travel and beneficiary.travel_request_id != travel.id:
            raise serializers.ValidationError(
                {'beneficiary': 'O favorecido não pertence a esta viagem.'}
            )
        return data
