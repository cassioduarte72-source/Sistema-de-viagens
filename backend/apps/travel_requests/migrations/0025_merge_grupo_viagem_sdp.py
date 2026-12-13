"""Une a migração do grupo de viagem com a cadeia do preenchimento do SDP."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('travel_requests', '0021_grupo_viagem'),
        ('travel_requests', '0024_meio_retroativa'),
    ]

    operations = []
