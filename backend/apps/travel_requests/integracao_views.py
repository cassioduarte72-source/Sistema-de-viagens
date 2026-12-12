"""Telas de apoio: impressão, conciliação SAGU, SEI e alçada."""
from django.http import HttpResponse
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .impressoes import GERADORES
from .integracoes import cliente_sei, conciliar, conector_sagu
from .models import TravelRequest
from .alcadas import escolher_fase


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def imprimir(request, tipo, pk):
    gerador = GERADORES.get(tipo)
    if gerador is None:
        return Response({'error': 'Tipo de impressão desconhecido.'}, status=404)
    try:
        viagem = TravelRequest.objects.get(pk=pk)
    except TravelRequest.DoesNotExist:
        return Response({'error': 'Viagem não encontrada.'}, status=404)
    conteudo = gerador(viagem)
    resp = HttpResponse(conteudo, content_type='application/pdf')
    resp['Content-Disposition'] = f'inline; filename="{tipo}-{viagem.request_number}.pdf"'
    return resp


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def sagu_status(request):
    from django.conf import settings
    return Response({
        'conector_padrao': getattr(settings, 'SAGU_CONECTOR', 'nenhum'),
        'conectores': ['nenhum', 'mock', 'arquivo'],
        'api_real': False,
        'aviso': 'Não há API pública do SAGU. O mock e o arquivo CSV/XLSX estão disponíveis.',
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def sagu_saldo(request):
    codigo = request.query_params.get('atividade') or ''
    conector = conector_sagu(request.query_params.get('conector') or 'mock')
    return Response(conector.consultar_saldo(codigo))


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def sagu_conciliar(request):
    arquivo = request.FILES.get('arquivo')
    conector_nome = request.data.get('conector') or ('arquivo' if arquivo else 'mock')
    conector = conector_sagu(conector_nome)
    if arquivo:
        lancamentos = conector.importar_lancamentos(arquivo.read(), arquivo.name)
    else:
        lancamentos = conector.importar_lancamentos(b'')
    return Response({'conector': conector.nome, 'linhas': conciliar(lancamentos)})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def sei_status(request):
    from django.conf import settings
    return Response({
        'habilitado': bool(getattr(settings, 'SEI_HABILITADO', False)),
        'operacoes': ['gerarProcedimento', 'incluirDocumento', 'consultarProcedimento'],
        'implementacao': 'mock' if getattr(settings, 'SEI_HABILITADO', False) else 'desligada',
        'aviso': 'O cliente SOAP real ainda não está ligado. O mock simula o SeiWS.',
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def sei_gerar(request):
    viagem = TravelRequest.objects.get(pk=request.data.get('viagem'))
    forcar = bool(request.data.get('simular'))
    cliente = cliente_sei(forcar_mock=forcar)
    gerado = cliente.gerar_procedimento(viagem)
    if gerado.get('numero'):
        viagem.sei_process = gerado['numero']
        viagem.save(update_fields=['sei_process', 'updated_at'])
        from .impressoes import pdf_av
        cliente.incluir_documento(gerado['numero'], 'AV', pdf_av(viagem))
    return Response(gerado)


EMPREGADOS_SIRH = [
    {'nome': 'Cassio Duarte Oliveira', 'matricula': 'CNPMF-001', 'cpf': '39053344705', 'cargo': 'Supervisor do SOF'},
    {'nome': 'Ana Paula Nascimento', 'matricula': 'CNPMF-014', 'cpf': '39053344705', 'cargo': 'Analista'},
    {'nome': 'Francisco Laranjeira', 'matricula': 'CNPMF-022', 'cpf': '', 'cargo': 'Chefe de setor'},
    {'nome': 'Maria das Graças Souza', 'matricula': 'CNPMF-031', 'cpf': '', 'cargo': 'Pesquisadora'},
]


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def sirh_status(request):
    return Response({
        'conector': 'mock',
        'observacao': 'O SIRH real não está ligado. A lista abaixo é o mock; a planilha importa empregados para o cadastro.',
        'empregados': EMPREGADOS_SIRH,
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def sirh_importar(request):
    """Importa empregados do mock ou de uma planilha (nome;matricula;cargo)."""
    from apps.users.models import Favorecido
    linhas = []
    arquivo = request.FILES.get('arquivo')
    if arquivo:
        texto = arquivo.read().decode('utf-8', errors='replace')
        for linha in texto.splitlines():
            partes = [p.strip() for p in linha.replace(',', ';').split(';')]
            if len(partes) < 2 or partes[0].lower() in ('nome', 'name'):
                continue
            linhas.append({'nome': partes[0], 'matricula': partes[1], 'cargo': partes[2] if len(partes) > 2 else ''})
    else:
        linhas = EMPREGADOS_SIRH
    criados = 0
    for item in linhas:
        _, novo = Favorecido.objects.get_or_create(
            registration_number=item['matricula'],
            defaults={
                'full_name': item['nome'],
                'position': item.get('cargo') or '',
                'cpf': item.get('cpf') or '',
                'person_type': 'EMPLOYEE',
                'unit': 'Embrapa Mandioca e Fruticultura',
                'is_example': True,
            },
        )
        criados += int(novo)
    return Response({'importados': criados, 'recebidos': len(linhas), 'origem': 'planilha' if arquivo else 'mock'})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def avaliar_alcada(request):
    viagem = TravelRequest.objects.get(pk=request.query_params.get('viagem'))
    return Response({'fase': escolher_fase(viagem)})
