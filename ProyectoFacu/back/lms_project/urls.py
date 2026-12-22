from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    # Registro, login, confirmación de email y recuperación de contraseña
    path('cuenta/', include('allauth.urls')),
    path('', include('capacitaciones.urls')),
]
