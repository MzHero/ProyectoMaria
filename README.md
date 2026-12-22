# Academia S&H

Plataforma web de capacitaciones online. Las personas compran cursos o los canjean con un código de su empresa, ven las clases en video, rinden una evaluación multiple choice y obtienen su certificado.

Está hecha con **Django 6.1** (Python), plantillas HTML con Bootstrap, **django-allauth** para las cuentas y **Mercado Pago** para los cobros.

> **Estado:** en desarrollo, todavía no está en producción. Usa SQLite como base de datos y aún no tiene la configuración de servidor.

## Estructura

```
ProyectoFacu/
├── back/                  Backend (Django)
│   ├── manage.py
│   ├── requirements.txt   Dependencias de Python
│   ├── .env.example       Variables de configuración, explicadas
│   ├── backend.md         Lo que el backend expone al front
│   ├── lms_project/       Configuración del proyecto
│   └── capacitaciones/    Modelos, vistas, URLs, admin y tests
└── front/                 Frontend
    ├── templates/         Plantillas HTML
    └── static/            CSS, JS e imágenes
```

El back y el front los desarrollan personas distintas. Cada uno trabaja en su carpeta. Lo que el front necesita del back (URLs, variables de cada pantalla, formularios) está en [`back/backend.md`](ProyectoFacu/back/backend.md).

## Instalación

Requiere **Python 3.12 o superior**.

```bash
cd ProyectoFacu

# 1. Entorno virtual
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # Mac o Linux

# 2. Dependencias y configuración
cd back
pip install -r requirements.txt
copy .env.example .env          # Windows (en Mac o Linux: cp)

# 3. Base de datos y usuario administrador
python manage.py migrate
python manage.py createsuperuser

# 4. Servidor
python manage.py runserver
```

El sitio queda en http://127.0.0.1:8000 y el panel de administración en http://127.0.0.1:8000/admin/.

Si PowerShell no deja activar el entorno, ejecutá una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y volvé a intentar.

## Uso en desarrollo

- **Cursos, lecciones y evaluaciones** se cargan desde `/admin/`.
- **Al panel `/admin/` se entra con el usuario; al sitio, con el email.** Para entrar al sitio con la cuenta de administrador, hay que confirmar su email la primera vez.
- **Los mails no se envían:** se muestran en la terminal donde corre `runserver`. Para confirmar una cuenta, copiá de ahí el enlace y abrilo en el navegador.
- **Después de actualizar el código** (`git pull`), conviene repetir `pip install -r requirements.txt` y `python manage.py migrate`. Si no hay cambios, no hacen nada.

## Configuración

Toda la configuración que cambia entre la computadora de cada uno y el servidor está en `back/.env`. Ese archivo **no se sube a Git**, porque tiene claves privadas, y cada uno tiene el suyo. [`back/.env.example`](ProyectoFacu/back/.env.example) lista todas las variables con su explicación.

Copiado tal cual, el ejemplo sirve para desarrollar. Solo hace falta completar algo para:

| Para | Variables |
|---|---|
| Probar pagos | `MP_ACCESS_TOKEN`, con las credenciales de prueba de Mercado Pago |
| Enviar mails de verdad | `EMAIL_BACKEND` y los `EMAIL_*` |
| El servidor | `DJANGO_DEBUG=False`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` y `DJANGO_CSRF_TRUSTED_ORIGINS` |

Mercado Pago avisa los pagos aprobados a una URL pública. En desarrollo, eso requiere exponer el servidor local con una herramienta como ngrok y agregar ese dominio a `DJANGO_ALLOWED_HOSTS`.

## Tests

```bash
cd back
python manage.py test capacitaciones
```

## Migraciones

Si cambiás un modelo en `models.py`:

```bash
python manage.py makemigrations
python manage.py migrate
```

Subí los archivos nuevos de `capacitaciones/migrations/` junto con el cambio del modelo.
