import logging

from allauth.account.adapter import DefaultAccountAdapter
from allauth.core import context
from django.contrib import messages

logger = logging.getLogger(__name__)


class CuentaAdapter(DefaultAccountAdapter):
    """Personaliza django-allauth para la Academia."""

    def send_mail(self, template_prefix, email, context_mail):
        # Si el servidor de correo falla, la persona ve un aviso en lugar de un
        # error 500. La cuenta queda creada sin confirmar: al intentar iniciar
        # sesión, allauth le reenvía el mail de confirmación.
        try:
            super().send_mail(template_prefix, email, context_mail)
        except OSError:
            logger.exception('No se pudo enviar el mail %s a %s', template_prefix, email)
            if context.request is None:
                return
            if 'email_confirmation' in template_prefix:
                aviso = ('No pudimos enviar el correo de confirmación. '
                         'Esperá unos minutos e iniciá sesión: te lo vamos a reenviar.')
            else:
                aviso = 'No pudimos enviar el correo. Esperá unos minutos y volvé a intentarlo.'
            messages.error(context.request, aviso)
