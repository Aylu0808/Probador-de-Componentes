import network, json, socket
from machine import Pin, ADC, UART, lightsleep
from time import sleep_ms, ticks_ms, ticks_us, ticks_diff
import time
import esp32

# =====================================================
# PANTALLA DWIN
# =====================================================

uart = UART(1, baudrate=115200, tx=38, rx=39)

contador = 0
modo_pendiente = None
ocupado = False
medir_pendiente = False

# RESISTENCIAS: paginas 2 a 11
pagina_secuencia = 2
VP_MEDIR = 0x0201

# CAPACITORES RC: paginas 28 a 37
VP_MEDIR_28 = 0x1C01
pagina_cap_secuencia = 28

# NUEVO PICO: PICOCAPACITORES: paginas 41 a 50
VP_INICIAR_PICO = 0x0103   # boton que inicia picocapacitores (ajustar si es otro)
VP_MEDIR_PICO = 0x2901
pagina_pico_secuencia = 41

# NUEVO PICO: PAGINA 52: DIEZ MEDICIONES DE PICOCAPACITORES
# 10 campos de 8 bytes, VP de a 4 palabras (En DGUS: Text Length = 8)
# ANTISOLAPE: la direccion de cada campo es VP_PICO_BASE + PASO_PICO * i
# y su largo es PASO_PICO * 2 bytes. Los 10 controles de texto de la
# pagina 52 en DGUS TIENEN que tener exactamente estos VP:
#   B401, B405, B409, B40D, B411, B415, B419, B41D, B421, B425
# Si en DGUS los pusiste con otro salto, cambia PASO_PICO por ese salto.
PRUEBA_PAGINA52 = False  # al arrancar muestra A12345..J12345 en pag 52
VP_PICO_BASE = 0xB401
PASO_PICO = 4
CAMPOS_PICO = [
    (VP_PICO_BASE + PASO_PICO * i, PASO_PICO * 2)
    for i in range(10)
]
mediciones_pico_dwin = []

# NUEVO PAGINA 53: RESULTADOS DE PICOCAPACITORES
# 3 campos de 12 bytes, VP de a 6 palabras (igual que la pagina 40)
# En DGUS: Text Length = 12 en los 3 controles
VP_RESULTADOS_PICO = 0x3401   # boton que pasa a la pagina 53
CAMPOS_RES_PICO = [
    (0xB501, 12),   # promedio
    (0xB507, 12),   # valor comercial
    (0xB50D, 12)    # COINCIDE / NO COINCIDE
]
resultado_pico_dwin = None
ollama_pico_listo = False

# DIODOS: paginas 15 a 24 = medicion (boton 0F01 mide y pasa de pagina)
#         pagina 25 = fin de las mediciones (boton 1901 -> pagina 26)
#         pagina 26 = los 10 valores medidos (boton 1A01 -> pagina 27)
#         pagina 27 = resultado del lote (boton 1B01 -> pagina 1)
VP_INICIAR_DIODOS = 0x0101   # boton que inicia diodos (ajustar si es otro)
VP_MEDIR_DIODO = 0x0F01
VP_DIODOS_25_A_26 = 0x1901   # ajustar si tu boton de la pagina 25 es otro
VP_DIODOS_26_A_27 = 0x1A01   # ajustar si tu boton de la pagina 26 es otro
pagina_diodo_secuencia = 15

# PAGINA 26: 10 valores con los VP que tenes en DGUS
# (mismo esquema que la pagina 13 de resistencias).
# El largo de cada campo es el espacio hasta el VP siguiente:
#   (VP, largo en bytes) -> Text Length en DGUS
CAMPOS_DIODOS = [
    (0x9A01, 8),
    (0x9A05, 8),
    (0x9A09, 12),
    (0x9A0F, 12),
    (0x9A15, 16),
    (0x9A1D, 16),
    (0x9A25, 20),
    (0x9A2F, 20),
    (0x9A39, 24),
    (0x9A45, 24)
]

# PAGINA 27: promedio, comercial y coincide, 12 caracteres cada uno
# En DGUS: 9B01, 9B07, 9B0D con Text Length = 12
CAMPOS_RES_DIODO = [
    (0x9B01, 12),   # promedio
    (0x9B07, 12),   # tipo comercial
    (0x9B0D, 12)    # COINCIDE / NO COINCIDE
]

mediciones_diodo_dwin = []
resultado_diodo_dwin = None
ollama_diodos_listo = False

# BOTONES QUE VUELVEN A LA PAGINA 1
# (0x3501 tambien es el boton de la pagina 53 que vuelve a la pagina 1)
VP_VOLVER_1 = (0x0E01, 0x2801, 0x1B01, 0x3501)

# PAGINA 39: DIEZ MEDICIONES DE CAPACITORES
# ARREGLADO: 10 campos de 8 bytes, VP de a 4 palabras (no se pisan)
# En DGUS: Text Length = 8 en los 10 controles
CAMPOS_CAP = [(0xA701 + 4 * i, 8) for i in range(10)]

# PAGINA 13: DIEZ MEDICIONES DE RESISTENCIAS
mediciones_dwin = []

CAMPOS_DWIN = [
    (0x8D01, 8),
    (0x8D05, 8),
    (0x8D09, 12),
    (0x8D0F, 12),
    (0x8D15, 16),
    (0x8D1D, 16),
    (0x8D25, 20),
    (0x8D2F, 20),
    (0x8D39, 24),
    (0x8D45, 24)
]

# PAGINA 14: RESULTADOS DE RESISTENCIAS
CAMPOS_RES = [
    (0x8E01, 8),
    (0x8E07, 8),
    (0x8E0D, 12)
]

resultado_dwin = None
ollama_resistencias_listo = False

# PAGINA 40: RESULTADOS DE CAPACITORES RC
# ARREGLADO: 3 campos de 12 bytes, VP de a 6 palabras (no se pisan)
# En DGUS: Text Length = 12 en los 3 controles
CAMPOS_RES_CAP = [
    (0xA801, 12),
    (0xA807, 12),
    (0xA80D, 12)
]

mediciones_cap_dwin = []
resultado_cap_dwin = None
ollama_capacitores_listo = False


# =====================================================
# SLEEP MODE (EL ESP32 SE DUERME DE VERDAD)
# =====================================================
# Si nadie toca un boton durante TIEMPO_INACTIVIDAD_MS:
#   1) la pantalla baja a BRILLO_BAJO
#   2) el ESP32 entra en lightsleep (se congela, mantiene las variables)
# Al tocar cualquier boton de cualquier pagina, la pantalla manda datos
# por su TX, el ESP32 se despierta y el brillo vuelve a BRILLO_ALTO.
#
# CABLEADO: el TX de la pantalla tiene que ir al GPIO 39 (UART, como
# ahora) Y TAMBIEN al PIN_DESPERTAR (un cable mas, en paralelo).
# El GPIO 39 no puede despertar al ESP32-S3; solo los GPIO 0 a 21.
# GPIO 13 esta libre en este programa.
#
# El ESP32 solo se duerme cuando no esta midiendo (en la pagina de
# inicio o mirando resultados). Mientras espera un toque para medir,
# solo baja el brillo.

TIEMPO_INACTIVIDAD_MS = 60000   # 1 minuto sin tocar
BRILLO_ALTO = 100               # brillo normal (0 a 100)
BRILLO_BAJO = 5               # brillo en reposo (0 = apagada; 1 a 5 puede titilar)

PIN_DESPERTAR = 13              # GPIO 0 a 21, unido al TX de la pantalla

# False: desactiva por completo el modo reposo (para probar)
USAR_SLEEP = True

pin_despertar = Pin(PIN_DESPERTAR, Pin.IN, Pin.PULL_UP)   # PULL_UP: evita que se despierte solo por ruido
esp32.wake_on_ext0(pin=pin_despertar, level=esp32.WAKEUP_ALL_LOW)

ultimo_toque = time.ticks_ms()
pantalla_dormida = False


def verificar_inactividad(permitir_dormir=True):
    global pantalla_dormida
    global ultimo_toque

    if not USAR_SLEEP:
        return

    tiempo_transcurrido = time.ticks_diff(
        time.ticks_ms(), ultimo_toque
    )

    if tiempo_transcurrido < TIEMPO_INACTIVIDAD_MS:
        return

    if not permitir_dormir:
        # Midiendo: solo baja el brillo (despierta con el proximo toque)
        if not pantalla_dormida:
            print("\n[ESP32] Sin toques: baja el brillo de la pantalla")
            ajustar_brillo(BRILLO_BAJO)
            pantalla_dormida = True
        return

    print("\n[ESP32] Sin toques: baja el brillo y entra en Light Sleep")
    ajustar_brillo(BRILLO_BAJO)
    sleep_ms(100)              # deja salir la trama del brillo

    lightsleep()               # duerme hasta que la pantalla mande algo

    # --- Al tocar un boton, el ESP32 despierta ACA ---
    sleep_ms(50)
    uart.read()                # descarta el toque que lo desperto

    print("[ESP32] Pantalla tocada: despertando de Light Sleep")
    ajustar_brillo(BRILLO_ALTO)

    pantalla_dormida = False
    ultimo_toque = time.ticks_ms()


def despertar_pantalla():
    # Para el caso en que solo se bajo el brillo (sin dormir)
    global pantalla_dormida

    if not pantalla_dormida:
        return False

    print("[ESP32] Toque: vuelve el brillo de la pantalla")
    ajustar_brillo(BRILLO_ALTO)
    pantalla_dormida = False

    return True


# =====================================================
# COMUNICACION DWIN
# =====================================================

# Si en la configuracion de la pantalla (DGUS) esta activado el CRC,
# la pantalla IGNORA todas las ordenes que no lo traen (cambiar de
# pagina, escribir textos, brillo), aunque los toques sigan llegando.
# El programa lo detecta solo con el primer toque y lo agrega.
USAR_CRC = False


def crc16(datos):
    crc = 0xFFFF

    for b in datos:
        crc ^= b

        for i in range(8):
            if crc & 1:
                crc = (crc >> 1) ^ 0xA001
            else:
                crc >>= 1

    return crc


def enviar(trama):
    # Todas las ordenes a la pantalla pasan por aca
    if USAR_CRC:
        cuerpo = trama[3:]
        crc = crc16(cuerpo)
        trama = (
            bytes([trama[0], trama[1], trama[2] + 2]) +
            cuerpo +
            bytes([crc & 0xFF, (crc >> 8) & 0xFF])
        )

    uart.write(trama)



def escribir_vp_pantalla(vp, valor):
    trama = bytes([
        0x5A, 0xA5, 0x05, 0x82,
        (vp >> 8) & 0xFF,
        vp & 0xFF,
        (valor >> 8) & 0xFF,
        valor & 0xFF
    ])

    enviar(trama)

    print(
        "[ESP32 -> DWIN] VP: 0x%04X Valor: %d" %
        (vp, valor)
    )

def escribir_texto_campo(campos, i, texto):
    vp, largo = campos[i]

    d = str(texto).encode("ascii", "replace")

    # Recortar si supera la longitud configurada
    if len(d) > largo:
        d = d[:largo]

    # Completar con espacios hasta alcanzar la longitud exacta
    while len(d) < largo:
        d += b" "

    # Crear trama DWIN
    trama = (
        bytes([
            0x5A,
            0xA5,
            len(d) + 3,
            0x82,
            (vp >> 8) & 0xFF,
            vp & 0xFF
        ]) + d
    )

    enviar(trama)
    sleep_ms(50)
def escribir_texto_pantalla(i, texto):
    escribir_texto_campo(CAMPOS_DWIN, i, texto)


# ARREGLADO: avisa si los VP de una lista de campos se pisan
def revisar_campos(nombre, campos):
    for i in range(len(campos) - 1):
        vp, largo = campos[i]

        if vp + (largo + 1) // 2 > campos[i + 1][0]:
            print(
                "SE PISAN en %s: campo %d y campo %d" %
                (nombre, i + 1, i + 2)
            )


# ARREGLADO: formato de capacitores que entra en el largo del campo
def formato_cap(v, un, largo):
    t = formato(v, un)

    if len(t) > largo:
        t = t.replace(" ", "")

    return t[:largo]


# NUEVO PICO ANTISOLAPE: formato corto para picocapacitores.
# Deja 2 bytes libres al final del campo para el terminador 0xFFFF,
# asi el valor nunca se mezcla con el del campo siguiente.
def formato_pico(v, largo):
    maximo = largo - 2

    if v is None:
        return "---"[:maximo]

    if v >= 1e6:
        f, s = 1e6, "uF"
    elif v >= 1e3:
        f, s = 1e3, "nF"
    else:
        f, s = 1, "pF"

    x = v / f

    # Probar con 2, 1 y 0 decimales hasta que entre en el campo
    for dec in (2, 1, 0):
        t = ("%." + str(dec) + "f") % x

        if "." in t:
            t = t.rstrip("0").rstrip(".")

        t = t + s

        if len(t) <= maximo:
            return t

    return t[:maximo]


# NUEVO PICO ANTISOLAPE: escribe texto + terminador 0xFFFF.
# La pantalla DWIN deja de leer al encontrar 0xFFFF, entonces aunque
# el Text Length del control en DGUS sea mayor que 8, no muestra
# los caracteres del VP siguiente (que es lo que provocaba el solape).
def escribir_texto_pico(i, texto):
    vp, largo = CAMPOS_PICO[i]

    maximo = largo - 2

    d = str(texto).encode("ascii", "replace")[:maximo]

    while len(d) < maximo:
        d += b" "

    d += b"\xFF\xFF"

    trama = (
        bytes([
            0x5A,
            0xA5,
            len(d) + 3,
            0x82,
            (vp >> 8) & 0xFF,
            vp & 0xFF
        ]) + d
    )

    enviar(trama)
    sleep_ms(50)


# NUEVO PICO ANTISOLAPE: borra los 10 campos de la pagina 52
def limpiar_pagina52():
    for i in range(len(CAMPOS_PICO)):
        escribir_texto_pico(i, "")


# PRUEBA: escribe "C1".."C10" en la pagina 52 para ver que control
# lee que VP. Ejecutar desde la consola: prueba_pagina52()
# Si un control muestra otra cosa que su numero, su VP en DGUS esta mal.
def prueba_pagina52():
    cambiar_pagina(52)
    sleep_ms(300)

    limpiar_pagina52()

    # Cada campo recibe una letra distinta + "12345":
    # campo 1 = A12345, campo 2 = B12345, ... campo 10 = J12345
    # - La letra dice de que VP vino el texto.
    # - Los numeros dicen si el texto se esta cortando.
    letras = "ABCDEFGHIJ"

    for i in range(len(CAMPOS_PICO)):
        texto = letras[i] + "12345"

        escribir_texto_pico(i, texto)

        print(
            "Campo %d -> VP 0x%04X -> %s" %
            (i + 1, CAMPOS_PICO[i][0], texto)
        )


UN_DWIN = [
    (1e6, "M"),
    (1e3, "k"),
    (1, "")
]


def formato_dwin(v, largo):
    f = 1
    s = ""

    for ff, ss in UN_DWIN:
        if v >= ff:
            f = ff
            s = ss
            break

    t = ("%.1f" % (v / f)) + s + " ohm"

    if len(t) > largo:
        t = str(round(v / f)) + s + " ohm"

    if len(t) > largo:
        t = t[:largo]

    return t


# =====================================================
# PAGINA 13: RESISTENCIAS
# =====================================================

def mostrar_pagina13():
    cambiar_pagina(13)
    sleep_ms(300)

    if len(mediciones_dwin) >= 10:
        for i in range(10):
            escribir_texto_pantalla(
                i,
                formato_dwin(
                    mediciones_dwin[i],
                    CAMPOS_DWIN[i][1]
                )
            )

        print("10 mediciones enviadas a pagina 13.")

    else:
        print("Todavia no hay 10 mediciones.")


def mostrar_pagina14():
    if resultado_dwin is None:
        print("Todavia no hay resultado del lote.")
        return

    prom, com, ok = resultado_dwin

    escribir_texto_campo(
        CAMPOS_RES, 0,
        formato_dwin(prom, CAMPOS_RES[0][1])
    )

    if com is None:
        escribir_texto_campo(CAMPOS_RES, 1, "---")
    else:
        escribir_texto_campo(
            CAMPOS_RES, 1,
            formato_dwin(com, CAMPOS_RES[1][1])
        )

    escribir_texto_campo(
        CAMPOS_RES, 2,
        "COINCIDE" if ok else "NO COINCIDE"
    )

    cambiar_pagina(14)

    print("Resultado de resistencias enviado a pagina 14.")


# =====================================================
# PAGINA 39: CAPACITORES RC
# =====================================================

def mostrar_pagina39():
    if len(mediciones_cap_dwin) != 10:
        print("Todavia no hay 10 mediciones de capacitores.")
        return

    cambiar_pagina(39)
    sleep_ms(300)

    for i in range(10):
        escribir_texto_campo(
            CAMPOS_CAP,
            i,
            formato_cap(
                mediciones_cap_dwin[i],
                UN_UF,
                CAMPOS_CAP[i][1]
            )
        )

    print("10 mediciones enviadas a pagina 39.")


# =====================================================
# PAGINA 40: RESULTADOS DE CAPACITORES RC
# =====================================================

def mostrar_pagina40():
    if resultado_cap_dwin is None:
        print("Todavia no hay resultados de capacitores.")
        return

    if not ollama_capacitores_listo:
        print("Ollama no valido las 10 mediciones.")
        return

    prom, com, ok = resultado_cap_dwin

    escribir_texto_campo(
        CAMPOS_RES_CAP,
        0,
        formato_cap(prom, UN_UF, CAMPOS_RES_CAP[0][1])
    )

    if com is None:
        escribir_texto_campo(
            CAMPOS_RES_CAP, 1, "---"
        )
    else:
        escribir_texto_campo(
            CAMPOS_RES_CAP,
            1,
            formato_cap(com, UN_UF, CAMPOS_RES_CAP[1][1])
        )

    escribir_texto_campo(
        CAMPOS_RES_CAP,
        2,
        "COINCIDE" if ok else "NO COINCIDE"
    )

    cambiar_pagina(40)

    print("Resultados enviados a pagina 40.")


# =====================================================
# NUEVO PICO: PAGINA 52: PICOCAPACITORES
# =====================================================

def mostrar_pagina52():
    if len(mediciones_pico_dwin) != 10:
        print("Todavia no hay 10 mediciones de picocapacitores.")
        return

    cambiar_pagina(52)
    sleep_ms(300)

    # MISMO METODO QUE LA PAGINA 39 (capacitores RC, que anda bien):
    # escribir_texto_campo + formato_cap, campos de 8 bytes de a 4 VP
    for i in range(10):
        texto = formato_cap(
            mediciones_pico_dwin[i],
            UN_C,
            CAMPOS_PICO[i][1]
        )

        escribir_texto_campo(
            CAMPOS_PICO,
            i,
            texto
        )

        print(
            "Pag 52 campo %d -> VP 0x%04X -> '%s'" %
            (i + 1, CAMPOS_PICO[i][0], texto)
        )

    print("10 mediciones enviadas a pagina 52.")


# =====================================================
# NUEVO: PAGINA 53: RESULTADOS DE PICOCAPACITORES
# =====================================================

def mostrar_pagina53():
    if resultado_pico_dwin is None:
        print("Todavia no hay resultados de picocapacitores.")
        return

    if not ollama_pico_listo:
        print("Ollama no valido las 10 mediciones de picocapacitores.")
        return

    prom, com, ok = resultado_pico_dwin

    # IGUAL QUE LA PRUEBA QUE FUNCIONA:
    # 1) ir a la pagina 53
    # 2) escribir B501, B507 y B50D con 12 caracteres cada uno
    cambiar_pagina(53)
    sleep_ms(300)

    texto_prom = formato_cap(prom, UN_C, 12)

    if com is None:
        texto_com = "---"
    else:
        texto_com = formato_cap(com, UN_C, 12)

    texto_ok = "COINCIDE" if ok else "NO COINCIDE"

    escribir_texto_campo(CAMPOS_RES_PICO, 0, texto_prom)
    escribir_texto_campo(CAMPOS_RES_PICO, 1, texto_com)
    escribir_texto_campo(CAMPOS_RES_PICO, 2, texto_ok)

    print(
        "Pagina 53: B501=%s  B507=%s  B50D=%s" %
        (texto_prom, texto_com, texto_ok)
    )


# =====================================================
# DIODOS: PAGINA 26 (VALORES) Y PAGINA 27 (RESULTADO)
# =====================================================

def mostrar_pagina26():
    if len(mediciones_diodo_dwin) != 10:
        print("Todavia no hay 10 mediciones de diodos.")
        return

    # Igual que la prueba que funciona: primero la pagina, despues los datos
    cambiar_pagina(26)
    sleep_ms(300)

    for i in range(10):
        texto = texto_medicion_diodo(mediciones_diodo_dwin[i])

        escribir_texto_campo(CAMPOS_DIODOS, i, texto)

        print(
            "Pag 26 campo %d -> VP 0x%04X -> '%s'" %
            (i + 1, CAMPOS_DIODOS[i][0], texto)
        )

    print("10 mediciones enviadas a pagina 26.")


def mostrar_pagina27():
    if resultado_diodo_dwin is None or not ollama_diodos_listo:
        print("Todavia no hay resultado de diodos.")
        return

    prom, com, ok = resultado_diodo_dwin

    cambiar_pagina(27)
    sleep_ms(300)

    texto_prom = "%.3f V" % prom
    texto_com = nombre_corto(com) if com else "DESCONOCIDO"
    texto_ok = "COINCIDE" if ok else "NO COINCIDE"

    escribir_texto_campo(CAMPOS_RES_DIODO, 0, texto_prom)
    escribir_texto_campo(CAMPOS_RES_DIODO, 1, texto_com)
    escribir_texto_campo(CAMPOS_RES_DIODO, 2, texto_ok)

    print(
        "Pagina 27: 9B01=%s  9B07=%s  9B0D=%s" %
        (texto_prom, texto_com, texto_ok)
    )


# =====================================================
# CAMBIAR PAGINA Y BRILLO
# =====================================================

def cambiar_pagina(id_pagina):
    trama = bytes([
        0x5A, 0xA5, 0x07, 0x82,
        0x00, 0x84,
        0x5A, 0x01,
        (id_pagina >> 8) & 0xFF,
        id_pagina & 0xFF
    ])

    enviar(trama)

    print(
        "[ESP32 -> DWIN] Cambiando a pagina %d" %
        id_pagina
    )


def ajustar_brillo(nivel_porcentaje):
    brillo = max(0, min(100, nivel_porcentaje))

    # Misma trama que usaba el programa original (antes andaba asi)
    trama = bytes([
        0x5A, 0xA5, 0x04, 0x82,
        0x00, 0x82,
        brillo & 0xFF
    ])

    enviar(trama)

    print("[ESP32 -> DWIN] Brillo:", brillo)


# =====================================================
# INTERRUPCION UART
# =====================================================

def handler_uart(uart_obj):

    global ultimo_toque
    global modo_pendiente
    global medir_pendiente
    global pagina_secuencia
    global pagina_cap_secuencia
    global pagina_pico_secuencia
    global ollama_resistencias_listo
    global ollama_capacitores_listo
    global mediciones_cap_dwin
    global mediciones_pico_dwin
    global resultado_cap_dwin
    global resultado_pico_dwin
    global ollama_pico_listo
    global pagina_diodo_secuencia
    global mediciones_diodo_dwin
    global resultado_diodo_dwin
    global ollama_diodos_listo
    global USAR_CRC

    if not uart_obj.any():
        return

    time.sleep_ms(30)

    datos = uart_obj.read()

    if (
        not datos or
        len(datos) < 4 or
        datos[0] != 0x5A or
        datos[1] != 0xA5
    ):
        return

    if datos[3] == 0x82:
        hex_ack = " ".join(
            "{:02X}".format(b) for b in datos[:6]
        )

        print("[DWIN -> ESP32] ACK:", hex_ack)

    # Muestra lo que llego tal cual (para diagnostico)
    print("[DWIN -> ESP32] Crudo:", " ".join("%02X" % b for b in datos))

    # Deteccion automatica del CRC: un toque normal tiene largo
    # 4 + 2*palabras; con CRC tiene 2 bytes mas.
    if datos[3] == 0x83 and len(datos) >= 7 and not USAR_CRC:
        if datos[2] == 4 + 2 * datos[6] + 2:
            USAR_CRC = True
            print("[ESP32] La pantalla usa CRC: se activa en las ordenes")

    if datos[3] == 0x83 and len(datos) >= 9:

        vp = (datos[4] << 8) | datos[5]
        valor_recibido = (datos[7] << 8) | datos[8]

        # Cualquier toque reinicia el tiempo de inactividad
        ultimo_toque = time.ticks_ms()

        if despertar_pantalla():
            print("(toque usado solo para despertar la pantalla)")
            return

        print(
            "\n[DWIN -> ESP32] Evento tactil "
            "| VP: 0x%04X | Valor: 0x%04X" %
            (vp, valor_recibido)
        )

        # TOQUE GLOBAL
        if vp == 0xFFFF:
            print("[EVENTO] Pantalla tocada")

        # RESISTENCIAS: MEDICION
        elif vp == VP_MEDIR:

            if 2 <= pagina_secuencia <= 11:
                medir_pendiente = True

                pagina_secuencia += 1
                cambiar_pagina(pagina_secuencia)

        # CAPACITORES RC: MEDICION
        elif vp == VP_MEDIR_28:

            if 28 <= pagina_cap_secuencia <= 37:

                medir_pendiente = True

                pagina_cap_secuencia += 1

                cambiar_pagina(pagina_cap_secuencia)

            else:
                print("Secuencia de capacitores completa.")

        # NUEVO PICO: PICOCAPACITORES: MEDICION (paginas 41 a 50)
        elif vp == VP_MEDIR_PICO:

            if 41 <= pagina_pico_secuencia <= 50:

                medir_pendiente = True

                pagina_pico_secuencia += 1

                cambiar_pagina(pagina_pico_secuencia)

            else:
                print("Secuencia de picocapacitores completa.")

        # DIODOS: MEDICION (paginas 15 a 24; la ultima pasa a la 25)
        elif vp == VP_MEDIR_DIODO:

            if 15 <= pagina_diodo_secuencia <= 24:

                medir_pendiente = True

                pagina_diodo_secuencia += 1

                cambiar_pagina(pagina_diodo_secuencia)

            else:
                print("Secuencia de diodos completa.")

        # DIODOS: INICIAR
        elif vp == VP_INICIAR_DIODOS:

            if not ocupado:

                pagina_diodo_secuencia = 15
                mediciones_diodo_dwin = []
                resultado_diodo_dwin = None
                ollama_diodos_listo = False

                cambiar_pagina(15)

                modo_pendiente = 3

        # DIODOS: PAGINA 25 A 26 (valores medidos)
        # Solo funciona cuando ya estan las 10 mediciones Y Ollama
        # ya mando los resultados del lote.
        elif vp == VP_DIODOS_25_A_26:

            if len(mediciones_diodo_dwin) != 10:
                print("Todavia no hay 10 diodos medidos.")
                print("BOTON 1901 BLOQUEADO.")

            elif not ollama_diodos_listo:
                print("Ollama todavia no mando los resultados.")
                print("BOTON 1901 BLOQUEADO.")

            else:
                mostrar_pagina26()

        # DIODOS: PAGINA 26 A 27 (resultado del lote)
        elif vp == VP_DIODOS_26_A_27:

            if ollama_diodos_listo:
                mostrar_pagina27()
            else:
                print("Ollama todavia no devolvio el resultado.")
                print("BOTON 1A01 BLOQUEADO.")

        # VOLVER A PAGINA 1
        elif vp == 0x0000:
            cambiar_pagina(1)

        # INICIAR RESISTENCIAS
        elif vp == 0x0100:

            if not ocupado:
                pagina_secuencia = 2
                ollama_resistencias_listo = False

                cambiar_pagina(2)

                modo_pendiente = 0

        # NUEVO PICO: INICIAR PICOCAPACITORES
        elif vp == VP_INICIAR_PICO:

            if not ocupado:

                pagina_pico_secuencia = 41
                mediciones_pico_dwin = []
                resultado_pico_dwin = None
                ollama_pico_listo = False

                cambiar_pagina(41)

                modo_pendiente = 1

        # INICIAR CAPACITORES RC
        elif vp == 0x0102:

            if not ocupado:

                pagina_cap_secuencia = 28

                ollama_capacitores_listo = False
                mediciones_cap_dwin = []
                resultado_cap_dwin = None

                cambiar_pagina(28)

                modo_pendiente = 2

        # VOLVER A PAGINA 1
        elif vp == 0x0300:
            cambiar_pagina(1)

        elif vp == 0x0500:
            cambiar_pagina(1)

        # RESISTENCIAS: PAGINA 12 A 13
        elif vp == 0x0C01:

            if len(mediciones_dwin) == 10:
                mostrar_pagina13()
            else:
                print("Todavia no hay 10 resistencias.")

        # RESISTENCIAS: PAGINA 13 A 14
        elif vp == 0x0D01:

            if ollama_resistencias_listo:
                mostrar_pagina14()
            else:
                print("Ollama todavia no devolvio los 10 valores.")
                print("BOTON 0D01 BLOQUEADO.")

        # BOTONES QUE VUELVEN A PAGINA 1 (0E01, 2801, 1B01, 3501)
        elif vp in VP_VOLVER_1:
            cambiar_pagina(1)

        # CAPACITORES: PAGINA 38 A 39
        elif vp == 0x2601:

            if len(mediciones_cap_dwin) == 10:
                mostrar_pagina39()
            else:
                print("Todavia no hay 10 capacitores.")

        # CAPACITORES: PAGINA 39 A 40
        elif vp == 0x2701:

            if ollama_capacitores_listo:
                mostrar_pagina40()
            else:
                print("Ollama todavia no devolvio los 10 valores.")
                print("BOTON 2701 BLOQUEADO.")

        # NUEVO PICO: PICOCAPACITORES: PAGINA 51 A 52
        elif vp == 0x3301:

            if len(mediciones_pico_dwin) == 10:
                mostrar_pagina52()
            else:
                print("Todavia no hay 10 picocapacitores.")

        # NUEVO: PICOCAPACITORES: PAGINA 52 A 53 (resultados)
        elif vp == VP_RESULTADOS_PICO:

            if ollama_pico_listo:
                mostrar_pagina53()
            else:
                print("Ollama todavia no devolvio los 10 valores.")
                print("BOTON 3401 BLOQUEADO.")

        elif vp == 0x0600:
            cambiar_pagina(1)

        elif vp == 0x0601:
            cambiar_pagina(1)


# =====================================================
# WIFI Y OLLAMA
# =====================================================

WIFI = "Aylulinda"
CLAVE = "aylu0808"

IP_PC = "10.146.26.120"
PUERTO = 11434
MODELO = "qwen2.5:3b"

wlan = network.WLAN(network.STA_IF)

N = 10
V_EXC = 3.280


# =====================================================
# RESISTENCIAS
# =====================================================

ADC_MIN = 265
ADC_MAX = 3225

MUESTRAS = 12
T_EST = 20

ESCALAS = [
    (5, 464),
    (6, 2164),
    (7, 9900),
    (8, 46300),
    (9, 265300)
]

adc_r = ADC(Pin(1))
adc_r.atten(ADC.ATTN_11DB)

pines = {
    g: Pin(g, Pin.IN)
    for g, r in ESCALAS
}


# =====================================================
# PICOCAPACITORES
# =====================================================

GPIO_EXC = 47
GPIO_ADC_C = 2

C_REF = 115
C_P = 85

MUESTRAS_C = 20

ADC_MIN_C = 0
ADC_MAX_C = 4095

exc = Pin(GPIO_EXC, Pin.OUT, value=0)


# =====================================================
# CAPACITORES RC
# =====================================================

ESCALAS_C = [
    (3, 47000),
    (8, 10000),
    (18, 2200),
    (17, 470)
]

GPIO_DESCARGA = 17
GPIO_ADC_RC = 4

adc_rc = ADC(Pin(GPIO_ADC_RC))
adc_rc.atten(ADC.ATTN_11DB)

pines_rc = {
    g: Pin(g, Pin.IN)
    for g, r in ESCALAS_C
}

descarga = Pin(GPIO_DESCARGA, Pin.OUT, value=0)

ADC_UMBRAL = 2428
ADC_DESCARGADO = 40

TIEMPO_MIN = 2500
TIEMPO_MAX = 150000

TIMEOUT_FINAL = 60000000

MUESTRAS_RC = 3


# =====================================================
# DIODOS
# =====================================================

GPIO_EXC_DIODO = 40
GPIO_ADC_DIODO = 10

R_REF_DIODO = 2164.0

MUESTRAS_DIODO = 32

ADC_MIN_DIODO = 80
ADC_MAX_DIODO = 4000

exc_diodo = Pin(
    GPIO_EXC_DIODO,
    Pin.OUT,
    value=0
)

adc_diodo = ADC(Pin(GPIO_ADC_DIODO))
adc_diodo.atten(ADC.ATTN_11DB)


# =====================================================
# PULSADOR GPIO 11
# =====================================================

pulsador = Pin(11, Pin.IN, Pin.PULL_UP)


# =====================================================
# UNIDADES
# =====================================================

UN_R = [
    (1e6, " MOhm"),
    (1e3, " kOhm"),
    (1, " Ohm")
]

UN_C = [
    (1e6, " uF"),
    (1e3, " nF"),
    (1, " pF")
]

UN_UF = [
    (1, " uF"),
    (0.001, " nF")
]


# =====================================================
# FUNCIONES COMUNES
# =====================================================

def adc_a_voltios(n):

    return (
        -2.09174616e-8 * n**2 +
        9.05325625e-4 * n -
        0.00144014
    )


def formato(v, un):

    if v is None:
        return "Ninguno"

    for f, s in un:

        if v >= f:

            t = str(round(v / f, 2))

            if t.endswith(".0"):
                t = t[:-2]

            return t + s

    return str(round(v, 2)) + un[-1][1]


def cargar_json(archivo):

    with open(archivo, "r") as f:
        datos = json.load(f)

    if not isinstance(datos, dict):
        raise Exception(
            "El archivo " + archivo +
            " debe contener un objeto JSON."
        )

    return datos


def cargar_lista_json(archivo, claves):

    datos = cargar_json(archivo)

    for clave in claves:

        if clave in datos and isinstance(datos[clave], list):

            if len(datos[clave]) == 0:
                raise Exception(
                    "La lista " + clave + " esta vacia."
                )

            return datos[clave]

    raise Exception(
        "No se encontro una lista valida en " + archivo
    )


def conectar_wifi():

    wlan.active(True)

    wlan.config(pm=network.WLAN.PM_NONE)

    if not wlan.isconnected():

        print("Conectando al Wi-Fi...")

        wlan.connect(WIFI, CLAVE)

        for i in range(30):

            if wlan.isconnected():
                break

            sleep_ms(1000)

    if not wlan.isconnected():
        raise Exception("No se pudo conectar al Wi-Fi")

    sleep_ms(2000)

    print(
        "Wi-Fi conectado, IP:",
        wlan.ifconfig()[0]
    )


# =====================================================
# MEDICION DE RESISTENCIAS
# =====================================================

def desactivar_escalas():

    for g, r in ESCALAS:
        pines[g].init(Pin.IN)


def medir_adc(g):

    desactivar_escalas()

    pines[g].init(Pin.OUT)
    pines[g].value(1)

    sleep_ms(T_EST)

    s = 0

    for i in range(MUESTRAS):

        s += adc_r.read()

        sleep_ms(2)

    desactivar_escalas()

    return s / MUESTRAS


def medir_resistencia():

    mejor = None
    mejor_d = 1000000

    for g, rref in ESCALAS:

        c = medir_adc(g)

        if ADC_MIN <= c <= ADC_MAX:

            v = adc_a_voltios(c)

            if 0 < v < V_EXC:

                d = abs(v - V_EXC / 2)

                if d < mejor_d:

                    rx = rref * v / (V_EXC - v)

                    if rx > 0:

                        mejor = rx
                        mejor_d = d

    desactivar_escalas()

    if mejor is None:
        return None

    return round(mejor, 2)


def elegir_comercial(r, comerciales):

    for v in comerciales:

        if v >= r:
            return v

    return None


# =====================================================
# PICOCAPACITORES
# =====================================================

def leer_adc_c():

    exc.value(0)
    exc_diodo.value(0)

    Pin(GPIO_ADC_C, Pin.OUT, value=0)

    sleep_ms(20)

    a = ADC(Pin(GPIO_ADC_C))
    a.atten(ADC.ATTN_11DB)

    exc.value(1)

    l = a.read()

    Pin(GPIO_ADC_C, Pin.OUT, value=0)

    exc.value(0)

    return l


def medir_capacitor():

    lect = [
        leer_adc_c()
        for i in range(MUESTRAS_C)
    ]

    prom = sum(lect) / MUESTRAS_C

    if min(lect) < ADC_MIN_C or max(lect) > ADC_MAX_C:
        return None

    v = adc_a_voltios(prom)

    if v <= 0 or v >= V_EXC:
        return None

    return round(
        (C_REF + C_P) * v / (V_EXC - v),
        2
    )


# =====================================================
# CAPACITORES RC
# =====================================================

def desactivar_escalas_rc():

    for g, r in ESCALAS_C:
        pines_rc[g].init(Pin.IN)


def descargar_rc():

    desactivar_escalas_rc()

    descarga.init(Pin.OUT, value=0)

    sleep_ms(10)

    t0 = ticks_ms()

    while adc_rc.read() > ADC_DESCARGADO:

        if ticks_diff(ticks_ms(), t0) > 5000:

            desactivar_escalas_rc()

            descarga.value(0)

            return False

        sleep_ms(10)

    sleep_ms(30)

    desactivar_escalas_rc()

    descarga.value(0)

    return True


def tiempo_carga(g, timeout):

    desactivar_escalas_rc()

    p = pines_rc[g]

    p.init(Pin.OUT, value=0)

    t0 = ticks_us()

    p.value(1)

    while True:

        if adc_rc.read() >= ADC_UMBRAL:

            t = ticks_diff(ticks_us(), t0)

            break

        if ticks_diff(ticks_us(), t0) > timeout:

            t = None

            break

    p.value(0)

    desactivar_escalas_rc()

    return t


def medir_rc():

    sel = None

    for i, (g, rref) in enumerate(ESCALAS_C):

        if not descargar_rc():

            print("Error de descarga")

            return None

        if i == len(ESCALAS_C) - 1:
            tmo = TIMEOUT_FINAL
        else:
            tmo = TIEMPO_MAX

        t = tiempo_carga(g, tmo)

        if t is None:
            continue

        if t < TIEMPO_MIN:

            print("Capacidad demasiado pequena")

            return None

        sel = (g, rref, t)

        break

    if sel is None:

        print("Fuera del rango de medicion")

        return None

    g, rref, t = sel

    tiempos = [t]

    for i in range(MUESTRAS_RC - 1):

        if not descargar_rc():

            print("Error de descarga")

            return None

        t = tiempo_carga(g, TIMEOUT_FINAL)

        if t is None:

            print("Error de tiempo")

            return None

        tiempos.append(t)

    return round(
        sum(tiempos) / len(tiempos) / rref,
        4
    )


def cercano(x, lista):

    mejor = None

    for v in lista:

        if mejor is None or abs(v - x) < abs(mejor - x):
            mejor = v

    return mejor


# =====================================================
# MEDICION DE DIODOS
# =====================================================

def medir_diodo():

    exc_diodo.value(0)

    sleep_ms(10)

    exc_diodo.value(1)

    sleep_ms(30)

    suma = 0
    minimo = 4095
    maximo = 0

    for i in range(MUESTRAS_DIODO):

        lectura = adc_diodo.read()

        suma += lectura

        if lectura < minimo:
            minimo = lectura

        if lectura > maximo:
            maximo = lectura

        sleep_ms(2)

    exc_diodo.value(0)

    promedio = suma / MUESTRAS_DIODO

    if promedio < ADC_MIN_DIODO:

        return {
            "estado": "posible_corto_o_Vf_muy_baja",
            "adc": round(promedio, 1),
            "vf": None,
            "corriente_mA": None
        }

    if promedio > ADC_MAX_DIODO:

        return {
            "estado": "sin_conduccion_o_diodo_abierto",
            "adc": round(promedio, 1),
            "vf": None,
            "corriente_mA": 0
        }

    vf = adc_a_voltios(promedio)

    if vf < 0 or vf > V_EXC:

        return {
            "estado": "lectura_invalida",
            "adc": round(promedio, 1),
            "vf": None,
            "corriente_mA": None
        }

    corriente = (V_EXC - vf) / R_REF_DIODO * 1000

    return {
        "estado": "medido",
        "adc": round(promedio, 1),
        "vf": round(vf, 3),
        "corriente_mA": round(corriente, 3)
    }


# =====================================================
# TABLA DE DIODOS Y LEDS: SE LEE DE diodos_comerciales.json
# =====================================================
# El archivo tiene que estar guardado en el ESP32 junto a main.py.
# Cada tipo tiene: familia, corto (nombre para la pantalla, max 12),
# vf_min, vf_tipica, vf_max y modelos.

ARCHIVO_DIODOS = "diodos_comerciales.json"


def cargar_base_diodos():

    base = cargar_json(ARCHIVO_DIODOS)

    if "diodos" not in base or not isinstance(base["diodos"], list):
        raise Exception(
            ARCHIVO_DIODOS + " debe tener una lista llamada 'diodos'."
        )

    tabla = []

    for d in base["diodos"]:

        if (
            d.get("familia") is None or
            d.get("vf_min") is None or
            d.get("vf_tipica") is None or
            d.get("vf_max") is None
        ):
            print("Tipo incompleto en el JSON, se ignora:", d)
            continue

        tabla.append(d)

    if not tabla:
        raise Exception("No hay tipos de diodo validos en " + ARCHIVO_DIODOS)

    print("Diodos: %d tipos cargados de %s" % (len(tabla), ARCHIVO_DIODOS))

    return tabla


def nombre_corto(d):
    return str(d.get("corto", d.get("familia", "?")))[:12]


# =====================================================
# CLASIFICACION DE DIODOS
# =====================================================

def clasificar_vf(vf, tabla):
    # Devuelve (tipo elegido, lista de otros tipos posibles)
    # Elegido = el de vf_tipica mas cercana entre los que contienen a vf.
    if vf is None:
        return None, []

    candidatos = []

    for d in tabla:

        mn = d.get("vf_min")
        tp = d.get("vf_tipica")
        mx = d.get("vf_max")

        if mn is None or tp is None or mx is None:
            continue

        if mn <= vf <= mx:
            candidatos.append((abs(vf - tp), d))

    if not candidatos:
        return None, []

    candidatos.sort(key=lambda x: x[0])

    return candidatos[0][1], [c[1] for c in candidatos[1:]]


def texto_tipo(vf, tabla):
    d, otros = clasificar_vf(vf, tabla)

    if d is None:
        return "DESCONOCIDO"

    return d["familia"]


def texto_medicion_diodo(dato):
    # Texto corto para la pagina 26 (8 caracteres)
    if dato["vf"] is not None:
        return "%.3f V" % dato["vf"]

    if dato["estado"] == "sin_conduccion_o_diodo_abierto":
        return "ABIERTO"

    if dato["estado"] == "posible_corto_o_Vf_muy_baja":
        return "CORTO"

    return "ERROR"


def resultado_local_diodos(lote, tabla):
    # Calculo propio: se usa para comparar y si Ollama falla
    vfs = [d["vf"] for d in lote if d["vf"] is not None]

    if not vfs:
        return None, None, False

    prom = sum(vfs) / len(vfs)

    com, otros = clasificar_vf(prom, tabla)

    tipos = []

    for d in lote:
        t, o = clasificar_vf(d["vf"], tabla)
        tipos.append(t["familia"] if t else None)

    ok = (
        len(vfs) == len(lote) and
        tipos[0] is not None and
        all(t == tipos[0] for t in tipos)
    )

    return prom, com, ok


# =====================================================
# OLLAMA: PROMPT Y LECTURA DE LA RESPUESTA
# =====================================================

def prompt_diodos(lote, tabla):

    t = ""

    for d in tabla:
        t += (
            "- " + d["familia"] +
            ": Vf minima " + str(d["vf_min"]) +
            " V, Vf tipica " + str(d["vf_tipica"]) +
            " V, Vf maxima " + str(d["vf_max"]) + " V\n"
        )

    m = ""

    for i, dato in enumerate(lote):

        if dato["vf"] is None:
            m += "DIODO %d: sin medicion (%s)\n" % (i + 1, dato["estado"])
        else:
            m += "DIODO %d: Vf = %.3f V, tipo = %s\n" % (
                i + 1, dato["vf"], texto_tipo(dato["vf"], tabla)
            )

    p = (
        "Sos un clasificador de diodos y LEDs. Usa SOLO esta tabla "
        "de tipos (la Vf se midio en directa a 1 mA aprox.):\n" +
        t +
        "\nMediciones de un lote de 10 diodos:\n" +
        m +
        "\nTarea:\n"
        "1) Calcula el promedio de las Vf medidas.\n"
        "2) Elegi de la tabla el tipo cuya Vf tipica sea la mas "
        "cercana al promedio y que lo contenga entre su minima y "
        "su maxima.\n"
        "3) El lote COINCIDE si todos los diodos son del mismo tipo "
        "de la tabla; si no, NO COINCIDE.\n"
        "No inventes tipos que no esten en la tabla.\n\n"
        "Responde SOLO estas 3 lineas, sin nada mas:\n"
        "PROMEDIO: <numero> V\n"
        "COMERCIAL: <nombre exacto del tipo de la tabla>\n"
        "LOTE: COINCIDE o NO COINCIDE\n"
    )

    return p


def extraer_numero(texto):
    num = ""
    empezo = False

    for c in texto:

        if c.isdigit() or (c in ".," and empezo):
            num += "." if c == "," else c
            empezo = True

        elif empezo:
            break

    try:
        return float(num)
    except:
        return None


def buscar_tipo(texto, tabla):
    t = texto.upper().strip()

    if not t:
        return None

    # Primero coincidencia exacta, despues parcial
    for d in tabla:
        if d["familia"].upper() == t:
            return d

    mejor = None

    for d in tabla:
        f = d["familia"].upper()

        if f in t or t in f or nombre_corto(d).upper() == t:
            # Quedarse con el nombre mas largo (mas especifico)
            if mejor is None or len(f) > len(mejor["familia"]):
                mejor = d

    return mejor


def leer_respuesta_diodos(resp, tabla):
    # Devuelve (promedio, tipo, coincide) o None si la respuesta no sirve
    prom = None
    com = None
    ok = None

    for linea in resp.split("\n"):

        l = linea.strip().replace("*", "").replace("#", "")
        u = l.upper()

        if u.startswith("PROMEDIO") and ":" in l:
            prom = extraer_numero(l.split(":", 1)[1])

        elif u.startswith("COMERCIAL") and ":" in l:
            com = buscar_tipo(l.split(":", 1)[1], tabla)

        elif u.startswith("LOTE") and ":" in l:
            dato = u.split(":", 1)[1]

            if "NO COINCIDE" in dato:
                ok = False
            elif "COINCIDE" in dato:
                ok = True

    if prom is None or com is None or ok is None:
        return None

    return prom, com, ok


# =====================================================
# LOTE DE DIODOS CON PANTALLA (paginas 15 a 27)
# =====================================================

def medir_diodo_con_reintentos():
    dato = medir_diodo()
    intentos = 0

    while dato["vf"] is None and intentos < 3:
        print("Lectura no valida; reintentando...")
        sleep_ms(300)
        dato = medir_diodo()
        intentos += 1

    return dato


def lote_diodos(tabla):

    global mediciones_diodo_dwin
    global resultado_diodo_dwin
    global ollama_diodos_listo

    mediciones_diodo_dwin = []
    resultado_diodo_dwin = None
    ollama_diodos_listo = False

    lote = []

    for i in range(1, N + 1):

        print("\n--------------------------------")
        print("DIODO", i, "DE", N)
        print("Apreta el boton de la pantalla para medir")

        esperar_boton()

        dato = medir_diodo_con_reintentos()

        if dato["vf"] is None:
            print("Estado:", dato["estado"])
        else:
            print(
                "Vf = %.3f V  I = %.3f mA  -> %s" %
                (dato["vf"], dato["corriente_mA"],
                 texto_tipo(dato["vf"], tabla))
            )

        lote.append(dato)

    mediciones_diodo_dwin = lote

    print("\n=== LOTE DE 10 DIODOS ===")

    for i, dato in enumerate(lote):
        print(
            "D%d: %s - %s" %
            (i + 1, texto_medicion_diodo(dato),
             texto_tipo(dato["vf"], tabla))
        )

    # Calculo propio para comparar con Ollama
    prom_l, com_l, ok_l = resultado_local_diodos(lote, tabla)

    print("\nEnviando las 10 mediciones a Ollama...")

    resultado = None

    try:

        respuesta = consultar(prompt_diodos(lote, tabla))

        print("\n=== RESPUESTA DE OLLAMA ===")
        print(respuesta)

        resultado = leer_respuesta_diodos(respuesta, tabla)

        if resultado is None:
            print("\nOllama no respondio con el formato pedido.")

    except Exception as e:

        print("ERROR AL CONSULTAR OLLAMA PARA DIODOS:", e)

    if resultado is not None:

        # Ollama respondio. El resultado que se muestra es SIEMPRE el
        # calculo propio con la tabla, asi el tipo del lote es el mismo
        # que el de cada diodo. Si Ollama dijo otra cosa, se corrige.
        prom_o, com_o, ok_o = resultado

        if com_o is not com_l or ok_o != ok_l:
            print(
                "\nOllama dijo: %s / %s -> se corrige con la tabla." %
                (com_o["familia"] if com_o else "?",
                 "COINCIDE" if ok_o else "NO COINCIDE")
            )

        resultado_diodo_dwin = (prom_l, com_l, ok_l)
        ollama_diodos_listo = True

        print("BOTON 1901 HABILITADO.")

    else:

        # Sin respuesta valida de Ollama el boton 1901 queda bloqueado.
        # El calculo propio solo se muestra en la consola.
        ollama_diodos_listo = False

        print("\nOllama no mando los resultados.")
        print("BOTON 1901 BLOQUEADO. Volve a medir el lote.")

        if prom_l is not None:
            resultado_diodo_dwin = (prom_l, com_l, ok_l)
            print("(Calculo propio, solo en consola)")

    if resultado_diodo_dwin is not None:

        prom, com, ok = resultado_diodo_dwin

        print("\n=== RESULTADO DEL LOTE DE DIODOS ===")
        print("Promedio: %.3f V" % prom)
        print("Comercial:", com["familia"] if com else "DESCONOCIDO")

        if com:
            print("Modelos posibles:", ", ".join(com.get("modelos", [])))

        print("LOTE:", "COINCIDE" if ok else "NO COINCIDE")

    exc_diodo.value(0)


# =====================================================
# COMUNICACION CON OLLAMA
# =====================================================

def decodificar_chunked(c):

    out = b""
    pos = 0

    while pos < len(c):

        fin = c.find(b"\r\n", pos)

        if fin < 0:
            break

        try:

            tam = int(
                c[pos:fin].decode("ascii"),
                16
            )

        except:
            break

        if tam == 0:
            break

        ini = fin + 2

        if ini + tam > len(c):
            break

        out += c[ini:ini + tam]

        pos = ini + tam + 2

    return out


def consultar(prompt):

    if not wlan.isconnected():
        conectar_wifi()

    cuerpo = json.dumps({

        "model": MODELO,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "10m",
        "options": {
            "num_predict": 300
        }

    }).encode()

    s = None

    try:

        for i in range(3):

            s = socket.socket()

            s.settimeout(10)

            try:

                s.connect((IP_PC, PUERTO))

                break

            except OSError as e:

                print("Reintento conexion", i + 1, e)

                s.close()

                s = None

                sleep_ms(2000)

        if s is None:
            raise Exception("No conecta con Ollama")

        s.settimeout(180)

        s.write((
            "POST /api/generate HTTP/1.1\r\nHost: " +
            IP_PC + ":" + str(PUERTO) +
            "\r\nContent-Type: application/json\r\nContent-Length: " +
            str(len(cuerpo)) +
            "\r\nConnection: close\r\n\r\n"
        ).encode())

        s.write(cuerpo)

        resp = b""

        while True:

            b = s.recv(2048)

            if not b:
                break

            resp += b

        sep = resp.find(b"\r\n\r\n")

        if sep < 0:
            raise Exception("Respuesta HTTP invalida")

        enc = resp[:sep].decode("utf-8", "ignore")

        cont = resp[sep + 4:]

        if "200" not in enc.split("\r\n")[0]:

            print(cont.decode("utf-8", "ignore"))

            raise Exception("Ollama devolvio un error")

        if "transfer-encoding: chunked" in enc.lower():

            cont = decodificar_chunked(cont)

        cont = cont.strip()

        if len(cont) == 0:
            raise Exception("Respuesta vacia")

        res = json.loads(
            cont.decode("utf-8", "ignore")
        )

        if "response" not in res:
            raise Exception("Falta el campo response")

        return res["response"]

    finally:

        if s is not None:
            s.close()


# =====================================================
# LIMPIAR RESPUESTA
# =====================================================

def limpiar(resp, prefijo):

    sal = ""

    for l in resp.split("\n"):

        t = l.strip()

        if t.upper().startswith(prefijo) and ":" in t:

            nom, dat = t.split(":", 1)

            v = dat.strip().split(" - ")

            if len(v) >= 2:

                sal += (
                    nom.strip() + ": " +
                    v[0].strip() + " - " +
                    v[1].strip() + "\n"
                )

            else:

                sal += t + "\n"

    return sal.strip() if sal else resp


# =====================================================
# PROMPT RESISTENCIAS
# =====================================================

def prompt_resistencias(lote):

    txt = ""

    for i in range(len(lote)):

        txt += (
            "Resistencia " + str(i + 1) + ": " +
            str(lote[i]["medicion"]) +
            " ohmios. Comercial: " +
            str(lote[i]["comercial"]) +
            " ohmios.\n"
        )

    p = (
        "Analiza estas 10 resistencias. Para cada una, informa "
        "solamente el numero, el valor medido y el valor comercial "
        "proporcionado. No escribas COINCIDE ni NO COINCIDE. "
        "No evalues el lote completo. No inventes ni cambies "
        "los valores comerciales.\n\n" +
        txt +
        "\nResponde exactamente con este formato, una resistencia "
        "por linea:\n\n"
    )

    for i in range(1, 11):

        p += (
            "RESISTENCIA " + str(i) +
            ": valor medido - valor comercial\n"
        )

    return p


# =====================================================
# PROMPT CAPACITORES
# =====================================================

def prompt_capacitores(lote, comerciales, unidad):

    txt = ""

    for i in range(len(lote)):

        txt += (
            "Capacitor " + str(i + 1) + ": " +
            str(lote[i]) + " " + unidad + ".\n"
        )

    p = (
        "MODO DE MEDICION: " +
        (
            "PICOCAPACITORES"
            if unidad == "pF"
            else "CAPACITORES RC"
        ) +
        "\nLa lista de valores comerciales esta expresada en " +
        unidad + ":\n" +
        json.dumps(comerciales) +
        "\n\n"
        "Para cada capacitor medido, elegi el valor comercial de "
        "la lista mas cercano al valor medido. Usa unicamente "
        "valores de la lista, conserva las unidades y no inventes "
        "valores. No mezcles este modo con resistencias ni con "
        "el otro modo de capacitores. No evalues el lote completo.\n\n" +
        txt +
        "\nResponde exactamente con este formato, un capacitor "
        "por linea:\n\n"
    )

    for i in range(1, 11):

        p += (
            "CAPACITOR " + str(i) +
            ": valor medido - valor comercial\n"
        )

    return p


# =====================================================
# LOTES DE MEDICION
# =====================================================

def medir_lote(nombre, medir, un):

    lote = []

    for n in range(1, N + 1):

        print("\n--------------------------------")
        print(nombre, n, "DE", N)

        v = medir()

        intentos = 0

        while v is None and intentos < 3:

            print("Medicion fuera de rango. Reintentando...")

            sleep_ms(300)

            v = medir()

            intentos += 1

        if v is None:

            print(
                "No se pudo medir este elemento "
                "luego de 4 intentos."
            )

            print("Lote cancelado.")

            return None

        print("Valor medido:", formato(v, un))

        lote.append(v)

        sleep_ms(250)

    return lote


def esperar_boton():

    global medir_pendiente

    sleep_ms(800)

    medir_pendiente = False

    while not medir_pendiente:

        verificar_inactividad(permitir_dormir=False)

        sleep_ms(50)


def medir_lote_pantalla(
    nombre,
    medir,
    un,
    pagina_fin=None
):

    global contador

    lote = []

    contador = 0

    for n in range(1, N + 1):

        print("\n--------------------------------")

        print(nombre, n, "DE", N)

        print("Apreta el boton de la pantalla para medir")

        esperar_boton()

        v = medir()

        intentos = 0

        while v is None and intentos < 3:

            print("Medicion fuera de rango. Reintentando...")

            sleep_ms(300)

            v = medir()

            intentos += 1

        if v is None:

            print(
                "No se pudo medir este elemento "
                "luego de 4 intentos."
            )

            print("Lote cancelado.")

            return None

        print("Valor medido:", formato(v, un))

        lote.append(v)

        contador += 1

    if pagina_fin is not None:
        cambiar_pagina(pagina_fin)

    return lote


# =====================================================
# VALIDAR RESPUESTA OLLAMA: RESISTENCIAS
# =====================================================

def respuesta_ollama_resistencias_valida(respuesta):

    if respuesta is None:
        return False

    texto = respuesta.upper()

    for numero in range(1, 11):

        etiqueta = "RESISTENCIA " + str(numero) + ":"

        inicio = texto.find(etiqueta)

        if inicio < 0:
            return False

        fin = texto.find("\n", inicio)

        if fin < 0:
            fin = len(texto)

        linea = texto[inicio:fin]

        dato = linea.split(":", 1)[1].strip()

        if dato == "" or dato == "-":
            return False

    return True


# =====================================================
# VALIDAR RESPUESTA OLLAMA: CAPACITORES
# =====================================================

def respuesta_ollama_capacitores_valida(respuesta):

    if respuesta is None:
        return False

    texto = respuesta.upper()

    for numero in range(1, 11):

        etiqueta = "CAPACITOR " + str(numero) + ":"

        inicio = texto.find(etiqueta)

        if inicio < 0:
            return False

        fin = texto.find("\n", inicio)

        if fin < 0:
            fin = len(texto)

        linea = texto[inicio:fin]

        dato = linea.split(":", 1)[1].strip()

        if dato == "" or dato == "-":
            return False

    return True


# =====================================================
# LOTE DE RESISTENCIAS
# =====================================================

def lote_resistencias(comerciales):

    global mediciones_dwin
    global resultado_dwin
    global ollama_resistencias_listo

    ollama_resistencias_listo = False

    med = medir_lote_pantalla(
        "RESISTENCIA",
        medir_resistencia,
        UN_R,
        None
    )

    if med is None:

        print("Lote cancelado.")

        return

    mediciones_dwin = med

    lote = [

        {
            "medicion": m,
            "comercial": elegir_comercial(m, comerciales)
        }

        for m in med
    ]

    prom = sum(med) / N

    ok_lote = all(
        x["comercial"] == lote[0]["comercial"]
        for x in lote
    )

    resultado_dwin = (
        prom,
        elegir_comercial(prom, comerciales),
        ok_lote
    )

    print("\n=== LOTE DE 10 RESISTENCIAS ===")

    for i in range(N):

        print(
            "R%d: %s - %s" %
            (
                i + 1,
                formato(lote[i]["medicion"], UN_R),
                formato(lote[i]["comercial"], UN_R)
            )
        )

    print("\nEnviando las 10 mediciones a Ollama...")

    try:

        respuesta_original = consultar(
            prompt_resistencias(lote)
        )

        r = limpiar(
            respuesta_original,
            "RESISTENCIA"
        )

        print("\n=== RESULTADO DE OLLAMA ===\n" + r)

        if respuesta_ollama_resistencias_valida(
            respuesta_original
        ):

            ollama_resistencias_listo = True

            print("\nOllama devolvio los 10 valores correctamente.")

            print("BOTON 0D01 HABILITADO.")

        else:

            ollama_resistencias_listo = False

            print(
                "\nLa respuesta de Ollama no contiene "
                "los 10 valores requeridos."
            )

            print("BOTON 0D01 BLOQUEADO.")

    except Exception as e:

        ollama_resistencias_listo = False

        print("ERROR AL CONSULTAR OLLAMA:", e)

        print("BOTON 0D01 BLOQUEADO.")

    c0 = lote[0]["comercial"]

    ok = all(
        x["comercial"] == c0
        for x in lote
    )

    print("\n=== RESULTADO DEL LOTE ===")

    if ok:

        print(
            "VALOR COMERCIAL DEL LOTE:",
            formato(c0, UN_R)
        )

        print("LOTE: COINCIDE")

    else:

        print("LOTE: NO COINCIDE")


# =====================================================
# LOTE DE CAPACITORES (RC Y PICO)
# =====================================================

def lote_capacitores(
    comerciales,
    medir,
    un,
    unidad,
    pantalla=False
):

    global mediciones_cap_dwin
    global mediciones_pico_dwin
    global resultado_cap_dwin
    global ollama_capacitores_listo
    global resultado_pico_dwin
    global ollama_pico_listo

    # NUEVO PICO: los picocapacitores no usan los datos del RC
    es_pico = (unidad == "pF")

    if not es_pico:

        ollama_capacitores_listo = False

        resultado_cap_dwin = None

    else:

        ollama_pico_listo = False

        resultado_pico_dwin = None

    if pantalla:

        med = medir_lote_pantalla(
            "CAPACITOR",
            medir,
            un,
            None
        )

    else:

        med = medir_lote(
            "CAPACITOR",
            medir,
            un
        )

    if med is None:

        print("Lote cancelado.")

        return

    # Guardar las diez mediciones: pagina 39 (RC) o pagina 52 (pico).
    if pantalla:

        if es_pico:

            mediciones_pico_dwin = med

        else:

            mediciones_cap_dwin = med

    print("\n=== LOTE DE 10 CAPACITORES ===")

    for i in range(N):

        print(
            "C%d: %s" %
            (
                i + 1,
                formato(med[i], un)
            )
        )

    # Valor comercial mas cercano de cada capacitor.
    com = [
        cercano(m, comerciales)
        for m in med
    ]

    # Promedio de las diez mediciones.
    prom = sum(med) / N

    # Comprobar si los diez valores comerciales coinciden.
    ok = all(
        c == com[0]
        for c in com
    )

    # Comercial mas cercano al promedio.
    com_prom = cercano(prom, comerciales)

    # Guardar resultados para pagina 40 (solo RC).
    if pantalla and not es_pico:

        resultado_cap_dwin = (
            prom,
            com_prom,
            ok
        )

    # NUEVO: guardar resultados para pagina 53 (solo pico)
    if pantalla and es_pico:

        resultado_pico_dwin = (
            prom,
            com_prom,
            ok
        )

    print("\nEnviando las 10 mediciones a Ollama...")

    try:

        respuesta_original = consultar(
            prompt_capacitores(
                med,
                comerciales,
                unidad
            )
        )

        r = limpiar(
            respuesta_original,
            "CAPACITOR"
        )

        print("\n=== RESULTADO DE OLLAMA ===")

        print(r)

        if pantalla and not es_pico:

            if respuesta_ollama_capacitores_valida(
                respuesta_original
            ):

                ollama_capacitores_listo = True

                print(
                    "\nOllama devolvio los 10 valores correctamente."
                )

                print("BOTON 2701 HABILITADO.")

            else:

                ollama_capacitores_listo = False

                print(
                    "\nOllama no devolvio los 10 valores requeridos."
                )

                print("BOTON 2701 BLOQUEADO.")

        # NUEVO: habilitar el boton 3401 cuando Ollama responde (pico)
        if pantalla and es_pico:

            if respuesta_ollama_capacitores_valida(
                respuesta_original
            ):

                ollama_pico_listo = True

                print(
                    "\nOllama devolvio los 10 valores correctamente."
                )

                print("BOTON 3401 HABILITADO.")

            else:

                ollama_pico_listo = False

                print(
                    "\nOllama no devolvio los 10 valores requeridos."
                )

                print("BOTON 3401 BLOQUEADO.")

    except Exception as e:

        if not es_pico:
            ollama_capacitores_listo = False
        else:
            ollama_pico_listo = False

        print("ERROR AL CONSULTAR OLLAMA:", e)

        if pantalla and not es_pico:
            print("BOTON 2701 BLOQUEADO.")

        if pantalla and es_pico:
            print("BOTON 3401 BLOQUEADO.")

    print("\n=== RESULTADO DEL LOTE ===")

    print("Promedio:", formato(prom, un))

    print("Min:", formato(min(med), un))

    print("Max:", formato(max(med), un))

    if ok:

        print(
            "VALOR COMERCIAL DEL LOTE:",
            formato(com[0], un)
        )

        print("LOTE: COINCIDE")

    else:

        print(
            "VALOR COMERCIAL MAS CERCANO AL PROMEDIO:",
            formato(com_prom, un)
        )

        print("LOTE: NO COINCIDE")


# =====================================================
# PROGRAMA PRINCIPAL
# =====================================================

try:

    # ARREGLADO: revisa que los VP de cada lista no se pisen
    revisar_campos("pagina 13", CAMPOS_DWIN)
    revisar_campos("pagina 14", CAMPOS_RES)
    revisar_campos("pagina 39", CAMPOS_CAP)
    revisar_campos("pagina 40", CAMPOS_RES_CAP)
    revisar_campos("pagina 52", CAMPOS_PICO)
    revisar_campos("pagina 53", CAMPOS_RES_PICO)
    revisar_campos("pagina 26", CAMPOS_DIODOS)
    revisar_campos("pagina 27", CAMPOS_RES_DIODO)

    # PRUEBA AUTOMATICA DE LA PAGINA 52: poner en False cuando ande bien
    if PRUEBA_PAGINA52:
        print("\n=== PRUEBA PAGINA 52 (10 segundos) ===")
        prueba_pagina52()
        sleep_ms(10000)
        cambiar_pagina(1)

    conectar_wifi()

    uart.irq(
        handler=handler_uart,
        trigger=UART.IRQ_RX
    )

    ajustar_brillo(BRILLO_ALTO)

    # JSON DE RESISTENCIAS
    com_r = cargar_lista_json(
        "datos.json",
        [
            "valores_comerciales_ohms",
            "valores_comerciales",
            "valores_ohmios"
        ]
    )

    com_r.sort()

    # JSON DE PICOCAPACITORES
    com_pf = cargar_lista_json(
        "pico.json",
        [
            "valores_picocapacitores_faradios",
            "valores_picocapacitores_pf",
            "valores_picocapacitores",
            "valores_comerciales_pf"
        ]
    )

    com_pf.sort()

    # JSON DE CAPACITORES RC
    com_uf = cargar_lista_json(
        "capacitores.json",
        [
            "valores_capacitores_uf",
            "valores_comerciales_uf",
            "valores_capacitores"
        ]
    )

    com_uf.sort()

    # TABLA DE DIODOS Y LEDS (diodos_comerciales.json)
    tabla_diodos = cargar_base_diodos()

    print("\nSISTEMA LISTO - elegir modo en la pantalla")

    while True:

        verificar_inactividad()

        if modo_pendiente is None:

            sleep_ms(50)

            continue

        m = modo_pendiente

        modo_pendiente = None

        ocupado = True

        if m == 3:

            print("MODO: DIODOS")

            lote_diodos(tabla_diodos)

        elif m == 2:

            print("MODO: CAPACITORES RC")

            lote_capacitores(
                com_uf,
                medir_rc,
                UN_UF,
                "uF",
                True
            )

        elif m == 1:

            print("MODO: PICOCAPACITORES")

            # NUEVO PICO: ahora mide con un toque del boton por medicion
            lote_capacitores(
                com_pf,
                medir_capacitor,
                UN_C,
                "pF",
                True
            )

        else:

            print("MODO: RESISTENCIAS")

            lote_resistencias(com_r)

        ocupado = False

        ultimo_toque = time.ticks_ms()

        print("\n=== LOTE TERMINADO ===")


finally:

    desactivar_escalas()

    desactivar_escalas_rc()

    descarga.init(Pin.OUT, value=0)

    exc.value(0)

    exc_diodo.value(0)

    Pin(GPIO_ADC_C, Pin.OUT, value=0)
