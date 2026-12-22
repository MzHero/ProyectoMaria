import mercadopago
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Prefetch
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .certificados import generar_pdf, nombre_de_archivo
from .models import (
    Curso, Inscripcion, Examen, Leccion, Pregunta, Opcion, IntentoExamen, Certificado,
    CodigoB2B, PerfilUsuario, ProgresoLeccion, RespuestaIntento,
)
from .servicios import aprobo_el_examen, emitir_certificado, lecciones_del_curso, progreso_del_curso


# ==========================================
# 1. FLUJO B2B: CANJEAR CÓDIGO EMPRESARIAL
# ==========================================
@login_required
def canjear_codigo(request):
    if request.method == 'POST':
        codigo_ingresado = CodigoB2B.normalizar(request.POST.get('codigo'))
        
        try:
            codigo_obj = CodigoB2B.objects.get(codigo=codigo_ingresado, activo=True)
            
            # Validación A: Verificar si el usuario YA está inscripto en este curso
            ya_inscripto = Inscripcion.objects.filter(usuario=request.user, curso=codigo_obj.curso).exists()
            if ya_inscripto:
                messages.warning(request, f"Ya te encuentras inscripto en el curso '{codigo_obj.curso.titulo}'.")
                return redirect('mis_cursos')

            # Validación B: Verificar cupos disponibles
            if codigo_obj.usos_actuales < codigo_obj.usos_maximos:
                # 1. Crear la inscripción
                Inscripcion.objects.create(
                    usuario=request.user,
                    curso=codigo_obj.curso,
                    origen_inscripcion='codigo_b2b',
                    codigo_b2b=codigo_obj
                )
                
                # 2. Vincular empresa al perfil del usuario
                perfil, _ = PerfilUsuario.objects.get_or_create(user=request.user)
                perfil.empresa = codigo_obj.empresa
                perfil.save()

                # 3. Descontar cupo
                codigo_obj.usos_actuales += 1
                if codigo_obj.usos_actuales >= codigo_obj.usos_maximos:
                    codigo_obj.activo = False
                codigo_obj.save()

                messages.success(request, f"¡Inscripción exitosa al curso {codigo_obj.curso.titulo}!")
                return redirect('mis_cursos')
            else:
                messages.error(request, "Este código ya agotó el límite de licencias permitidas.")

        except CodigoB2B.DoesNotExist:
            messages.error(request, "El código ingresado es inválido o no existe.")

    return render(request, 'capacitaciones/canjear_codigo.html')


# ==========================================
# 2. VISTA DE MIS CURSOS (DASHBOARD ALUMNO)
# ==========================================
@login_required
def mis_cursos(request):
    inscripciones = list(
        Inscripcion.objects.filter(usuario=request.user).select_related('curso')
    )
    certificados = {c.curso_id: c for c in Certificado.objects.filter(usuario=request.user)}
    for inscripcion in inscripciones:
        # Datos extra para la plantilla: inscripcion.progreso e inscripcion.certificado
        inscripcion.progreso = progreso_del_curso(request.user, inscripcion.curso)
        inscripcion.certificado = certificados.get(inscripcion.curso_id)
    return render(request, 'capacitaciones/mis_cursos.html', {'inscripciones': inscripciones})


# ==========================================
# 3. FLUJO B2C: MERCADO PAGO
# ==========================================

# Catálogo público de cursos
def catalogo_cursos(request):
    cursos = Curso.objects.filter(activo=True, precio_b2c__gt=0)
    return render(request, 'capacitaciones/catalogo.html', {'cursos': cursos})


# Generación del Checkout Pro de Mercado Pago
@login_required
def iniciar_compra_b2c(request, curso_id):
    curso = get_object_or_404(Curso, id=curso_id, activo=True)
    sdk = mercadopago.SDK(settings.MERCADOPAGO_ACCESS_TOKEN)

    # Construir URLs dinámicas
    base_url = request.build_absolute_uri('/')[:-1] # Obtiene http://127.0.0.1:8000
    notification_url = request.build_absolute_uri('/webhook/mercadopago/')
    
    # Mercado Pago rechaza URLs de retorno o notificación no seguras en auto_return
    if "127.0.0.1" in notification_url or "localhost" in notification_url:
        notification_url = "https://webhook.site/test"

    preference_data = {
        "items": [
            {
                "id": str(curso.id),
                "title": curso.titulo,
                "quantity": 1,
                "currency_id": "ARS",
                "unit_price": float(curso.precio_b2c),
            }
        ],
        "payer": {
            "email": request.user.email or "test_user@test.com",
            "name": request.user.first_name or request.user.username,
        },
        "back_urls": {
            "success": f"{base_url}/pago-exitoso/",
            "failure": f"{base_url}/pago-fallido/",
            "pending": f"{base_url}/pago-fallido/",
        },
        # Comentamos auto_return en entorno local para evitar el rechazo con URLs HTTP
        # "auto_return": "approved",
        "notification_url": notification_url,
        "external_reference": f"{request.user.id}_{curso.id}"
    }

    preference_response = sdk.preference().create(preference_data)
    preference = preference_response.get("response", {})

    # Verificar si Mercado Pago devolvió init_point correctamente
    if "init_point" in preference:
        return redirect(preference["init_point"])
    else:
        # En caso de error de credenciales o formato, mostramos el detalle exacto en consola
        print("Error al crear preferencia MP:", preference)
        messages.error(request, f"Error de pasarela de pago: {preference.get('message', 'Credenciales o datos inválidos')}")
        return redirect('catalogo_cursos')

# Receptor Webhook
@csrf_exempt
def webhook_mercadopago(request):
    if request.method == 'POST':
        topic = request.GET.get('topic') or request.GET.get('type')
        payment_id = request.GET.get('id') or request.GET.get('data.id')

        if topic == 'payment' and payment_id:
            sdk = mercadopago.SDK(settings.MERCADOPAGO_ACCESS_TOKEN)
            payment_info = sdk.payment().get(payment_id)
            payment = payment_info["response"]

            if payment.get("status") == "approved":
                external_ref = payment.get("external_reference")
                if external_ref:
                    user_id, curso_id = external_ref.split("_")

                    usuario = User.objects.get(id=int(user_id))
                    curso = Curso.objects.get(id=int(curso_id))

                    Inscripcion.objects.get_or_create(
                        usuario=usuario,
                        curso=curso,
                        defaults={'origen_inscripcion': 'compra_b2c'}
                    )

        return HttpResponse(status=200)
    return HttpResponse(status=400)


# Pantallas de resultado de pago
@login_required
def pago_exitoso(request):
    return render(request, 'capacitaciones/pago_exitoso.html')

@login_required
def pago_fallido(request):
    return render(request, 'capacitaciones/pago_fallido.html')

def home(request):
    # Traemos hasta 3 cursos destacados para la portada
    cursos_destacados = Curso.objects.filter(activo=True, precio_b2c__gt=0)[:3]
    return render(request, 'capacitaciones/home.html', {'cursos': cursos_destacados})

def quien_soy(request):
    return render(request, 'capacitaciones/quien_soy.html')

def capacitaciones(request):
    # Obtenemos los cursos activos desde la base de datos
    cursos = Curso.objects.filter(activo=True)
    
    # Se los pasamos a la plantilla mediante el diccionario de contexto
    return render(request, 'capacitaciones/catalogo.html', {'cursos': cursos}) 

def contacto(request):
    return render(request, 'capacitaciones/contacto.html')


def detalle_curso(request, curso_id):
    curso = get_object_or_404(Curso, id=curso_id)
    return render(request, 'capacitaciones/detalle_curso.html', {'curso': curso})

def _inscripto(usuario, curso):
    return Inscripcion.objects.filter(usuario=usuario, curso=curso).exists()


def _quiere_json(request):
    """True si el pedido viene de JavaScript con Accept: application/json."""
    return 'application/json' in request.headers.get('Accept', '')


# ==========================================
# AULA VIRTUAL
# ==========================================
@login_required
def ver_curso(request, curso_id):
    curso = get_object_or_404(Curso, id=curso_id)

    if not _inscripto(request.user, curso):
        messages.error(request, "Debes estar inscripto para ver las clases.")
        return redirect('mis_cursos')

    lecciones = lecciones_del_curso(curso)
    progreso = progreso_del_curso(request.user, curso, lecciones)

    # La clase elegida con ?leccion=<id>; si no, la primera sin completar
    leccion_actual = None
    leccion_pedida = request.GET.get('leccion', '')
    if leccion_pedida.isdigit():
        leccion_actual = next((l for l in lecciones if l.id == int(leccion_pedida)), None)
    if leccion_actual is None:
        leccion_actual = next((l for l in lecciones if l.id not in progreso['ids_completadas']), None)
    if leccion_actual is None and lecciones:
        leccion_actual = lecciones[0]

    anterior = siguiente = None
    if leccion_actual is not None:
        posicion = lecciones.index(leccion_actual)
        anterior = lecciones[posicion - 1] if posicion > 0 else None
        siguiente = lecciones[posicion + 1] if posicion + 1 < len(lecciones) else None

    examen = Examen.objects.filter(curso=curso).first()
    examen_aprobado = examen is not None and aprobo_el_examen(request.user, examen)

    return render(request, 'capacitaciones/ver_curso.html', {
        'curso': curso,
        'lecciones': lecciones,
        # Se mantiene el nombre leccion_principal porque la plantilla actual lo usa
        'leccion_principal': leccion_actual,
        'leccion_anterior': anterior,
        'leccion_siguiente': siguiente,
        'lecciones_completadas': progreso['ids_completadas'],
        'progreso': progreso,
        'examen_habilitado': examen is not None and progreso['completo'] and not examen_aprobado,
        'examen_aprobado': examen_aprobado,
        'certificado': Certificado.objects.filter(usuario=request.user, curso=curso).first(),
    })


@login_required
@require_POST
def completar_leccion(request, curso_id, leccion_id):
    curso = get_object_or_404(Curso, id=curso_id)
    leccion = get_object_or_404(Leccion, id=leccion_id, curso=curso)

    if not _inscripto(request.user, curso):
        if _quiere_json(request):
            return JsonResponse({'error': 'No estás inscripto en este curso.'}, status=403)
        messages.error(request, "Debes estar inscripto para ver las clases.")
        return redirect('mis_cursos')

    ProgresoLeccion.objects.get_or_create(usuario=request.user, leccion=leccion)

    lecciones = lecciones_del_curso(curso)
    progreso = progreso_del_curso(request.user, curso, lecciones)
    examen = Examen.objects.filter(curso=curso).first()
    examen_habilitado = (
        examen is not None and progreso['completo'] and not aprobo_el_examen(request.user, examen)
    )

    if _quiere_json(request):
        return JsonResponse({
            'completadas': progreso['completadas'],
            'total': progreso['total'],
            'porcentaje': progreso['porcentaje'],
            'curso_completo': progreso['completo'],
            'examen_habilitado': examen_habilitado,
        })

    # Desde un formulario común: pasa a la clase siguiente, si hay
    posicion = lecciones.index(leccion)
    destino = lecciones[posicion + 1] if posicion + 1 < len(lecciones) else leccion
    return redirect(f"{reverse('ver_curso', args=[curso.id])}?leccion={destino.id}")


@login_required
def tomar_examen(request, curso_id):
    curso = get_object_or_404(Curso, id=curso_id)

    # 1. Validar inscripción
    if not _inscripto(request.user, curso):
        messages.error(request, "Debes estar inscripto para rendir la evaluación.")
        return redirect('mis_cursos')

    # 2. Obtener examen
    examen = Examen.objects.filter(curso=curso).first()
    if examen is None:
        messages.warning(request, "Este curso aún no tiene un examen habilitado.")
        return redirect('ver_curso', curso_id=curso.id)

    # 3. Una vez aprobado, no se vuelve a rendir
    if aprobo_el_examen(request.user, examen):
        messages.info(request, "Ya aprobaste esta evaluación. Tu certificado está en Mis cursos.")
        return redirect('mis_cursos')

    # 4. Hay que completar todas las clases. Se controla acá, no solo en la página.
    if not progreso_del_curso(request.user, curso)['completo']:
        messages.warning(request, "Completá todas las clases antes de rendir la evaluación.")
        return redirect('ver_curso', curso_id=curso.id)

    # 5. Sin preguntas no hay evaluación
    preguntas = Pregunta.objects.filter(curso=curso)
    total_preguntas = preguntas.count()
    if total_preguntas == 0:
        messages.error(request, "La evaluación todavía no tiene preguntas cargadas.")
        return redirect('ver_curso', curso_id=curso.id)

    # 6. Validar límite de intentos
    intentos_realizados = IntentoExamen.objects.filter(usuario=request.user, examen=examen).count()
    if intentos_realizados >= examen.limite_intentos:
        messages.error(request, f"Has alcanzado el límite máximo de {examen.limite_intentos} intentos para este examen.")
        return redirect('mis_cursos')

    # 7. Corregir y guardar las respuestas
    if request.method == 'POST':
        respuestas = []
        for pregunta in preguntas.prefetch_related('opciones'):
            opcion_id = request.POST.get(f'pregunta_{pregunta.id}', '')
            opcion = None
            if opcion_id.isdigit():
                # Solo cuenta si la opción es de esta pregunta
                opcion = next((o for o in pregunta.opciones.all() if o.id == int(opcion_id)), None)
            respuestas.append((pregunta, opcion, bool(opcion and opcion.es_correcta)))

        respuestas_correctas = sum(1 for _, _, correcta in respuestas if correcta)
        nota_obtenida = respuestas_correctas * 100 // total_preguntas
        aprobado = nota_obtenida >= examen.nota_minima_aprobacion

        with transaction.atomic():
            intento = IntentoExamen.objects.create(
                usuario=request.user,
                examen=examen,
                nota_obtenida=nota_obtenida,
                aprobado=aprobado,
            )
            RespuestaIntento.objects.bulk_create([
                RespuestaIntento(intento=intento, pregunta=pregunta, opcion=opcion, correcta=correcta)
                for pregunta, opcion, correcta in respuestas
            ])

        certificado = emitir_certificado(request.user, curso, nota_obtenida) if aprobado else None

        return render(request, 'capacitaciones/resultado_examen.html', {
            'curso': curso,
            'examen': examen,
            'nota_obtenida': nota_obtenida,
            'aprobado': aprobado,
            'correctas': respuestas_correctas,
            'total': total_preguntas,
            'intentos_restantes': examen.limite_intentos - (intentos_realizados + 1),
            'certificado': certificado,
        })

    # Preguntas y opciones en un orden distinto en cada intento
    preguntas_mezcladas = preguntas.order_by('?').prefetch_related(
        Prefetch('opciones', queryset=Opcion.objects.order_by('?'))
    )
    return render(request, 'capacitaciones/examen.html', {
        'curso': curso,
        'examen': examen,
        'preguntas': preguntas_mezcladas,
        'intentos_restantes': examen.limite_intentos - intentos_realizados,
    })


# ==========================================
# CERTIFICADOS
# ==========================================
@login_required
def descargar_certificado(request, codigo):
    certificado = get_object_or_404(
        Certificado, codigo_validacion=Certificado.normalizar_codigo(codigo)
    )
    # Solo lo descarga su dueño o el staff. Para el resto, es como si no existiera.
    if certificado.usuario_id != request.user.id and not request.user.is_staff:
        raise Http404

    url_validacion = request.build_absolute_uri(
        reverse('validar_certificado', args=[certificado.codigo_validacion])
    )
    respuesta = HttpResponse(generar_pdf(certificado, url_validacion), content_type='application/pdf')
    respuesta['Content-Disposition'] = f'attachment; filename="{nombre_de_archivo(certificado)}"'
    return respuesta


def validar_certificado(request, codigo):
    """Página pública: cualquiera puede comprobar si un certificado es auténtico."""
    codigo = Certificado.normalizar_codigo(codigo)
    certificado = Certificado.objects.filter(codigo_validacion=codigo).first()
    return render(request, 'capacitaciones/validar_certificado.html', {
        'codigo': codigo,
        'certificado': certificado,
        'buscado': True,
    }, status=200 if certificado else 404)


def buscar_certificado(request):
    """Formulario para escribir un código a mano."""
    codigo = Certificado.normalizar_codigo(request.GET.get('codigo'))
    if codigo:
        return redirect('validar_certificado', codigo=codigo)
    return render(request, 'capacitaciones/validar_certificado.html', {
        'codigo': '',
        'certificado': None,
        'buscado': False,
    })
