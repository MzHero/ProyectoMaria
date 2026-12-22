# Backend: lo que el front necesita saber

Este documento explica qué expone el backend a las plantillas de `front/`: URLs, variables, formularios y mensajes.

Se actualiza en el mismo cambio que modifica algo de esto. Si una variable o URL no figura acá, preguntá antes de usarla.

**Última actualización:** 22/12/2026

## Pendiente para el front

**Avisar que se terminó una clase.** Desde el 22/12/2026, el servidor solo habilita el examen si el alumno completó todas las clases. La plantilla `ver_curso.html` hoy no le avisa al servidor cuando termina el video, así que **nadie puede rendir hasta que se agregue esto**. Ver [Avance de las clases](#avance-de-las-clases).

## Cómo levantar el proyecto

```bash
cd back
copy .env.example .env            # solo la primera vez (en Mac o Linux: cp)
pip install -r requirements.txt   # la primera vez, y cada vez que cambie requirements.txt
python manage.py migrate          # la primera vez, y cada vez que haya migraciones nuevas
python manage.py runserver
```

- **Configuración local:** `back/.env` no se sube a Git; cada uno tiene el suyo. Copiado del ejemplo ya funciona, sin completar nada.
- **Mails en desarrollo:** no se envían, se muestran en la terminal donde corre `runserver`. Para confirmar una cuenta de prueba, copiá de ahí el enlace del mail y abrilo en el navegador.
- **Plantillas:** `front/templates/capacitaciones/`.
- **CSS, JS e imágenes:** van en `front/static/` y se cargan con `{% load static %}` y `{% static 'css/estilos.css' %}`.

## Disponible en todas las plantillas

| Variable | Qué es |
|---|---|
| `user` | Usuario actual. Usá `user.is_authenticated`, `user.email` y `user.is_superuser`. |
| `user.perfil` | Datos extra: `dni`, `telefono`, `rol` y `empresa`. Lo tiene todo usuario creado desde el 22/12/2026; los anteriores pueden no tenerlo. |
| `messages` | Avisos para mostrar al usuario después de una acción. Ver [Mensajes](#mensajes). |
| `request` | Por ejemplo, `request.resolver_match.url_name` sirve para marcar el menú activo. |

`user.username` todavía existe, pero ya no lo elige la persona: se genera a partir del email. Para mostrar quién está conectado, usá `user.email`.

## Pantallas

Usá siempre el **nombre** de la URL, por ejemplo `{% url 'mis_cursos' %}` o `{% url 'ver_curso' curso.id %}`, nunca la ruta escrita a mano.

«Login» indica que si no hay sesión iniciada, redirige al login.

### Públicas

| Nombre | Ruta | Plantilla | Variables |
|---|---|---|---|
| `home` | `/` | `home.html` | `cursos`: hasta 3 cursos activos con precio |
| `quien_soy` | `/quien-soy/` | `quien_soy.html` | — |
| `capacitaciones` | `/capacitaciones/` | `catalogo.html` | `cursos`: todos los cursos activos, también los gratuitos |
| `catalogo_cursos` | `/cursos/` | `catalogo.html` | `cursos`: cursos activos con precio |
| `detalle_curso` | `/curso/<id>/` | `detalle_curso.html` | `curso` |
| `contacto` | `/contacto/` | `contacto.html` | — (todavía no hay formulario en el back) |

### Cuenta

Las pantallas de cuenta las genera **django-allauth** bajo `/cuenta/`. Ver [Cómo diseñar las pantallas de cuenta](#cómo-diseñar-las-pantallas-de-cuenta).

| Nombre | Ruta | Plantilla | Formulario (POST) |
|---|---|---|---|
| `account_login` | `/cuenta/login/` | `account/login.html` | `login` (el email), `password` y `remember` (casilla «Recordarme») |
| `account_signup` | `/cuenta/signup/` | `account/signup.html` | `email`, `password1`, `password2` (repetir la contraseña), `first_name` (nombre), `last_name` (apellido) y `dni`. Todos obligatorios. El DNI acepta puntos y espacios, y tiene que tener 7 u 8 números |
| `account_email_verification_sent` | `/cuenta/confirm-email/` | `account/verification_sent.html` | — Se muestra después de registrarse o al intentar entrar sin haber confirmado el email |
| `account_confirm_email` | `/cuenta/confirm-email/<clave>/` | `account/email_confirm.html` | Botón de confirmar. Es el enlace que llega por mail |
| `account_reset_password` | `/cuenta/password/reset/` | `account/password_reset.html` | `email` |
| `account_reset_password_done` | `/cuenta/password/reset/done/` | `account/password_reset_done.html` | — |
| `account_reset_password_from_key` | llega por mail | `account/password_reset_from_key.html` | `password1` y `password2` |
| `account_reset_password_from_key_done` | `/cuenta/password/reset/key/done/` | `account/password_reset_from_key_done.html` | — |
| `account_change_password` | `/cuenta/password/change/` | `account/password_change.html` | `oldpassword`, `password1` y `password2`. Login |
| `logout` | `/logout/` | — | **Solo por POST**, con `{% csrf_token %}`; un enlace común no funciona. Vuelve a `home` |

Las contraseñas tienen que cumplir las reglas de Django: al menos 8 caracteres, no ser solo números, no ser comunes ni parecidas al email. Si no las cumplen, el formulario vuelve con los errores en `form.errors`.

**Nombres viejos:** `{% url 'login' %}` y `{% url 'registro' %}` siguen funcionando, pero redirigen a `account_login` y `account_signup`. Conviene cambiarlos por los nombres nuevos.

**Plantillas que ya no se usan:** `capacitaciones/login.html` y `capacitaciones/registro.html`. Se pueden borrar cuando estén listas las de `account/`.

### Alumno (login)

| Nombre | Ruta | Plantilla | Variables y formulario |
|---|---|---|---|
| `mis_cursos` | `/mis-cursos/` | `mis_cursos.html` | `inscripciones`: lista de inscripciones del usuario. Cada una trae `inscripcion.progreso` (ver [Progreso](#progreso)) e `inscripcion.certificado` (o vacío si todavía no aprobó) |
| `canjear_codigo` | `/canjear/` | `canjear_codigo.html` | Envía `codigo` por POST. Acepta minúsculas y espacios. Si sale bien, redirige a `mis_cursos`. |
| `ver_curso` | `/curso/<id>/aula/` | `ver_curso.html` | Ver [Aula](#aula). Si no está inscripto, redirige a `mis_cursos`. |
| `completar_leccion` | `/curso/<id>/leccion/<id>/completar/` | — | **Solo POST.** Marca la clase como vista. Ver [Avance de las clases](#avance-de-las-clases). |
| `tomar_examen` | `/curso/<id>/examen/` | `examen.html` | `curso`, `examen`, `preguntas` e `intentos_restantes`. Ver [Examen](#examen). |
| ↳ al enviar | misma ruta, POST | `resultado_examen.html` | `curso`, `examen`, `nota_obtenida` (0 a 100), `aprobado`, `correctas`, `total`, `intentos_restantes` y `certificado` (si aprobó) |

### Certificados

| Nombre | Ruta | Plantilla | Variables |
|---|---|---|---|
| `descargar_certificado` | `/certificado/<código>/descargar/` | — | Descarga el PDF. Login: solo lo puede bajar su dueño. Ejemplo: `{% url 'descargar_certificado' certificado.codigo_validacion %}` |
| `validar_certificado` | `/certificado/<código>/` | `validar_certificado.html` | **Pública.** `certificado` (vacío si el código no existe), `codigo` y `buscado` (`True`). Es la dirección del QR del PDF |
| `buscar_certificado` | `/validar/` | `validar_certificado.html` | **Pública.** Formulario para escribir el código a mano: envía `codigo` por GET. Mismas variables, con `buscado` en `False` |

`validar_certificado.html` ya existe como plantilla provisoria en `back/capacitaciones/templates/capacitaciones/`, para que la página funcione desde ahora. Para rediseñarla, creá `front/templates/capacitaciones/validar_certificado.html`: Django usa la del front en lugar de la provisoria.

En la página pública, mostrá `certificado.dni_parcial` (por ejemplo, `*****456`) y **nunca** `certificado.dni`, que tiene el DNI completo.

### Pagos (login)

| Nombre | Ruta | Plantilla | Variables |
|---|---|---|---|
| `comprar_curso` | `/comprar/<id>/` | — | Redirige a Mercado Pago. Si falla, vuelve a `catalogo_cursos` con mensaje de error. |
| `pago_exitoso` | `/pago-exitoso/` | `pago_exitoso.html` | — |
| `pago_fallido` | `/pago-fallido/` | `pago_fallido.html` | — (también se usa para pagos pendientes) |

`webhook_mp` y `/admin/` no son pantallas para el front.

## Cómo diseñar las pantallas de cuenta

Hoy se ven con el estilo básico de allauth, sin el menú ni el pie del sitio. Hay dos formas de darles el diseño, y se pueden combinar.

**1. Que usen la plantilla del sitio.** Creá `front/templates/allauth/layouts/base.html` con este contenido:

```django
{% extends 'capacitaciones/base.html' %}
```

Las pantallas de allauth ponen su contenido en `{% block content %}`, el mismo bloque que usa `capacitaciones/base.html`. Con eso ya aparecen el menú, el pie y los mensajes del sitio.

**2. Rediseñar una pantalla completa.** Creá el archivo con el mismo nombre de la tabla dentro de `front/templates/`, por ejemplo `front/templates/account/login.html`. Usá los nombres de campo de la tabla y mostrá los errores de `form.errors`.

Los textos de los mails también se pueden cambiar. Están en `account/email/`; los principales son:
- `email_confirmation_signup_message.txt`: confirmación al registrarse.
- `password_reset_key_message.txt`: recuperar la contraseña.

## Aula

`ver_curso.html` muestra una clase por vez. Recibe:

| Variable | Qué es |
|---|---|
| `curso` | El curso |
| `lecciones` | Todas las clases, en orden |
| `leccion_principal` | La clase que se está viendo. Por defecto, la primera sin completar. Para abrir otra: `{% url 'ver_curso' curso.id %}?leccion={{ leccion.id }}` |
| `leccion_anterior` y `leccion_siguiente` | Para los botones de navegación. Vacías en la primera y la última clase |
| `lecciones_completadas` | Los ids de las clases completadas. Por ejemplo: `{% if leccion.id in lecciones_completadas %}✓{% endif %}` |
| `progreso` | Ver [Progreso](#progreso) |
| `examen_habilitado` | `True` si completó todas las clases, el curso tiene examen y todavía no lo aprobó. Usalo para mostrar el botón del examen |
| `examen_aprobado` | `True` si ya aprobó |
| `certificado` | Su certificado de este curso, o vacío |

### Progreso

`progreso` (en el aula) e `inscripcion.progreso` (en Mis cursos) tienen:
- `completadas`: cuántas clases completó;
- `total`: cuántas clases tiene el curso;
- `porcentaje`: de 0 a 100, sirve para una barra de avance;
- `completo`: `True` si completó todas.

## Avance de las clases

El servidor registra cada clase vista y no deja rendir el examen hasta completarlas todas, aunque alguien entre a la URL directamente. Para marcar una clase como vista, la página hace un POST a `completar_leccion`.

**Clases con video:** cuando el video llega al final, en el `onStateChange` de YouTube (`YT.PlayerState.ENDED`):

```js
fetch("{% url 'completar_leccion' curso.id leccion_principal.id %}", {
    method: 'POST',
    headers: {'Accept': 'application/json', 'X-CSRFToken': '{{ csrf_token }}'},
})
    .then(respuesta => respuesta.json())
    .then(datos => {
        // datos: completadas, total, porcentaje, curso_completo y examen_habilitado
        if (datos.examen_habilitado) {
            // mostrar o habilitar el botón del examen
        }
    });
```

Las dos cabeceras son obligatorias: sin `X-CSRFToken`, el servidor rechaza el pedido con un 403, y sin `Accept: application/json` responde con una redirección en vez de los datos.

**Clases sin video** (solo texto): un formulario común. Al enviarlo, abre la clase siguiente.

```django
<form method="post" action="{% url 'completar_leccion' curso.id leccion_principal.id %}">
    {% csrf_token %}
    <button type="submit">Marcar como vista</button>
</form>
```

El botón del examen se puede mostrar según `examen_habilitado`. Si alguien entra al examen sin haber completado las clases, el servidor lo devuelve al aula con un aviso.

## Examen

Cada pregunta se envía con el nombre `pregunta_<id de la pregunta>` y como valor el id de la opción elegida:

```html
<input type="radio" name="pregunta_{{ pregunta.id }}" value="{{ opcion.id }}">
```

**Nunca muestres `opcion.es_correcta` en `examen.html`:** quedaría la respuesta en el código de la página.

- **Orden al azar:** las preguntas y sus opciones llegan en otro orden cada vez. Recorrelas en el orden en que vienen, sin reordenarlas.
- **Cuándo no se puede rendir:** el servidor redirige con un aviso si el alumno ya aprobó, si no completó las clases, si el examen no tiene preguntas o si no le quedan intentos.
- **Preguntas sin responder:** cuentan como incorrectas.

## Datos que se pueden mostrar

| Objeto | Campos |
|---|---|
| `curso` | `id`, `titulo`, `descripcion`, `precio_b2c`, `imagen_url` (puede venir vacío), `activo` y `creado_en` |
| `curso.lecciones.all` | Lecciones. Conviene usar `lecciones`, que ya viene ordenada. |
| `leccion` | `titulo`, `contenido_html` (HTML cargado desde el admin; para que se vea con formato, usá `{{ leccion.contenido_html|safe }}`), `url_video`, `orden` y `youtube_id` (id del video o vacío) |
| `examen` | `nota_minima_aprobacion` (porcentaje) y `limite_intentos` |
| `pregunta` | `id`, `texto` y `opciones.all` |
| `opcion` | `id` y `texto` |
| `inscripcion` | `curso`, `fecha_inscripcion` y `get_origen_inscripcion_display` («Compra B2C», «Código B2B» o «Manual Admin»). En Mis cursos, también `progreso` y `certificado` |
| `certificado` | `codigo_validacion`, `nombre_completo`, `dni_parcial`, `curso_titulo`, `nota` y `fecha_emision`. Son los datos del momento en que se emitió: no cambian aunque después cambie el nombre del alumno o del curso |
| `user` | Además de lo de siempre: `user.first_name`, `user.last_name` y `user.get_full_name` |
| `user.perfil` | `dni` y `telefono`, además de `rol` y `empresa` |

## Mensajes

Las vistas dejan avisos con niveles `success`, `warning`, `error` e `info`, y la plantilla los muestra con `{% for message in messages %}`. Allauth también deja avisos, por ejemplo al iniciar o cerrar sesión, o si no se pudo enviar un mail.

`message.tags` devuelve `error`, pero Bootstrap usa `alert-danger`. Hay que traducirlo en la plantilla, por ejemplo:

```django
alert-{% if message.tags == 'error' %}danger{% else %}{{ message.tags }}{% endif %}
```

## Registro de cambios

Lo más reciente primero.

### 22/12/2026 (cuarta parte)
- **Registro:** pide nombre, apellido y DNI.
- **Aula:**
  - muestra cualquier clase con `?leccion=`;
  - registra las clases vistas con `completar_leccion`;
  - recibe variables nuevas: avance, navegación y estado del examen.
- **Examen:**
  - exige completar todas las clases;
  - no se puede volver a rendir después de aprobar;
  - mezcla el orden de preguntas y opciones.
- **Certificados:**
  - PDF descargable con código y QR;
  - página pública de validación en `/certificado/<código>/` y `/validar/`.
- **Mis cursos:** cada inscripción trae `progreso` y `certificado`.
- **Para el front:**
  - **es obligatorio** agregar el aviso de clase vista (ver [Pendiente para el front](#pendiente-para-el-front));
  - el resto son variables nuevas, y ninguna de las anteriores cambió.

### 22/12/2026 (tercera parte)
- **Para levantar el proyecto:** hay que crear `back/.env` copiando `back/.env.example`. Sin ese archivo, el proyecto no arranca y muestra un error que explica qué hacer.
- **Mails:** en desarrollo se muestran en la terminal de `runserver` en vez de enviarse.
- **Para el front:** no cambió ninguna URL ni variable.

### 22/12/2026 (segunda parte)
- **Nuevo:** login con email, confirmación de email obligatoria y recuperación de contraseña, con django-allauth.
- **Cambió para el front:**
  - las pantallas de cuenta ahora están en `/cuenta/`, con los nombres y campos de la tabla [Cuenta](#cuenta);
  - `login.html` y `registro.html` ya no se usan;
  - el registro ya no pide nombre de usuario.
- **Sin cambios:** `{% url 'login' %}`, `{% url 'registro' %}` y `{% url 'logout' %}` siguen funcionando.
- **Registro:** pide repetir la contraseña y aplica las reglas de seguridad. Si falla el mail de confirmación, aparece un aviso y se reenvía cuando la persona intenta iniciar sesión.
- **Para levantar el proyecto:** hay que correr `pip install -r requirements.txt` y `python manage.py migrate`.
- **Cuentas de prueba anteriores:** las creadas con el registro viejo no tienen el email confirmado. Conviene borrarlas desde el admin y registrarlas de nuevo.

### 22/12/2026
- **Arreglado:** el registro y el canje de códigos ya no dan error 500.
- **Canje:** los códigos se aceptan en minúscula y con espacios.
- **Para el front:** no cambió ninguna URL ni variable.

### 21/12/2026
- Se separó el proyecto en `back/` y `front/`. Las plantillas se movieron sin cambios.

## Cambios que vienen y afectan al front

Por ahora, ninguno. Lo que ya está hecho y falta en las plantillas está en [Pendiente para el front](#pendiente-para-el-front).
