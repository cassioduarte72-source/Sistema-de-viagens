"""apps/users/serializers.py — Serializers de perfil de usuário."""
from rest_framework import serializers
from core.pagamentos import PixInvalido, validar_dados_pagamento
from .models import UserProfile, Favorecido, Fornecedor


def validar_pix(serializer, data):
    """Completa os campos de PIX com o que já está gravado e confere o formato."""
    instancia = serializer.instance
    payload = {}
    for campo in (
        'payment_method', 'pix_key_type', 'pix_key',
        'pix_holder_name', 'pix_holder_document',
    ):
        if campo in data:
            payload[campo] = data[campo]
        elif instancia is not None:
            payload[campo] = getattr(instancia, campo, '')
        else:
            payload[campo] = ''
    try:
        normalizado = validar_dados_pagamento(payload)
    except PixInvalido as exc:
        raise serializers.ValidationError({exc.campo: exc.mensagem})
    for campo in ('pix_key', 'pix_key_type'):
        if campo in data and normalizado.get(campo):
            data[campo] = normalizado[campo]
    return data


class UserProfileSummarySerializer(serializers.ModelSerializer):
    """Versão resumida para embutir em outras respostas (evita over-fetching)."""
    class Meta:
        model = UserProfile
        fields = [
            'id', 'full_name', 'email', 'registration_number',
            'employee_type', 'profile_role', 'unit',
        ]


class FavorecidoSerializer(serializers.ModelSerializer):
    """Pessoa buscada no cadastro do SAGU para o campo Favorecido."""
    person_type_display = serializers.CharField(source='get_person_type_display', read_only=True)

    class Meta:
        model = Favorecido
        fields = [
            'id', 'full_name', 'person_type', 'person_type_display',
            'registration_number', 'cpf', 'email',
            'unit', 'position', 'chief_name', 'address', 'bank_info',
            'payment_method', 'pix_key_type', 'pix_key',
            'pix_holder_name', 'pix_holder_document',
            'active', 'blocked', 'blocked_reason', 'is_example',
        ]

    def validate(self, data):
        return validar_pix(self, data)


class FornecedorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Fornecedor
        fields = [
            'id', 'name', 'document', 'bank_info', 'payment_method',
            'pix_key_type', 'pix_key', 'pix_holder_name', 'pix_holder_document',
            'active', 'is_example',
        ]

    def validate(self, data):
        return validar_pix(self, data)


class UserProfileDetailSerializer(serializers.ModelSerializer):
    supervisor = UserProfileSummarySerializer(read_only=True)
    username = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = UserProfile
        fields = [
            'id', 'username', 'full_name', 'email', 'registration_number',
            'employee_type', 'profile_role', 'unit', 'sector', 'phone',
            'supervisor', 'is_active', 'created_at',
        ]
