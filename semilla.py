# [SOLO DEMO] Datos de ejemplo para la demostración (usuarios y placas).
# Solo se cargan si la base está vacía, así no se borra nada real.
# En la instalación real no se cargan placas de ejemplo ni cuentas de prueba.
import random
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

import db
from validaciones import luhn_valido

# Usuarios de demostración (se muestran en la pantalla de inicio de sesión)
USUARIOS_DEMO = [
    ("jefe", "Jefe de Producción", "jefe123", "jefe"),
    ("operario1", "Operario Soldadura", "operario123", "operario"),
    ("operario2", "Técnico Reparación", "operario123", "operario"),
]

# DNI de ejemplo (ficticios) para los usuarios de demostración
DNI_DEMO = {"jefe": "10000001", "operario1": "10000002", "operario2": "10000003"}

# Recorridos de ejemplo que puede seguir una placa
RECORRIDOS = [
    ["SOLDADURA"],
    ["SOLDADURA", "REPARACION"],
    ["SOLDADURA", "REPARACION", "VERIFICACION"],
    ["SOLDADURA", "REPARACION", "VERIFICACION", "TERMINADA_OK"],
    ["SOLDADURA", "REPARACION", "VERIFICACION", "TERMINADA_OK"],
    ["SOLDADURA", "REPARACION", "VERIFICACION", "TERMINADA_OK"],
    ["SOLDADURA", "REPARACION", "VERIFICACION", "REPARACION", "VERIFICACION", "TERMINADA_OK"],
    ["SOLDADURA", "REPARACION", "PERDIDA_TOTAL"],
]


def imei_de_ejemplo(numero):
    """Arma un IMEI válido: 14 dígitos + el dígito de control que cumple Luhn."""
    base = "86123450" + str(100000 + numero)  # 8 dígitos (TAC de ejemplo) + 6 de serie
    for control in range(10):
        if luhn_valido(base + str(control)):
            return base + str(control)


def corregir_fechas_futuras():
    """Algunas placas de ejemplo podían quedar con fechas posteriores a hoy.

    Esas placas se mueven hacia atrás en el tiempo (todas sus fechas juntas),
    para que su historial termine 30 minutos antes de ahora.
    Los registros reales nunca tienen fechas futuras, así que no se tocan.
    """
    futuras = db.consultar(
        "SELECT placa_id, MAX(fecha) - NOW() + INTERVAL '30 minutes' AS desfase "
        "FROM movimientos GROUP BY placa_id HAVING MAX(fecha) > NOW()"
    )
    with db.conectar() as con:
        for fila in futuras:
            con.execute("UPDATE placas SET fecha_registro = fecha_registro - %s WHERE id = %s",
                        (fila["desfase"], fila["placa_id"]))
            con.execute("UPDATE movimientos SET fecha = fecha - %s WHERE placa_id = %s",
                        (fila["desfase"], fila["placa_id"]))


def completar_dni_demo():
    """Pone el DNI de ejemplo a los usuarios de demostración que aún no lo tienen."""
    for usuario, dni in DNI_DEMO.items():
        db.ejecutar("UPDATE usuarios SET dni = %s WHERE usuario = %s AND dni IS NULL", (dni, usuario))


def cargar_si_vacia():
    """Crea las tablas y, si no hay usuarios, carga los datos de ejemplo."""
    db.crear_tablas()
    if db.consultar_uno("SELECT COUNT(*) AS n FROM usuarios")["n"] > 0:
        corregir_fechas_futuras()
        completar_dni_demo()
        return  # ya hay datos, no se borra nada

    for usuario, nombre, clave, rol in USUARIOS_DEMO:
        db.ejecutar(
            "INSERT INTO usuarios (usuario, nombre, clave_hash, rol) VALUES (%s, %s, %s, %s)",
            (usuario, nombre, generate_password_hash(clave), rol),
        )
    completar_dni_demo()
    ids = {f["usuario"]: f["id"] for f in db.consultar("SELECT id, usuario FROM usuarios")}

    azar = random.Random(2025)  # semilla fija: siempre salen los mismos datos
    ahora = datetime.now()
    with db.conectar() as con:
        for numero in range(1, 41):
            recorrido = azar.choice(RECORRIDOS)
            fecha = ahora - timedelta(days=azar.randint(1, 12), hours=azar.randint(0, 8))
            placa = con.execute(
                "INSERT INTO placas (imei, estado, fecha_registro, registrado_por) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                (imei_de_ejemplo(numero), recorrido[-1], fecha, ids["operario1"]),
            ).fetchone()
            anterior = None
            for estado in recorrido:
                obs = "Pistas rotas" if estado == "PERDIDA_TOTAL" else None
                usuario = ids["operario1"] if estado == "SOLDADURA" else ids["operario2"]
                con.execute(
                    "INSERT INTO movimientos (placa_id, estado_anterior, estado_nuevo, observacion, usuario_id, fecha) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (placa["id"], anterior, estado, obs, usuario, fecha),
                )
                anterior = estado
                fecha = fecha + timedelta(hours=azar.randint(2, 20))
    corregir_fechas_futuras()


if __name__ == "__main__":
    cargar_si_vacia()
    print("Base de datos lista.")
