from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    name = 'apps.notifications'

    def ready(self):
        from django.db.models.signals import post_save
        from apps.fleet.models import VehicleAssignment
        from apps.travel_requests.sdp_models import TransportRequest
        from .sinais import ao_agendar_veiculo, ao_salvar_rt
        post_save.connect(ao_salvar_rt, sender=TransportRequest, dispatch_uid='aviso_rt')
        post_save.connect(ao_agendar_veiculo, sender=VehicleAssignment, dispatch_uid='aviso_veiculo')
