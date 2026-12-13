"""Rótulos do meio de transporte que o botão Preencher SV procura no SDP.

A lista vista numa demonstração (oito nomes) é o padrão e pode ser alterada
em Configuração. O código interno da viagem não muda.
"""
from core.models import SystemConfig

# Ordem e textos iniciais. Não são um HTML confirmado do SDP.
PADRAO = (
    ('AIR', 'Aéreo'),
    ('AIR_ROAD', 'Aéreo/Rodoviário'),
    ('RIVER', 'Fluvial'),
    ('MIXED', 'Misto'),
    ('OWN', 'Próprio'),
    ('ROAD', 'Rodoviário'),
    ('COMPANY', 'Veículo da Empresa'),
    ('RENTED', 'Veículo Locado'),
)
# Valor antigo, fora dos oito. Continua válido para viagens já gravadas.
EXTRA = (('RIVER_ROAD', 'Fluvial/Rodoviário'),)
TODOS = PADRAO + EXTRA


def _chave(codigo: str) -> str:
    return f'MEIO_SDP_{codigo}'


def rotulos_meios() -> dict:
    resultado = {}
    for codigo, padrao in TODOS:
        gravado = (SystemConfig.get_value(_chave(codigo), '') or '').strip()
        resultado[codigo] = gravado or padrao
    return resultado


def rotulo_meio(codigo: str) -> str:
    if not codigo:
        return ''
    return rotulos_meios().get(codigo, '')


def opcoes_meio() -> list:
    rotulos = rotulos_meios()
    return [{'value': codigo, 'label': rotulos[codigo]} for codigo, _ in TODOS]


def definir_rotulos(mapa: dict) -> list:
    if not isinstance(mapa, dict):
        raise ValueError('Informe os rótulos dos meios de transporte.')
    conhecidos = {codigo for codigo, _ in TODOS}
    for codigo, texto in mapa.items():
        if codigo not in conhecidos:
            raise ValueError(f'Meio desconhecido: {codigo}')
        rotulo = str(texto or '').strip()
        if not rotulo:
            raise ValueError(f'O rótulo de {codigo} não pode ficar vazio.')
        if len(rotulo) > 80:
            raise ValueError('Cada rótulo pode ter no máximo 80 caracteres.')
        SystemConfig.objects.update_or_create(
            config_key=_chave(codigo),
            defaults={
                'config_value': rotulo,
                'description': 'Rótulo do meio de transporte no SDP',
            },
        )
    return opcoes_meio()
