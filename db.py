# Conexión a la base de datos PostgreSQL.
# La dirección de la base se lee de la variable DATABASE_URL.
#   - En la demo en internet [SOLO DEMO], DATABASE_URL apunta a la base de Neon.
#   - En la instalación real, apunta al PostgreSQL instalado en el servidor local (localhost).
# Si no existe, se usa una base local llamada "labotec".
import os
import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/labotec")


def conectar():
    """Abre una conexión. Cada fila se devuelve como diccionario: fila["imei"]."""
    con = psycopg.connect(DATABASE_URL, row_factory=dict_row)
    con.execute("SET TIME ZONE 'America/Lima'")  # fechas en hora de Perú
    return con


def consultar(sql, datos=()):
    """Ejecuta un SELECT y devuelve una lista de filas."""
    with conectar() as con:
        return con.execute(sql, datos).fetchall()


def consultar_uno(sql, datos=()):
    """Ejecuta un SELECT y devuelve solo la primera fila (o None)."""
    with conectar() as con:
        return con.execute(sql, datos).fetchone()


def ejecutar(sql, datos=()):
    """Ejecuta un INSERT, UPDATE o DELETE y guarda los cambios."""
    with conectar() as con:
        con.execute(sql, datos)


def crear_tablas():
    """Crea las tablas leyendo el archivo schema.sql."""
    ruta = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(ruta, encoding="utf-8") as archivo:
        sql = archivo.read()
    with conectar() as con:
        con.execute(sql)
