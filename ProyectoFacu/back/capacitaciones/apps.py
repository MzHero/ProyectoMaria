from django.apps import AppConfig


class CapacitacionesConfig(AppConfig):
    name = 'capacitaciones'

    def ready(self):
        from . import signals  # noqa: F401  Registra las señales
