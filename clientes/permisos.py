from seguridad.models import Permiso, Rol


def puede_gestionar_clientes(usuario, accion):
    if accion == "desactivar" and usuario.rol.nombre != Rol.ADMINISTRADOR:
        return False
    return Permiso.controlarAccesoPorRol(usuario, "clientes", accion)
