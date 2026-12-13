import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('travel_requests', '0021_grupo_viagem'),
        ('fleet', '0006_alcadas_manutencao'),
    ]

    operations = [
        migrations.AddField(
            model_name='vehicle',
            name='seats',
            field=models.PositiveSmallIntegerField(default=5, verbose_name='Lugares'),
        ),
        migrations.AddField(
            model_name='vehiclerequisition',
            name='seats_needed',
            field=models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='Lugares necessários'),
        ),
        migrations.AddField(
            model_name='vehiclerequisition',
            name='conductor_name',
            field=models.CharField(blank=True, help_text='Viajante que conduz, quando o grupo não pede motorista do SLT.', max_length=200, verbose_name='Condutor'),
        ),
        migrations.AddField(
            model_name='vehiclerequisition',
            name='grupo',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='requisicoes', to='travel_requests.grupoviagem', verbose_name='Grupo de viagem'),
        ),
    ]
