from uuid import uuid4

from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from seguridad.models import Auditoria, Permiso, Rol, Usuario

from .models import Cliente


DATOS_CLIENTE = {
    "tipoIdentificacion": "CC",
    "numeroIdentificacion": "100000001",
    "nombre": "Camila de Prueba",
    "telefono": "3005550100",
    "correo": "camila@example.test",
    "direccion": "Dirección de prueba",
}


class ClientesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.recepcionista = cls.crear_cuenta("Recepcionista", "recepcion")
        cls.administrador = cls.crear_cuenta("Administrador", "administracion")

    @staticmethod
    def crear_cuenta(rol, username):
        return Usuario.objects.create_user(
            username=username, email=f"{username}@example.test", nombreCompleto="Cuenta de prueba",
            rol=Rol.objects.get(nombre=rol),
        )

    def setUp(self):
        self.client.force_login(self.recepcionista)
        self.nuevo = reverse("clientes:nuevo")
        self.listado = reverse("clientes:listado")

    def test_registro_busqueda_y_detalle(self):
        dashboard = self.client.get("/dashboard/")
        self.assertContains(dashboard, f'href="{self.nuevo}"')
        self.assertContains(dashboard, f'href="{self.listado}">Clientes</a>')
        self.assertContains(self.client.get(self.nuevo), "Registrar cliente")
        respuesta = self.client.post(self.nuevo, DATOS_CLIENTE)
        cliente = Cliente.objects.get()
        ficha = reverse("clientes:ficha", args=[cliente.pk])
        self.assertRedirects(respuesta, ficha)
        self.assertIsNone(cliente.usuario_id)
        self.assertTrue(cliente.estado)
        for criterio in ("CAMILA", "100000001", "3005550100"):
            with self.subTest(criterio=criterio):
                listado = self.client.get(self.listado, {"q": criterio})
                self.assertContains(listado, cliente.nombre)
                self.assertContains(listado, ficha)
                self.assertContains(
                    listado, f"<td>{cliente.tipoIdentificacion} {cliente.numeroIdentificacion}</td>", html=True,
                )
                self.assertNotContains(listado, cliente.correo)
        self.assertContains(self.client.get(ficha), cliente.correo)
        self.assertContains(self.client.get(self.listado, {"q": "sin resultado"}), "No se encontraron clientes.")
        self.assertEqual(self.client.get(reverse("clientes:ficha", args=[uuid4()])).status_code, 404)

    def test_validacion_y_restriccion_compuesta(self):
        self.client.post(self.nuevo, DATOS_CLIENTE)
        respuesta = self.client.post(self.nuevo, DATOS_CLIENTE)
        self.assertContains(respuesta, "Ya existe una ficha")
        self.assertEqual(Cliente.objects.count(), 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Cliente.objects.create(**DATOS_CLIENTE)
        self.client.post(self.nuevo, {**DATOS_CLIENTE, "tipoIdentificacion": "CE"})
        self.assertEqual(Cliente.objects.count(), 2)
        respuesta = self.client.post(self.nuevo, {
            **DATOS_CLIENTE, "numeroIdentificacion": "300", "correo": "", "direccion": "",
        })
        self.assertEqual(set(respuesta.context["form"].errors), {"correo", "direccion"})
        self.assertEqual(Cliente.objects.count(), 2)

    def test_edicion_con_auditoria_y_duplicado_rechazado(self):
        cliente = Cliente.objects.create(**DATOS_CLIENTE)
        duplicado = Cliente.objects.create(**{**DATOS_CLIENTE, "numeroIdentificacion": "200"})
        editar = reverse("clientes:editar", args=[cliente.pk])
        ficha = reverse("clientes:ficha", args=[cliente.pk])
        self.assertContains(self.client.get(editar), cliente.nombre)
        self.assertContains(
            self.client.post(editar, {**DATOS_CLIENTE, "numeroIdentificacion": duplicado.numeroIdentificacion}),
            "Ya existe una ficha",
        )
        self.assertFalse(Auditoria.objects.filter(accion="actualizarCliente").exists())
        respuesta = self.client.post(editar, {**DATOS_CLIENTE, "nombre": "Camila Actualizada"})
        self.assertRedirects(respuesta, ficha)
        cliente.refresh_from_db()
        self.assertEqual(cliente.nombre, "Camila Actualizada")
        self.assertTrue(Auditoria.objects.filter(
            usuario=self.recepcionista, accion="actualizarCliente", detalle__contains=str(cliente.pk),
        ).exists())

    def test_busqueda_combina_criterio_y_estado(self):
        activo = Cliente.objects.create(**DATOS_CLIENTE)
        inactivo = Cliente.objects.create(**{
            **DATOS_CLIENTE, "numeroIdentificacion": "200", "nombre": "Camila Inactiva", "estado": False,
        })
        Cliente.objects.create(**{
            **DATOS_CLIENTE, "numeroIdentificacion": "300", "nombre": "Otro cliente", "estado": False,
        })

        listado = self.client.get(self.listado, {"q": "CAMILA"})
        self.assertContains(listado, '<option value="activo" selected>Activos</option>')
        self.assertEqual(list(listado.context["fichas"]), [activo])
        self.assertContains(listado, "<td>Activo</td>", html=True)

        listado = self.client.get(self.listado, {"q": "CAMILA", "estado": "inactivo"})
        self.assertContains(listado, '<option value="inactivo" selected>Inactivos</option>')
        self.assertEqual(list(listado.context["fichas"]), [inactivo])
        self.assertContains(listado, "<td>Inactivo</td>", html=True)

    def test_desactivacion_requiere_administrador_confirmacion_y_csrf(self):
        cliente = Cliente.objects.create(**DATOS_CLIENTE, usuario=self.recepcionista)
        cliente_id = cliente.pk
        desactivar = reverse("clientes:desactivar", args=[cliente_id])
        ficha = reverse("clientes:ficha", args=[cliente_id])
        self.assertNotContains(self.client.get(ficha), "Desactivar cliente")
        Permiso.objects.create(
            rol=self.recepcionista.rol, recurso="clientes", accion="desactivar", nombre="Prueba",
        )
        self.assertEqual(self.client.get(desactivar).status_code, 403)
        self.assertEqual(self.client.post(desactivar).status_code, 403)
        self.client.force_login(self.administrador)
        confirmacion = self.client.get(desactivar)
        self.assertContains(confirmacion, "Confirmar desactivación")
        self.assertContains(confirmacion, f'href="{ficha}">Cancelar')
        cliente.refresh_from_db()
        self.assertTrue(cliente.estado)
        seguro = Client(enforce_csrf_checks=True)
        seguro.force_login(self.administrador)
        self.assertEqual(seguro.post(desactivar).status_code, 403)

        self.assertRedirects(self.client.post(desactivar), self.listado)
        cliente.refresh_from_db()
        self.assertFalse(cliente.estado)
        self.assertEqual(cliente.usuario_id, self.recepcionista.pk)
        self.assertNotContains(self.client.get(self.listado), cliente.nombre)
        self.assertContains(self.client.get(self.listado, {"estado": "inactivo"}), cliente.nombre)
        ficha_inactiva = self.client.get(ficha)
        self.assertContains(ficha_inactiva, "<dd>Inactivo</dd>")
        self.assertNotContains(ficha_inactiva, "Desactivar cliente")

        self.assertRedirects(self.client.post(desactivar), ficha)
        eventos = Auditoria.objects.filter(
            usuario=self.administrador, accion="desactivarCliente", detalle=f"Cliente {cliente_id}",
        )
        self.assertEqual(eventos.count(), 1)

    def test_rutas_exigen_sesion_y_permiso(self):
        anonimo = Client()
        self.assertRedirects(anonimo.get(self.listado), f"/login/?next={self.listado}")
        for rol, username in [("Cliente", "cliente"), ("Mecánico", "mecanico")]:
            with self.subTest(rol=rol):
                self.client.force_login(self.crear_cuenta(rol, username))
                self.assertEqual(self.client.get(self.listado).status_code, 403)
                self.assertEqual(self.client.post(self.nuevo, DATOS_CLIENTE).status_code, 403)
