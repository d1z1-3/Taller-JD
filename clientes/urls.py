from django.urls import path

from . import views

app_name = "clientes"
urlpatterns = [
    path("", views.listado, name="listado"),
    path("nuevo/", views.registrar, name="nuevo"),
    path("<uuid:ficha_id>/", views.ficha, name="ficha"),
    path("<uuid:ficha_id>/editar/", views.actualizar, name="editar"),
    path("<uuid:ficha_id>/desactivar/", views.desactivar, name="desactivar"),
]
