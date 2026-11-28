# Trazabilidad del acceso al taller

Fuentes: CU-008 pág. 13, CU-009 pág. 14, CU-040 pág. 45; clases V2 pág. 1; ER V2 pág. 1; Excel «RFs» filas 9, 10 y 41 y «Priorización MoSCoW» filas 3 a 5 (Muy alta). El flujo cronológico ubica acceso al inicio y permite cerrar al terminar. El alcance docente confirmado es configuración, BD, panel admin y login hasta el dashboard. El calendario provisional no fija el alcance.

Los métodos de dominio de la tabla están en `seguridad/models.py`. Las rutas están en `taller_jd/urls.py` y las pruebas en `seguridad/tests.py`. El prefijo físico de las cinco tablas propias es `seguridad_`.

| RF/CU y regla | Operación de clases → símbolo ejecutado | Entrada y persistencia real | Prueba automatizada y resultado |
|---|---|---|---|
| 008 · validar identidad y estado | Usuario.autenticar → método homónimo; Django AuthenticationForm → AccesoTaller.authenticate | POST /login/ y /admin/login/; usuario.username, password, is_active | test_clave_invalida_inactivo_y_reinicio y test_admin_prepara_cuenta · pasan |
| 008 · tercer fallo, plazo y reinicio | Usuario.registrarIntentoFallido → bloquearUsuario; restablecerIntentos al vencer o acertar | usuario.intentosFallidos y bloqueadoHasta nullable; transacción y SELECT FOR UPDATE en PostgreSQL | test_bloqueo_admin_y_expiracion y test_fallos_simultaneos · pasan |
| 008 · iniciar y llegar al panel por rol | Sesion.iniciarSesion en señal user_logged_in; seguridad.views.dashboard | django_session y sesion.usuarioId, fechaInicio, fechaExpiracion, activa; panel y acceso real según permisos | test_login_next_y_permisos y test_cierre_y_auditoria · pasan |
| 009 · exigir sesión y comprobar destino directo o next | Sesion.validarSesion en middleware ValidarSesion; Permiso.controlarAccesoPorRol en ambas vistas | GET /dashboard/ y /dashboard/permisos/; usuario.rolId y permiso(rolId,recurso,accion) único | test_login_next_y_permisos y test_staff_limitado · pasan |
| 040 · invalidar y auditar cierre | LogoutView → señal user_logged_out → Sesion.cerrarSesion → Auditoria.registrarEvento | POST /logout/; sesión nativa invalidada, dominio inactivo; auditoria.usuarioId, fechaHora, accion, detalle, direccionIP | test_cierre_y_auditoria · pasa para sesión activa, repetición anónima y cookie anterior |
| 008/009 · impedir acceso vencido | Sesion.validarSesion y expiración nativa; comando expirar_sesiones | django_session.expire_date y sesion.fechaExpiracion comparten el plazo | test_sesion_expirada y test_expiracion_nativa_y_limpieza · pasan |
| 001/002/003 · preparar y mantener cuentas | UsuarioAdmin y formularios nativos para el subconjunto administrativo; el diagrama define registrarUsuario, actualizarUsuario, desactivarUsuario | /admin/seguridad/usuario/; UUID, dos UQ independientes, nombreCompleto, rolId, hash y estado | test_admin_prepara_cuenta, test_esquema y rechazo de cuenta inactiva · cobertura parcial; pendientes las fichas completas, entre ellas la protección al último administrador y el enlace al trabajador |

## Diccionario de equivalencias

| Plano | Python y columna física | Comportamiento |
|---|---|---|
| Usuario.id, nombreUsuario, nombreCompleto, correo | Usuario.id → id UUID; username → username UQ; nombreCompleto → nombreCompleto; email → email UQ | El identificador de login y el correo tienen restricciones independientes. |
| Usuario.hashContrasena, estado | Usuario.password → password; Usuario.is_active → is_active | Django guarda un hash con sal; check_password verifica la clave. Inactivo impide login. El bloqueo temporal usa otra columna. |
| Usuario.rolId; Rol.id/nombre/descripcion | Usuario.rol → rolId FK; Rol conserva los tres nombres | Un único rol efectivo por cuenta. PROTECT impide borrar el rol de un usuario existente. |
| Rol.asignarPermiso; Permiso.id/nombre/recurso/accion y rolId | El alta real es el guardado de Permiso desde Django ModelAdmin con FK rol; controlarAccesoPorRol consulta esas filas | La edición de permisos se refleja en la siguiente petición. El UUID distingue reglas; el mismo recurso/acción no se duplica para un rol. |
| Sesion.id y FK Usuario | Sesion.id UUID, Sesion.usuario → usuarioId; django_session.session_data contiene sesion_dominio | Preserva la FK y el historial, y delega la cookie, rotación e invalidación en Django. |
| Auditoria y FK Usuario | Auditoria.id UUID, usuario → usuarioId, fechaHora, accion, detalle, direccionIP | Cierre idempotente de sesión activa. El evento contiene el usuario y datos del evento, sin clave de acceso ni identificador de sesión. |

## Límites de la verificación

Pruebas ejecutadas desde un clúster PostgreSQL local aislado con cuentas ficticias, migraciones desde cero y verificación de cuatro FK, UUID y unicidades. En Edge se recorrieron login, dashboard y salida. CU-009 está verificado sobre las rutas comerciales disponibles en este sprint. Los módulos posteriores aparecen como pendientes. Supabase está configurado mediante DATABASE_URL; queda pendiente la prueba real en un proyecto separado de desarrollo. No hay conversión de la base beta ni migración de sus usuarios enteros a UUID.
