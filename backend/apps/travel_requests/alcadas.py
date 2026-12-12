"""
Alçadas superiores do SDP, configuráveis por critério.

Cada SdpApprovalRule.when pode ter:
- internacional (bool)
- sem_onus (bool)
- cargo_contem (texto no cargo do favorecido)
- valor_min (decimal)
- antecedencia_max_dias (int)

A primeira regra ativa que casa, pela prioridade, define a fase.
Sem regra, a alçada é o diretor/supervisor da unidade.
"""
from datetime import date
from decimal import Decimal

from .sdp_models import SdpApprovalRule

SEM_ONUS = {
    'NO_ONUS', 'NO_COST_LOCAL', 'NO_EMBRAPA_COST', 'EXTERNAL_PROJECT', 'SPONSOR',
}


def _casa(condicao: dict, viagem) -> bool:
    if not condicao:
        return False
    if 'internacional' in condicao:
        destino = viagem.destination
        internacional = bool(destino and destino.is_international)
        if bool(condicao['internacional']) != internacional:
            return False
    if 'sem_onus' in condicao:
        if bool(condicao['sem_onus']) != (viagem.cost_type in SEM_ONUS):
            return False
    texto = (condicao.get('cargo_contem') or '').strip().lower()
    if texto:
        cargos = ' '.join(
            (b.position or '') for b in viagem.beneficiaries.all()
        ).lower()
        if texto not in cargos:
            return False
    if condicao.get('valor_min') not in (None, ''):
        total = viagem.total_beneficiaries_value or Decimal('0')
        if total < Decimal(str(condicao['valor_min'])):
            return False
    if condicao.get('antecedencia_max_dias') not in (None, ''):
        dias = (viagem.departure_date - date.today()).days
        if dias > int(condicao['antecedencia_max_dias']):
            return False
    return True


def escolher_fase(viagem) -> str:
    regras = SdpApprovalRule.objects.filter(active=True).order_by('priority', 'code')
    for regra in regras:
        if _casa(regra.when or {}, viagem):
            return regra.phase
    return 'AWAITING_DIRECTOR'
