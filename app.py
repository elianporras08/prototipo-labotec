# Sistema de registro de inventario de placas GPS - LABOTEC PERU S.A.C.
# Prototipo de demostración hecho con Flask.
# Para iniciarlo:  python app.py   y abrir  http://localhost:5000
#
# Las partes marcadas con [SOLO DEMO] existen solo para la demostración publicada en
# internet (Render + Neon). En la instalación real en la red local de la empresa se
# retiran o se desactivan. Todo lo demás funciona igual en ambos casos.
import csv
import io
import os
import secrets

from flask import Flask, render_template, request, redirect, url_for, session, flash, Response, abort
from werkzeug.security import check_password_hash, generate_password_hash

import db
import semilla
from validaciones import ESTADOS, SIGUIENTES, validar_imei, leer_estado, generar_imei, validar_dni

app = Flask(__name__)
# Clave secreta para firmar las sesiones. En la demo la genera Render; en el servidor local
# se define como variable de entorno SECRET_KEY con un valor largo y al azar.
app.secret_key = os.environ.get("SECRET_KEY", "clave-solo-para-pruebas-locales")

# Al iniciar: crea las tablas y carga los datos de ejemplo si la base está vacía.
# [SOLO DEMO] Los datos de ejemplo (semilla.py) son para la demostración; en la instalación
# real la base empieza vacía, solo con la cuenta del jefe.
semilla.cargar_si_vacia()


# ---------------------------------------------------------------- Protección CSRF
# Cada formulario lleva un código oculto que solo conoce el sistema.
# Si un formulario llega sin ese código (por ejemplo, enviado desde otra página), se rechaza.

def codigo_csrf():
    """Devuelve el código de la sesión (lo crea la primera vez)."""
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.before_request
def revisar_csrf():
    if request.method == "POST":
        codigo = session.get("csrf")
        if not codigo or request.form.get("csrf") != codigo:
            abort(400, "Formulario vencido o no válido. Vuelva a cargar la página.")


# Variables disponibles en todas las plantillas HTML
@app.context_processor
def datos_globales():
    # Si existe el archivo static/logo.png, se muestra el logo de la empresa
    hay_logo = os.path.exists(os.path.join(app.static_folder, "logo.png"))
    return {"ESTADOS": ESTADOS, "hay_logo": hay_logo, "codigo_csrf": codigo_csrf}


def revisar_acceso(rol=None):
    """Si no hay sesión (o el rol no alcanza), devuelve a dónde redirigir.

    Si el usuario sí puede entrar, devuelve None.
    """
    if "usuario_id" not in session:
        return redirect(url_for("login"))

    # Se revisa en la base que el usuario siga activo y que esta sea su sesión vigente
    usuario = db.consultar_uno("SELECT activo, sesion_token FROM usuarios WHERE id = %s",
                               (session["usuario_id"],))
    if usuario is None or not usuario["activo"]:
        session.clear()
        flash("Su usuario está deshabilitado.", "warning")
        return redirect(url_for("login"))
    if usuario["sesion_token"] != session.get("token"):
        session.clear()
        flash("Su sesión se cerró porque se inició sesión con su usuario en otro equipo.", "warning")
        return redirect(url_for("login"))

    if rol is not None and session["rol"] != rol:
        flash("Esa opción es solo para el jefe.", "warning")
        return redirect(url_for("inicio"))
    return None


def cambiar_estado(con, placa, estado_nuevo, observacion, origen):
    """Actualiza el estado de la placa y guarda el movimiento en el historial."""
    con.execute(
        "UPDATE placas SET estado = %s, observacion = %s WHERE id = %s",
        (estado_nuevo, observacion, placa["id"]),
    )
    con.execute(
        "INSERT INTO movimientos (placa_id, estado_anterior, estado_nuevo, observacion, origen, usuario_id) "
        "VALUES (%s, %s, %s, %s, %s, %s)",
        (placa["id"], placa["estado"], estado_nuevo, observacion, origen, session["usuario_id"]),
    )


# ---------------------------------------------------------------- Salud

# [SOLO DEMO] Sirve para que un monitor externo (UptimeRobot) mantenga despierta la demo en
# Render. En la red local no se necesita, porque el servidor está siempre encendido.
@app.route("/salud")
def salud():
    """Página mínima para un monitor (ej. UptimeRobot). No usa la base de datos."""
    return "ok"


# ---------------------------------------------------------------- Sesión

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        usuario = db.consultar_uno(
            "SELECT * FROM usuarios WHERE usuario = %s", (request.form["usuario"].strip(),)
        )
        if usuario and check_password_hash(usuario["clave_hash"], request.form["clave"]):
            if not usuario["activo"]:
                flash("Este usuario está deshabilitado. Consulte con el jefe.", "danger")
                return redirect(url_for("login"))
            # Una sola sesión por usuario: se crea un código nuevo y la sesión anterior queda inválida
            token = secrets.token_hex(16)
            db.ejecutar("UPDATE usuarios SET sesion_token = %s WHERE id = %s", (token, usuario["id"]))
            session.clear()
            session["usuario_id"] = usuario["id"]
            session["nombre"] = usuario["nombre"]
            session["rol"] = usuario["rol"]
            session["token"] = token
            return redirect(url_for("inicio"))
        flash("Usuario o contraseña incorrectos.", "danger")
    # [SOLO DEMO] Se envían las cuentas de prueba para mostrarlas en el login
    return render_template("login.html", usuarios_demo=semilla.USUARIOS_DEMO)


@app.route("/salir")
def salir():
    if "usuario_id" in session and "token" in session:
        # Se borra la sesión vigente solo si es esta misma (no la de otro equipo)
        db.ejecutar("UPDATE usuarios SET sesion_token = NULL WHERE id = %s AND sesion_token = %s",
                    (session["usuario_id"], session["token"]))
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def inicio():
    bloqueo = revisar_acceso()
    if bloqueo:
        return bloqueo
    if session["rol"] == "jefe":
        return redirect(url_for("panel"))
    return redirect(url_for("registrar"))


# ---------------------------------------------------------------- Operario

@app.route("/registrar", methods=["GET", "POST"])
def registrar():
    bloqueo = revisar_acceso()
    if bloqueo:
        return bloqueo

    if request.method == "POST":
        imei, error = validar_imei(request.form["imei"])
        observacion = request.form.get("observacion", "").strip() or None
        # Estado con el que entra la placa: normalmente Soldadura, a veces directo a Reparación
        estado_inicial = request.form.get("estado_inicial", "SOLDADURA")
        if estado_inicial not in ("SOLDADURA", "REPARACION"):
            estado_inicial = "SOLDADURA"

        if error is None and db.consultar_uno("SELECT id FROM placas WHERE imei = %s", (imei,)):
            error = f"El IMEI {imei} ya está registrado (no se permiten duplicados)."

        if error:
            flash(error, "danger")
        else:
            with db.conectar() as con:
                placa = con.execute(
                    "INSERT INTO placas (imei, estado, observacion, registrado_por) "
                    "VALUES (%s, %s, %s, %s) RETURNING id",
                    (imei, estado_inicial, observacion, session["usuario_id"]),
                ).fetchone()
                con.execute(
                    "INSERT INTO movimientos (placa_id, estado_nuevo, observacion, usuario_id) "
                    "VALUES (%s, %s, %s, %s)",
                    (placa["id"], estado_inicial, observacion, session["usuario_id"]),
                )
            flash(f"Placa {imei} registrada en {ESTADOS[estado_inicial].upper()}.", "success")
        # Se recuerda el estado inicial elegido para la siguiente placa
        return redirect(url_for("registrar", estado=estado_inicial))

    estado_inicial = request.args.get("estado", "SOLDADURA")

    # [SOLO DEMO] Botón "Generar IMEI de prueba": se crea uno válido que no esté registrado.
    # En la planta el IMEI siempre se lee del QR del módem con el lector.
    imei_sugerido = ""
    if request.args.get("generar"):
        imei_sugerido = generar_imei()
        while db.consultar_uno("SELECT id FROM placas WHERE imei = %s", (imei_sugerido,)):
            imei_sugerido = generar_imei()

    ultimas = db.consultar("SELECT * FROM placas ORDER BY fecha_registro DESC LIMIT 10")
    return render_template("registrar.html", ultimas=ultimas, imei_sugerido=imei_sugerido,
                           estado_inicial=estado_inicial)


@app.route("/placas")
def placas():
    bloqueo = revisar_acceso()
    if bloqueo:
        return bloqueo

    buscar = "".join(c for c in request.args.get("buscar", "") if c.isdigit())
    estado = request.args.get("estado", "")

    sql = "SELECT * FROM placas WHERE imei LIKE %s"
    datos = ["%" + buscar + "%"]
    if estado in ESTADOS:
        sql += " AND estado = %s"
        datos.append(estado)
    sql += " ORDER BY fecha_registro DESC"

    lista = db.consultar(sql, datos)
    return render_template("placas.html", placas=lista, buscar=buscar, estado=estado)


@app.route("/placa/<imei>", methods=["GET", "POST"])
def placa(imei):
    bloqueo = revisar_acceso()
    if bloqueo:
        return bloqueo

    datos_placa = db.consultar_uno("SELECT * FROM placas WHERE imei = %s", (imei,))
    if datos_placa is None:
        flash("No existe una placa con ese IMEI.", "warning")
        return redirect(url_for("placas"))

    if request.method == "POST":
        nuevo = request.form["estado"]
        observacion = request.form.get("observacion", "").strip() or None
        if nuevo not in SIGUIENTES[datos_placa["estado"]]:
            flash("Ese cambio de estado no está permitido.", "danger")
        else:
            with db.conectar() as con:
                cambiar_estado(con, datos_placa, nuevo, observacion, "MANUAL")
            flash(f"Estado cambiado a {ESTADOS[nuevo]}.", "success")
        return redirect(url_for("placa", imei=imei))

    historial = db.consultar(
        "SELECT m.*, u.nombre FROM movimientos m LEFT JOIN usuarios u ON u.id = m.usuario_id "
        "WHERE m.placa_id = %s ORDER BY m.fecha, m.id",
        (datos_placa["id"],),
    )
    return render_template("placa.html", placa=datos_placa, historial=historial,
                           siguientes=SIGUIENTES[datos_placa["estado"]])


@app.route("/importar", methods=["GET", "POST"])
def importar():
    """Importa el CSV de Serial Port Tester con las columnas: imei, estado, observacion."""
    bloqueo = revisar_acceso()
    if bloqueo:
        return bloqueo

    resultados = []
    if request.method == "POST":
        archivo = request.files.get("archivo")
        if not archivo or archivo.filename == "":
            flash("Seleccione un archivo CSV.", "warning")
            return redirect(url_for("importar"))

        texto = archivo.read().decode("utf-8-sig", errors="replace")
        separador = ";" if texto.count(";") > texto.count(",") else ","
        filas = csv.DictReader(io.StringIO(texto), delimiter=separador)
        # Los nombres de columna se pasan a minúsculas para no depender de mayúsculas
        filas.fieldnames = [nombre.strip().lower() for nombre in (filas.fieldnames or [])]

        if "imei" not in filas.fieldnames or "estado" not in filas.fieldnames:
            flash("El CSV debe tener al menos las columnas 'imei' y 'estado'.", "danger")
            return redirect(url_for("importar"))

        with db.conectar() as con:
            for numero, fila in enumerate(filas, start=2):  # la fila 1 es el encabezado
                imei, error = validar_imei(fila.get("imei"))
                nuevo = leer_estado(fila.get("estado"))
                observacion = (fila.get("observacion") or "").strip() or None
                datos_placa = None

                if error is None and nuevo is None:
                    error = f"Estado desconocido: '{fila.get('estado')}'."
                if error is None:
                    datos_placa = con.execute("SELECT * FROM placas WHERE imei = %s", (imei,)).fetchone()
                    if datos_placa is None:
                        error = "La placa no está registrada. Regístrela primero."
                if error is None and nuevo == datos_placa["estado"]:
                    resultados.append((numero, imei, "Sin cambios", "secondary"))
                    continue
                if error is None and nuevo not in SIGUIENTES[datos_placa["estado"]]:
                    error = f"No se puede pasar de {ESTADOS[datos_placa['estado']]} a {ESTADOS[nuevo]}."

                if error:
                    resultados.append((numero, imei, error, "danger"))
                else:
                    cambiar_estado(con, datos_placa, nuevo, observacion, "CSV")
                    resultados.append((numero, imei, f"Actualizada a {ESTADOS[nuevo]}", "success"))

        correctas = sum(1 for r in resultados if r[3] == "success")
        flash(f"Importación terminada: {correctas} de {len(resultados)} filas actualizadas.", "info")

    return render_template("importar.html", resultados=resultados)


# ---------------------------------------------------------------- Jefe

@app.route("/panel")
def panel():
    bloqueo = revisar_acceso("jefe")
    if bloqueo:
        return bloqueo

    conteo = {codigo: 0 for codigo in ESTADOS}
    for fila in db.consultar("SELECT estado, COUNT(*) AS n FROM placas GROUP BY estado"):
        conteo[fila["estado"]] = fila["n"]

    total = sum(conteo.values())
    terminadas = conteo["TERMINADA_OK"] + conteo["PERDIDA_TOTAL"]  # placas que ya salieron del proceso
    pct_buenas = round(conteo["TERMINADA_OK"] * 100 / terminadas, 1) if terminadas else 0
    pct_perdida = round(conteo["PERDIDA_TOTAL"] * 100 / terminadas, 1) if terminadas else 0
    hoy = db.consultar_uno("SELECT COUNT(*) AS n FROM placas WHERE fecha_registro::date = CURRENT_DATE")["n"]

    return render_template("panel.html", conteo=conteo, total=total, terminadas=terminadas,
                           pct_buenas=pct_buenas, pct_perdida=pct_perdida, hoy=hoy)


@app.route("/historial")
def historial():
    bloqueo = revisar_acceso("jefe")
    if bloqueo:
        return bloqueo
    # Filtros elegidos en el formulario (todos son opcionales)
    filtros = {
        "imei": "".join(c for c in request.args.get("imei", "") if c.isdigit()),
        "estado": request.args.get("estado", ""),
        "usuario": request.args.get("usuario", ""),
        "origen": request.args.get("origen", ""),
        "desde": request.args.get("desde", ""),
        "hasta": request.args.get("hasta", ""),
    }

    # Se arma la consulta agregando una condición por cada filtro usado
    sql = ("SELECT m.*, p.imei, u.nombre FROM movimientos m "
           "JOIN placas p ON p.id = m.placa_id LEFT JOIN usuarios u ON u.id = m.usuario_id WHERE 1 = 1")
    datos = []
    if filtros["imei"]:
        sql += " AND p.imei LIKE %s"
        datos.append("%" + filtros["imei"] + "%")
    if filtros["estado"] in ESTADOS:
        sql += " AND m.estado_nuevo = %s"
        datos.append(filtros["estado"])
    if filtros["usuario"].isdigit():
        sql += " AND m.usuario_id = %s"
        datos.append(int(filtros["usuario"]))
    if filtros["origen"] in ("MANUAL", "CSV"):
        sql += " AND m.origen = %s"
        datos.append(filtros["origen"])
    if filtros["desde"]:
        sql += " AND m.fecha::date >= %s"
        datos.append(filtros["desde"])
    if filtros["hasta"]:
        sql += " AND m.fecha::date <= %s"
        datos.append(filtros["hasta"])
    sql += " ORDER BY m.fecha DESC, m.id DESC LIMIT 300"

    movimientos = db.consultar(sql, datos)
    usuarios = db.consultar("SELECT id, nombre FROM usuarios ORDER BY nombre")
    return render_template("historial.html", movimientos=movimientos, filtros=filtros, usuarios=usuarios)


@app.route("/reporte.csv")
def reporte():
    """Descarga todas las placas en un CSV que se abre con Excel."""
    bloqueo = revisar_acceso("jefe")
    if bloqueo:
        return bloqueo
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=";")
    escritor.writerow(["imei", "estado", "observacion", "fecha_registro"])
    for p in db.consultar("SELECT * FROM placas ORDER BY fecha_registro"):
        escritor.writerow([p["imei"], ESTADOS[p["estado"]], p["observacion"] or "",
                           p["fecha_registro"].strftime("%d/%m/%Y %H:%M")])
    return Response("﻿" + salida.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=reporte_placas.csv"})


@app.route("/usuarios", methods=["GET", "POST"])
def usuarios():
    bloqueo = revisar_acceso("jefe")
    if bloqueo:
        return bloqueo
    if request.method == "POST":
        usuario = request.form["usuario"].strip().lower()
        nombre = request.form["nombre"].strip()
        dni, error_dni = validar_dni(request.form["dni"])
        clave = request.form["clave"]
        rol = request.form["rol"]
        if not usuario or not nombre or len(clave) < 6 or rol not in ("operario", "jefe"):
            flash("Complete todos los campos (contraseña de al menos 6 caracteres).", "danger")
        elif error_dni:
            flash(error_dni, "danger")
        elif db.consultar_uno("SELECT id FROM usuarios WHERE usuario = %s", (usuario,)):
            flash("Ese nombre de usuario ya existe.", "danger")
        elif db.consultar_uno("SELECT id FROM usuarios WHERE dni = %s", (dni,)):
            flash("Ya existe un usuario con ese DNI.", "danger")
        else:
            db.ejecutar(
                "INSERT INTO usuarios (usuario, nombre, dni, clave_hash, rol) VALUES (%s, %s, %s, %s, %s)",
                (usuario, nombre, dni, generate_password_hash(clave), rol),
            )
            flash(f"Usuario {usuario} creado.", "success")
        return redirect(url_for("usuarios"))
    lista = db.consultar("SELECT id, usuario, nombre, dni, rol, activo FROM usuarios ORDER BY id")
    return render_template("usuarios.html", usuarios=lista)


@app.route("/usuarios/<int:usuario_id>/activo", methods=["POST"])
def cambiar_activo(usuario_id):
    """Deshabilita o vuelve a habilitar un usuario. Su historial no se borra."""
    bloqueo = revisar_acceso("jefe")
    if bloqueo:
        return bloqueo
    if usuario_id == session["usuario_id"]:
        flash("No puede deshabilitar su propio usuario.", "warning")
    else:
        # NOT activo invierte el valor; al deshabilitar también se cierra su sesión
        db.ejecutar("UPDATE usuarios SET activo = NOT activo, sesion_token = NULL WHERE id = %s", (usuario_id,))
        flash("Se actualizó el acceso del usuario.", "success")
    return redirect(url_for("usuarios"))


# ---------------------------------------------------------------- Inicio del servidor

if __name__ == "__main__":
    from waitress import serve
    puerto = int(os.environ.get("PORT", 5000))
    print(f"Sistema listo. Abra en el navegador: http://localhost:{puerto}")
    serve(app, host="0.0.0.0", port=puerto)  # 0.0.0.0 = accesible desde la red local
