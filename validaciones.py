# Reglas del negocio: validación del IMEI y estados de la placa.
import random

# Estados posibles. A la izquierda el código guardado, a la derecha el texto visible.
ESTADOS = {
    "SOLDADURA": "Soldadura",
    "REPARACION": "Reparación",
    "VERIFICACION": "Verificación",
    "TERMINADA_OK": "Terminada OK",
    "PERDIDA_TOTAL": "Pérdida total",
}

# A qué estados se puede pasar desde cada estado.
SIGUIENTES = {
    "SOLDADURA": ["REPARACION"],
    "REPARACION": ["VERIFICACION", "PERDIDA_TOTAL"],
    "VERIFICACION": ["TERMINADA_OK", "REPARACION", "PERDIDA_TOTAL"],
    "TERMINADA_OK": [],     # estado final
    "PERDIDA_TOTAL": [],    # estado final
}


def luhn_valido(numero):
    """Revisa el dígito de control con el algoritmo de Luhn.

    Desde la derecha, se duplica un dígito sí y otro no. Si al duplicar
    sale más de 9, se le resta 9. La suma total debe terminar en 0.
    """
    suma = 0
    for posicion, caracter in enumerate(reversed(numero)):
        digito = int(caracter)
        if posicion % 2 == 1:
            digito = digito * 2
            if digito > 9:
                digito = digito - 9
        suma = suma + digito
    return suma % 10 == 0


# [SOLO DEMO] Generador de IMEI de prueba (en la planta se lee el QR real del módem)
def generar_imei():
    """Crea un IMEI de prueba válido: 8 dígitos de TAC + 6 de serie + dígito de control.

    Sirve para la demostración, cuando no se tiene una placa real a la mano.
    """
    tac = "86123460"                                  # TAC de ejemplo (8 dígitos)
    serie = str(random.randint(0, 999999)).zfill(6)   # 6 dígitos al azar
    base = tac + serie
    for control in range(10):                         # se busca el dígito que cumple Luhn
        if luhn_valido(base + str(control)):
            return base + str(control)


def validar_imei(texto):
    """Limpia y valida un IMEI escrito a mano o leído por el lector QR/USB.

    Devuelve (imei, error). Si todo está bien, error es None.
    """
    texto = texto or ""
    # El QR del módem trae "IMEI;MPN;otro código": solo se usa lo que va antes del primer ";"
    texto = texto.split(";")[0]
    # Se quitan espacios, guiones y cualquier carácter que no sea número
    imei = "".join(c for c in texto if c.isdigit())

    if imei == "":
        return imei, "Ingrese o escanee un IMEI."
    if len(imei) != 15:
        return imei, f"El IMEI debe tener 15 dígitos (se leyeron {len(imei)})."
    if not luhn_valido(imei):
        return imei, "El IMEI no es válido: el dígito de control no coincide (revise la digitación)."
    return imei, None


def validar_dni(texto):
    """El DNI peruano tiene 8 dígitos. Devuelve (dni, error)."""
    dni = (texto or "").strip()
    if len(dni) != 8 or not dni.isdigit():
        return dni, "El DNI debe tener 8 dígitos."
    return dni, None


def leer_estado(texto):
    """Convierte un texto como 'Terminada OK' o 'pérdida total' en su código.

    Sirve para leer los estados que vienen en el CSV. Devuelve None si no lo reconoce.
    """
    limpio = (texto or "").strip().upper()
    for con_tilde, sin_tilde in [("Á", "A"), ("É", "E"), ("Í", "I"), ("Ó", "O"), ("Ú", "U")]:
        limpio = limpio.replace(con_tilde, sin_tilde)
    limpio = limpio.replace(" ", "_")
    if limpio in ESTADOS:
        return limpio
    if limpio in ("OK", "TERMINADA"):
        return "TERMINADA_OK"
    if limpio in ("PERDIDA", "FALLA_TOTAL"):
        return "PERDIDA_TOTAL"
    return None
