from django.contrib import admin
from .models import (
    Empresa, PerfilUsuario, Curso, Leccion, 
    Examen, Pregunta, Opcion, 
    CodigoB2B, Inscripcion, IntentoExamen, Certificado,
    ProgresoLeccion, RespuestaIntento,
)

class LeccionInline(admin.TabularInline):
    model = Leccion
    extra = 1

class OpcionInline(admin.TabularInline):
    model = Opcion
    extra = 4

@admin.register(Pregunta)
class PreguntaAdmin(admin.ModelAdmin):
    inlines = [OpcionInline]
    list_display = ('texto', 'curso')
    list_filter = ('curso',)
    search_fields = ('texto',)

@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    list_display = ('titulo', 'precio_b2c', 'activo', 'creado_en')
    list_filter = ('activo',)
    search_fields = ('titulo',)
    inlines = [LeccionInline]

@admin.register(CodigoB2B)
class CodigoB2BAdmin(admin.ModelAdmin):
    list_display = ('codigo', 'empresa', 'curso', 'usos_actuales', 'usos_maximos', 'activo')
    list_filter = ('empresa', 'curso', 'activo')
    search_fields = ('codigo', 'empresa__nombre')

class RespuestaIntentoInline(admin.TabularInline):
    model = RespuestaIntento
    extra = 0
    can_delete = False
    readonly_fields = ('pregunta', 'opcion', 'correcta')

    def has_add_permission(self, request, obj=None):
        return False

@admin.register(IntentoExamen)
class IntentoExamenAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'examen', 'nota_obtenida', 'aprobado', 'fecha_intento')
    list_filter = ('aprobado',)
    inlines = [RespuestaIntentoInline]

@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ('user', 'nombre', 'dni', 'rol', 'empresa')
    list_filter = ('rol', 'empresa')
    search_fields = ('user__email', 'user__first_name', 'user__last_name', 'dni')

    @admin.display(description='Nombre')
    def nombre(self, perfil):
        return perfil.user.get_full_name()

@admin.register(Certificado)
class CertificadoAdmin(admin.ModelAdmin):
    list_display = ('codigo_validacion', 'nombre_completo', 'curso_titulo', 'nota', 'fecha_emision')
    search_fields = ('codigo_validacion', 'nombre_completo', 'dni', 'curso_titulo')
    # Los datos del certificado no se editan: son los que figuran en el PDF emitido
    readonly_fields = ('codigo_validacion', 'usuario', 'curso', 'fecha_emision',
                       'nombre_completo', 'dni', 'curso_titulo', 'nota')

@admin.register(ProgresoLeccion)
class ProgresoLeccionAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'leccion', 'completada_en')
    list_filter = ('leccion__curso',)
    search_fields = ('usuario__email',)

admin.site.register(Empresa)
admin.site.register(Examen)
admin.site.register(Leccion)
admin.site.register(Inscripcion)
