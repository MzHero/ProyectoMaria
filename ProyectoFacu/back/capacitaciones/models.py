import re
import secrets

from django.contrib.auth.models import User
from django.db import models

class Empresa(models.Model):
    nombre = models.CharField(max_length=150)
    cuit_tax_id = models.CharField(max_length=50, unique=True, null=True, blank=True)
    contacto_email = models.EmailField(null=True, blank=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nombre

class PerfilUsuario(models.Model):
    ROLES = (
        ('super_admin', 'Super Admin'),
        ('empresa_admin', 'Admin Empresa'),
        ('alumno', 'Alumno'),
    )
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    rol = models.CharField(max_length=20, choices=ROLES, default='alumno')
    empresa = models.ForeignKey(Empresa, on_delete=models.SET_NULL, null=True, blank=True, related_name='empleados')
    # Se pide al registrarse; puede faltar en usuarios creados desde el admin
    dni = models.CharField('DNI', max_length=8, blank=True, help_text='Solo números, sin puntos.')
    telefono = models.CharField('Teléfono', max_length=30, blank=True)

    def __str__(self):
        return f"{self.user.username} ({self.rol})"

class Curso(models.Model):
    titulo = models.CharField(max_length=200)
    descripcion = models.TextField()
    precio_b2c = models.DecimalField(max_digits=10, decimal_places=2, default=0.0)
    imagen_url = models.URLField(blank=True, null=True, help_text="URL de la imagen del curso")
    activo = models.BooleanField(default=True)
    creado_en = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.titulo

class Leccion(models.Model):
    curso = models.ForeignKey(Curso, on_delete=models.CASCADE, related_name='lecciones')
    titulo = models.CharField(max_length=200)
    contenido_html = models.TextField(blank=True)
    url_video = models.URLField(blank=True, null=True)
    orden = models.PositiveIntegerField(default=1)

    def __str__(self):
        return f"{self.curso.titulo} - {self.titulo}"

    @property
    def youtube_id(self):
        """Extrae la ID del video de YouTube a partir de la URL"""
        if not self.url_video:
            return None
        pattern = r'(?:v=|\/)([0-9A-Za-z_-]{11}).*'
        match = re.search(pattern, self.url_video)
        return match.group(1) if match else None


class ProgresoLeccion(models.Model):
    """Una clase que el alumno completó. El examen se habilita cuando completó todas."""
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='progresos')
    leccion = models.ForeignKey(Leccion, on_delete=models.CASCADE, related_name='progresos')
    completada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Lección completada'
        verbose_name_plural = 'Lecciones completadas'
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'leccion'], name='progreso_unico_por_leccion'),
        ]

    def __str__(self):
        return f"{self.usuario} - {self.leccion}"

class Examen(models.Model):
    curso = models.OneToOneField(Curso, on_delete=models.CASCADE, related_name='examen')
    nota_minima_aprobacion = models.PositiveIntegerField(default=70)
    limite_intentos = models.PositiveIntegerField(default=3)

    def __str__(self):
        return f"Examen de {self.curso.titulo}"

class Pregunta(models.Model):
    curso = models.ForeignKey(Curso, on_delete=models.CASCADE, related_name='preguntas')
    texto = models.TextField("Texto de la pregunta")

    def __str__(self):
        return f"{self.curso.titulo} - {self.texto[:50]}"

    class Meta:
        verbose_name = "Pregunta"
        verbose_name_plural = "Preguntas"

class Opcion(models.Model):
    pregunta = models.ForeignKey(Pregunta, on_delete=models.CASCADE, related_name='opciones')
    texto = models.CharField("Texto de la opción", max_length=255)
    es_correcta = models.BooleanField("¿Es la opción correcta?", default=False)

    def __str__(self):
        return self.texto

    class Meta:
        verbose_name = "Opción"
        verbose_name_plural = "Opciones"

class ResultadoExamen(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE)
    curso = models.ForeignKey(Curso, on_delete=models.CASCADE)
    puntaje = models.FloatField("Porcentaje obtenido (0-100)")
    aprobado = models.BooleanField("¿Aprobó?", default=False)
    fecha = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        estado = "Aprobado" if self.aprobado else "Reprobado"
        return f"{self.usuario.username} - {self.curso.titulo}: {self.puntaje}% ({estado})"

class CodigoB2B(models.Model):
    codigo = models.CharField(max_length=50, unique=True)
    empresa = models.ForeignKey(Empresa, on_delete=models.CASCADE, related_name='codigos')
    curso = models.ForeignKey(Curso, on_delete=models.CASCADE)
    usos_maximos = models.PositiveIntegerField()
    usos_actuales = models.PositiveIntegerField(default=0)
    activo = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.codigo} - {self.empresa.nombre}"

    @staticmethod
    def normalizar(codigo):
        """Los códigos se guardan y se buscan sin espacios y en mayúscula."""
        return (codigo or '').strip().upper()

    def clean(self):
        # Se normaliza antes de validar que sea único, para que el admin
        # avise si ya existe el mismo código escrito en minúscula.
        self.codigo = self.normalizar(self.codigo)

    def save(self, *args, **kwargs):
        self.codigo = self.normalizar(self.codigo)
        super().save(*args, **kwargs)

class Inscripcion(models.Model):
    ORIGENES = (
        ('compra_b2c', 'Compra B2C'),
        ('codigo_b2b', 'Código B2B'),
        ('manual_admin', 'Manual Admin'),
    )
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='inscripciones')
    curso = models.ForeignKey(Curso, on_delete=models.CASCADE)
    origen_inscripcion = models.CharField(max_length=20, choices=ORIGENES)
    codigo_b2b = models.ForeignKey(CodigoB2B, on_delete=models.SET_NULL, null=True, blank=True)
    fecha_inscripcion = models.DateTimeField(auto_now_add=True)

class IntentoExamen(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='intentos')
    examen = models.ForeignKey(Examen, on_delete=models.CASCADE)
    nota_obtenida = models.PositiveIntegerField()
    aprobado = models.BooleanField()
    fecha_intento = models.DateTimeField(auto_now_add=True)


class RespuestaIntento(models.Model):
    """La opción que eligió el alumno en cada pregunta de un intento."""
    intento = models.ForeignKey(IntentoExamen, on_delete=models.CASCADE, related_name='respuestas')
    pregunta = models.ForeignKey(Pregunta, on_delete=models.CASCADE)
    # Vacía si no respondió esa pregunta
    opcion = models.ForeignKey(Opcion, on_delete=models.SET_NULL, null=True, blank=True)
    correcta = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'Respuesta'
        verbose_name_plural = 'Respuestas'
        constraints = [
            models.UniqueConstraint(fields=['intento', 'pregunta'], name='respuesta_unica_por_pregunta'),
        ]


class Certificado(models.Model):
    # Sin letras ni números que se confundan entre sí (O y 0, I y 1)
    ALFABETO_CODIGO = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
    LARGO_CODIGO = 10

    codigo_validacion = models.CharField(max_length=100, unique=True)
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='certificados')
    curso = models.ForeignKey(Curso, on_delete=models.CASCADE)
    fecha_emision = models.DateTimeField(auto_now_add=True)
    # Datos tal como estaban al emitirlo: si después cambian el nombre del
    # alumno o del curso, el certificado no cambia.
    nombre_completo = models.CharField(max_length=300, blank=True)
    dni = models.CharField('DNI', max_length=8, blank=True)
    curso_titulo = models.CharField(max_length=200, blank=True)
    nota = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['usuario', 'curso'], name='un_certificado_por_curso'),
        ]

    def __str__(self):
        return f"{self.codigo_validacion} - {self.nombre_completo} - {self.curso_titulo}"

    @classmethod
    def normalizar_codigo(cls, codigo):
        """Mayúsculas y solo letras y números: acepta el código copiado con espacios o guiones."""
        return re.sub(r'[^A-Z0-9]', '', (codigo or '').upper())

    @classmethod
    def generar_codigo(cls):
        while True:
            codigo = ''.join(secrets.choice(cls.ALFABETO_CODIGO) for _ in range(cls.LARGO_CODIGO))
            if not cls.objects.filter(codigo_validacion=codigo).exists():
                return codigo

    @property
    def dni_parcial(self):
        """DNI con los primeros números ocultos, para mostrar en público."""
        if not self.dni:
            return ''
        return '*' * (len(self.dni) - 3) + self.dni[-3:]