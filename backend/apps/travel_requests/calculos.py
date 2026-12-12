"""
Cálculo de diárias da Embrapa — Deliberação nº 17, de 14/12/2012
(BCA nº 1, de 07/01/2013), com os valores fixados a partir de 01/05/2025.

A Embrapa não usa a tabela do Decreto nº 11.872/2023. O Presidente fixa os
valores (item 8). Vigentes em 01/05/2025:

- I — Diretoria Executiva, empregados e servidores de outros órgãos:
  R$ 160,00 no DF e nas capitais; R$ 128,00 no interior. Valor fixo.
- II — Convidado (vínculo federal): até R$ 640,00 / até R$ 512,00.
- III — Colaborador especial (vínculo estadual ou municipal): mesmos tetos.
- IV — Colaborador eventual (sem vínculo): mesmos tetos.
- Estagiário (item 8.3): não é diária; ressarcimento até a metade da diária
  do empregado, sem adiantamento.

Hospedagem (nota de 01/05/2025 e item 21, "a"): o teto diário é 3 vezes a
diária da categoria I (R$ 480,00 na capital e R$ 384,00 no interior).

Não há adicional de deslocamento de R$ 95. A locomoção urbana está na diária
(item 8.5). O trecho até o embarque é transporte não urbano, pago com
comprovante (itens 21, "c", e 21.2).

Os números saem do SystemConfig (DAILY_RATE_I_CAPITAL etc.) para a próxima
atualização do Presidente não depender de deploy.
"""
from decimal import Decimal, ROUND_HALF_UP
import unicodedata

from core.models import SystemConfig

CENT = Decimal('0.01')

# DF e capitais na mesma faixa. Brasília não tem valor próprio.
CAPITAIS = {
    ('brasilia', 'df'),
    ('rio branco', 'ac'), ('maceio', 'al'), ('macapa', 'ap'), ('manaus', 'am'),
    ('salvador', 'ba'), ('fortaleza', 'ce'), ('vitoria', 'es'), ('goiania', 'go'),
    ('sao luis', 'ma'), ('cuiaba', 'mt'), ('campo grande', 'ms'),
    ('belo horizonte', 'mg'), ('belem', 'pa'), ('joao pessoa', 'pb'),
    ('curitiba', 'pr'), ('recife', 'pe'), ('teresina', 'pi'),
    ('rio de janeiro', 'rj'), ('natal', 'rn'), ('porto alegre', 'rs'),
    ('porto velho', 'ro'), ('boa vista', 'rr'), ('florianopolis', 'sc'),
    ('sao paulo', 'sp'), ('aracaju', 'se'), ('palmas', 'to'),
}

CATEGORIAS = ('I', 'II', 'III', 'IV', 'ESTAGIARIO')


class TetoEstourado(ValueError):
    """Valor informado acima do que a norma permite."""


def _dinheiro(valor) -> Decimal:
    return Decimal(str(valor or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def _sem_acento(texto: str) -> str:
    base = unicodedata.normalize('NFKD', texto or '')
    return ''.join(c for c in base if not unicodedata.combining(c)).strip().lower()


def _cfg(chave: str, padrao: str) -> Decimal:
    return _dinheiro(SystemConfig.get_value(chave, padrao))


def partir_localidade(cidade: str = '', uf: str = '') -> tuple[str, str]:
    cidade = (cidade or '').strip()
    uf = (uf or '').strip().upper()
    if cidade and '/' in cidade and not uf:
        nome, sigla = cidade.rsplit('/', 1)
        return nome.strip(), sigla.strip().upper()
    return cidade, uf


def classe_localidade(cidade: str = '', uf: str = '', internacional: bool = False) -> str:
    """DF e capitais numa faixa; o restante é interior. Não há faixa 'especial'."""
    if internacional:
        return 'INTERNACIONAL'
    nome, sigla = partir_localidade(cidade, uf)
    if (_sem_acento(nome), sigla.lower()) in CAPITAIS or sigla == 'DF':
        return 'CAPITAL'
    return 'INTERIOR'


def quantidade_diarias(saida, retorno, sem_pernoite=False, limitrofe=False) -> Decimal:
    """
    Item 8.6: com pernoite, 1 diária por dia e metade no retorno, qualquer hora.
    Item 8.7: sem pernoite, fora da região limítrofe ou metropolitana, só meia.
    Item 8.8: sem pernoite em município limítrofe ou na mesma região
    metropolitana — não gera diária automática; o ressarcimento é por
    comprovante, até meia diária, via autorização de pagamento.
    """
    if retorno < saida:
        raise ValueError('A data de retorno não pode ser anterior à saída.')
    if limitrofe and (sem_pernoite or retorno == saida):
        return Decimal('0')
    if sem_pernoite or retorno == saida:
        return Decimal('0.5')
    return Decimal((retorno - saida).days) + Decimal('0.5')


def pernoites(saida, retorno, sem_pernoite=False, limitrofe=False) -> int:
    if sem_pernoite or limitrofe or retorno <= saida:
        return 0
    return (retorno - saida).days


def valor_categoria_i(classe: str) -> Decimal:
    if classe == 'INTERIOR':
        return _cfg('DAILY_RATE_I_INTERIOR', '128.00')
    if classe == 'INTERNACIONAL':
        # A tabela de 01/05/2025 é nacional. O valor no exterior é parâmetro da unidade.
        return _cfg('DAILY_RATE_INTERNATIONAL', '200.00')
    return _cfg('DAILY_RATE_I_CAPITAL', '160.00')


def teto_categoria(categoria: str, classe: str) -> Decimal:
    """Valor fixo da categoria I (e do estagiário) ou teto das categorias II a IV."""
    categoria = (categoria or 'I').upper()
    base = valor_categoria_i(classe)
    if categoria == 'ESTAGIARIO':
        # Item 8.3.2: até a metade da diária do empregado.
        return _dinheiro(base / 2)
    if categoria == 'I':
        return base
    if classe == 'INTERIOR':
        return _cfg('DAILY_RATE_II_IV_INTERIOR', '512.00')
    return _cfg('DAILY_RATE_II_IV_CAPITAL', '640.00')


def valor_diaria(categoria: str, classe: str, informado=None, em_dobro=False) -> Decimal:
    """
    Categoria I: só o valor da tabela (item 8 e tabela de 01/05/2025).
    II, III e IV: qualquer valor entre zero e o teto.
    Estagiário: metade da categoria I, fixa.
    Item 8.10: o ordenador pode autorizar até o dobro, só para empregado
    (categoria I), em local sem hospedagem e alimentação adequadas.
    """
    categoria = (categoria or 'I').upper()
    if categoria not in CATEGORIAS:
        raise TetoEstourado(f'Categoria de beneficiário desconhecida: {categoria}.')
    teto = teto_categoria(categoria, classe)
    fixo = categoria in ('I', 'ESTAGIARIO')
    if informado in (None, ''):
        valor = teto
    else:
        valor = _dinheiro(informado)
    if fixo and valor != teto:
        raise TetoEstourado(
            f'A categoria {categoria} tem valor fixo de R$ {teto} '
            f'({"interior" if classe == "INTERIOR" else "DF e capitais"}).'
        )
    if not fixo and valor > teto:
        raise TetoEstourado(
            f'A categoria {categoria} admite até R$ {teto} '
            f'({"interior" if classe == "INTERIOR" else "DF e capitais"}).'
        )
    if valor < 0:
        raise TetoEstourado('O valor da diária não pode ser negativo.')
    if em_dobro:
        if categoria != 'I':
            raise TetoEstourado('O dobro da diária (item 8.10) vale para empregado.')
        valor = _dinheiro(valor * 2)
    return valor


def teto_hotel_diario(classe: str) -> Decimal:
    """3 × diária da categoria I. Capital R$ 480; interior R$ 384 (nota de 01/05/2025)."""
    fator = Decimal(SystemConfig.get_value('HOTEL_DAILY_MULTIPLIER', '3') or '3')
    return _dinheiro(valor_categoria_i(classe) * fator)


def validar_hotel(hotel, classe: str, noites: int) -> Decimal:
    """Vl. do Hotel é o total do período. O teto é o diário vezes as pernoites."""
    valor = _dinheiro(hotel)
    if noites <= 0:
        if valor > 0:
            raise TetoEstourado(
                'Sem pernoite não há hospedagem a pagar (itens 8.7 e 8.8).'
            )
        return valor
    teto = _dinheiro(teto_hotel_diario(classe) * Decimal(noites))
    if valor > teto:
        raise TetoEstourado(
            f'Hospedagem de R$ {valor} ultrapassa o teto de R$ {teto} '
            f'({noites} pernoite(s) × {teto_hotel_diario(classe)} por dia).'
        )
    return valor


def calcular_pedido(
    *,
    saida,
    retorno,
    cidade='',
    uf='',
    internacional=False,
    sem_pernoite=False,
    limitrofe=False,
    categoria='I',
    valor_informado=None,
    em_dobro=False,
    hotel=0,
    adicionais=0,
    outros=0,
    deslocamento_comprovado=0,
    adiantamento_excepcional=False,
) -> dict:
    """
    Adiantamento (item 9.1): até 4 vezes o valor das diárias do período,
    salvo justificativa do ordenador. Estagiário não recebe adiantamento
    (item 8.3.1). O adicional de R$ 95 não é somado.
    """
    classe = classe_localidade(cidade, uf, internacional)
    qtd = quantidade_diarias(saida, retorno, sem_pernoite=sem_pernoite, limitrofe=limitrofe)
    taxa = valor_diaria(categoria, classe, valor_informado, em_dobro=em_dobro)
    noites = pernoites(saida, retorno, sem_pernoite=sem_pernoite, limitrofe=limitrofe)
    total_diarias = _dinheiro(qtd * taxa)
    hotel = validar_hotel(hotel, classe, noites)
    adicionais = _dinheiro(adicionais)
    outros = _dinheiro(outros)
    # Item 21, "c": transporte não urbano entra pelo valor comprovado, não por tabela.
    desloc = _dinheiro(deslocamento_comprovado)
    categoria = (categoria or 'I').upper()
    proposto = _dinheiro(total_diarias + hotel + adicionais + outros + desloc)
    if categoria == 'ESTAGIARIO':
        teto_adiantamento = Decimal('0.00')
        adiantamento = Decimal('0.00')
        if proposto > 0 and not adiantamento_excepcional:
            # O ressarcimento existe, mas não como adiantamento.
            adiantamento = Decimal('0.00')
    else:
        fator = Decimal(SystemConfig.get_value('ADVANCE_MULTIPLIER', '4') or '4')
        teto_adiantamento = _dinheiro(total_diarias * fator)
        if proposto > teto_adiantamento and not adiantamento_excepcional:
            raise TetoEstourado(
                f'O adiantamento de R$ {proposto} passa de 4 vezes as diárias '
                f'(R$ {teto_adiantamento}). O item 9.1 exige justificativa do ordenador.'
            )
        adiantamento = proposto
    meia_retorno = (not sem_pernoite) and (not limitrofe) and (retorno - saida).days > 0
    return {
        'quantidade_diarias': qtd,
        'classe_localidade': classe,
        'categoria': categoria,
        'valor_fixo': categoria in ('I', 'ESTAGIARIO'),
        'teto_diaria': teto_categoria(categoria, classe),
        'valor_diaria': taxa,
        'pernoites': noites,
        'teto_hotel_diario': teto_hotel_diario(classe),
        'teto_hotel': _dinheiro(teto_hotel_diario(classe) * Decimal(noites)),
        'total_diarias': total_diarias,
        'hotel': hotel,
        'adicionais': adicionais,
        'outros_adiantamentos': outros,
        'adicional_deslocamento': desloc,
        'teto_adiantamento': teto_adiantamento,
        'adiantamento': adiantamento,
        'meia_diaria_no_retorno': meia_retorno,
        'somente_meia': qtd == Decimal('0.5'),
        'ressarcimento_limitrofe': bool(limitrofe and qtd == 0),
        'teto_ressarcimento_limitrofe': _dinheiro(teto_categoria(categoria, classe) / 2) if limitrofe else Decimal('0'),
        'fundamento': (
            'Deliberação nº 17/2012, itens 8.6 a 8.8, 9.1 e 21, "a"; '
            'tabela de diárias da Embrapa vigente em 01/05/2025.'
        ),
    }


def tabela_publica() -> dict:
    """O que o formulário precisa para não gravar a tabela no navegador."""
    return {
        'vigencia': '2025-05-01',
        'norma': 'Deliberação nº 17, de 14/12/2012; valores a partir de 01/05/2025.',
        'capital': str(valor_categoria_i('CAPITAL')),
        'interior': str(valor_categoria_i('INTERIOR')),
        'teto_ii_iv_capital': str(teto_categoria('II', 'CAPITAL')),
        'teto_ii_iv_interior': str(teto_categoria('II', 'INTERIOR')),
        'hotel_capital': str(teto_hotel_diario('CAPITAL')),
        'hotel_interior': str(teto_hotel_diario('INTERIOR')),
        'hotel_multiplicador': SystemConfig.get_value('HOTEL_DAILY_MULTIPLIER', '3'),
        'adiantamento_multiplicador': SystemConfig.get_value('ADVANCE_MULTIPLIER', '4'),
        'adicional_deslocamento': '0.00',
        'categorias': [
            {'codigo': 'I', 'nome': 'Diretoria Executiva, empregados e servidores de outros órgãos', 'fixo': True},
            {'codigo': 'II', 'nome': 'Convidado (vínculo com o serviço público federal)', 'fixo': False},
            {'codigo': 'III', 'nome': 'Colaborador especial (vínculo estadual ou municipal)', 'fixo': False},
            {'codigo': 'IV', 'nome': 'Colaborador eventual (sem vínculo)', 'fixo': False},
            {'codigo': 'ESTAGIARIO', 'nome': 'Estagiário (ressarcimento até meia diária, sem adiantamento)', 'fixo': True},
        ],
        'fundamento': (
            'Tabela interna da Embrapa. O Decreto nº 11.872/2023 não é a tabela aplicada.'
        ),
    }
