import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0008_pix'),
        ('travel_requests', '0020_codigo_referencia_ob'),
    ]

    operations = [
        migrations.CreateModel(
            name='GrupoViagem',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Criado em')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Atualizado em')),
                ('number', models.CharField(blank=True, max_length=20, unique=True, verbose_name='Número do grupo')),
                ('origin_city', models.CharField(max_length=100, verbose_name='Cidade de origem')),
                ('origin_state', models.CharField(blank=True, max_length=2, verbose_name='UF de origem')),
                ('itinerary', models.CharField(blank=True, max_length=255, verbose_name='Roteiro')),
                ('departure_date', models.DateField(verbose_name='Saída do grupo')),
                ('return_date', models.DateField(verbose_name='Retorno do grupo')),
                ('departure_time', models.TimeField(blank=True, null=True, verbose_name='Hora de saída')),
                ('return_time', models.TimeField(blank=True, null=True, verbose_name='Hora de retorno')),
                ('transport_means', models.CharField(blank=True, max_length=20, verbose_name='Meio de transporte')),
                ('trip_type', models.CharField(blank=True, max_length=20, verbose_name='Tipo de viagem')),
                ('objective', models.TextField(verbose_name='Objetivo')),
                ('is_example', models.BooleanField(default=False, verbose_name='Dado de exemplo')),
                ('created_by', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='grupos_criados', to='users.userprofile', verbose_name='Criado por')),
                ('destination', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='grupos', to='travel_requests.destination', verbose_name='Destino')),
            ],
            options={
                'verbose_name': 'Grupo de viagem',
                'verbose_name_plural': 'Grupos de viagem',
                'db_table': 'travel_groups',
                'ordering': ['-departure_date'],
            },
        ),
        migrations.CreateModel(
            name='GrupoMembro',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('created_at', models.DateTimeField(auto_now_add=True, verbose_name='Criado em')),
                ('updated_at', models.DateTimeField(auto_now=True, verbose_name='Atualizado em')),
                ('departure_date', models.DateField(blank=True, null=True, verbose_name='Ida própria')),
                ('return_date', models.DateField(blank=True, null=True, verbose_name='Volta própria')),
                ('conduz', models.BooleanField(default=False, verbose_name='Conduz o veículo')),
                ('grupo', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='membros', to='travel_requests.grupoviagem', verbose_name='Grupo')),
                ('travel_request', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='grupo_membro', to='travel_requests.travelrequest', verbose_name='Solicitação')),
            ],
            options={
                'verbose_name': 'Viajante do grupo',
                'verbose_name_plural': 'Viajantes do grupo',
                'db_table': 'travel_group_members',
                'ordering': ['created_at'],
            },
        ),
    ]
