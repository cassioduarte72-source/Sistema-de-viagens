"""Gera a fixture do CONOB no formato da tela do SIAFI. Nomes fictícios."""
from pathlib import Path

from reportlab.pdfgen import canvas


LINHAS = [
    'SIAFI2026-DOCUMENTO-CONSULTA-CONOB (CONSULTA ORDEM BANCARIA)',
    'UG EMITENTE : 135014 - EMBRAPA/CNPMF',
    'DATA : 10Dez26',
    'NUMERO FAVORECIDO TP RELACAO V A L O R ESTADO',
    '001376 MARIA SOUZA EXEMPLO 12 400,00 SACADA',
    '001377 MARIA SOUZA EXEMPLO 12 150,00 SACADA',
    '001378 JOAO SEM VIAGEM EX 11 999,99 SACADA',
    '001379 MARIA SOUZA EXEMPLO 12 50,00 CANCELADA',
    'CONTINUA ...',
    'PF1=AJUDA PF2=VOLTA',
]


def gerar(destino: Path):
    destino.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(destino))
    y = 800
    for linha in LINHAS:
        pdf.drawString(40, y, linha)
        y -= 16
    pdf.showPage()
    pdf.drawString(40, 800, '001380 PAULO LIMA TESTE 11 80,00 SACADA')
    pdf.drawString(40, 780, 'PF1=AJUDA')
    pdf.save()


if __name__ == '__main__':
    gerar(Path(__file__).with_name('conob_exemplo.pdf'))
