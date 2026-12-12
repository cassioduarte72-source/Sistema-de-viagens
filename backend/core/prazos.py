"""
Prazos em dias úteis.

Dia útil = dia que não é sábado, domingo, feriado nacional da Lei nº 662/1949
(e alterações) nem Sexta-feira da Paixão. Corpus Christi e carnaval ficam de
fora por serem ponto facultativo; dá para incluí-los em FERIADOS_EXTRAS
(SystemConfig, datas ISO separadas por vírgula) sem alterar código.

O mapeamento do SDP pode trocar a regra para dias corridos com
PCV_DEADLINE_MODE=corridos.
"""
from datetime import date, timedelta

from core.models import SystemConfig


def pascoa(ano: int) -> date:
    """Domingo de Páscoa (algoritmo gregoriano anônimo)."""
    a = ano % 19
    b = ano // 100
    c = ano % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    ell = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ell) // 451
    mes = (h + ell - 7 * m + 114) // 31
    dia = ((h + ell - 7 * m + 114) % 31) + 1
    return date(ano, mes, dia)


def feriados_nacionais(ano: int) -> set:
    """Feriados nacionais fixos + Sexta-feira da Paixão."""
    sexta_santa = pascoa(ano) - timedelta(days=2)
    return {
        date(ano, 1, 1),
        sexta_santa,
        date(ano, 4, 21),
        date(ano, 5, 1),
        date(ano, 9, 7),
        date(ano, 10, 12),
        date(ano, 11, 2),
        date(ano, 11, 15),
        date(ano, 12, 25),
    }


def feriados_configurados(anos) -> set:
    """Feriados nacionais dos anos pedidos, mais a lista extra do SystemConfig."""
    todos = set()
    for ano in anos:
        todos |= feriados_nacionais(ano)
    extra = SystemConfig.get_value('FERIADOS_EXTRAS', '') or ''
    for pedaco in extra.split(','):
        pedaco = pedaco.strip()
        if not pedaco:
            continue
        try:
            todos.add(date.fromisoformat(pedaco))
        except ValueError:
            continue
    return todos


def eh_dia_util(dia: date, feriados: set) -> bool:
    return dia.weekday() < 5 and dia not in feriados


def somar_dias_uteis(inicio: date, quantidade: int, feriados: set | None = None) -> date:
    """
    Data que cai `quantidade` dias úteis depois de `inicio`.
    O próprio dia inicial não conta (prazo "após o término").
    """
    if quantidade < 0:
        raise ValueError('Quantidade de dias úteis não pode ser negativa.')
    proprios = feriados is None
    if feriados is None:
        feriados = feriados_configurados({inicio.year, inicio.year + 1})
    else:
        feriados = set(feriados)
    dia = inicio
    restantes = quantidade
    while restantes > 0:
        dia += timedelta(days=1)
        if proprios and dia.year > inicio.year + 1:
            feriados |= feriados_nacionais(dia.year)
        if eh_dia_util(dia, feriados):
            restantes -= 1
    return dia


def prazo_prestacao_contas(data_retorno: date, outra_unidade: bool = False) -> date:
    """
    Deliberação 17/2012, item 19: 5 dias úteis se a própria unidade custeia;
    8 dias úteis se outra unidade custeia ou o empregado está fora da lotação.
    PCV_DEADLINE_MODE=corridos usa dias corridos.
    """
    if not data_retorno:
        return None
    if outra_unidade:
        dias = int(SystemConfig.get_value('PCV_DEADLINE_OTHER_UNIT_DAYS', '8') or '8')
    else:
        dias = int(SystemConfig.get_value('PCV_DEADLINE_DAYS', '5') or '5')
    modo = (SystemConfig.get_value('PCV_DEADLINE_MODE', 'uteis') or 'uteis').strip().lower()
    if modo == 'corridos':
        return data_retorno + timedelta(days=dias)
    return somar_dias_uteis(data_retorno, dias)
