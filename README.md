# Prototipo: Sistema de registro de inventario de placas GPS

Prototipo de demostración para **LABOTEC PERU S.A.C.** Es una aplicación web que registra
cada placa GPS por su **IMEI** y sigue su estado durante la producción:

**SOLDADURA → REPARACIÓN → VERIFICACIÓN → TERMINADA OK / PÉRDIDA TOTAL**

## ¿Qué hace?

| Función | Quién la usa |
|---|---|
| Iniciar sesión con usuario y contraseña (guardada cifrada). Un usuario solo puede tener una sesión abierta: si entra en otro equipo, la anterior se cierra | Todos |
| Protección CSRF: cada formulario lleva un código oculto para que no pueda enviarse desde otra página | Automático |
| Registrar una placa por IMEI, en estado Soldadura o Reparación: con lector QR/USB, con el botón "Leer QR" (foto en el celular o imagen en la PC) o escribiendo los 15 dígitos. Del QR del módem (`IMEI;MPN;código`) solo se toma el IMEI | Operario y jefe |
| Validar el IMEI: 15 dígitos, dígito de control (Luhn) y que no esté repetido | Automático |
| Botón "Generar IMEI de prueba" (crea un IMEI válido que no esté registrado) | Operario y jefe |
| Buscar placas y cambiar su estado (solo cambios permitidos) | Operario y jefe |
| Importar el CSV de Serial Port Tester | Operario y jefe |
| Panel: placas por estado, % buenas y % pérdida total, reporte para Excel | Jefe |
| Historial de todos los cambios con filtros (IMEI, estado, usuario, origen, fechas) y gestión de usuarios (con DNI; deshabilitar sin borrar su historial) | Jefe |

**Usuarios de demostración** (también aparecen en la pantalla de inicio):

| Usuario | Contraseña | Rol |
|---|---|---|
| jefe | jefe123 | jefe |
| operario1 | operario123 | operario |
| operario2 | operario123 | operario |

Al iniciar por primera vez, el sistema crea las tablas y carga 40 placas de ejemplo.

## Demo en internet y versión para la red local

Este proyecto está preparado para la instalación en la red local de la empresa
(Python + Flask + PostgreSQL + Waitress en una PC servidor). Para poder mostrarlo,
también se publicó una **demo en internet** (Render + Neon). En el código, las partes
que existen solo para esa demo están marcadas con **`[SOLO DEMO]`**:

| Parte | Por qué es solo de la demo | En la red local |
|---|---|---|
| `render.yaml` | Configura la publicación en Render | No se usa; Waitress inicia con Windows |
| `DATABASE_URL` hacia Neon | La base de la demo está en la nube | Apunta al PostgreSQL del servidor (localhost) |
| Página `/salud` | Mantiene despierta la demo en Render | No hace falta |
| Tarjeta "Accesos de prueba" del login | Facilita probar la demo | Se elimina |
| Botón "Generar IMEI de prueba" | Permite probar sin una placa real | Se elimina; el IMEI se lee del QR |
| `semilla.py` (datos de ejemplo) | Llena la demo con placas de muestra | La base empieza vacía, solo con el jefe |

Todo lo demás (registro, validación del IMEI, estados, importación de CSV, historial,
panel, usuarios y seguridad) funciona igual en ambos casos.

## ¿Qué hay en cada archivo?

| Archivo | Para qué sirve |
|---|---|
| `app.py` | Las pantallas del sistema (cada `@app.route` es una página) |
| `validaciones.py` | Validación del IMEI (Luhn) y los estados permitidos |
| `db.py` | Conexión a la base de datos PostgreSQL |
| `schema.sql` | Las 3 tablas: `usuarios`, `placas`, `movimientos` |
| `semilla.py` | Usuarios y placas de ejemplo |
| `templates/` | Las páginas HTML (Jinja2 + Bootstrap 5) |
| `static/bootstrap/` | Bootstrap 5 guardado en el proyecto (no necesita internet) |
| `static/estilo.css` | Colores (lavanda, negro y el morado del logo), bordes y fuentes (Verdana, Tahoma, Trebuchet MS) |
| `static/logo.png` | Logo de LABOTEC (y `logo_nube.png`, versión pequeña para la barra superior) |
| `static/qr/` | Lectura de QR en el navegador (librería jsQR, licencia libre Apache 2.0) |
| `ejemplos/` | Un CSV de ejemplo de Serial Port Tester para probar la importación |
| `render.yaml` | Configuración para publicarlo en Render |
| `iniciar.bat` | Inicia el sistema en Windows con doble clic |

### Formato del CSV de Serial Port Tester

Columnas `imei`, `estado` y, opcional, `observacion` (se ignoran las demás, como `fecha`).
Puede ir separado por `;` o por `,`. Ejemplo:

```
fecha;imei;estado;observacion
05/12/2026 09:10;861234501000015;Verificación;Reparado puerto USB
05/12/2026 10:40;861234501000148;Pérdida total;Pistas rotas
```

---

## Parte 1: Abrirlo y ver el código en Visual Studio Code (Windows)

1. Descomprime `prototipo-labotec.zip` en una carpeta (por ejemplo, en Documentos).
2. Abre Visual Studio Code → **Archivo → Abrir carpeta…** → elige la carpeta `prototipo-labotec`.
3. Si VS Code sugiere instalar la extensión **Python**, acepta.

Si algunas palabras de `import` salen subrayadas, no es un error del código: solo falta
instalar Python y las librerías. Se arregla con la Parte 2 (después cierra y vuelve a abrir VS Code).

## Parte 2: Correrlo en tu computadora (Windows)

**Solo la primera vez:**

1. Instala Python 3.12 o más nuevo desde <https://www.python.org/downloads/>.
   En la primera pantalla del instalador **marca la casilla "Add python.exe to PATH"**.
2. Necesitas una base de datos. Lo más fácil es usar la misma de Neon (ver Parte 3, pasos 1 a 4).
   Copia la dirección de conexión de Neon.
3. En la carpeta del proyecto crea un archivo de texto llamado **`base_de_datos.txt`**
   y pega dentro esa dirección en una sola línea (empieza con `postgresql://`). Guarda.

**Cada vez que quieras usarlo:**

4. Haz doble clic en **`iniciar.bat`**. La primera vez tarda unos minutos porque instala las librerías.
5. Se abre el navegador en <http://localhost:5000>. Si dice que no carga, espera unos segundos y actualiza.
6. Para apagarlo, cierra la ventana negra.

> Otras computadoras de la misma red pueden entrar con `http://IP-de-tu-PC:5000`
> (Windows puede preguntar si permites el acceso: elige "Redes privadas").

## Parte 3: Publicarlo en internet gratis (Neon + Render)

Ambos servicios tienen plan gratis y no piden tarjeta. **Nunca elijas un plan de pago.**

### A. Base de datos en Neon

1. Entra a <https://neon.com> → **Sign up** → **Continue with GitHub**.
2. Crea un proyecto: nombre `labotec`, versión de Postgres la que salga por defecto,
   región **AWS US East 2 (Ohio)** (la misma zona que usa Render en `render.yaml`).
3. En el panel del proyecto, haz clic en **Connect**.
4. Copia la dirección que aparece (**Connection string**). Se ve así:
   `postgresql://neondb_owner:xxxx@ep-xxxx.us-east-1.aws.neon.tech/neondb?sslmode=require...`
   Guárdala, es como una contraseña: no la publiques.

### B. Página web en Render

1. Entra a <https://render.com> → **Get Started** → **GitHub**.
2. Arriba a la derecha: **New + → Blueprint**.
3. Conecta tu cuenta de GitHub si lo pide y elige el repositorio **prototipo-labotec**.
4. Render lee el archivo `render.yaml`. Te pedirá el valor de **DATABASE_URL**:
   pega la dirección de Neon del paso A.4.
5. Clic en **Apply** (o **Deploy Blueprint**). Espera de 3 a 5 minutos.
6. Entra al servicio **prototipo-labotec**. Arriba verás tu dirección, por ejemplo
   `https://prototipo-labotec.onrender.com`. ¡Listo!

**Importante del plan gratis:** si nadie entra en 15 minutos, la página "se duerme" y la primera
visita tarda cerca de 1 minuto en despertar. Antes de una exposición, ábrela unos minutos antes.

Si cambias algo en el código de GitHub, Render lo vuelve a publicar solo.

### ¿Algo falló?

- En Render, abre el servicio → **Logs**: ahí aparece el error.
- `password authentication failed` o `could not translate host name`: la dirección de Neon
  está mal copiada. Corrígela en Render → **Environment** → `DATABASE_URL` → **Save**.
