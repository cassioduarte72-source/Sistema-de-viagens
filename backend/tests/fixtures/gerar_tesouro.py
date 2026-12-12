"""Gera a fixture XLSX no layout do Tesouro Gerencial. Nomes, CPFs e números fictícios."""
from pathlib import Path

from openpyxl import Workbook


def gerar(destino: Path):
    destino.parent.mkdir(parents=True, exist_ok=True)
    livro = Workbook()
    aba = livro.active
    aba.title = '135014EMBRAPACNPMF'
    aba.append(['01 - DOCUMENTOS CNPMF'])
    aba.append(['Filtro do relatorio:'])
    aba.append(['({Emitente - UG} = 135014:EMBRAPA/CNPMF) E ({Doc - Tipo} = OB:ORDEM BANCARIA)'])
    aba.append(['Paginas: 1'])
    aba.append([''])
    aba.append([''])
    aba.append([''])
    aba.append([''])
    aba.append([
        'Emissao - Mes', 'Emissao - Dia', 'Favorecido Doc.', None,
        'Documento', 'Doc - Observacao', 'Doc - Valor',
    ])
    aba.append([
        'DEZ/2008', '01/12/2008', '39053344705', 'Registro Antigo Exemplo',
        '135014132032008OB000099', 'PAGAMENTO ANTIGO FORA DA JANELA', '10',
    ])
    aba.append([
        'DEZ/2026', '10/12/2026', '39053344705', 'Ana Costa Ficticia',
        '135014132032026OB001384',
        'PAGAMENTO DA DESPESA REFERENTE REEMBOLSO DE VIAGEM DE EMPREGADO, CONFORME PCV-0573/2026, PERIODO: 15/11/2026 A 20/11/2026, SEI 21186.001363/2026-59.',
        '2343,21',
    ])
    aba.append([
        'DEZ/2026', '11/12/2026', '52998224725', 'Bruno Alves Exemplo',
        '135014132032026OB001385', 'PGTO DA DESPESA DE DIARIAS', '64',
    ])
    aba.append([
        'DEZ/2026', '12/12/2026', '11222333000181', 'Agencia Viagens Ficticia Ltda',
        '135014132032026OB001386', 'FATURA DE PASSAGENS', '6901,2',
    ])
    aba.append([
        'DEZ/2026', '13/12/2026', 3905334470, 'Clara Nunes Teste',
        '135014132032026OB001387', 'REEMBOLSO', '15,5',
    ])
    aba.append([
        'DEZ/2026', '14/12/2026', '135014', 'EMBRAPA CNPMF',
        '135014132032026OB001388', 'TRANSFERENCIA ENTRE UG', '20',
    ])
    aba.append([
        'DEZ/2026', '15/12/2026', '135014001', 'OUTRA UG FICTICIA',
        '135014132032026OB001389', 'TRANSFERENCIA', '30',
    ])
    aba.append([
        'NOV/2026', '20/11/2026', '39053344705', 'Ana Costa Ficticia',
        '135014132032026OB001390',
        'PGTO DA DESPESA, CONFORME PCV-0890 E 1008/2026, PERIODO DE 15/11 E 18/11.',
        '150',
    ])
    aba.append([
        'NOV/2026', '21/11/2026', '52998224725', 'Bruno Alves Exemplo',
        '135014132032026OB001391',
        'PAGAMENTO DA DESPESA, SEI 21186.000101/202',
        '80',
    ])
    aba.append([
        'NOV/2026', '23/11/2026', '52998224725', 'Bruno Alves Exemplo',
        '135014132032026OB001392',
        '08 - CANCELAMENTO DA 2007OB902093 NAO SACADA HA MAIS DE 7 DIAS',
        '80',
    ])
    livro.save(destino)


if __name__ == '__main__':
    gerar(Path(__file__).with_name('tesouro_exemplo.xlsx'))
