
# ============================================================
# MEDIDOR DE RESISTENCIAS ESP32-S3 + OLLAMA
#
# GPIO 1: entrada analogica del circuito
# GPIO 5, 6, 7, 8 y 9: escalas de medicion
# GPIO 11: pulsador conectado a GND
# datos.json: base de valores comerciales
#
# En cada pulsacion:
# 1. Mide la resistencia.
# 2. Busca el valor comercial superior en datos.json.
# 3. Consulta obligatoriamente a Ollama.
# 4. Muestra la medicion y el valor comercial.
# ============================================================

import network
import json
import socket
from machine import Pin, ADC
from time import sleep_ms


# ------------------------------------------------------------
# 1. CONFIGURACION WIFI Y OLLAMA
# ------------------------------------------------------------

WIFI = "TeleCentro-2c0c"
CLAVE = "KTNZYGZETYXM"

# IP de la PC donde esta instalado Ollama.
IP_PC = "192.168.0.111"
PUERTO = 11434

# Modelo instalado en Ollama.
MODELO = "qwen2.5:3b"


# ------------------------------------------------------------
# 2. PARAMETROS DE MEDICION
# ------------------------------------------------------------

V_EXC = 3.280
ADC_MIN = 265
ADC_MAX = 3225
MUESTRAS = 12
TIEMPO_ESTABILIZACION = 20


# ------------------------------------------------------------
# 3. CONFIGURAR ADC Y PULSADOR
# ------------------------------------------------------------

# Leer la tension analogica por GPIO 1.
adc = ADC(Pin(1))
adc.atten(ADC.ATTN_11DB)

# Pulsador entre GPIO 11 y GND.
# Suelto = 1. Presionado = 0.
pulsador = Pin(11, Pin.IN, Pin.PULL_UP)


# ------------------------------------------------------------
# 4. RESISTENCIAS DE REFERENCIA
# ------------------------------------------------------------

ESCALAS = [
    (5, 464),
    (6, 2164),
    (7, 9900),
    (8, 46300),
    (9, 265300)
]

# Configurar inicialmente las escalas como entradas.
pines = {}

for gpio, rref in ESCALAS:
    pines[gpio] = Pin(gpio, Pin.IN)


# ------------------------------------------------------------
# 5. DESACTIVAR LAS ESCALAS
# ------------------------------------------------------------

def desactivar_escalas():
    for gpio, rref in ESCALAS:
        pines[gpio].init(Pin.IN)


# ------------------------------------------------------------
# 6. CONVERTIR CUENTAS ADC A VOLTIOS
# ------------------------------------------------------------

def adc_a_voltios(n):
    voltaje = (
        -2.09174616e-8 * n**2
        + 9.05325625e-4 * n
        - 0.00144014
    )

    return voltaje


# ------------------------------------------------------------
# 7. MEDIR LA TENSION DE UNA ESCALA
# ------------------------------------------------------------

def medir_adc(gpio):
    # Desactivar las demas escalas.
    desactivar_escalas()

    # Activar la escala seleccionada.
    pines[gpio].init(Pin.OUT)
    pines[gpio].value(1)

    # Esperar a que se estabilice el circuito.
    sleep_ms(TIEMPO_ESTABILIZACION)

    suma = 0

    # Promediar varias lecturas del ADC.
    for i in range(MUESTRAS):
        suma = suma + adc.read()
        sleep_ms(2)

    promedio = suma / MUESTRAS

    # Desactivar la escala al terminar.
    desactivar_escalas()

    return promedio


# ------------------------------------------------------------
# 8. CALCULAR LA RESISTENCIA DESCONOCIDA
# ------------------------------------------------------------

def medir_resistencia():
    mejor_resistencia = None
    mejor_distancia = 1000000

    # Probar cada resistencia de referencia.
    for gpio, rref in ESCALAS:
        cuentas = medir_adc(gpio)

        # Comprobar que la lectura sea valida.
        if cuentas >= ADC_MIN and cuentas <= ADC_MAX:
            voltaje = adc_a_voltios(cuentas)

            if voltaje > 0 and voltaje < V_EXC:

                # Elegir la tension mas cercana a V_EXC / 2.
                distancia = abs(voltaje - V_EXC / 2)

                if distancia < mejor_distancia:

                    # Formula del divisor de tension:
                    # Rx = Rref * Vout / (Vexc - Vout)
                    rx = rref * voltaje / (V_EXC - voltaje)

                    if rx > 0:
                        mejor_resistencia = rx
                        mejor_distancia = distancia

    desactivar_escalas()

    if mejor_resistencia is None:
        return None

    return round(mejor_resistencia, 2)


# ------------------------------------------------------------
# 9. CARGAR datos.json
# ------------------------------------------------------------

def cargar_db():
    # Leer la base de datos guardada en el ESP32.
    with open("datos.json", "r") as archivo:
        db = json.load(archivo)

    # Obtener los valores comerciales.
    comerciales = db["valores_comerciales_ohms"]
    comerciales.sort()

    # Obtener la tolerancia configurada en el archivo.
    tolerancia = db["tolerancia_porcentaje"]

    return comerciales, tolerancia


# ------------------------------------------------------------
# 10. BUSCAR EL COMERCIAL SUPERIOR
# ------------------------------------------------------------

def elegir_comercial(resistencia, comerciales):
    # Recorrer los valores de menor a mayor.
    for valor in comerciales:

        # Seleccionar el primero igual o superior a la medicion.
        if valor >= resistencia:
            return valor

    return None


# ------------------------------------------------------------
# 11. FORMATEAR LOS VALORES
# ------------------------------------------------------------

def formato_resistencia(valor):
    if valor is None:
        return "Ninguno"

    # Convertir a megaohmios.
    if valor >= 1000000:
        numero = round(valor / 1000000, 2)
        unidad = " MOhm"

    # Convertir a kiloohmios.
    elif valor >= 1000:
        numero = round(valor / 1000, 2)
        unidad = " kOhm"

    # Mantener en ohmios.
    else:
        numero = round(valor, 2)
        unidad = " Ohm"

    texto = str(numero)

    if texto.endswith(".0"):
        texto = texto[:-2]

    return texto + unidad


# ------------------------------------------------------------
# 12. CONECTAR AL WIFI
# ------------------------------------------------------------

def conectar_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)

    if not wlan.isconnected():
        wlan.connect(WIFI, CLAVE)

        intentos = 0

        # Esperar hasta 30 segundos por la conexion.
        while not wlan.isconnected() and intentos < 30:
            sleep_ms(1000)
            intentos = intentos + 1

    if wlan.isconnected():
        print("Wi-Fi conectado")
    else:
        raise Exception("No se pudo conectar al Wi-Fi")


# ------------------------------------------------------------
# 13. CONSULTAR OBLIGATORIAMENTE A OLLAMA
# ------------------------------------------------------------

def consultar_ollama(resistencia, comercial, tolerancia):

    # Calcular el error porcentual respecto del comercial.
    if comercial is not None and comercial > 0:
        error = abs(comercial - resistencia) / comercial * 100
    else:
        error = None

    # Enviar a Ollama los datos calculados por el ESP32.
    prompt = (
        "Analiza esta medicion de una resistencia. "
        "Resistencia medida: " + str(resistencia) + " ohmios. "
        "Valor comercial superior de la base de datos: "
        + str(comercial) + " ohmios. "
        "Error porcentual respecto al comercial: "
        + str(error) + "%. "
        "Tolerancia permitida: " + str(tolerancia) + "%. "
        "Indica si el error cumple la tolerancia. "
        "Utiliza los datos proporcionados y no inventes valores."
    )

    # Crear el mensaje para la API de Ollama.
    datos = {
        "model": MODELO,
        "prompt": prompt,
        "stream": False,
        "options": {
            "num_predict": 80
        }
    }

    cuerpo = json.dumps(datos).encode()

    conexion = None

    try:
        # Abrir la conexion con la PC.
        conexion = socket.socket()
        conexion.settimeout(30)
        conexion.connect((IP_PC, PUERTO))

        # Preparar la solicitud HTTP.
        encabezado = (
            "POST /api/generate HTTP/1.1\r\n"
            "Host: " + IP_PC + ":" + str(PUERTO) + "\r\n"
            "Content-Type: application/json\r\n"
            "Content-Length: " + str(len(cuerpo)) + "\r\n"
            "Connection: close\r\n"
            "\r\n"
        )

        # Enviar encabezado y contenido a Ollama.
        conexion.send(encabezado.encode())
        conexion.send(cuerpo)

        # Recibir la respuesta completa.
        respuesta = b""

        while True:
            bloque = conexion.recv(1024)

            if not bloque:
                break

            respuesta = respuesta + bloque

        # Separar encabezados HTTP del contenido JSON.
        separador = respuesta.find(b"\r\n\r\n")

        if separador < 0:
            raise Exception("Respuesta HTTP no valida")

        contenido = respuesta[separador + 4:]

        # Verificar que Ollama haya respondido correctamente.
        encabezados = respuesta[:separador].decode()

        if "200" not in encabezados.split("\r\n")[0]:
            raise Exception("Ollama no respondio correctamente")

        # Interpretar la respuesta JSON de Ollama.
        resultado = json.loads(contenido.decode())

        # Comprobar que la respuesta incluya la explicacion.
        if "response" not in resultado:
            raise Exception("Respuesta de Ollama incompleta")

        # La respuesta se utiliza para confirmar que la consulta
        # se realizo, pero no se imprime en la consola.
        return resultado["response"]

    finally:
        # Cerrar la conexion incluso si ocurre un error.
        if conexion is not None:
            conexion.close()


# ------------------------------------------------------------
# 14. PROGRAMA PRINCIPAL
# ------------------------------------------------------------

try:
    # Conectarse a la red Wi-Fi.
    conectar_wifi()

    # Cargar los valores comerciales y la tolerancia.
    comerciales, tolerancia = cargar_db()

    # Indicar que se puede iniciar una medicion.
    print("Toque el pulsador para medir")

    while True:

        # Detectar la pulsacion.
        if pulsador.value() == 0:
            sleep_ms(40)

            # Confirmar que no sea un rebote.
            if pulsador.value() == 0:

                # Medir la resistencia conectada.
                resistencia = medir_resistencia()

                if resistencia is not None:

                    # Buscar el comercial superior.
                    comercial = elegir_comercial(
                        resistencia,
                        comerciales
                    )

                    # Consultar Ollama antes de mostrar el resultado.
                    # Si Ollama falla, se producira un error y no
                    # se mostrara el resultado como si se hubiera
                    # realizado la consulta.
                    consultar_ollama(
                        resistencia,
                        comercial,
                        tolerancia
                    )

                    # Mostrar unicamente los dos valores solicitados.
                    print(
                        "Medido:",
                        formato_resistencia(resistencia)
                    )

                    print(
                        "Comercial:",
                        formato_resistencia(comercial)
                    )

                else:
                    # No existe una medicion valida.
                    print("Medido: fuera de rango")
                    print("Comercial: Ninguno")

                # Esperar hasta que se suelte el pulsador.
                while pulsador.value() == 0:
                    sleep_ms(20)

                # Reducir posibles rebotes al soltar.
                sleep_ms(40)

finally:
    # Desactivar las escalas al finalizar el programa.
    desactivar_escalas()

