"""PDFs simples de AV, RT, PCV, seguro viagem e papeleta. Não são o formulário gráfico do SDP."""
from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet


def _doc(titulo, linhas) -> bytes:
    buffer = BytesIO()
    pdf = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=1.6 * cm, rightMargin=1.6 * cm)
    estilos = getSampleStyleSheet()
    fluxo = [
        Paragraph('SAGU — Solicitação de Viagens e Gestão de Frotas', estilos['Title']),
        Paragraph('Embrapa Mandioca e Fruticultura · CNPMF', estilos['Normal']),
        Spacer(1, 8),
        Paragraph(titulo, estilos['Heading2']),
        Spacer(1, 6),
    ]
    for rotulo, valor in linhas:
        fluxo.append(Paragraph(f'<b>{rotulo}:</b> {valor or "—"}', estilos['Normal']))
    pdf.build(fluxo)
    return buffer.getvalue()


def pdf_av(viagem) -> bytes:
    fav = viagem.beneficiaries.first()
    return _doc('Autorização de Viagem (AV)', [
        ('Número', viagem.sdp_number or viagem.request_number),
        ('Favorecido', fav.full_name if fav else viagem.requester.full_name),
        ('Período', f'{viagem.departure_date} a {viagem.return_date}'),
        ('Roteiro', viagem.itinerary),
        ('Objetivo', viagem.objective),
        ('Pagamento', fav.pix_resumo if fav and fav.payment_method == 'PIX' else (fav.bank_info if fav else '')),
        ('Processo SEI', viagem.sei_process),
    ])


def pdf_rt(viagem) -> bytes:
    rt = viagem.transport_requests.first()
    if rt is None:
        return _doc('Requisição de Transporte (RT)', [
            ('Viagem', viagem.request_number),
            ('Situação', 'Sem RT cadastrada'),
        ])
    return _doc('Requisição de Transporte (RT)', [
        ('Número', rt.number or viagem.request_number),
        ('Trecho', f'{rt.origin_airport} → {rt.destination_airport}'),
        ('Voo', f'{rt.airline} {rt.flight_number}'),
        ('Data', str(rt.flight_date or '')),
        ('Bilhete', f'{rt.ticket_status} {rt.ticket_number}'),
        ('Valor estimado', str(rt.estimated_value or '')),
    ])


def pdf_pcv(viagem) -> bytes:
    relatorio = getattr(viagem, 'accountability_report', None)
    if relatorio is None:
        return _doc('Prestação de Contas (PCV)', [
            ('Viagem', viagem.request_number),
            ('Situação', 'Sem prestação'),
        ])
    return _doc('Prestação de Contas de Viagem (PCV)', [
        ('Número', relatorio.sdp_number or viagem.request_number),
        ('Relatório de viagem', relatorio.report_number),
        ('Entregue', 'Sim' if relatorio.report_delivered else 'Não'),
        ('A devolver', str(relatorio.valor_a_devolver)),
        ('A receber', str(relatorio.valor_a_receber)),
        ('Empenho', relatorio.commitment_number),
    ])


def pdf_seguro(viagem) -> bytes:
    fav = viagem.beneficiaries.first()
    return _doc('Seguro viagem', [
        ('Viajante', fav.full_name if fav else viagem.requester.full_name),
        ('CPF', fav.cpf if fav else ''),
        ('Período', f'{viagem.departure_date} a {viagem.return_date}'),
        ('Destino', str(viagem.destination or viagem.itinerary)),
        ('Apólice de veículo próprio', viagem.insurance_policy),
        ('Observação', 'Documento de apoio. A apólice contratada fica com a seguradora.'),
    ])


def pdf_papeleta(viagem) -> bytes:
    fav = viagem.beneficiaries.first()
    return _doc('Papeleta de viagem', [
        ('Viagem', viagem.request_number),
        ('Nome', fav.full_name if fav else viagem.requester.full_name),
        ('Matrícula', fav.registration_number if fav else viagem.requester.registration_number),
        ('Saída', str(viagem.departure_date)),
        ('Retorno', str(viagem.return_date)),
        ('Roteiro', viagem.itinerary or viagem.objective),
    ])


GERADORES = {
    'av': pdf_av,
    'rt': pdf_rt,
    'pcv': pdf_pcv,
    'seguro': pdf_seguro,
    'papeleta': pdf_papeleta,
}
