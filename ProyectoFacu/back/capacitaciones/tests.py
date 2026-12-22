import re
from unittest.mock import patch

from allauth.account.models import EmailAddress
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .models import (
    Certificado, CodigoB2B, Curso, Empresa, Examen, Inscripcion, IntentoExamen, Leccion, Opcion,
    PerfilUsuario, Pregunta, ProgresoLeccion, RespuestaIntento,
)

CLAVE = 'Clave-segura-123'


def enlace_del_ultimo_mail(patron):
    """Devuelve la ruta del enlace que coincide con el patrón en el último mail."""
    return re.search(r'https?://[^/\s]+(' + patron + r')', mail.outbox[-1].body).group(1)


class CuentaTests(TestCase):
    def setUp(self):
        # Allauth limita los reenvíos con la caché; se limpia para que cada test empiece igual
        cache.clear()

    def registrar(self, email='ana@ejemplo.com', clave=CLAVE, confirmacion=None, **extra):
        datos = {
            'email': email, 'password1': clave, 'password2': confirmacion or clave,
            'first_name': 'Ana', 'last_name': 'García', 'dni': '30.123.456',
        }
        datos.update(extra)
        return self.client.post(reverse('account_signup'), datos)

    def iniciar_sesion(self, email='ana@ejemplo.com', clave=CLAVE):
        return self.client.post(reverse('account_login'), {'login': email, 'password': clave})

    def confirmar_email(self):
        enlace = enlace_del_ultimo_mail(r'/cuenta/confirm-email/[^/\s]+/')
        return self.client.post(enlace)

    def sesion_iniciada(self):
        return '_auth_user_id' in self.client.session

    # Registro

    def test_registro_crea_usuario_con_perfil_y_envia_mail_de_confirmacion(self):
        respuesta = self.registrar()

        self.assertRedirects(respuesta, reverse('account_email_verification_sent'))
        usuario = User.objects.get(email='ana@ejemplo.com')
        self.assertTrue(PerfilUsuario.objects.filter(user=usuario).exists())
        self.assertFalse(EmailAddress.objects.get(user=usuario).verified)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['ana@ejemplo.com'])
        self.assertTrue(mail.outbox[0].subject.startswith('[Academia S&H]'))

    def test_registro_guarda_nombre_apellido_y_dni_sin_puntos(self):
        self.registrar()

        usuario = User.objects.get(email='ana@ejemplo.com')
        self.assertEqual(usuario.get_full_name(), 'Ana García')
        self.assertEqual(usuario.perfil.dni, '30123456')

    def test_rechaza_dni_invalido(self):
        for dni in ['12AB345', '123456', '123456789']:
            with self.subTest(dni=dni):
                self.registrar(dni=dni)
                self.assertFalse(User.objects.exists())

    def test_exige_nombre_apellido_y_dni(self):
        for campo in ['first_name', 'last_name', 'dni']:
            with self.subTest(campo=campo):
                self.registrar(**{campo: ''})
                self.assertFalse(User.objects.exists())

    def test_rechaza_clave_debil(self):
        self.registrar(clave='1')

        self.assertFalse(User.objects.exists())

    def test_rechaza_si_las_claves_no_coinciden(self):
        self.registrar(confirmacion='Otra-clave-456')

        self.assertFalse(User.objects.exists())

    def test_rechaza_email_repetido_aunque_cambien_mayusculas(self):
        self.registrar()
        self.registrar(email='ANA@Ejemplo.com')

        self.assertEqual(User.objects.count(), 1)

    def test_si_falla_el_mail_avisa_sin_error_500_y_se_reenvia_al_iniciar_sesion(self):
        with patch('django.core.mail.EmailMessage.send', side_effect=OSError('SMTP caído')):
            respuesta = self.registrar()

        self.assertEqual(respuesta.status_code, 302)
        respuesta = self.client.get(respuesta.url)
        self.assertContains(respuesta, 'No pudimos enviar el correo')
        self.assertEqual(len(mail.outbox), 0)

        cache.clear()  # Simula los minutos de espera que pide el aviso
        self.iniciar_sesion()

        self.assertEqual(len(mail.outbox), 1)

    # Inicio de sesión

    def test_no_puede_entrar_sin_confirmar_el_email_y_se_le_reenvia(self):
        self.registrar()
        cache.clear()  # Simula que pasó el tiempo mínimo entre reenvíos

        respuesta = self.iniciar_sesion()

        self.assertRedirects(respuesta, reverse('account_email_verification_sent'))
        self.assertFalse(self.sesion_iniciada())
        self.assertEqual(len(mail.outbox), 2)

    def test_confirma_el_email_y_entra_con_el_email_en_cualquier_mayuscula(self):
        self.registrar()
        self.confirmar_email()

        respuesta = self.iniciar_sesion(email='ANA@ejemplo.com')

        self.assertRedirects(respuesta, reverse('home'), fetch_redirect_response=False)
        self.assertTrue(self.sesion_iniciada())

    def test_clave_incorrecta_no_inicia_sesion(self):
        self.registrar()
        self.confirmar_email()

        self.iniciar_sesion(clave='Incorrecta-999')

        self.assertFalse(self.sesion_iniciada())

    def test_cerrar_sesion_por_post(self):
        self.registrar()
        self.confirmar_email()
        self.iniciar_sesion()

        respuesta = self.client.post(reverse('logout'))

        self.assertRedirects(respuesta, reverse('home'), fetch_redirect_response=False)
        self.assertFalse(self.sesion_iniciada())

    # Recuperación de contraseña

    def test_recupera_la_contrasena_por_mail(self):
        self.registrar()
        self.confirmar_email()

        self.client.post(reverse('account_reset_password'), {'email': 'ana@ejemplo.com'})
        enlace = enlace_del_ultimo_mail(r'/cuenta/password/reset/key/[^/\s]+/')
        formulario = self.client.get(enlace, follow=True)
        nueva = 'Nueva-clave-789'
        self.client.post(formulario.redirect_chain[-1][0], {'password1': nueva, 'password2': nueva})

        self.iniciar_sesion(clave=nueva)

        self.assertTrue(self.sesion_iniciada())

    # Compatibilidad y perfiles

    def test_rutas_viejas_redirigen_a_las_nuevas(self):
        self.assertRedirects(
            self.client.get('/login/?next=/mis-cursos/'),
            reverse('account_login') + '?next=/mis-cursos/',
        )
        self.assertRedirects(self.client.get('/registro/'), reverse('account_signup'))

    def test_pagina_protegida_lleva_al_login_nuevo(self):
        respuesta = self.client.get(reverse('mis_cursos'))

        self.assertRedirects(respuesta, reverse('account_login') + '?next=/mis-cursos/')

    def test_usuarios_creados_fuera_del_registro_tambien_tienen_perfil(self):
        admin = User.objects.create_superuser('admin', 'admin@ejemplo.com', CLAVE)

        self.assertTrue(PerfilUsuario.objects.filter(user=admin).exists())


class ConfiguracionTests(SimpleTestCase):
    """Lectura de variables del .env en settings.py."""

    def test_variable_vacia_usa_el_valor_por_defecto(self):
        from lms_project.settings import env_bool, env_int, env_lista, env_str

        vacias = {'X_STR': '', 'X_INT': ' ', 'X_BOOL': '', 'X_LISTA': ''}
        with patch.dict('os.environ', vacias):
            self.assertEqual(env_str('X_STR', 'defecto'), 'defecto')
            self.assertEqual(env_int('X_INT', 587), 587)
            self.assertTrue(env_bool('X_BOOL', True))
            self.assertEqual(env_lista('X_LISTA'), [])

    def test_lee_los_valores_definidos(self):
        from lms_project.settings import env_bool, env_int, env_lista

        valores = {'X_INT': '465', 'X_BOOL': 'False', 'X_LISTA': 'a.com, www.a.com,'}
        with patch.dict('os.environ', valores):
            self.assertEqual(env_int('X_INT', 587), 465)
            self.assertFalse(env_bool('X_BOOL', True))
            self.assertEqual(env_lista('X_LISTA'), ['a.com', 'www.a.com'])


class CanjeCodigoTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user('beto', 'beto@ejemplo.com', CLAVE)
        self.empresa = Empresa.objects.create(nombre='Acme')
        self.curso = Curso.objects.create(titulo='Seguridad e higiene', descripcion='d')
        self.codigo = CodigoB2B.objects.create(
            codigo='ACME2027', empresa=self.empresa, curso=self.curso, usos_maximos=2
        )
        self.client.force_login(self.usuario)

    def canjear(self, codigo):
        return self.client.post(reverse('canjear_codigo'), {'codigo': codigo})

    def test_canje_inscribe_vincula_empresa_y_descuenta_cupo(self):
        respuesta = self.canjear('ACME2027')

        self.assertRedirects(respuesta, reverse('mis_cursos'))
        inscripcion = Inscripcion.objects.get(usuario=self.usuario, curso=self.curso)
        self.assertEqual(inscripcion.origen_inscripcion, 'codigo_b2b')
        self.usuario.perfil.refresh_from_db()
        self.assertEqual(self.usuario.perfil.empresa, self.empresa)
        self.codigo.refresh_from_db()
        self.assertEqual(self.codigo.usos_actuales, 1)

    def test_acepta_el_codigo_en_minuscula_y_con_espacios(self):
        self.canjear('  acme2027 ')

        self.assertTrue(Inscripcion.objects.filter(usuario=self.usuario, curso=self.curso).exists())

    def test_codigo_se_guarda_en_mayuscula(self):
        otro = CodigoB2B.objects.create(
            codigo=' promo-x ', empresa=self.empresa, curso=self.curso, usos_maximos=1
        )

        self.assertEqual(otro.codigo, 'PROMO-X')

    def test_admin_avisa_si_el_codigo_ya_existe_en_minuscula(self):
        admin = User.objects.create_superuser('admin', 'admin@ejemplo.com', CLAVE)
        self.client.force_login(admin)

        respuesta = self.client.post(reverse('admin:capacitaciones_codigob2b_add'), {
            'codigo': 'acme2027', 'empresa': self.empresa.pk, 'curso': self.curso.pk,
            'usos_maximos': 5, 'usos_actuales': 0, 'activo': 'on',
        })

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe')
        self.assertEqual(CodigoB2B.objects.count(), 1)

    def test_ultimo_cupo_desactiva_el_codigo(self):
        self.codigo.usos_maximos = 1
        self.codigo.save()

        self.canjear('ACME2027')

        self.codigo.refresh_from_db()
        self.assertFalse(self.codigo.activo)

    def test_no_inscribe_dos_veces_ni_descuenta_cupo(self):
        self.canjear('ACME2027')
        self.canjear('ACME2027')

        self.assertEqual(Inscripcion.objects.filter(usuario=self.usuario).count(), 1)
        self.codigo.refresh_from_db()
        self.assertEqual(self.codigo.usos_actuales, 1)

    def test_codigo_inexistente_no_inscribe(self):
        respuesta = self.canjear('NOEXISTE')

        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Inscripcion.objects.exists())


class AulaBase(TestCase):
    """Un curso con tres clases (la última sin video), examen y dos preguntas."""

    def setUp(self):
        self.usuario = User.objects.create_user(
            'ana', 'ana@ejemplo.com', CLAVE, first_name='Ana', last_name='García'
        )
        self.usuario.perfil.dni = '30123456'
        self.usuario.perfil.save()
        self.curso = Curso.objects.create(titulo='Trabajo en altura', descripcion='d')
        self.lecciones = [
            Leccion.objects.create(curso=self.curso, titulo='Clase 1', orden=1,
                                   url_video='https://www.youtube.com/watch?v=abcdefghijk'),
            Leccion.objects.create(curso=self.curso, titulo='Clase 2', orden=2,
                                   url_video='https://youtu.be/bcdefghijkl'),
            Leccion.objects.create(curso=self.curso, titulo='Lectura final', orden=3),
        ]
        self.examen = Examen.objects.create(curso=self.curso, nota_minima_aprobacion=70, limite_intentos=3)
        self.preguntas = []
        for numero in (1, 2):
            pregunta = Pregunta.objects.create(curso=self.curso, texto=f'Pregunta {numero}')
            correcta = Opcion.objects.create(pregunta=pregunta, texto='Correcta', es_correcta=True)
            incorrecta = Opcion.objects.create(pregunta=pregunta, texto='Incorrecta')
            Opcion.objects.create(pregunta=pregunta, texto='Otra')
            Opcion.objects.create(pregunta=pregunta, texto='Otra más')
            self.preguntas.append((pregunta, correcta, incorrecta))
        Inscripcion.objects.create(usuario=self.usuario, curso=self.curso, origen_inscripcion='manual_admin')
        self.client.force_login(self.usuario)

    def completar(self, leccion, por_javascript=True):
        cabeceras = {'HTTP_ACCEPT': 'application/json'} if por_javascript else {}
        return self.client.post(
            reverse('completar_leccion', args=[self.curso.id, leccion.id]), **cabeceras
        )

    def completar_todas(self):
        for leccion in self.lecciones:
            self.completar(leccion)

    def rendir(self, respuestas):
        datos = {f'pregunta_{pregunta.id}': opcion.id for pregunta, opcion in respuestas}
        return self.client.post(reverse('tomar_examen', args=[self.curso.id]), datos)

    def aprobar(self):
        self.completar_todas()
        return self.rendir([(p, correcta) for p, correcta, _ in self.preguntas])

    def url_aula(self, **params):
        url = reverse('ver_curso', args=[self.curso.id])
        return url + (f"?leccion={params['leccion']}" if params else '')


class AvanceTests(AulaBase):
    def test_el_aula_abre_la_primera_clase_sin_completar(self):
        ProgresoLeccion.objects.create(usuario=self.usuario, leccion=self.lecciones[0])

        respuesta = self.client.get(self.url_aula())

        self.assertEqual(respuesta.context['leccion_principal'], self.lecciones[1])
        self.assertEqual(respuesta.context['leccion_anterior'], self.lecciones[0])
        self.assertEqual(respuesta.context['leccion_siguiente'], self.lecciones[2])
        self.assertEqual(respuesta.context['progreso']['porcentaje'], 33)
        self.assertEqual(respuesta.context['lecciones_completadas'], {self.lecciones[0].id})
        self.assertFalse(respuesta.context['examen_habilitado'])

    def test_se_puede_elegir_la_clase(self):
        respuesta = self.client.get(self.url_aula(leccion=self.lecciones[2].id))

        self.assertEqual(respuesta.context['leccion_principal'], self.lecciones[2])

    def test_completar_desde_javascript_devuelve_el_avance(self):
        respuesta = self.completar(self.lecciones[0])

        self.assertEqual(respuesta.json(), {
            'completadas': 1, 'total': 3, 'porcentaje': 33,
            'curso_completo': False, 'examen_habilitado': False,
        })

    def test_completar_la_ultima_habilita_el_examen(self):
        self.completar(self.lecciones[0])
        self.completar(self.lecciones[1])

        respuesta = self.completar(self.lecciones[2])

        self.assertTrue(respuesta.json()['examen_habilitado'])
        self.assertTrue(self.client.get(self.url_aula()).context['examen_habilitado'])

    def test_completar_desde_un_formulario_pasa_a_la_clase_siguiente(self):
        respuesta = self.completar(self.lecciones[0], por_javascript=False)

        self.assertRedirects(respuesta, self.url_aula(leccion=self.lecciones[1].id))

    def test_completar_dos_veces_no_duplica(self):
        self.completar(self.lecciones[0])
        self.completar(self.lecciones[0])

        self.assertEqual(ProgresoLeccion.objects.count(), 1)

    def test_completar_solo_por_post(self):
        respuesta = self.client.get(reverse('completar_leccion', args=[self.curso.id, self.lecciones[0].id]))

        self.assertEqual(respuesta.status_code, 405)

    def test_sin_inscripcion_no_se_puede_completar(self):
        Inscripcion.objects.all().delete()

        respuesta = self.completar(self.lecciones[0])

        self.assertEqual(respuesta.status_code, 403)
        self.assertFalse(ProgresoLeccion.objects.exists())

    def test_clase_de_otro_curso_da_404(self):
        otro = Curso.objects.create(titulo='Otro', descripcion='d')
        ajena = Leccion.objects.create(curso=otro, titulo='Ajena')

        respuesta = self.client.post(
            reverse('completar_leccion', args=[self.curso.id, ajena.id]), HTTP_ACCEPT='application/json'
        )

        self.assertEqual(respuesta.status_code, 404)

    def test_examen_bloqueado_hasta_completar_todas_las_clases(self):
        self.completar(self.lecciones[0])

        respuesta = self.client.get(reverse('tomar_examen', args=[self.curso.id]))
        self.assertRedirects(respuesta, self.url_aula())
        # Tampoco se puede enviar directamente
        self.rendir([(p, correcta) for p, correcta, _ in self.preguntas])
        self.assertFalse(IntentoExamen.objects.exists())

        self.completar(self.lecciones[1])
        self.completar(self.lecciones[2])
        self.assertEqual(self.client.get(reverse('tomar_examen', args=[self.curso.id])).status_code, 200)

    def test_curso_sin_clases_habilita_el_examen(self):
        Leccion.objects.all().delete()

        respuesta = self.client.get(reverse('tomar_examen', args=[self.curso.id]))

        self.assertEqual(respuesta.status_code, 200)


class EvaluacionTests(AulaBase):
    def test_aprobar_guarda_las_respuestas(self):
        respuesta = self.aprobar()

        self.assertTrue(respuesta.context['aprobado'])
        intento = IntentoExamen.objects.get()
        self.assertEqual(intento.respuestas.count(), 2)
        self.assertTrue(all(r.correcta for r in intento.respuestas.all()))

    def test_pregunta_sin_responder_cuenta_como_incorrecta(self):
        self.completar_todas()
        primera, correcta, _ = self.preguntas[0]

        respuesta = self.rendir([(primera, correcta)])

        self.assertEqual(respuesta.context['nota_obtenida'], 50)
        vacia = RespuestaIntento.objects.get(pregunta=self.preguntas[1][0])
        self.assertIsNone(vacia.opcion)
        self.assertFalse(vacia.correcta)

    def test_opcion_de_otra_pregunta_no_cuenta(self):
        self.completar_todas()
        (primera, _, _), (_, correcta_de_la_segunda, _) = self.preguntas

        respuesta = self.rendir([(primera, correcta_de_la_segunda)])

        self.assertEqual(respuesta.context['correctas'], 0)

    def test_despues_de_aprobar_no_se_puede_volver_a_rendir(self):
        self.aprobar()

        respuesta = self.client.get(reverse('tomar_examen', args=[self.curso.id]))

        self.assertRedirects(respuesta, reverse('mis_cursos'))
        self.rendir([(p, incorrecta) for p, _, incorrecta in self.preguntas])
        self.assertEqual(IntentoExamen.objects.count(), 1)

    def test_desaprobar_permite_reintentar_hasta_el_limite(self):
        self.completar_todas()
        for _ in range(3):
            self.rendir([(p, incorrecta) for p, _, incorrecta in self.preguntas])

        respuesta = self.client.get(reverse('tomar_examen', args=[self.curso.id]))

        self.assertRedirects(respuesta, reverse('mis_cursos'))
        self.assertEqual(IntentoExamen.objects.count(), 3)

    def test_examen_sin_preguntas_no_se_abre(self):
        self.completar_todas()
        Pregunta.objects.all().delete()

        respuesta = self.client.get(reverse('tomar_examen', args=[self.curso.id]))

        self.assertRedirects(respuesta, self.url_aula())

    def test_preguntas_y_opciones_se_mezclan(self):
        self.completar_todas()
        ordenes = set()
        for _ in range(30):
            preguntas = self.client.get(reverse('tomar_examen', args=[self.curso.id])).context['preguntas']
            ordenes.add(tuple(
                (pregunta.id, tuple(o.id for o in pregunta.opciones.all())) for pregunta in preguntas
            ))

        self.assertGreater(len(ordenes), 1)
        # Siempre están todas las opciones
        for orden in ordenes:
            self.assertTrue(all(len(opciones) == 4 for _, opciones in orden))


class CertificadoTests(AulaBase):
    def certificado(self):
        self.aprobar()
        return Certificado.objects.get()

    def test_aprobar_emite_el_certificado_con_los_datos_del_momento(self):
        respuesta = self.aprobar()

        certificado = respuesta.context['certificado']
        self.assertEqual(certificado.nombre_completo, 'Ana García')
        self.assertEqual(certificado.dni, '30123456')
        self.assertEqual(certificado.curso_titulo, 'Trabajo en altura')
        self.assertEqual(certificado.nota, 100)
        self.assertRegex(certificado.codigo_validacion, r'^[A-HJ-NP-Z2-9]{10}$')

    def test_el_certificado_no_cambia_si_cambian_los_datos(self):
        certificado = self.certificado()
        self.usuario.first_name = 'Anabel'
        self.usuario.save()
        self.curso.titulo = 'Nuevo nombre'
        self.curso.save()

        certificado.refresh_from_db()

        self.assertEqual(certificado.nombre_completo, 'Ana García')
        self.assertEqual(certificado.curso_titulo, 'Trabajo en altura')

    def test_desaprobar_no_emite_certificado(self):
        self.completar_todas()

        respuesta = self.rendir([(p, incorrecta) for p, _, incorrecta in self.preguntas])

        self.assertIsNone(respuesta.context['certificado'])
        self.assertFalse(Certificado.objects.exists())

    def test_el_dueno_descarga_el_pdf(self):
        certificado = self.certificado()

        respuesta = self.client.get(reverse('descargar_certificado', args=[certificado.codigo_validacion]))

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        self.assertEqual(respuesta['Content-Disposition'],
                         'attachment; filename="certificado-trabajo-en-altura.pdf"')
        self.assertTrue(respuesta.content.startswith(b'%PDF'))

    def test_otro_usuario_no_puede_descargarlo(self):
        certificado = self.certificado()
        self.client.force_login(User.objects.create_user('beto', 'beto@ejemplo.com', CLAVE))

        respuesta = self.client.get(reverse('descargar_certificado', args=[certificado.codigo_validacion]))

        self.assertEqual(respuesta.status_code, 404)

    def test_sin_sesion_pide_iniciar_sesion(self):
        certificado = self.certificado()
        self.client.logout()

        respuesta = self.client.get(reverse('descargar_certificado', args=[certificado.codigo_validacion]))

        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta.url.startswith(reverse('account_login')))

    def test_pdf_con_letras_de_otros_idiomas(self):
        self.usuario.first_name, self.usuario.last_name = 'Łukasz', 'Nguyễn “Ñandú”'
        self.usuario.save()
        certificado = self.certificado()

        respuesta = self.client.get(reverse('descargar_certificado', args=[certificado.codigo_validacion]))

        self.assertTrue(respuesta.content.startswith(b'%PDF'))

    def test_validacion_publica_muestra_datos_minimos(self):
        certificado = self.certificado()
        self.client.logout()

        respuesta = self.client.get(reverse('validar_certificado', args=[certificado.codigo_validacion]))

        self.assertContains(respuesta, 'Certificado válido')
        self.assertContains(respuesta, 'Ana García')
        self.assertContains(respuesta, 'Trabajo en altura')
        self.assertContains(respuesta, '*****456')
        self.assertNotContains(respuesta, '30123456')

    def test_validacion_acepta_el_codigo_en_minuscula_y_con_espacios(self):
        certificado = self.certificado()
        codigo = certificado.codigo_validacion

        respuesta = self.client.get(reverse('buscar_certificado'), {'codigo': f' {codigo[:5].lower()} {codigo[5:]} '})

        self.assertRedirects(respuesta, reverse('validar_certificado', args=[codigo]))

    def test_codigo_inexistente(self):
        respuesta = self.client.get(reverse('validar_certificado', args=['NOEXISTE23']))

        self.assertContains(respuesta, 'No existe ningún certificado', status_code=404)

    def test_mis_cursos_muestra_avance_y_certificado(self):
        certificado = self.certificado()

        inscripcion = self.client.get(reverse('mis_cursos')).context['inscripciones'][0]

        self.assertEqual(inscripcion.progreso['porcentaje'], 100)
        self.assertEqual(inscripcion.certificado, certificado)
