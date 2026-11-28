from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import UUID

from django.core.management import call_command
from django.db import IntegrityError, connection, connections, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from .models import Auditoria, Permiso, Rol, Sesion, Usuario


def cuenta(nombre="demo", rol="Recepcionista", **kwargs):
    return Usuario.objects.create_user(username=nombre, password="ClaveEjemplo987", email=f"{nombre}@example.test",
                                       nombreCompleto="Cuenta de prueba", rol=Rol.objects.get(nombre=rol), **kwargs)


class AccesoTests(TestCase):
    def setUp(self):
        self.usuario = cuenta()
        self.datos = {"username": self.usuario.username, "password": "ClaveEjemplo987"}

    def entrar(self):
        return self.client.post("/login/", self.datos)

    def test_login_next_y_permisos(self):
        self.assertRedirects(self.client.get("/dashboard/permisos/"), "/login/?next=/dashboard/permisos/")
        self.assertRedirects(self.client.post("/login/?next=/dashboard/permisos/", self.datos),
                             "/dashboard/permisos/", target_status_code=403)
        self.assertNotContains(self.client.get("/dashboard/"), "Consultar permisos del taller")
        for nombre in ["Mecánico", "Administrador"]:
            self.usuario.rol = Rol.objects.get(nombre=nombre)
            self.usuario.save()
            self.assertContains(self.client.get("/dashboard/"), self.usuario.rol.descripcion)
        self.assertContains(self.client.get("/dashboard/"), "Consultar permisos del taller")
        self.assertEqual(self.client.get("/dashboard/permisos/").status_code, 200)
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        Permiso.objects.filter(rol=self.usuario.rol, recurso="dashboard").delete()
        self.assertEqual(self.client.get("/dashboard/").status_code, 403)

    def test_bloqueo_admin_y_expiracion(self):
        self.usuario.is_staff = True
        self.usuario.save()
        for url in ["/login/", "/admin/login/", "/login/"]:
            self.client.post(url, {**self.datos, "password": "incorrecta"})
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.intentosFallidos, 3)
        self.assertGreater(self.usuario.bloqueadoHasta, timezone.now())
        for url in ["/admin/login/", "/login/"]:
            self.assertEqual(self.client.post(url, self.datos).status_code, 200)
            self.assertNotIn("_auth_user_id", self.client.session)
        self.usuario.bloqueadoHasta = timezone.now() - timedelta(seconds=1)
        self.usuario.save()
        self.assertEqual(self.entrar().status_code, 302)
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.intentosFallidos, 0)
        self.assertIsNone(self.usuario.bloqueadoHasta)

    def test_clave_invalida_inactivo_y_reinicio(self):
        self.client.post("/login/", {**self.datos, "password": "mala"})
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.entrar(), "/dashboard/")
        self.usuario.refresh_from_db()
        self.assertEqual(self.usuario.intentosFallidos, 0)
        self.client.post("/logout/")
        self.usuario.is_active = False
        self.usuario.save()
        self.assertEqual(self.entrar().status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_cierre_y_auditoria(self):
        self.entrar()
        sesion = Sesion.objects.get(usuario=self.usuario)
        cookie = self.client.cookies["sessionid"].value
        self.assertTrue(sesion.activa)
        self.assertRedirects(self.client.post("/logout/"), "/login/")
        sesion.refresh_from_db()
        self.assertFalse(sesion.activa)
        self.client.cookies["sessionid"] = cookie
        self.assertRedirects(self.client.get("/dashboard/"), "/login/?next=/dashboard/")
        self.assertRedirects(self.client.post("/logout/"), "/login/")
        evento = Auditoria.objects.get()
        self.assertEqual((evento.usuario, evento.accion), (self.usuario, "cerrarSesion"))
        self.assertNotIn(cookie, evento.detalle)

    def test_sesion_expirada(self):
        self.entrar()
        Sesion.objects.update(fechaExpiracion=timezone.now() - timedelta(seconds=1))
        call_command("expirar_sesiones", verbosity=0)
        self.assertFalse(Sesion.objects.get().activa)
        self.assertRedirects(self.client.get("/dashboard/"), "/login/?next=/dashboard/")

    def test_staff_limitado(self):
        self.usuario.is_staff = True
        self.usuario.save()
        self.assertEqual(self.client.post("/admin/login/", self.datos).status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        self.assertEqual(self.client.get("/admin/seguridad/usuario/add/").status_code, 403)
        self.assertEqual(self.client.get("/dashboard/permisos/").status_code, 403)

    def test_expiracion_nativa_y_limpieza(self):
        from django.contrib.sessions.models import Session
        self.entrar()
        expirada = timezone.now() - timedelta(seconds=1)
        Session.objects.update(expire_date=expirada)
        Sesion.objects.update(fechaExpiracion=expirada)
        self.assertRedirects(self.client.get("/dashboard/"), "/login/?next=/dashboard/")
        call_command("expirar_sesiones")
        self.assertFalse(Sesion.objects.get().activa)
        self.assertFalse(Session.objects.exists())

    def test_admin_prepara_cuenta(self):
        self.usuario.is_staff = self.usuario.is_superuser = True
        self.usuario.save()
        self.assertEqual(self.client.post("/admin/login/", self.datos).status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        url = "/admin/seguridad/usuario/add/"
        self.assertEqual(self.client.get(url).status_code, 200)
        datos = {"username": "nueva", "nombreCompleto": "Demo", "rol": self.usuario.rol_id,
                 "email": "nueva@example.test", "password1": "OtraClave987!", "password2": "OtraClave987!"}
        self.assertEqual(self.client.post(url, datos).status_code, 302)
        self.assertTrue(Usuario.objects.get(username="nueva").check_password(datos["password1"]))

    def test_esquema(self):
        self.assertIsInstance(self.usuario.pk, UUID)
        self.assertIsNone(self.usuario.bloqueadoHasta)
        for campo in ("email", "username"):
            with self.assertRaises(IntegrityError), transaction.atomic():
                otra = cuenta("otra")
                setattr(otra, campo, getattr(self.usuario, campo))
                otra.save()
        for modelo, campo, destino in [(Usuario, "rolId", Rol), (Permiso, "rolId", Rol),
                                       (Sesion, "usuarioId", Usuario), (Auditoria, "usuarioId", Usuario)]:
            with connection.cursor() as cursor:
                indices = connection.introspection.get_constraints(cursor, modelo._meta.db_table)
            self.assertTrue(any(i["columns"] == [campo] and i["foreign_key"] == (destino._meta.db_table, "id")
                                for i in indices.values()))


class ConcurrenciaTests(TransactionTestCase):
    def test_fallos_simultaneos(self):
        rol = Rol.objects.create(nombre="Prueba concurrente", descripcion="Prueba")
        usuario = cuenta(rol=rol.nombre)
        barrera = Barrier(3)

        def fallar(_):
            try:
                barrera.wait(timeout=10)
                Usuario.autenticar(usuario.username, "incorrecta")
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(fallar, range(3)))
        usuario.refresh_from_db()
        self.assertEqual(usuario.intentosFallidos, 3)
        self.assertIsNotNone(usuario.bloqueadoHasta)
