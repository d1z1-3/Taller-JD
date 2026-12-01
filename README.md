# Taller JD · Sprint 1

Aplicación Django del taller automotriz. La entrega docente comprende configuración, PostgreSQL, administración y acceso al dashboard. El flujo implementado desarrolla CU-008, aplica CU-009 a los recursos disponibles y registra el cierre de CU-040. [Matriz de trazabilidad y pruebas](docs/trazabilidad.md).

## Instalación y demo en Windows

Desde el directorio del proyecto, preparar Python 3.12 y una base PostgreSQL de desarrollo. En Windows, una terminal nueva de VS Code toma el entorno virtual del proyecto.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

Si todavía no existe `.env`, crearlo en la raíz del proyecto con estas variables de ejemplo.

```dotenv
DJANGO_SECRET_KEY=replace-with-a-random-local-secret
DATABASE_URL=postgresql://demo:example@127.0.0.1:5432/taller_desarrollo
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
BLOQUEO_MINUTOS=15
```

En `.env`, definir una clave aleatoria privada y la URL de la base de desarrollo. Para generar una clave se puede usar `.\.venv\Scripts\python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`. En Supabase, usar el URI PostgreSQL del **proyecto separado de desarrollo**, con su contraseña codificada como componente URL y `sslmode=require`. Django gestiona las cuentas. El proyecto de producción de la beta tiene tablas y claves diferentes.

```powershell
.\.venv\Scripts\python manage.py migrate
.\.venv\Scripts\python manage.py shell
```

Con la base vacía ya migrada, crear el primer administrador desde la consola de Django con un rol explícito. En una base que ya tiene administrador, usar esa cuenta.

```python
from getpass import getpass
from django.contrib.auth.password_validation import validate_password
from seguridad.models import Rol, Usuario

datos = {
    "username": input("Usuario: "),
    "email": input("Correo: "),
    "nombreCompleto": input("Nombre completo: "),
    "rol": Rol.objects.get(nombre=Rol.ADMINISTRADOR),
}
clave = getpass("Contraseña: ")
validate_password(clave, Usuario(**datos))
Usuario.objects.create_superuser(password=clave, **datos)
exit()
```

```powershell
.\.venv\Scripts\python manage.py runserver
```

Entrar en `/admin/` como Administrador del taller con privilegios de superusuario. Para la demostración de Cliente, crear una cuenta ficticia con rol **Cliente**. La migración carga ese rol con el permiso para ver el dashboard. Conceder un rol del taller y conceder acceso técnico al admin son operaciones distintas.

1. Abrir `/dashboard/` en una ventana privada. Aparece el formulario en `/login/` y se conserva el destino.
2. Comparar Administrador con Recepcionista y Mecánico. Cada rol presenta su descripción. El administrador comercial puede consultar los permisos efectivos en `/dashboard/permisos/`. Para Recepcionista, Mecánico y Cliente esa URL devuelve 403.
3. Probar tres contraseñas incorrectas con una cuenta de demo. La clave correcta también se rechaza durante el bloqueo. El plazo por defecto es 15 minutos, configurable con `BLOQUEO_MINUTOS`.
4. Cerrar sesión desde el dashboard y volver a pedir la URL protegida. Consultar el evento con `python manage.py shell -c "from seguridad.models import Auditoria; print(list(Auditoria.objects.values_list('accion','fechaHora')))"` usando el entorno virtual.
5. En **Usuarios**, crear y editar una cuenta ficticia. El nombre de usuario se conserva después del alta. Para darla de baja, usar **Desactivar** y confirmar. La edición y la desactivación dejan un evento en `Auditoria`.
6. Entrar al dashboard como **Cliente**. El menú muestra **Mis citas** y **Mis vehículos** como pendientes. El cambio de contraseña desde el dashboard pide la contraseña actual, la nueva y su confirmación.

## Arquitectura MVC con convenciones Django

| Parte | Directorio o archivo | Responsabilidad |
|---|---|---|
| Modelo | `seguridad/models.py`, `seguridad/migrations/` | Entidades del ER, reglas del acceso, restricciones y evolución del esquema. |
| Controlador | `taller_jd/urls.py`, `seguridad/views.py`, `backends.py`, `middleware.py`, `apps.py` | Rutas, coordinación HTTP, autenticación reutilizable, sesión y autorización. |
| Presentación | `seguridad/templates/seguridad/`, `seguridad/static/seguridad/` | Formulario de login, panel por rol, catálogo de permisos y estilos locales. |
| Administración | `seguridad/admin.py` | Preparación de cuentas, roles y permisos. |
| Verificación | `seguridad/tests.py` | Pruebas funcionales, de persistencia y de concurrencia. |

**Recorrido.** El POST a `/login/` entra en `LoginView`. Su `AuthenticationForm` valida las entradas y usa `AccesoTaller.authenticate → Usuario.autenticar`. En PostgreSQL, la fila de Usuario queda bloqueada durante la decisión y la actualización del contador. Si la autenticación es válida, Django crea la sesión y emite la señal que ejecuta `Sesion.iniciarSesion`. La URL de destino aplica `login_required` y la vista comprueba `Permiso.controlarAccesoPorRol` antes de renderizar la plantilla. El formulario de admin usa el mismo backend y exige además cuenta activa y staff.

**Ciclo de vida.** La sesión nativa y la de dominio reciben el mismo vencimiento fijo. La sesión nativa contiene el UUID del registro de dominio. Ante cada petición autenticada se comprueban usuario, vigencia y estado. El cierre por POST invalida la sesión nativa y registra el cierre una vez. Programar periódicamente `python manage.py expirar_sesiones` para materializar `activa=False` en registros vencidos por inactividad y limpiar sesiones nativas caducadas. El acceso vence por fecha aunque la limpieza esté pendiente.

**Permisos.** Rol → Permiso es la fuente de acceso comercial. Staff, superusuario, grupos y permisos nativos gobiernan Django Admin. La gestión de cuentas exige el rol Administrador y privilegios de superusuario; los técnicos con permisos específicos pueden gestionar roles y reglas comerciales en Admin. Conceder un rol del taller no activa staff.

## Pruebas

Con las variables apuntando exclusivamente a PostgreSQL aislado y un usuario de pruebas con permiso de crear bases, ejecutar `python manage.py test seguridad`. Django crea y elimina una base temporal. `python manage.py check` y `python manage.py makemigrations --check --dry-run` verifican configuración y coherencia de migraciones.
