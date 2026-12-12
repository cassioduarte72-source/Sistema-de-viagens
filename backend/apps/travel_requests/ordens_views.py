"""Importação do PDF CONOB e resolução manual das OBs em dúvida."""
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .ordens import (
    _abertas, fonte_pelo_arquivo, importar_ordens, sincronizar_pagamentos,
    texto_para_siafi, vincular_linha,
)
from .sdp_models import ImportacaoOb, LinhaImportacaoOb, PagamentoViagem

PAPEIS = ('FINANCE', 'ADMIN')


def _negar(request):
    if request.user.profile.profile_role not in PAPEIS:
        return Response({'detail': 'Acesso restrito à SOF.'}, status=403)
    return None


def _linha(item):
    pagamento = item.payment
    return {
        'id': str(item.id),
        'ob': item.ob_number,
        'data': item.issued_on.isoformat() if item.issued_on else '',
        'documento': item.document,
        'nome': item.payee_name,
        'valor': str(item.amount) if item.amount is not None else '',
        'observacao': item.note,
        'situacao': item.status,
        'viagem': pagamento.travel_request.request_number if pagamento else '',
        'candidatos': item.candidates or [],
    }


def _carga(carga):
    return {
        'id': str(carga.id),
        'fonte': carga.source,
        'arquivo': carga.filename,
        'quando': carga.created_at.isoformat(),
        'registradas': carga.registered_count,
        'encerradas': carga.closed_count,
        'duvidas': carga.doubt_count,
        'nao_encontradas': carga.missing_count,
        'ignoradas': carga.ignored_count,
        'conferencia': carga.conference_count,
        'linhas': [_linha(item) for item in carga.linhas.all()],
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ordens_fonte(request):
    negado = _negar(request)
    if negado:
        return negado
    return Response({
        'fonte': 'planilha',
        'implementacoes': ['planilha', 'conob-pdf', 'api'],
        'aviso': (
            'A fonte principal é a planilha do Tesouro Gerencial, casada pelo código de referência '
            'e, se não houver, pelo CPF e pelo valor. O PDF da tela CONOB, sem CPF, fica para conferência pelo nome. '
            'A API do Portal da Transparência ou do SIAFI ainda está desligada.'
        ),
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ordens_pagamentos(request):
    """Parcelas em aberto, com o texto pronto para a observação do documento hábil."""
    negado = _negar(request)
    if negado:
        return negado
    sincronizar_pagamentos()
    qs = PagamentoViagem.objects.select_related('travel_request').filter(
        ob_number='', travel_request__in=_abertas(),
    )
    viagem = request.query_params.get('viagem')
    if viagem:
        qs = qs.filter(travel_request_id=viagem)
    return Response([
        {
            'id': str(p.id),
            'viagem': p.travel_request.request_number,
            'tipo': p.get_kind_display(),
            'valor': str(p.amount),
            'nome': p.payee_name,
            'codigo': p.reference_code,
            'texto': texto_para_siafi(p),
        }
        for p in qs.order_by('travel_request__request_number', 'kind')[:80]
    ])


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def ordens_importacoes(request):
    negado = _negar(request)
    if negado:
        return negado
    cargas = ImportacaoOb.objects.prefetch_related('linhas', 'linhas__payment__travel_request')[:20]
    return Response([_carga(carga) for carga in cargas])


@api_view(['POST'])
@permission_classes([IsAuthenticated])
@parser_classes([MultiPartParser, FormParser])
def ordens_importar(request):
    negado = _negar(request)
    if negado:
        return negado
    arquivo = request.FILES.get('arquivo')
    if not arquivo:
        return Response({'detail': 'Envie a planilha do Tesouro Gerencial ou o PDF do CONOB.'}, status=400)
    fonte = request.data.get('fonte') or fonte_pelo_arquivo(arquivo.name)
    if fonte == 'api':
        return Response({'detail': 'A API do SIAFI e do Portal da Transparência ainda não está ligada.'}, status=400)
    resumo = importar_ordens(arquivo.read(), arquivo.name, request.user.profile, fonte)
    carga = ImportacaoOb.objects.prefetch_related('linhas', 'linhas__payment__travel_request').get(pk=resumo['id'])
    return Response(_carga(carga), status=201)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def ordens_vincular(request, linha_id):
    negado = _negar(request)
    if negado:
        return negado
    try:
        linha = LinhaImportacaoOb.objects.select_related('importacao').get(pk=linha_id)
        pagamento = PagamentoViagem.objects.select_related('travel_request').get(pk=request.data.get('pagamento'))
        vincular_linha(linha, pagamento, request.user.profile)
    except (LinhaImportacaoOb.DoesNotExist, PagamentoViagem.DoesNotExist):
        return Response({'detail': 'Linha ou pagamento não encontrado.'}, status=404)
    except ValueError as exc:
        return Response({'detail': str(exc)}, status=400)
    carga = ImportacaoOb.objects.prefetch_related('linhas', 'linhas__payment__travel_request').get(pk=linha.importacao_id)
    return Response(_carga(carga))
