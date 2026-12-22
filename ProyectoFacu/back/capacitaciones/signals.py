from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import PerfilUsuario


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def crear_perfil(sender, instance, created, **kwargs):
    """Todo usuario nuevo tiene su PerfilUsuario, venga del registro, del admin o de la consola."""
    if created:
        PerfilUsuario.objects.get_or_create(user=instance)
