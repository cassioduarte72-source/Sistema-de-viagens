from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('notifications', '0001_avisos_email'),
    ]

    operations = [
        migrations.AddField(
            model_name='avisoemail',
            name='to_logistics',
            field=models.BooleanField(default=False, verbose_name='Logística (SLT)'),
        ),
    ]
