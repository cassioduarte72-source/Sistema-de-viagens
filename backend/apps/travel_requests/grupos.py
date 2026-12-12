"""
Grupo de viagem: várias solicitações no mesmo roteiro, período e transporte.

Cada viajante continua com a própria solicitação (diárias, adiantamentos,
prestação de contas, ordem bancária e número no SDP). O grupo só guarda
o que é comum e avisa quando a ida ou a volta de alguém foge um pouco.
"""
from django.db import IntegrityError, models, transaction
from django.utils import timezone

from core.models import BaseModel


VIAGEM_COM_VEICULO = ('EMBRAPA_WITH_SLT', 'EMBRAPA_NO_SLT')


class GrupoViagem(BaseModel):
    """Roteiro compartilhado. Os dados de cada pessoa ficam na solicitação."""

    number = models.CharField(
        max_length=20, unique=True, blank=True, verbose_name='Número do grupo',
    )
    created_by = models.ForeignKey(
        'users.UserProfile', on_delete=models.PROTECT,
        related_name='grupos_criados', verbose_name='Criado por',
    )
    origin_city = models.CharField(max_length=100, verbose_name='Cidade de origem')
    origin_state = models.CharField(max_length=2, blank=True, verbose_name='UF de origem')
    destination = models.ForeignKey(
        'travel_requests.Destination', null=True, blank=True,
        on_delete=models.PROTECT, related_name='grupos', verbose_name='Destino',
    )
    itinerary = models.CharField(max_length=255, blank=True, verbose_name='Roteiro')
    departure_date = models.DateField(verbose_name='Saída do grupo')
    return_date = models.DateField(verbose_name='Retorno do grupo')
    departure_time = models.TimeField(null=True, blank=True, verbose_name='Hora de saída')
    return_time = models.TimeField(null=True, blank=True, verbose_name='Hora de retorno')
    transport_means = models.CharField(max_length=20, blank=True, verbose_name='Meio de transporte')
    trip_type = models.CharField(max_length=20, blank=True, verbose_name='Tipo de viagem')
    objective = models.TextField(verbose_name='Objetivo')
    is_example = models.BooleanField(default=False, verbose_name='Dado de exemplo')

    class Meta:
        db_table = 'travel_groups'
        verbose_name = 'Grupo de viagem'
        verbose_name_plural = 'Grupos de viagem'
        ordering = ['-departure_date']

    def __str__(self):
        return f'{self.number or "Grupo"} — {self.itinerary or self.objective[:40]}'

    @property
    def veiculo_da_empresa(self) -> bool:
        return self.trip_type in VIAGEM_COM_VEICULO

    def _gerar_numero(self) -> str:
        ano = timezone.now().year
        prefixo = f'GV-{ano}-'
        for _ in range(5):
            with transaction.atomic():
                ultimo = (
                    GrupoViagem.objects.filter(number__startswith=prefixo)
                    .order_by('-number')
                    .values_list('number', flat=True)
                    .first()
                )
                seq = int(ultimo.rsplit('-', 1)[1]) + 1 if ultimo else 1
                numero = f'{prefixo}{seq:05d}'
                try:
                    GrupoViagem.objects.filter(pk=self.pk).update(number=numero)
                    self.number = numero
                    return numero
                except IntegrityError:
                    continue
        raise IntegrityError('Não foi possível gerar número único para o grupo.')


class GrupoMembro(BaseModel):
    """Uma solicitação dentro do grupo. As datas próprias são opcionais."""

    grupo = models.ForeignKey(
        GrupoViagem, on_delete=models.CASCADE,
        related_name='membros', verbose_name='Grupo',
    )
    travel_request = models.OneToOneField(
        'travel_requests.TravelRequest', on_delete=models.CASCADE,
        related_name='grupo_membro', verbose_name='Solicitação',
    )
    # Vazias = usa o período do grupo. Preenchidas = ida/volta próprias.
    departure_date = models.DateField(null=True, blank=True, verbose_name='Ida própria')
    return_date = models.DateField(null=True, blank=True, verbose_name='Volta própria')
    conduz = models.BooleanField(default=False, verbose_name='Conduz o veículo')

    class Meta:
        db_table = 'travel_group_members'
        verbose_name = 'Viajante do grupo'
        verbose_name_plural = 'Viajantes do grupo'
        ordering = ['created_at']

    def __str__(self):
        return f'{self.travel_request.request_number} em {self.grupo.number}'

    @property
    def inicio(self):
        return self.departure_date or self.grupo.departure_date

    @property
    def fim(self):
        return self.return_date or self.grupo.return_date

    @property
    def periodo_divergente(self) -> bool:
        return self.inicio != self.grupo.departure_date or self.fim != self.grupo.return_date


from django.db.models.signals import post_save  # noqa: E402
from django.dispatch import receiver  # noqa: E402


@receiver(post_save, sender=GrupoViagem)
def gerar_numero_do_grupo(sender, instance, created, **kwargs):
    if created and not instance.number:
        instance._gerar_numero()
