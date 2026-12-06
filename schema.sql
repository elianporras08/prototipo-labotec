-- Tablas del sistema de inventario de placas GPS.
-- "IF NOT EXISTS" permite ejecutar este archivo varias veces sin error.

-- Usuarios que entran al sistema (operarios y jefe)
CREATE TABLE IF NOT EXISTS usuarios (
    id         SERIAL PRIMARY KEY,
    usuario    VARCHAR(30) UNIQUE NOT NULL,
    nombre     VARCHAR(80) NOT NULL,
    clave_hash TEXT NOT NULL,              -- la contraseña se guarda cifrada (hash)
    rol        VARCHAR(10) NOT NULL CHECK (rol IN ('operario', 'jefe'))
);

-- Una fila por cada placa GPS, identificada por su IMEI (no se puede repetir)
CREATE TABLE IF NOT EXISTS placas (
    id             SERIAL PRIMARY KEY,
    imei           CHAR(15) UNIQUE NOT NULL,
    estado         VARCHAR(15) NOT NULL DEFAULT 'SOLDADURA'
                   CHECK (estado IN ('SOLDADURA', 'REPARACION', 'VERIFICACION',
                                     'TERMINADA_OK', 'PERDIDA_TOTAL')),
    observacion    TEXT,
    fecha_registro TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    registrado_por INTEGER REFERENCES usuarios(id)
);

-- Historial: cada cambio de estado queda guardado con usuario y fecha
CREATE TABLE IF NOT EXISTS movimientos (
    id              SERIAL PRIMARY KEY,
    placa_id        INTEGER NOT NULL REFERENCES placas(id),
    estado_anterior VARCHAR(15),           -- vacío cuando la placa recién se registra
    estado_nuevo    VARCHAR(15) NOT NULL,
    observacion     TEXT,
    origen          VARCHAR(10) NOT NULL DEFAULT 'MANUAL',  -- MANUAL o CSV
    usuario_id      INTEGER REFERENCES usuarios(id),
    fecha           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Columnas agregadas después (ADD COLUMN IF NOT EXISTS no falla si ya existen)
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS dni CHAR(8) UNIQUE;               -- DNI de 8 dígitos
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS activo BOOLEAN NOT NULL DEFAULT TRUE;  -- FALSE = deshabilitado
ALTER TABLE usuarios ADD COLUMN IF NOT EXISTS sesion_token TEXT;                -- sesión vigente (una por usuario)
