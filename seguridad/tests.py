import os
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from unittest.mock import Mock, patch
from uuid import UUID, uuid4

from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, connection, connections, transaction
from django.test import Client, TestCase, TransactionTestCase, skipUnlessDBFeature
from django.test.client import RequestFactory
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

    def test_ingresa_con_correo_largo_sin_distinguir_mayusculas(self):
        self.usuario.email = "demo@" + ".".join(["a" * 50, "b" * 50, "c" * 50, "test"])
        self.usuario.save(update_fields=["email"])
        self.datos["username"] = self.usuario.email.upper()
        self.assertRedirects(self.entrar(), "/dashboard/")
        self.assertEqual(self.client.get("/dashboard/").wsgi_request.user.pk, self.usuario.pk)

    def test_correo_unico_sin_mayusculas_y_prioridad_del_nombre_de_usuario(self):
        otra = cuenta("otra")
        otra.email = self.usuario.email.upper()
        with self.assertRaises(IntegrityError), transaction.atomic():
            otra.save(update_fields=["email"])
        self.datos["username"] = self.usuario.email

        otra.username = self.usuario.email
        otra.save(update_fields=["username"])
        self.assertRedirects(self.entrar(), "/dashboard/")
        self.assertEqual(self.client.get("/dashboard/").wsgi_request.user.pk, otra.pk)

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
            identificador = self.usuario.email if url == "/admin/login/" else self.usuario.username
            self.client.post(url, {"username": identificador, "password": "incorrecta"})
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
        self.usuario.estado = False
        self.usuario.save(update_fields=["estado"])
        self.assertFalse(self.usuario.is_active)
        self.datos["username"] = self.usuario.email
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
        self.usuario.rol = Rol.objects.get(nombre=Rol.ADMINISTRADOR)
        self.usuario.save()
        self.assertEqual(self.client.post("/admin/login/", self.datos).status_code, 302)
        self.assertEqual(self.client.get("/admin/").status_code, 200)
        url = "/admin/seguridad/usuario/add/"
        self.assertEqual(self.client.get(url).status_code, 200)
        datos = {"username": "nueva", "nombreCompleto": "Demo", "rol": self.usuario.rol_id,
                 "email": "nueva@example.test", "password1": "OtraClave987!", "password2": "OtraClave987!"}
        self.assertEqual(self.client.post(url, datos).status_code, 302)
        self.assertTrue(Usuario.objects.get(username="nueva").check_password(datos["password1"]))

        datos.update(username="otra", email=datos["email"].upper())
        respuesta = self.client.post(url, datos)
        self.assertIn("email", respuesta.context["adminform"].form.errors)
        self.assertFalse(Usuario.objects.filter(username="otra").exists())

    def test_esquema(self):
        self.assertEqual(Usuario._meta.get_field("estado").column, "is_active")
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


class CrearSuperusuarioTests(TestCase):
    def test_corrige_rol_y_repite_la_contrasena_antes_de_crear_la_cuenta(self):
        rol = Rol.objects.get(nombre=Rol.ADMINISTRADOR)
        clave = "Prueba-Robusta_94!"
        datos = ["super_demo", "super@example.test", "Administrador de prueba", str(uuid4()), str(rol.pk)]
        contrasenas = ["123", "123", clave, "confirmación distinta", clave, clave]
        salida = StringIO()
        errores = StringIO()

        with (
            patch("builtins.input", side_effect=datos),
            patch("seguridad.management.commands.createsuperuser.getpass", side_effect=contrasenas) as pedir,
        ):
            call_command("createsuperuser", stdin=Mock(isatty=Mock(return_value=True)),
                         stdout=salida, stderr=errores)

        cuenta = Usuario.objects.get(username="super_demo")
        self.assertEqual(cuenta.rol, rol)
        self.assertTrue(cuenta.is_staff and cuenta.is_superuser and cuenta.estado)
        self.assertTrue(cuenta.check_password(clave))
        self.assertEqual(pedir.call_count, 6)
        self.assertIn("El rol indicado no existe", errores.getvalue())
        self.assertIn("Las contraseñas no coinciden", errores.getvalue())
        self.assertIn("Superusuario creado correctamente", salida.getvalue())
        respuesta = self.client.post("/admin/login/", {
            "username": cuenta.username, "password": clave, "next": "/admin/",
        })
        self.assertRedirects(respuesta, "/admin/")

    def test_noinput_rechaza_una_clave_debil_y_acepta_una_valida(self):
        opciones = {
            "interactive": False,
            "username": "admin_automatico",
            "email": "automatico@example.test",
            "nombreCompleto": "Administrador automatizado",
            "rol": str(Rol.objects.get(nombre=Rol.ADMINISTRADOR).pk),
            "stdout": StringIO(),
        }

        with patch.dict(os.environ, {"DJANGO_SUPERUSER_PASSWORD": "123"}):
            with self.assertRaises(CommandError):
                call_command("createsuperuser", **opciones)
        self.assertFalse(Usuario.objects.filter(username=opciones["username"]).exists())

        clave = "Prueba-Segura_482!"
        with patch.dict(os.environ, {"DJANGO_SUPERUSER_PASSWORD": clave}):
            call_command("createsuperuser", **opciones)
        self.assertTrue(Usuario.objects.get(username=opciones["username"]).check_password(clave))
        with self.assertRaisesMessage(CommandError, "Ese correo ya está registrado."):
            call_command("createsuperuser", **{
                **opciones, "username": "otro_admin", "email": opciones["email"].upper(),
            })


class EdicionUsuarioAdminTests(TestCase):
    def setUp(self):
        self.admin = cuenta("administrador", rol="Administrador", is_staff=True, is_superuser=True)
        self.rol_recepcion = Rol.objects.get(nombre="Recepcionista")
        self.client.force_login(self.admin)
        self.url = f"/admin/seguridad/usuario/{self.admin.pk}/change/"
        self.datos = {
            "nombreCompleto": "Nombre editado",
            "email": self.admin.email,
            "rol": str(self.admin.rol_id),
            "estado": "on",
            "is_staff": "on",
            "is_superuser": "on",
        }

    def test_edicion_conserva_nombre_de_usuario_incluso_si_se_envia_por_post(self):
        respuesta = self.client.get(self.url)
        self.assertNotIn("username", respuesta.context["adminform"].form.fields)
        self.assertEqual(self.client.post(self.url, {**self.datos, "username": "alterado"}).status_code, 302)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.username, "administrador")
        self.assertEqual(self.admin.nombreCompleto, "Nombre editado")

    def test_no_se_puede_desactivar_ni_cambiar_el_rol_del_ultimo_administrador(self):
        mensaje = "El taller debe conservar al menos un administrador activo."
        respuesta = self.client.post(self.url, {**self.datos, "rol": str(self.rol_recepcion.pk)})
        self.assertFormError(respuesta.context["adminform"].form, "rol", mensaje)

        url_baja = self.url.replace("/change/", "/desactivar/")
        respuesta = self.client.post(url_baja, follow=True)
        self.assertContains(respuesta, mensaje)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.estado)
        self.assertEqual(self.admin.rol.nombre, Rol.ADMINISTRADOR)
        self.assertFalse(Auditoria.objects.exists())

    def test_ultimo_gestor_conserva_acceso_aunque_existan_otros_administradores(self):
        cuenta("sin_acceso", rol=Rol.ADMINISTRADOR, is_staff=True)
        for campo in ("is_staff", "is_superuser", "rol"):
            with self.subTest(campo=campo):
                datos = {**self.datos, campo: str(self.rol_recepcion.pk) if campo == "rol" else ""}
                respuesta = self.client.post(self.url, datos)
                self.assertIn(campo, respuesta.context["adminform"].form.errors)
        respuesta = self.client.post(self.url.replace("/change/", "/desactivar/"), follow=True)
        self.assertContains(respuesta, "acceso a la gestión de usuarios")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.estado and self.admin.is_staff and self.admin.is_superuser)
        self.assertFalse(Auditoria.objects.exists())

        cuenta("relevo", rol=Rol.ADMINISTRADOR, is_staff=True, is_superuser=True)
        self.assertEqual(self.client.post(self.url, {**self.datos, "is_superuser": ""}).status_code, 302)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_superuser)

    def test_desactivacion_confirmada_conserva_historial_y_registra_el_evento(self):
        usuario = cuenta("otra_admin", rol=Rol.ADMINISTRADOR)
        otro_navegador = Client()
        otro_navegador.force_login(usuario)
        url = f"/admin/seguridad/usuario/{usuario.pk}/desactivar/"
        self.assertContains(self.client.get(url), "Confirmar desactivación")
        usuario.refresh_from_db()
        self.assertTrue(usuario.estado)

        respuesta = self.client.post(url)
        self.assertEqual(respuesta.status_code, 302)
        usuario.refresh_from_db()
        self.assertFalse(usuario.estado)
        self.assertTrue(Sesion.objects.filter(usuario=usuario, activa=False).exists())
        self.assertRedirects(otro_navegador.get("/dashboard/"), "/login/?next=/dashboard/")
        evento = Auditoria.objects.get(accion="desactivarUsuario")
        self.assertEqual(evento.usuario, self.admin)
        self.assertIn(str(usuario.pk), evento.detalle)

        self.assertContains(self.client.post(url, follow=True), "La cuenta ya está inactiva.")
        self.assertEqual(Auditoria.objects.filter(accion="desactivarUsuario").count(), 1)

    def test_actualizacion_registra_auditoria_y_rechaza_correo_duplicado(self):
        otra = cuenta("otra")
        error = self.client.post(self.url, {**self.datos, "email": otra.email.upper()})
        self.assertTrue(error.context["adminform"].form.errors["email"])
        self.assertFalse(Auditoria.objects.exists())

        self.assertEqual(self.client.post(self.url, self.datos).status_code, 302)
        evento = Auditoria.objects.get(accion="actualizarUsuario")
        self.assertEqual(evento.usuario, self.admin)
        self.assertIn(str(self.admin.pk), evento.detalle)

    def test_superusuario_sin_rol_administrador_no_puede_gestionar_cuentas(self):
        otro = cuenta("otro_staff", is_staff=True, is_superuser=True)
        self.client.force_login(otro)
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.get("/admin/seguridad/usuario/add/").status_code, 403)
        self.assertEqual(self.client.post(self.url.replace("/change/", "/desactivar/")).status_code, 403)

    def test_asignar_permiso_desde_el_panel_lo_vincula_al_rol(self):
        datos = {"rol": self.rol_recepcion.pk, "nombre": "Ver citas", "recurso": "citas", "accion": "ver"}
        self.assertEqual(self.client.post("/admin/seguridad/permiso/add/", datos).status_code, 302)
        self.assertTrue(self.rol_recepcion.permisos.filter(recurso="citas", accion="ver").exists())


class CuentaClienteTests(TestCase):
    def test_cliente_entra_al_dashboard_y_solo_ve_sus_modulos_pendientes(self):
        usuario = cuenta("cliente", rol=Rol.CLIENTE)
        respuesta = self.client.post("/login/", {"username": usuario.username, "password": "ClaveEjemplo987"})
        self.assertRedirects(respuesta, "/dashboard/")
        panel = self.client.get("/dashboard/")
        for nombre in ("Mis citas", "Mis vehículos"):
            self.assertContains(
                panel, f"<summary>{nombre}</summary>", html=True
            )
        self.assertNotContains(panel, "Inventario")
        self.assertNotContains(panel, "Consultar permisos del taller")
        self.assertEqual(self.client.get("/dashboard/permisos/").status_code, 403)
        self.assertEqual(self.client.get("/admin/").status_code, 302)


class CambioContrasenaTests(TestCase):
    def setUp(self):
        self.usuario = cuenta()
        self.client.force_login(self.usuario)
        self.url = "/perfil/contrasena/"
        self.datos = {
            "old_password": "ClaveEjemplo987",
            "new_password1": "NuevaClaveDemo8!?G",
            "new_password2": "NuevaClaveDemo8!?G",
        }

    def test_rechaza_clave_actual_incorrecta_confirmacion_o_politica_invalida(self):
        for campo, datos in (
            ("old_password", {**self.datos, "old_password": "incorrecta"}),
            ("new_password2", {**self.datos, "new_password2": "diferente"}),
            ("new_password2", {**self.datos, "new_password1": "123", "new_password2": "123"}),
        ):
            with self.subTest(campo=campo):
                respuesta = self.client.post(self.url, datos)
                self.assertTrue(respuesta.context["form"].errors[campo])
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.check_password(self.datos["old_password"]))
        self.assertFalse(Auditoria.objects.filter(accion="cambiarContrasena").exists())

    def test_cambiar_contrasena_audita_y_conserva_solo_la_sesion_actual(self):
        otro_navegador = Client()
        otro_navegador.force_login(self.usuario)
        self.assertRedirects(self.client.post(self.url, self.datos), "/dashboard/")
        self.usuario.refresh_from_db()
        self.assertTrue(self.usuario.check_password(self.datos["new_password1"]))
        self.assertFalse(self.usuario.check_password(self.datos["old_password"]))
        self.assertEqual(Sesion.objects.filter(usuario=self.usuario, activa=True).count(), 1)
        self.assertRedirects(otro_navegador.get("/dashboard/"), "/login/?next=/dashboard/")
        evento = Auditoria.objects.get(usuario=self.usuario, accion="cambiarContrasena")
        self.assertNotIn(self.datos["new_password1"], evento.detalle)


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

    @skipUnlessDBFeature("has_select_for_update")
    def test_dos_bajas_simultaneas_conservan_un_gestor(self):
        Rol.objects.get_or_create(nombre=Rol.ADMINISTRADOR, defaults={"descripcion": "Administrador"})
        cuenta("sin_acceso", rol=Rol.ADMINISTRADOR)
        self.comprobar_bajas_simultaneas(is_staff=True, is_superuser=True)

    @skipUnlessDBFeature("has_select_for_update")
    def test_dos_bajas_simultaneas_conservan_un_administrador(self):
        self.comprobar_bajas_simultaneas()

    def comprobar_bajas_simultaneas(self, **permisos):
        Rol.objects.get_or_create(nombre=Rol.ADMINISTRADOR, defaults={"descripcion": "Administrador"})
        usuarios = [cuenta(f"admin_{i}", rol=Rol.ADMINISTRADOR, **permisos) for i in range(2)]
        barrera = Barrier(2)

        def desactivar(usuario_id):
            try:
                usuario = Usuario.objects.get(pk=usuario_id)
                request = RequestFactory().post("/")
                request.user = usuario
                barrera.wait(timeout=10)
                try:
                    usuario.desactivarUsuario(request)
                except ValidationError:
                    return False
                return True
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            resultados = list(pool.map(desactivar, [u.pk for u in usuarios]))
        self.assertCountEqual(resultados, [True, False])
        self.assertEqual(Usuario.objects.filter(rol__nombre=Rol.ADMINISTRADOR, estado=True, **permisos).count(), 1)
        self.assertEqual(Auditoria.objects.filter(accion="desactivarUsuario").count(), 1)

class SeguridadPerfilTests(TestCase):
    def setUp(self):
        self.usuario = cuenta()
        self.otro = cuenta("otra")
        self.client.force_login(self.usuario)

    def test_cambio_de_correo_propio_y_login(self):
        datos = {"email": "nuevo@example.test", "clave": "ClaveEjemplo987", "usuario": self.otro.pk}
        self.assertRedirects(self.client.post("/perfil/correo/", datos), "/perfil/seguridad/")
        self.usuario.refresh_from_db()
        self.otro.refresh_from_db()
        self.assertEqual(self.usuario.email, datos["email"])
        self.assertNotEqual(self.otro.email, datos["email"])
        self.client.logout()
        self.assertTrue(self.client.login(username=datos["email"], password=datos["clave"]))

    def test_correo_ocupado_y_contrasena_incorrecta(self):
        for email, clave in [(self.otro.email.upper(), "ClaveEjemplo987"), ("nuevo@example.test", "incorrecta")]:
            self.assertTrue(self.client.post("/perfil/correo/", {"email": email, "clave": clave})
                            .context["correo_form"].errors)
        original = self.usuario.email
        self.usuario.refresh_from_db()
        self.assertEqual(original, self.usuario.email)

    def test_actividad_solo_del_usuario(self):
        otro_cliente = Client()
        otro_cliente.force_login(self.otro)
        Auditoria.objects.create(usuario=self.otro, accion="cambiarContrasena", detalle="Prueba")
        panel = self.client.get("/perfil/seguridad/")
        self.assertEqual(panel.context["activas"], 1)
        self.assertIsNone(panel.context["ultimo_cambio"])
        self.assertIsNotNone(panel.context["ultimo_inicio"])

    def test_menu_por_rol(self):
        for rol, visible, excluido in [
            ("Cliente", "Mis vehículos", "Inventario"),
            ("Mecánico", "Órdenes asignadas", "Registrar cliente"),
            ("Recepcionista", "Registrar cliente", "Inventario"),
            ("Administrador", "Inventario", "Mis vehículos"),
        ]:
            self.usuario.rol = Rol.objects.get(nombre=rol)
            self.usuario.save(update_fields=["rol"])
            respuesta = self.client.get("/dashboard/")
            self.assertContains(respuesta, visible)
            self.assertNotContains(respuesta, excluido)


    def test_accion_de_bienvenida_por_rol(self):
        for nombre, rol, staff, destino in [
            ("adminjd", "Administrador", True, "/admin/"),
            ("sinpanel", "Administrador", False, "/dashboard/permisos/"),
            ("recepcion", "Recepcionista", False, "/dashboard/clientes/nuevo/"),
            ("taller", "Mecánico", False, "#modulo-mis-ordenes"),
            ("propietario", "Cliente", False, "#modulo-mis-vehiculos"),
        ]:
            with self.subTest(rol=rol, staff=staff):
                self.client.force_login(cuenta(nombre, rol, is_staff=staff))
                panel = self.client.get("/dashboard/").content.decode()
                bienvenida = panel.split('<section class="hero">')[1].split('</section>')[0]
                self.assertIn(f'href="{destino}"', bienvenida)
                self.assertEqual(bienvenida.count('<a '), 1)
                self.assertEqual(panel.count('href="/admin/"'), int(staff))
                if destino.startswith("#"):
                    self.assertIn(f'<details id="{destino[1:]}"', panel)
