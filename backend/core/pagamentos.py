"""
Forma de pagamento: conta bancária ou PIX.

A chave segue o tipo (CPF, CNPJ, e-mail, telefone ou aleatória). O titular
tem nome e CPF ou CNPJ, distintos da chave quando a chave não é o documento.
"""
import re
from django.db import models

EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
TELEFONE = re.compile(r'^\+55\d{10,11}$')
ALEATORIA = re.compile(
    r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$'
)


class PixInvalido(ValueError):
    def __init__(self, campo, mensagem):
        self.campo = campo
        self.mensagem = mensagem
        super().__init__(mensagem)


def somente_digitos(valor: str) -> str:
    return re.sub(r'\D', '', valor or '')


def _dv_cpf(base: str) -> str:
    def digito(nums, fator):
        soma = sum(int(n) * f for n, f in zip(nums, range(fator, 1, -1)))
        resto = (soma * 10) % 11
        return '0' if resto == 10 else str(resto)
    d1 = digito(base[:9], 10)
    d2 = digito(base[:9] + d1, 11)
    return d1 + d2


def cpf_valido(valor: str) -> bool:
    digitos = somente_digitos(valor)
    if len(digitos) != 11 or digitos == digitos[0] * 11:
        return False
    return digitos[-2:] == _dv_cpf(digitos)


def cnpj_valido(valor: str) -> bool:
    digitos = somente_digitos(valor)
    if len(digitos) != 14 or digitos == digitos[0] * 14:
        return False

    def digito(nums, pesos):
        soma = sum(int(n) * p for n, p in zip(nums, pesos))
        resto = soma % 11
        return '0' if resto < 2 else str(11 - resto)

    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return digitos[-2:] == digito(digitos[:12], pesos1) + digito(digitos[:13], pesos2)


def documento_valido(valor: str) -> bool:
    digitos = somente_digitos(valor)
    if len(digitos) == 11:
        return cpf_valido(digitos)
    if len(digitos) == 14:
        return cnpj_valido(digitos)
    return False


def validar_chave(tipo: str, chave: str) -> str:
    """Devolve a chave normalizada ou levanta PixInvalido."""
    chave = (chave or '').strip()
    if tipo == 'CPF':
        if not cpf_valido(chave):
            raise PixInvalido('pix_key', 'Chave CPF inválida. Use os 11 dígitos, com ou sem pontuação.')
        return somente_digitos(chave)
    if tipo == 'CNPJ':
        if not cnpj_valido(chave):
            raise PixInvalido('pix_key', 'Chave CNPJ inválida. Use os 14 dígitos, com ou sem pontuação.')
        return somente_digitos(chave)
    if tipo == 'EMAIL':
        if not EMAIL.match(chave) or len(chave) > 77:
            raise PixInvalido('pix_key', 'Chave de e-mail inválida.')
        return chave.lower()
    if tipo == 'PHONE':
        digitos = somente_digitos(chave)
        if digitos.startswith('55') and len(digitos) in (12, 13):
            normalizado = f'+{digitos}'
        elif len(digitos) in (10, 11):
            normalizado = f'+55{digitos}'
        else:
            normalizado = chave
        if not TELEFONE.match(normalizado):
            raise PixInvalido(
                'pix_key',
                'Telefone PIX no formato +55 e DDD com 10 ou 11 dígitos (ex.: +5571999999999).',
            )
        return normalizado
    if tipo == 'RANDOM':
        if not ALEATORIA.match(chave):
            raise PixInvalido('pix_key', 'Chave aleatória deve ser um UUID (ex.: 123e4567-e89b-12d3-a456-426614174000).')
        return chave.lower()
    raise PixInvalido('pix_key_type', 'Tipo de chave PIX desconhecido.')


def validar_dados_pagamento(dados: dict) -> dict:
    """
    Exige PIX completo quando a forma é PIX. Conta bancária não exige chave.
    Se a chave vier preenchida mesmo na conta, o formato também é conferido.
    """
    forma = (dados.get('payment_method') or 'BANK').upper()
    tipo = (dados.get('pix_key_type') or '').upper()
    chave = dados.get('pix_key') or ''
    titular = (dados.get('pix_holder_name') or '').strip()
    documento = dados.get('pix_holder_document') or ''
    if forma == 'PIX' or tipo or chave:
        if forma == 'PIX' and not tipo:
            raise PixInvalido('pix_key_type', 'Informe o tipo da chave PIX.')
        if forma == 'PIX' and not chave:
            raise PixInvalido('pix_key', 'Informe a chave PIX.')
        if tipo and chave:
            dados['pix_key'] = validar_chave(tipo, chave)
            dados['pix_key_type'] = tipo
        if forma == 'PIX' and not titular:
            raise PixInvalido('pix_holder_name', 'Informe o nome do titular do PIX.')
        if forma == 'PIX' and not documento_valido(documento):
            raise PixInvalido(
                'pix_holder_document',
                'Informe o CPF ou o CNPJ do titular, com dígitos verificadores válidos.',
            )
        elif documento and not documento_valido(documento):
            raise PixInvalido('pix_holder_document', 'CPF ou CNPJ do titular inválido.')
    return dados


class DadosPagamento(models.Model):
    """Campos de conta ou PIX, reutilizados em favorecido, agência, fornecedor e pagamento."""

    class Forma(models.TextChoices):
        BANK = 'BANK', 'Conta bancária'
        PIX = 'PIX', 'PIX'

    class TipoChave(models.TextChoices):
        CPF = 'CPF', 'CPF'
        CNPJ = 'CNPJ', 'CNPJ'
        EMAIL = 'EMAIL', 'E-mail'
        PHONE = 'PHONE', 'Telefone'
        RANDOM = 'RANDOM', 'Aleatória'

    payment_method = models.CharField(
        max_length=8, choices=Forma.choices, default=Forma.BANK,
        verbose_name='Forma de pagamento',
    )
    pix_key_type = models.CharField(
        max_length=10, choices=TipoChave.choices, blank=True,
        verbose_name='Tipo da chave PIX',
    )
    pix_key = models.CharField(max_length=77, blank=True, verbose_name='Chave PIX')
    pix_holder_name = models.CharField(max_length=200, blank=True, verbose_name='Nome do titular do PIX')
    pix_holder_document = models.CharField(
        max_length=18, blank=True, verbose_name='CPF ou CNPJ do titular',
    )

    class Meta:
        abstract = True

    @property
    def pix_resumo(self) -> str:
        if self.payment_method != self.Forma.PIX or not self.pix_key:
            return ''
        return f'{self.get_pix_key_type_display()}: {self.pix_key} ({self.pix_holder_name})'
