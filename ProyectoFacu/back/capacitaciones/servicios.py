"""Reglas del aula: avance del alumno, aprobación y certificados."""
from django.db import IntegrityError, transaction

from .models import Certificado, IntentoExamen, PerfilUsuario, ProgresoLeccion


def lecciones_del_curso(curso):
    return list(curso.lecciones.order_by('orden', 'id'))


def progreso_del_curso(usuario, curso, lecciones=None):
    """Cuántas clases del curso completó el alumno.

    Devuelve un dict con total, completadas (cantidad), ids_completadas (set),
    porcentaje (0 a 100) y completo (True si completó todas o el curso no
    tiene clases).
    """
    if lecciones is None:
        lecciones = lecciones_del_curso(curso)
    ids_curso = {leccion.id for leccion in lecciones}
    ids_completadas = set(
        ProgresoLeccion.objects
        .filter(usuario=usuario, leccion_id__in=ids_curso)
        .values_list('leccion_id', flat=True)
    )
    total = len(ids_curso)
    completadas = len(ids_completadas)
    return {
        'total': total,
        'completadas': completadas,
        'ids_completadas': ids_completadas,
        'porcentaje': round(completadas * 100 / total) if total else 100,
        'completo': completadas == total,
    }


def aprobo_el_examen(usuario, examen):
    return IntentoExamen.objects.filter(usuario=usuario, examen=examen, aprobado=True).exists()


def emitir_certificado(usuario, curso, nota):
    """Crea el certificado del curso, si el alumno todavía no tiene uno.

    Guarda nombre, DNI, curso y nota tal como están hoy: el certificado no
    cambia aunque después se modifiquen esos datos.
    """
    existente = Certificado.objects.filter(usuario=usuario, curso=curso).first()
    if existente:
        return existente

    perfil = PerfilUsuario.objects.filter(user=usuario).first()
    try:
        with transaction.atomic():
            return Certificado.objects.create(
                usuario=usuario,
                curso=curso,
                codigo_validacion=Certificado.generar_codigo(),
                nombre_completo=usuario.get_full_name() or usuario.email,
                dni=perfil.dni if perfil else '',
                curso_titulo=curso.titulo,
                nota=nota,
            )
    except IntegrityError:
        # Otro pedido simultáneo ya lo emitió
        return Certificado.objects.get(usuario=usuario, curso=curso)
