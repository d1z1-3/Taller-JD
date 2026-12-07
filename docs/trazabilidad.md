# Trazabilidad del acceso al taller

Fuentes: CU-008 pág. 13, CU-009 pág. 14, CU-040 pág. 45; clases V2 pág. 1; ER V2 pág. 1; Excel «RFs» filas 9, 10 y 41 y «Priorización MoSCoW» filas 3 a 5 (Muy alta). El flujo cronológico ubica acceso al inicio y permite cerrar al terminar. El alcance docente confirmado es configuración, BD, panel admin y login hasta el dashboard. El calendario provisional no fija el alcance.

Los métodos de dominio de la tabla están en `seguridad/models.py`. Las rutas están en `taller_jd/urls.py` y las pruebas en `seguridad/tests.py`. El prefijo físico de las cinco tablas propias es `seguridad_`.

| RF/CU y regla | Operación de clases → símbolo ejecutado | Entrada y persistencia real | Prueba automatizada y resultado |
|---|---|---|---|
| 008 · validar identidad y estado | Usuario.autenticar → método homónimo; Django AuthenticationForm → AccesoTaller.authenticate | POST /login/ y /admin/login/; usuario.username, password, estado (columna is_active) | test_clave_invalida_inactivo_y_reinicio y test_admin_prepara_cuenta · pasan |
| 008 · tercer fallo, plazo y reinicio | Usuario.registrarIntentoFallido → bloquearUsuario; restablecerIntentos al vencer o acertar | usuario.intentosFallidos y bloqueadoHasta nullable; transacción y SELECT FOR UPDATE en PostgreSQL | test_bloqueo_admin_y_expiracion y test_fallos_simultaneos · pasan |
| 008 · iniciar y llegar al panel por rol | Sesion.iniciarSesion en señal user_logged_in; seguridad.views.dashboard | django_session y sesion.usuarioId, fechaInicio, fechaExpiracion, activa; panel y acceso real según permisos | test_login_next_y_permisos y test_cierre_y_auditoria · pasan |
| 009 · exigir sesión y comprobar destino directo o next | Sesion.validarSesion en middleware ValidarSesion; Permiso.controlarAccesoPorRol en ambas vistas | GET /dashboard/ y /dashboard/permisos/; usuario.rolId y permiso(rolId,recurso,accion) único | test_login_next_y_permisos y test_staff_limitado · pasan |
| 040 · invalidar y auditar cierre | LogoutView → señal user_logged_out → Sesion.cerrarSesion → Auditoria.registrarEvento | POST /logout/; sesión nativa invalidada, dominio inactivo; auditoria.usuarioId, fechaHora, accion, detalle, direccionIP | test_cierre_y_auditoria · pasa para sesión activa, repetición anónima y cookie anterior |
| 008/009 · impedir acceso vencido | Sesion.validarSesion y expiración nativa; comando expirar_sesiones | django_session.expire_date y sesion.fechaExpiracion comparten el plazo | test_sesion_expirada y test_expiracion_nativa_y_limpieza · pasan |
| 001 · registrar usuario | `Usuario.registrarUsuario` llamado por `UsuarioAdmin.save_model`; el formulario valida y aplica el hash | Alta en `/admin/seguridad/usuario/`; UUID, usuario y correo únicos, nombreCompleto, rolId y password | `test_admin_prepara_cuenta` y `test_esquema`; queda pendiente el vínculo opcional con Trabajador |
| 002 · actualizar usuario | `Usuario.actualizarUsuario` y `UsuarioCambioForm.clean` | Edición en Django Admin; nombre de usuario inmutable, correo único y evento de actualización | Pruebas de edición, correo duplicado, auditoría y último Administrador |
| 003 · desactivar usuario | `Usuario.desactivarUsuario` llamado por `UsuarioAdmin.confirmar_desactivacion` | Confirmación explícita, cuenta inactiva, sesiones revocadas y evento de desactivación | Pruebas de confirmación, historial, cuenta ya inactiva y dos bajas simultáneas |
| Asignar permiso | `Rol.asignarPermiso` llamado por `PermisoAdmin.save_model` | Permiso vinculado al rol; restricción única por rol, recurso y acción | `test_asignar_permiso_desde_el_panel_lo_vincula_al_rol` |
| 010 · cambiar contraseña | `Usuario.cambiarContrasena` llamado desde la vista autenticada con `PasswordChangeForm` | `/perfil/contrasena/`; password con nuevo hash, sesión actual conservada y evento en Auditoria | Pruebas de contraseña actual, política, confirmación, auditoría y sesiones |
| 008/009 · acceso del Cliente | Login común, permiso `dashboard/ver` y menú del rol Cliente | Cuenta con rol Cliente y dos entradas pendientes: Mis citas y Mis vehículos | `test_cliente_entra_al_dashboard_y_solo_ve_sus_modulos_pendientes`; CU-017/018/019/022 quedan pendientes |

## Diccionario de equivalencias

| Plano | Python y columna física | Comportamiento |
|---|---|---|
| Usuario.id, nombreUsuario, nombreCompleto, correo | Usuario.id → id UUID; username → username UQ; nombreCompleto → nombreCompleto; email → email UQ | El identificador de login y el correo tienen restricciones independientes. |
| Usuario.hashContrasena, estado | Usuario.password → password; Usuario.estado → is_active | Django guarda un hash con sal; check_password verifica la clave. Inactivo impide login. Django consulta la propiedad de compatibilidad is_active. El bloqueo temporal usa otra columna. |
| Usuario.rolId; Rol.id/nombre/descripcion | Usuario.rol → rolId FK; Rol conserva los tres nombres | Un único rol efectivo por cuenta. PROTECT impide borrar el rol de un usuario existente. |
| Rol.asignarPermiso; Permiso.id/nombre/recurso/accion y rolId | PermisoAdmin llama a `Rol.asignarPermiso` para guardar la FK; controlarAccesoPorRol consulta esas filas | La edición de permisos se refleja en la siguiente petición. El UUID distingue reglas; el mismo recurso/acción no se duplica para un rol. |
| Sesion.id y FK Usuario | Sesion.id UUID, Sesion.usuario → usuarioId; django_session.session_data contiene sesion_dominio | Preserva la FK y el historial, y delega la cookie, rotación e invalidación en Django. |
| Auditoria y FK Usuario | Auditoria.id UUID, usuario → usuarioId, fechaHora, accion, detalle, direccionIP | Cierre idempotente de sesión activa. El evento contiene el usuario y datos del evento, sin clave de acceso ni identificador de sesión. |

## Límites de la verificación

La rama de trazabilidad se verificó con PostgreSQL local aislado. La prueba anterior de Supabase de desarrollo cubrió el login, el dashboard, el panel administrativo y el cierre de sesión. Las nuevas operaciones se verifican primero en el entorno local. La aplicación mantiene su configuración de PostgreSQL en Supabase mediante DATABASE_URL.

La migración `0003` registra el gestor estándar en el estado histórico y carece de cambios de esquema. `0004` agrega el rol Cliente y su permiso de dashboard. Su reversión conserva esos registros para preservar las cuentas vinculadas. El modelo Trabajador, la ficha Cliente y la recuperación con token quedan para una fase posterior.

## CRUD de Clientes

| RF y CU | Operación del V4 | Vista y persistencia |
|---|---|---|
| 011 | `Cliente.registrarCliente()` | `clientes:nuevo` guarda los seis campos de la ficha en `clientes_cliente`. PostgreSQL garantiza la unicidad del par tipo y número de identificación. `usuarioId` admite nulo y es único. |
| 012 | `Cliente.buscarCliente(criterio, estado)` | `clientes:listado` combina la búsqueda por identificación, nombre o teléfono con el filtro Activos/Inactivos. `clientes:ficha` abre por UUID. La búsqueda por placa queda pendiente de Vehículos. |
| 013 | `Cliente.actualizarCliente()` | `clientes:editar` reutiliza la validación del alta y registra la auditoría en la misma transacción. |
| 016 | `Cliente.desactivarCliente()` | `clientes:desactivar` requiere rol Administrador y permiso de desactivación. GET muestra la confirmación. POST guarda `estado=False` y registra auditoría. La ficha conserva su UUID y sus vínculos. |

Ejecutar `python manage.py test clientes seguridad` con `DATABASE_URL` apuntando a PostgreSQL aislado. Para la demo, aplicar `python manage.py migrate` en la base de desarrollo elegida y abrir **Clientes** con una cuenta de Administrador o Recepcionista. La migración de datos prepara los permisos del módulo. CU-017 se implementará con el historial de mantenimiento.
