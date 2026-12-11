"""
Cálculo de diárias, meia diária, adicional de deslocamento e adiantamento.

Fundamento (valores vigentes em 2026, segundo o Portal Embrapa — não houve
nova tabela federal depois do Decreto nº 11.872/2023):

- Decreto nº 5.992/2006, art. 2º: diária por dia de afastamento; metade quando
  não há pernoite, no dia do retorno, ou quando a União custeia a pousada /
  o servidor fica em imóvel da União.
- Art. 5º: diárias pagas antecipadamente, de uma só vez (adiantamento).
- Art. 8º e Anexo II (redação do Decreto nº 11.872/2023, mantida pelo
  Decreto nº 12.434/2025 quanto ao valor): adicional de R$ 95,00 por
  localidade de destino, no território nacional. Não é devido quando o
  deslocamento urbano é feito por transporte oficial (art. 8º, § 1º,
  incluído pelo Decreto nº 11.872/2023).
- Anexo I do Decreto nº 11.872/2023, grupo "d) Demais cargos, empregos e
  funções" — situação usual de pesquisador e analista da Embrapa:
  R$ 425,00 (Brasília, Manaus, Rio de Janeiro e São Paulo),
  R$ 380,00 (demais capitais) e R$ 335,00 (demais localidades).

Os valores saem do SystemConfig (DAILY_RATE_{GRUPO}_{CLASSE} e
DISPLACEMENT_ADDITIONAL). Trocar a tabela, quando o mapeamento do SDP
confirmar outro enquadramento, não exige mudança de código.
O protótipo anterior usava R$ 160/128 na tela e DAILY_RATE_NATIONAL=756,02
na configuração legada; essas chaves antigas não entram neste cálculo.
"""
from decimal import Decimal, ROUND_HALF_UP
import unicodedata

from core.models import SystemConfig

CENT = Decimal('0.01')

# Anexo I do Decreto nº 11.872/2023.
TABELA_PADRAO = {
    'A': {'ESPECIAL': '900.00', 'CAPITAL': '800.00', 'INTERIOR': '750.00'},
    'B': {'ESPECIAL': '800.00', 'CAPITAL': '700.00', 'INTERIOR': '650.00'},
    'C': {'ESPECIAL': '600.00', 'CAPITAL': '515.00', 'INTERIOR': '455.00'},
    'D': {'ESPECIAL': '425.00', 'CAPITAL': '380.00', 'INTERIOR': '335.00'},
}

# Capitais com a faixa mais alta (Anexo I, 1ª coluna, a partir de 2023).
CIDADES_ESPECIAIS = {
    ('brasilia', 'df'),
    ('manaus', 'am'),
    ('rio de janeiro', 'rj'),
    ('sao paulo', 'sp'),
}

# Demais capitais estaduais (2ª coluna).
CAPITAIS = {
    ('rio branco', 'ac'), ('maceio', 'al'), ('macapa', 'ap'), ('salvador', 'ba'),
    ('fortaleza', 'ce'), ('vitoria', 'es'), ('goiania', 'go'), ('sao luis', 'ma'),
    ('cuiaba', 'mt'), ('campo grande', 'ms'), ('belo horizonte', 'mg'),
    ('belem', 'pa'), ('joao pessoa', 'pb'), ('curitiba', 'pr'), ('recife', 'pe'),
    ('teresina', 'pi'), ('natal', 'rn'), ('porto alegre', 'rs'),
    ('porto velho', 'ro'), ('boa vista', 'rr'), ('florianopolis', 'sc'),
    ('aracaju', 'se'), ('palmas', 'to'),
}


def _dinheiro(valor) -> Decimal:
    return Decimal(str(valor or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


def _sem_acento(texto: str) -> str:
    base = unicodedata.normalize('NFKD', texto or '')
    return ''.join(c for c in base if not unicodedata.combining(c)).strip().lower()


def partir_localidade(cidade: str = '', uf: str = '') -> tuple[str, str]:
    """Aceita 'Salvador/BA' ou cidade e UF separados."""
    cidade = (cidade or '').strip()
    uf = (uf or '').strip().upper()
    if cidade and '/' in cidade and not uf:
        nome, sigla = cidade.rsplit('/', 1)
        return nome.strip(), sigla.strip().upper()
    return cidade, uf


def classe_localidade(cidade: str = '', uf: str = '', internacional: bool = False) -> str:
    if internacional:
        return 'INTERNACIONAL'
    nome, sigla = partir_localidade(cidade, uf)
    chave = (_sem_acento(nome), sigla.lower())
    if chave in CIDADES_ESPECIAIS:
        return 'ESPECIAL'
    if chave in CAPITAIS:
        return 'CAPITAL'
    return 'INTERIOR'


def quantidade_diarias(saida, retorno, sem_pernoite=False, hospedagem_pela_uniao=False) -> Decimal:
    """
    Dias de afastamento com o retorno em meia diária (art. 2º, § 1º).
    Sem pernoite (ida e volta no mesmo dia, ou flag explícita): somente meia.
    Pousada custeada pela União ou imóvel da União: cada dia pela metade.
    """
    if retorno < saida:
        raise ValueError('A data de retorno não pode ser anterior à saída.')
    noites = (retorno - saida).days
    if sem_pernoite or noites == 0:
        return Decimal('0.5')
    if hospedagem_pela_uniao:
        return Decimal(noites + 1) * Decimal('0.5')
    return Decimal(noites) + Decimal('0.5')


def valor_diaria(classe: str, grupo: str | None = None, override=None) -> Decimal:
    if override not in (None, ''):
        return _dinheiro(override)
    if classe == 'INTERNACIONAL':
        return _dinheiro(SystemConfig.get_value('DAILY_RATE_INTERNATIONAL', '1200.00'))
    grupo = (grupo or SystemConfig.get_value('DAILY_RATE_GROUP', 'D') or 'D').upper()
    if grupo not in TABELA_PADRAO:
        grupo = 'D'
    padrao = TABELA_PADRAO[grupo][classe]
    chave = f'DAILY_RATE_{grupo}_{classe}'
    return _dinheiro(SystemConfig.get_value(chave, padrao))


def adicional_deslocamento(localidades: int, transporte_oficial=False, internacional=False) -> Decimal:
    """Art. 8º: R$ 95 por localidade de destino; vedado com transporte oficial."""
    if transporte_oficial or internacional or localidades <= 0:
        return Decimal('0.00')
    unitario = _dinheiro(SystemConfig.get_value('DISPLACEMENT_ADDITIONAL', '95.00'))
    return _dinheiro(unitario * Decimal(int(localidades)))


def calcular_pedido(
    *,
    saida,
    retorno,
    cidade='',
    uf='',
    internacional=False,
    sem_pernoite=False,
    hospedagem_pela_uniao=False,
    transporte_oficial=False,
    localidades=1,
    hotel=0,
    adicionais=0,
    outros=0,
    grupo=None,
    override_diaria=None,
) -> dict:
    """Devolve quantidades e valores. Adiantamento = tudo o que se antecipa."""
    qtd = quantidade_diarias(
        saida, retorno,
        sem_pernoite=sem_pernoite,
        hospedagem_pela_uniao=hospedagem_pela_uniao,
    )
    classe = classe_localidade(cidade, uf, internacional)
    taxa = valor_diaria(classe, grupo, override_diaria)
    total_diarias = _dinheiro(qtd * taxa)
    adicional = adicional_deslocamento(
        int(localidades or 0),
        transporte_oficial=transporte_oficial,
        internacional=internacional,
    )
    hotel = _dinheiro(hotel)
    adicionais = _dinheiro(adicionais)
    outros = _dinheiro(outros)
    adiantamento = _dinheiro(total_diarias + adicional + hotel + adicionais + outros)
    return {
        'quantidade_diarias': qtd,
        'classe_localidade': classe,
        'grupo': (grupo or SystemConfig.get_value('DAILY_RATE_GROUP', 'D') or 'D').upper(),
        'valor_diaria': taxa,
        'total_diarias': total_diarias,
        'adicional_deslocamento': adicional,
        'hotel': hotel,
        'adicionais': adicionais,
        'outros_adiantamentos': outros,
        'adiantamento': adiantamento,
        'meia_diaria_no_retorno': not sem_pernoite and (retorno - saida).days > 0 and not hospedagem_pela_uniao,
        'somente_meia': sem_pernoite or (retorno - saida).days == 0 or hospedagem_pela_uniao,
        'transporte_oficial': bool(transporte_oficial),
        'fundamento': (
            'Decreto 5.992/2006, arts. 2º, 5º e 8º; tabela do Decreto 11.872/2023 '
            '(grupo dos demais cargos, salvo DAILY_RATE_GROUP) e adicional de R$ 95,00.'
        ),
    }


def tabela_publica() -> dict:
    """Tabela que o formulário usa para não duplicar os valores no frontend."""
    grupo = (SystemConfig.get_value('DAILY_RATE_GROUP', 'D') or 'D').upper()
    if grupo not in TABELA_PADRAO:
        grupo = 'D'
    return {
        'grupo': grupo,
        'especial': str(valor_diaria('ESPECIAL', grupo)),
        'capital': str(valor_diaria('CAPITAL', grupo)),
        'interior': str(valor_diaria('INTERIOR', grupo)),
        'internacional': str(valor_diaria('INTERNACIONAL', grupo)),
        'adicional': str(_dinheiro(SystemConfig.get_value('DISPLACEMENT_ADDITIONAL', '95.00'))),
        'cidades_especiais': [
            'Brasília/DF', 'Manaus/AM', 'Rio de Janeiro/RJ', 'São Paulo/SP',
        ],
        'fundamento': calcular_pedido(
            saida=__import__('datetime').date.today(),
            retorno=__import__('datetime').date.today(),
        )['fundamento'],
    }
