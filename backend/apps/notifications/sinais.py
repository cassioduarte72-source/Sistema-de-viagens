"""Disparos por evento, ligados a bilhete confirmado e veículo agendado."""


def ao_salvar_rt(sender, instance, **kwargs):
    if instance.ticket_status != 'CONFIRMED' or not instance.travel_request_id:
        return
    from .servico import disparar
    disparar(
        'bilhete_confirmado', instance.travel_request, marcador=str(instance.id),
        valor=instance.estimated_value,
    )


def ao_agendar_veiculo(sender, instance, created, **kwargs):
    if not created or not instance.travel_request_id:
        return
    from .servico import disparar
    disparar('veiculo_agendado', instance.travel_request, marcador=str(instance.id))
