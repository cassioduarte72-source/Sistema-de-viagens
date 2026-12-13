"""
Disparo dos avisos configuráveis.

Evento: a viagem muda de fase ou de situação e o serviço envia na hora.
Prazo: o comando `enviar_avisos` percorre lembretes e cobranças.
A chave do registro impede o mesmo aviso, para a mesma viagem e o mesmo ciclo,
de sair duas vezes.
"""
import re
from datetime import date, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction

from core.prazos import eh_dia_util, feriados_configurados, prazo_prestacao_contas

VARIAVEIS = (
    'nome', 'numero_viagem', 'destino', 'periodo', 'prazo_pcv', 'valor', 'link', 'motivo',
)

PADROES = [
    {
        'code': 'av_autorizada', 'name': 'AV autorizada', 'trigger': 'EVENTO', 'event': 'av_autorizada',
        'subject': '[SAGU] Autorização da viagem {numero_viagem}',
        'body': (
            'Prezado(a) {nome},\n\n'
            'A autorização da viagem {numero_viagem} para {destino} foi concedida.\n'
            'Período: {periodo}.\nValor: {valor}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True,
    },
    {
        'code': 'sv_devolvida', 'name': 'SV devolvida', 'trigger': 'EVENTO', 'event': 'sv_devolvida',
        'subject': '[SAGU] Viagem {numero_viagem} devolvida para ajuste',
        'body': (
            'Prezado(a) {nome},\n\n'
            'A solicitação {numero_viagem} ({destino}, {periodo}) foi devolvida.\n'
            'Motivo: {motivo}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True,
    },
    {
        'code': 'sv_reprovada', 'name': 'SV não aprovada', 'trigger': 'EVENTO', 'event': 'sv_reprovada',
        'subject': '[SAGU] Viagem {numero_viagem} não aprovada',
        'body': (
            'Prezado(a) {nome},\n\n'
            'A solicitação {numero_viagem} para {destino} não foi aprovada.\n'
            'Motivo: {motivo}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True,
    },
    {
        'code': 'pagamento_efetuado', 'name': 'Adiantamento ou diárias pagos', 'trigger': 'EVENTO',
        'event': 'pagamento_efetuado',
        'subject': '[SAGU] Pagamento da viagem {numero_viagem}',
        'body': (
            'Prezado(a) {nome},\n\n'
            'O adiantamento ou as diárias da viagem {numero_viagem} ({destino}) foram pagos.\n'
            'Valor: {valor}. Período: {periodo}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True,
    },
    {
        'code': 'bilhete_confirmado', 'name': 'Bilhete emitido ou RT confirmada', 'trigger': 'EVENTO',
        'event': 'bilhete_confirmado',
        'subject': '[SAGU] Bilhete da viagem {numero_viagem}',
        'body': (
            'Prezado(a) {nome},\n\n'
            'O bilhete da viagem {numero_viagem} para {destino} foi confirmado.\n'
            'Período: {periodo}. Valor: {valor}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True,
    },
    {
        'code': 'pcv_lembrete', 'name': 'Lembrete do prazo da PCV', 'trigger': 'PRAZO', 'event': 'pcv_lembrete',
        'subject': '[SAGU] Prestação de contas da viagem {numero_viagem}',
        'body': (
            'Prezado(a) {nome},\n\n'
            'O prazo da prestação de contas da viagem {numero_viagem} ({destino}, {periodo}) '
            'vence em {prazo_pcv}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True, 'business_days': 2,
    },
    {
        'code': 'pcv_vencida', 'name': 'PCV vencida', 'trigger': 'PRAZO', 'event': 'pcv_vencida',
        'subject': '[SAGU] Prazo vencido — viagem {numero_viagem}',
        'body': (
            'Prezado(a) {nome},\n\n'
            'A prestação de contas da viagem {numero_viagem} está vencida desde {prazo_pcv}. '
            'Regularize para evitar o bloqueio do CPF em novas viagens.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True, 'repeat_business_days': 2,
    },
    {
        'code': 'pcv_devolvida', 'name': 'PCV devolvida para ajuste', 'trigger': 'EVENTO',
        'event': 'pcv_devolvida',
        'subject': '[SAGU] Prestação de contas devolvida — {numero_viagem}',
        'body': (
            'Prezado(a) {nome},\n\n'
            'A prestação de contas da viagem {numero_viagem} voltou para ajuste.\n'
            'Motivo: {motivo}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True,
    },
    {
        'code': 'pcv_encerrada', 'name': 'PCV aprovada e encerrada', 'trigger': 'EVENTO',
        'event': 'pcv_encerrada',
        'subject': '[SAGU] Prestação de contas encerrada — {numero_viagem}',
        'body': (
            'Prezado(a) {nome},\n\n'
            'A prestação de contas da viagem {numero_viagem} foi aprovada e encerrada.\n'
            'Acerto: {motivo}. Valor: {valor}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True, 'to_finance': True,
    },
    {
        'code': 'veiculo_agendado', 'name': 'Veículo agendado', 'trigger': 'EVENTO',
        'event': 'veiculo_agendado',
        'subject': '[SAGU] Veículo agendado — {numero_viagem}',
        'body': (
            'Prezado(a) {nome},\n\n'
            'Há veículo da frota reservado para a viagem {numero_viagem}.\n'
            'Destino: {destino}. Período: {periodo}.\n\nAcesse: {link}\n'
        ),
        'to_requester': True, 'to_beneficiary': True,
    },
    {
        'code': 'grupo_logistica', 'name': 'Aviso à Logística – viagem em grupo',
        'trigger': 'EVENTO', 'event': 'grupo_logistica',
        'subject': '[SAGU] Viagem em grupo — {numero_viagem}',
        'body': (
            'Prezada logística,\n\n'
            '{motivo}\n\n'
            'Solicitação âncora: {numero_viagem}. Destino: {destino}. Período: {periodo}.\n'
            'Acesse: {link}\n'
        ),
        'to_requester': False, 'to_beneficiary': False, 'to_approver': False,
        'to_finance': False, 'to_logistics': True,
    },
    {
        'code': 'cnh_a_vencer', 'name': 'CNH a vencer', 'trigger': 'PRAZO', 'event': 'cnh_a_vencer',
        'subject': '[SAGU] CNH de {nome} a vencer',
        'body': (
            'Prezado(a),\n\n'
            'A CNH de {nome} vence em {prazo_pcv}. '
            'Viagem com saída depois do vencimento não pode reservar este motorista.\n\n'
            'Acesse: {link}\n'
        ),
        'to_requester': False, 'to_finance': True, 'business_days': 10,
    },
]


def smtp_configurado() -> bool:
    """Há servidor de saída. Sem EMAIL_HOST o aviso de grupo fica desligado."""
    return bool(str(getattr(settings, 'EMAIL_HOST', '') or '').strip())


def garantir_avisos_padrao():
    """Cria os avisos de fábrica sem sobrescrever texto que a unidade já editou."""
    from .models import AvisoEmail
    for item in PADROES:
        codigo = item['code']
        if AvisoEmail.objects.filter(code=codigo).exists():
            continue
        AvisoEmail.objects.create(**item)
    return AvisoEmail.objects.filter(code__in=[p['code'] for p in PADROES]).count()


def aplicar_modelo(texto, contexto):
    def troca(ocorrencia):
        return str(contexto.get(ocorrencia.group(1), ''))
    return re.sub(r'\{(\w+)\}', troca, texto or '')


def _dinheiro(valor):
    if valor is None or valor == '':
        return ''
    quantia = Decimal(str(valor))
    texto = f'{quantia:,.2f}'
    return 'R$ ' + texto.replace(',', 'X').replace('.', ',').replace('X', '.')


def dias_uteis_entre(inicio: date, fim: date) -> int:
    """Dias úteis depois de `inicio` até `fim`, inclusive o fim quando ele é útil."""
    if not inicio or not fim or fim <= inicio:
        return 0
    feriados = feriados_configurados(range(inicio.year, fim.year + 1))
    dia = inicio
    total = 0
    while dia < fim:
        dia += timedelta(days=1)
        if eh_dia_util(dia, feriados):
            total += 1
    return total


def subtrair_dias_uteis(data: date, quantidade: int) -> date:
    feriados = feriados_configurados({data.year - 1, data.year})
    dia = data
    restantes = quantidade
    while restantes > 0:
        dia -= timedelta(days=1)
        if dia.year < data.year - 1:
            feriados |= feriados_configurados({dia.year})
        if eh_dia_util(dia, feriados):
            restantes -= 1
    return dia


def _adicionar(lista, email, nome):
    email = (email or '').strip()
    if not email or any(item[0].lower() == email.lower() for item in lista):
        return
    lista.append((email, nome or email))


def destinatarios(aviso, viagem=None, nome_avulso=''):
    from apps.users.models import UserProfile
    lista = []
    if viagem is not None:
        if aviso.to_requester and viagem.requester_id:
            _adicionar(lista, viagem.requester.email, viagem.requester.full_name)
        if aviso.to_beneficiary:
            for favorecido in viagem.beneficiaries.all():
                _adicionar(lista, favorecido.email, favorecido.full_name)
        if aviso.to_approver and viagem.requester_id and viagem.requester.supervisor_id:
            chefe = viagem.requester.supervisor
            _adicionar(lista, chefe.email, chefe.full_name)
    if aviso.to_finance:
        for perfil in UserProfile.objects.filter(profile_role='FINANCE'):
            _adicionar(lista, perfil.email, perfil.full_name)
    if getattr(aviso, 'to_logistics', False):
        for perfil in UserProfile.objects.filter(profile_role='SIL'):
            _adicionar(lista, perfil.email, perfil.full_name)
    if not lista and nome_avulso:
        _adicionar(lista, '', nome_avulso)
    for pedaco in (aviso.copy_to or '').replace(';', ',').split(','):
        _adicionar(lista, pedaco, pedaco.strip())
    return [(email, nome) for email, nome in lista if email]


def _contexto(viagem, nome, motivo='', valor=None, prazo=None):
    destino = ''
    periodo = ''
    numero = ''
    if viagem is not None:
        destino = viagem.itinerary or (str(viagem.destination) if viagem.destination_id else '')
        if viagem.departure_date and viagem.return_date:
            periodo = f'{viagem.departure_date:%d/%m/%Y} a {viagem.return_date:%d/%m/%Y}'
        numero = viagem.request_number
        if valor is None:
            valor = viagem.committed_value
        if prazo is None and viagem.return_date:
            prazo = prazo_prestacao_contas(
                viagem.return_date, outra_unidade=bool(viagem.funded_by_other_unit),
            )
    return {
        'nome': nome,
        'numero_viagem': numero,
        'destino': destino,
        'periodo': periodo,
        'prazo_pcv': prazo.strftime('%d/%m/%Y') if hasattr(prazo, 'strftime') else (prazo or ''),
        'valor': _dinheiro(valor) if not isinstance(valor, str) else valor,
        'link': settings.FRONTEND_URL,
        'motivo': motivo or '',
    }


def _enviar(aviso, viagem, email, nome, marcador, motivo='', valor=None, prazo=None, referencia=''):
    from .models import EnvioEmail
    if not aviso.active:
        return None
    viagem_id = viagem.id if viagem is not None else 'sem-viagem'
    chave = f'{aviso.code}|{viagem_id}|{marcador}|{email.lower()}'[:300]
    if EnvioEmail.objects.filter(chave=chave).exists():
        return None
    ctx = _contexto(viagem, nome, motivo, valor, prazo)
    assunto = aplicar_modelo(aviso.subject, ctx)[:200]
    corpo = aplicar_modelo(aviso.body, ctx)
    status = EnvioEmail.Status.SENT
    erro = ''
    try:
        send_mail(
            subject=assunto, message=corpo, from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[email], fail_silently=False,
        )
    except Exception as exc:
        status = EnvioEmail.Status.FAILED
        erro = str(exc)[:255]
    try:
        with transaction.atomic():
            return EnvioEmail.objects.create(
                notice=aviso, travel_request=viagem, recipient=email, subject=assunto,
                body=corpo, status=status, error=erro, chave=chave, reference=referencia[:160],
            )
    except IntegrityError:
        return None


def disparar(evento, viagem, marcador='', motivo='', valor=None):
    """Envia os avisos de evento ligados. Aviso desligado não gera registro."""
    from .models import AvisoEmail
    enviados = []
    for aviso in AvisoEmail.objects.filter(active=True, trigger=AvisoEmail.Gatilho.EVENTO, event=evento):
        for email, nome in destinatarios(aviso, viagem):
            registro = _enviar(aviso, viagem, email, nome, marcador or evento, motivo, valor)
            if registro:
                enviados.append(registro)
    return enviados


def reenviar(envio):
    from .models import EnvioEmail
    from django.utils import timezone
    chave = f'reenvio|{envio.id}|{timezone.now().timestamp()}'
    try:
        send_mail(
            subject=envio.subject, message=envio.body, from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[envio.recipient], fail_silently=False,
        )
        status, erro = EnvioEmail.Status.SENT, ''
    except Exception as exc:
        status, erro = EnvioEmail.Status.FAILED, str(exc)[:255]
    return EnvioEmail.objects.create(
        notice=envio.notice, travel_request=envio.travel_request, recipient=envio.recipient,
        subject=envio.subject, body=envio.body, status=status, error=erro,
        chave=chave[:300], reference='Reenvio manual',
    )


def _pcv_aberta(viagem):
    if viagem.status in ('DRAFT', 'CANCELLED', 'CANCELLED_REQUESTER', 'REJECTED'):
        return False
    relatorio = getattr(viagem, 'accountability_report', None)
    if relatorio is not None and relatorio.status in ('SUBMITTED', 'UNDER_REVIEW', 'APPROVED', 'CLOSED'):
        return False
    return bool(viagem.return_date)


def processar_prazos(hoje=None):
    """Lembretes e cobranças. Rodar de novo no mesmo dia não reenvia."""
    from apps.fleet.models import Driver
    from apps.travel_requests.models import TravelRequest
    from .models import AvisoEmail

    hoje = hoje or date.today()
    total = 0
    avisos = AvisoEmail.objects.filter(active=True, trigger=AvisoEmail.Gatilho.PRAZO)
    viagens = TravelRequest.objects.select_related('requester', 'destination').prefetch_related('beneficiaries')
    for aviso in avisos:
        if aviso.event in ('pcv_lembrete', 'pcv_vencida'):
            for viagem in viagens:
                if not _pcv_aberta(viagem):
                    continue
                prazo = prazo_prestacao_contas(
                    viagem.return_date, outra_unidade=bool(viagem.funded_by_other_unit),
                )
                if not prazo:
                    continue
                if aviso.event == 'pcv_lembrete':
                    falta = dias_uteis_entre(hoje, prazo)
                    if falta <= 0 or falta > (aviso.business_days or 0):
                        continue
                    marcador = f'lembrete:{prazo.isoformat()}'
                else:
                    if hoje <= prazo:
                        continue
                    if aviso.repeat_business_days:
                        ciclo = dias_uteis_entre(prazo, hoje) // aviso.repeat_business_days
                        marcador = f'vencida:{ciclo}'
                    else:
                        marcador = 'vencida'
                for email, nome in destinatarios(aviso, viagem):
                    if _enviar(aviso, viagem, email, nome, marcador, prazo=prazo):
                        total += 1
        elif aviso.event == 'cnh_a_vencer':
            for motorista in Driver.objects.filter(active=True):
                falta = dias_uteis_entre(hoje, motorista.cnh_expiry)
                if falta <= 0 or falta > (aviso.business_days or 0):
                    continue
                for email, nome in destinatarios(aviso, nome_avulso=motorista.name):
                    if _enviar(
                        aviso, None, email, motorista.name,
                        f'{motorista.id}:{motorista.cnh_expiry}',
                        prazo=motorista.cnh_expiry, referencia=motorista.name,
                    ):
                        total += 1
    return total
