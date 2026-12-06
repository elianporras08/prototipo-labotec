# Datos de ejemplo para la demostración (usuarios y placas).
# Solo se cargan si la base está vacía, así no se borra nada real.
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


def cargar_si_vacia():
    """Crea las tablas y, si no hay usuarios, carga los datos de ejemplo."""
    db.crear_tablas()
    if db.consultar_uno("SELECT COUNT(*) AS n FROM usuarios")["n"] > 0:
        return  # ya hay datos, no se toca nada

    for usuario, nombre, clave, rol in USUARIOS_DEMO:
        db.ejecutar(
            "INSERT INTO usuarios (usuario, nombre, clave_hash, rol) VALUES (%s, %s, %s, %s)",
            (usuario, nombre, generate_password_hash(clave), rol),
        )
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


if __name__ == "__main__":
    cargar_si_vacia()
    print("Base de datos lista.")
