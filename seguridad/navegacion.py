# Operaciones previstas; cada enlace se habilita cuando existe su flujo real.
MODULOS = {
    "Administrador": [
        ("Clientes", [
            "Buscar clientes",
            "Registrar cliente",
        ]),
        ("Vehículos", [
            "Registro",
            "Historial",
        ]),
        ("Agendamiento", [
            "Citas",
            "Nueva cita",
        ]),
        ("Órdenes de trabajo", [
            "Listado de órdenes",
            "Recepción del vehículo",
        ]),
        ("Inventario", [
            "Repuestos",
            "Movimientos",
        ]),
        ("Caja", [
            "Pagos",
            "Comprobantes",
        ]),
    ],
    "Cliente": [
        ("Mis vehículos", [
            "Estado de mi vehículo",
            "Historial de mantenimiento",
        ]),
        ("Mis citas", [
            "Consultar mis citas",
            "Agendar cita",
            "Cancelar cita",
        ]),
        ("Cotizaciones", [
            "Mi cotización",
        ]),
    ],
    "Mecánico": [
        ("Mis órdenes", [
            "Órdenes asignadas",
            "Registrar diagnóstico y horas",
            "Adjuntar evidencias",
            "Asociar repuestos",
            "Actualizar estado",
            "Control de calidad",
        ]),
        ("Vehículos", [
            "Historial de mantenimiento",
        ]),
        ("Inventario", [
            "Consultar repuestos",
        ]),
    ],
    "Recepcionista": [
        ("Clientes", [
            "Buscar clientes",
            "Registrar cliente",
        ]),
        ("Vehículos", [
            "Registrar vehículo",
            "Consultar historial",
        ]),
        ("Citas", [
            "Agenda del taller",
            "Agendar cita",
            "Cancelar cita",
        ]),
        ("Órdenes de trabajo", [
            "Recibir vehículo y generar OT",
            "Consultar estado",
            "Cancelar orden",
            "Adjuntar evidencias",
        ]),
        ("Cotización y caja", [
            "Generar cotización",
            "Registrar autorización o rechazo",
            "Liquidar orden",
            "Procesar pago y emitir comprobante",
            "Registrar entrega",
        ]),
    ],
}

ACCESOS_RAPIDOS = {
    "Administrador": ["Clientes", "Vehículos"],
    "Recepcionista": ["Clientes", "Citas"],
    "Mecánico": ["Mis órdenes", "Inventario"],
    "Cliente": ["Mis vehículos", "Mis citas"],
}
