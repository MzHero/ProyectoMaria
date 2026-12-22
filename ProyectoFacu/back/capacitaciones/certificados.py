"""Genera el PDF del certificado.

Diseño provisorio: falta definir logo, firma y texto final (ver tarjeta de
negocio en el tablero). Todo el diseño está en generar_pdf().
"""
import io
import unicodedata

import segno
from django.utils import timezone
from fpdf import FPDF

MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
         'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']

ROJO = (220, 53, 69)       # El mismo rojo de la marca en el sitio
TINTA = (33, 37, 41)
GRIS = (108, 117, 125)

REEMPLAZOS = {'“': '"', '”': '"', '‘': "'", '’': "'", '–': '-', '—': '-', '…': '...'}


def texto_pdf(texto):
    """Adapta el texto a las fuentes del PDF, que solo cubren español y otros idiomas de Europa occidental.

    Las letras con signos de otros idiomas pierden el signo (ł → l) y lo que no
    tenga equivalente se reemplaza por '?', en vez de hacer fallar el PDF.
    """
    resultado = []
    for caracter in texto or '':
        caracter = REEMPLAZOS.get(caracter, caracter)
        try:
            caracter.encode('latin-1')
            resultado.append(caracter)
            continue
        except UnicodeEncodeError:
            pass
        base = ''.join(c for c in unicodedata.normalize('NFKD', caracter) if not unicodedata.combining(c))
        try:
            base.encode('latin-1')
            resultado.append(base)
        except UnicodeEncodeError:
            resultado.append('?')
    return ''.join(resultado)


def fecha_larga(fecha):
    fecha = timezone.localtime(fecha)
    return f'{fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}'


def dni_con_puntos(dni):
    return f'{int(dni):,}'.replace(',', '.') if dni and dni.isdigit() else dni


def nombre_de_archivo(certificado):
    base = unicodedata.normalize('NFKD', certificado.curso_titulo).encode('ascii', 'ignore').decode()
    base = ''.join(c if c.isalnum() else '-' for c in base.lower()).strip('-')
    while '--' in base:
        base = base.replace('--', '-')
    return f'certificado-{base or "curso"}.pdf'


def generar_pdf(certificado, url_validacion):
    """Devuelve el PDF del certificado en bytes."""
    pdf = FPDF(orientation='L', unit='mm', format='A4')
    pdf.set_auto_page_break(False)
    pdf.set_title(texto_pdf(f'Certificado - {certificado.curso_titulo}'))
    pdf.set_author('Academia S&H')
    pdf.add_page()
    ancho = pdf.w

    # Marco
    pdf.set_draw_color(*ROJO)
    pdf.set_line_width(1.2)
    pdf.rect(10, 10, ancho - 20, pdf.h - 20)
    pdf.set_line_width(0.3)
    pdf.rect(14, 14, ancho - 28, pdf.h - 28)

    def centrado(y, texto, tamano, estilo='', color=TINTA):
        pdf.set_xy(20, y)
        pdf.set_font('helvetica', estilo, tamano)
        pdf.set_text_color(*color)
        pdf.cell(ancho - 40, tamano * 0.5, texto_pdf(texto), align='C')

    centrado(26, 'ACADEMIA S&H', 14, 'B', ROJO)
    centrado(42, 'CERTIFICADO DE APROBACIÓN', 30, 'B')
    centrado(66, 'Se certifica que', 14, color=GRIS)

    # El nombre se achica si es muy largo
    nombre = texto_pdf(certificado.nombre_completo)
    tamano = 28
    pdf.set_font('helvetica', 'B', tamano)
    while pdf.get_string_width(nombre) > ancho - 60 and tamano > 14:
        tamano -= 1
        pdf.set_font('helvetica', 'B', tamano)
    centrado(78, certificado.nombre_completo, tamano, 'B')

    y = 94
    if certificado.dni:
        centrado(y, f'DNI {dni_con_puntos(certificado.dni)}', 13, color=GRIS)
        y += 10
    centrado(y, 'aprobó la capacitación', 14, color=GRIS)

    # El título del curso usa hasta dos líneas; si es más largo, la letra se achica
    titulo = texto_pdf(certificado.curso_titulo)
    tamano = 20
    pdf.set_font('helvetica', 'B', tamano)
    while pdf.get_string_width(titulo) > 1.8 * (ancho - 80) and tamano > 12:
        tamano -= 1
        pdf.set_font('helvetica', 'B', tamano)
    pdf.set_xy(40, y + 9)
    pdf.set_text_color(*TINTA)
    pdf.multi_cell(ancho - 80, tamano * 0.45, titulo, align='C')
    if certificado.nota is not None:
        centrado(pdf.get_y() + 3, f'con una calificación de {certificado.nota} %', 13, color=GRIS)

    # Firma provisoria
    pdf.set_draw_color(*TINTA)
    pdf.line(ancho / 2 - 35, 172, ancho / 2 + 35, 172)
    centrado(175, 'Academia S&H', 11, color=GRIS)

    # Datos de validación
    pdf.set_text_color(*GRIS)
    pdf.set_font('helvetica', '', 10)
    pdf.set_xy(24, 166)
    pdf.cell(0, 5, texto_pdf(f'Fecha de emisión: {fecha_larga(certificado.fecha_emision)}'))
    pdf.set_xy(24, 172)
    pdf.cell(0, 5, texto_pdf(f'Código de validación: {certificado.codigo_validacion}'))
    pdf.set_font('helvetica', '', 8)
    pdf.set_xy(24, 178)
    pdf.cell(0, 5, texto_pdf(f'Verificalo en {url_validacion}'))

    qr = io.BytesIO()
    segno.make(url_validacion, error='m').save(qr, kind='png', scale=10, border=1)
    qr.seek(0)
    pdf.image(qr, x=ancho - 52, y=150, w=32)

    return bytes(pdf.output())
