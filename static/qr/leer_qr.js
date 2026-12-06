// Lectura del código QR desde una foto o una imagen, sin internet.
// Usa la librería jsQR (archivo jsQR.js en esta misma carpeta).
// El QR del módem trae "IMEI;MPN;otro código": solo se toma el IMEI (lo que va antes del primer ";").

const botonQR = document.getElementById("boton-qr");
const archivoQR = document.getElementById("archivo-qr");
const campoIMEI = document.getElementById("campo-imei");
const mensajeQR = document.getElementById("mensaje-qr");

// Al presionar "Leer QR" se abre la cámara (celular) o el selector de imágenes (PC)
botonQR.addEventListener("click", function () {
  archivoQR.click();
});

archivoQR.addEventListener("change", function () {
  const archivo = archivoQR.files[0];
  if (!archivo) return;
  mensajeQR.textContent = "Leyendo el código QR...";

  const imagen = new Image();
  imagen.onload = function () {
    const texto = buscarQR(imagen);
    if (texto) {
      const imei = texto.split(";")[0].replace(/\D/g, "");  // solo los números antes del primer ";"
      campoIMEI.value = imei;
      mensajeQR.textContent = "QR leído. IMEI: " + imei + ". Revise y presione Registrar.";
      campoIMEI.focus();
    } else {
      mensajeQR.textContent = "No se encontró un código QR. Tome la foto más cerca y con buena luz.";
    }
    archivoQR.value = "";  // permite volver a elegir la misma imagen
  };
  imagen.src = URL.createObjectURL(archivo);
});

// Intenta leer el QR con la imagen en varios tamaños: achicar una foto borrosa ayuda a leerla
function buscarQR(imagen) {
  const tamanos = [1600, 1000, 800, 600, 400, 300, 250];
  for (const maximo of tamanos) {
    const escala = Math.min(1, maximo / Math.max(imagen.width, imagen.height));
    const lienzo = document.createElement("canvas");
    lienzo.width = Math.round(imagen.width * escala);
    lienzo.height = Math.round(imagen.height * escala);
    const contexto = lienzo.getContext("2d");
    contexto.drawImage(imagen, 0, 0, lienzo.width, lienzo.height);
    const datos = contexto.getImageData(0, 0, lienzo.width, lienzo.height);
    const resultado = jsQR(datos.data, datos.width, datos.height, { inversionAttempts: "attemptBoth" });
    if (resultado) return resultado.data;
  }
  return null;
}
