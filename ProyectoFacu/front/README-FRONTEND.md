# Maria - Frontend

Guía del frontend de la plataforma de cursos asincrónicos **Maria** (proyecto Django, carpeta `ProyectoFacu`). Este documento describe qué parte le toca al frontend, cómo se trabaja con el backend y cuál es el estado de las pantallas.

> Para instalar y levantar el proyecto completo, ver el `README.md` principal.

## Alcance

El frontend se renderiza desde Django (templates + htmx), no es un proyecto aparte. El trabajo se reparte por archivos dentro del mismo repositorio.

| Frontend | Backend |
|---|---|
| `capacitaciones/templates/` (incluido `templates/account/` de allauth) | `models.py`, `views.py`, `urls.py`, `admin.py` |
| `capacitaciones/static/` (CSS, JS, Chart.js) | `settings.py`, migraciones |
| Atributos `hx-*` y scripts de los gráficos | Pagos, exámenes, códigos B2B, señales |

## Stack del frontend

| Herramienta | Para qué se usa |
|---|---|
| Plantillas de Django | Estructura de las páginas, herencia desde `base.html` |
| Bootstrap 5.3.2 (CDN) | Estilos y componentes |
| django-allauth | Login, registro, confirmación de email y recuperación de contraseña |
| django-unfold | Estilo del panel de administración |
| django-htmx | Interacciones sin recargar la página |
| Chart.js | Gráficos (dashboard del admin y estadísticas) |

> Estado: Bootstrap ya está en uso. Allauth, Unfold, htmx y Chart.js están **planificados**; su configuración en `settings.py` y `urls.py` la hace backend (ver "Dependencias con backend").

## Estructura de plantillas

```
capacitaciones/templates/capacitaciones/
├── base.html              # Navbar, footer y {% block content %}
├── pago_exitoso.html
├── pago_fallido.html
├── pago_pendiente.html    # Nuevo, falta vista y URL (backend)
├── mis_cursos.html
├── canjear_codigo.html
├── contacto.html
├── quien_soy.html
└── ...
```

### Cómo se escribe una página

Cada página extiende `base.html` y pone su contenido en el bloque `content`. No se copia el navbar ni el footer.

```django-html
{% extends 'capacitaciones/base.html' %}

{% block content %}
  <!-- contenido de la página -->
{% endblock %}
```

### Título de la pestaña

`base.html` debe tener un título por bloque, y la etiqueta de cierre completa:

```django-html
<title>{% block title %}Maria{% endblock %}</title>
```

Y cada página puede definir el suyo:

```django-html
{% block title %}Pago recibido - Maria{% endblock %}
```

## Pantallas de pago (P0)

Son las pantallas a las que Mercado Pago devuelve al usuario **después de pagar**. No aparecen al tocar "Comprar", sino al volver del checkout.

| Estado | URL | Plantilla | Mensaje |
|---|---|---|---|
| Aprobado | `/pago-exitoso/` | `pago_exitoso.html` | Pago recibido, inscripción en confirmación |
| Rechazado | `/pago-fallido/` | `pago_fallido.html` | No se pudo procesar el pago |
| Pendiente | `/pago-pendiente/` | `pago_pendiente.html` | Pago en espera de acreditación |

### Reglas de contenido

- **No afirmar que la inscripción está activa hasta confirmarla.** La pantalla de éxito muestra el mensaje neutro ("estamos confirmando tu inscripción") y solo dice "Tu inscripción ya está activa" si la vista pasa `inscripcion_activa = True`.
- No prometer cosas que dependan del estado real del pago en Mercado Pago (por ejemplo, "no se realizó ningún cobro").
- Las tres pantallas llevan enlaces a **Mis Cursos** y al **catálogo**.

### Checklist

- [x] Maquetar éxito, fallo y pendiente sobre `base.html`
- [x] No afirmar que la inscripción está activa hasta confirmarla
- [x] Agregar enlaces a Mis Cursos y al catálogo
- [ ] Backend: crear la vista y la URL de `pago_pendiente`
- [ ] Backend: que la URL de retorno `pending` apunte a `/pago-pendiente/` (hoy va a `/pago-fallido/`)
- [ ] Backend (opcional): pasar `inscripcion_activa` desde `pago_exitoso`

### Cómo probarlas sin pagar

Con el servidor corriendo y logueado, entrar directo a:

- http://127.0.0.1:8000/pago-exitoso/
- http://127.0.0.1:8000/pago-fallido/
- http://127.0.0.1:8000/pago-pendiente/ (cuando exista la URL)

## Contrato con el backend

Antes de armar una pantalla, el backend confirma qué variables llegan a la plantilla y qué URLs existen. Este es el estado actual; completar a medida que se acuerda.

| Pantalla | Variables de contexto | Notas |
|---|---|---|
| `pago_exitoso.html` | `inscripcion_activa` (opcional, booleano) | Sin la variable muestra el mensaje neutro |
| `pago_fallido.html` | ninguna | |
| `pago_pendiente.html` | ninguna | |
| `mis_cursos.html` | `inscripciones` | A confirmar |
| Resto de pantallas | A completar | |

Nombres de URL usados en las plantillas (`{% url '...' %}`): `home`, `quien_soy`, `capacitaciones`, `contacto`, `mis_cursos`, `login`, `logout`, `admin:index`, `catalogo_cursos`. Verificar con backend que todos existan en `urls.py`.

### Fragmentos para htmx

Cada parte que se recarga sola es una plantilla chica con prefijo `_` (por ejemplo `_lista_cursos.html`). Frontend hace la plantilla y backend hace la vista que la devuelve cuando `request.htmx` es verdadero.

Buenos candidatos: filtro o búsqueda del catálogo, canje de código sin recargar, lista de Mis Cursos.

### Gráficos (Chart.js)

- Los datos los entrega la vista y se leen en la plantilla con `json_script`.
- Hay que acordar con backend el formato exacto (etiquetas y valores).
- Si un gráfico vive dentro de contenido que carga htmx, inicializarlo en el evento `htmx:afterSwap`.

## Problemas conocidos para corregir

- [ ] **Íconos Font Awesome no se ven:** las plantillas usan clases `fa-solid ...` pero `base.html` no carga la librería. Agregar el `<link>` en el `<head>`. Hasta entonces, las pantallas de pago usan símbolos de texto.
- [ ] **HTML duplicado:** `mis_cursos.html` y `canjear_codigo.html` traen su propio `<html>`, `<head>` y `<body>` dentro del bloque. Dejar solo el contenido.
- [ ] **Botones duplicados** en `mis_cursos.html`: "Ir a la Clase" e "Ingresar al Curso" hacen lo mismo y el segundo no hace nada.
- [ ] **Contenido de relleno:** `contacto.html` dice "Próximamente" y `quien_soy.html` tiene `[Tu Nombre]` sin completar.
- [ ] **Login:** el campo dice "Usuario (Email)" pero se loguea con el nombre de usuario.
- [ ] **"¿Olvidaste tu contraseña?"** apunta a `#`. Lo resuelve allauth.

## Flujo de trabajo con Git

- Frontend trabaja en la rama `frontend`; backend en `backend`. `main` es la versión que funciona y se actualiza por pull request revisado por el otro.
- Al empezar el día: `git pull origin main`.
- Si el pull se frena por cambios locales: guardar con un commit, o descartar con `git restore .` si no importan.
- El archivo `.env` no se sube. Cada uno crea el suyo (ver `README.md` principal).

## Orden de trabajo sugerido

1. Backend: configurar allauth, Unfold y django-htmx en `settings.py` y `urls.py`, crear `static/` y corregir los imports faltantes en `views.py` (`CodigoB2B` y `PerfilUsuario`).
2. Backend: cargar datos de prueba, para que frontend vea las pantallas con contenido.
3. Frontend: pantallas de pago (en curso).
4. Frontend: plantillas de allauth (login, registro, recuperación).
5. Frontend: limpieza de `mis_cursos.html` y `canjear_codigo.html`, y Font Awesome.
6. Frontend: htmx en catálogo y canje de códigos.
7. Frontend: dashboard con Chart.js en el panel de Unfold.
