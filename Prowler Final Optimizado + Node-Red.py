# =====================================================================
# MEDIDOR DE COMPONENTES - ESP32-S3 + PANTALLA DWIN + OLLAMA
# ---------------------------------------------------------------------
# Mide lotes de 10 componentes: resistencias, capacitores RC,
# picocapacitores y diodos/LEDs. Cada medicion se hace al tocar un boton
# de la pantalla. Al terminar el lote, las mediciones se mandan a Ollama
# y despues se pueden ver en la pantalla los 10 valores y el resultado
# del lote (promedio, valor comercial y si el lote coincide).
#
# Archivos que tienen que estar en el ESP32 junto a este programa:
#   datos.json               valores comerciales de resistencias (ohm)
#   capacitores.json         valores comerciales de capacitores RC (uF)
#   pico.json                valores comerciales de picocapacitores (pF)
#   diodos_comerciales.json  tipos de diodos y LEDs con su rango de Vf
# =====================================================================

import network, json, socket
from machine import Pin, ADC, UART, lightsleep
from time import sleep_ms, ticks_ms, ticks_us, ticks_diff
import esp32


# =====================================================================
# 1. CONFIGURACION GENERAL
# =====================================================================

# Pantalla DWIN: GPIO 38 (TX) -> RX pantalla / GPIO 39 (RX) <- TX pantalla
uart = UART(1, baudrate=115200, tx=38, rx=39)

# Wi-Fi y PC donde corre Ollama
WIFI = "Aylulinda"
CLAVE = "aylu0808"
IP_PC = "10.146.26.120"
PUERTO = 11434
MODELO = "qwen2.5:3b"

N = 10            # componentes por lote
V_EXC = 3.280     # tension de salida de los GPIO (V)


MQTT_BROKER   = "broker.hivemq.com"		# broker público de prueba
MQTT_PORT     = 1883
CLIENT_ID     = "ESP32_Prowler_Client"
TOPIC_PUB     = "esp32/componentes"
# DASHBOARD Node-red:   	http://localhost:1880/ui


# =====================================================================
# 2. MODO REPOSO
# ---------------------------------------------------------------------
# Si nadie toca un boton durante TIEMPO_INACTIVIDAD_MS, la pantalla baja
# a BRILLO_BAJO y el ESP32 entra en lightsleep (se congela, pero no
# pierde las variables). Al tocar un boton, la pantalla manda datos por
# su TX y el ESP32 se despierta.
#
# CABLEADO: el TX de la pantalla va al GPIO 39 (UART) y TAMBIEN al
# PIN_DESPERTAR. El GPIO 39 no puede despertar al ESP32-S3: solo pueden
# los GPIO 0 a 21.
#
# Mientras se esta midiendo un lote el ESP32 no se duerme: solo baja el
# brillo, que vuelve con el proximo toque.
# =====================================================================

TIEMPO_INACTIVIDAD_MS = 60000   # 1 minuto sin tocar
BRILLO_ALTO = 100               # brillo normal (0 a 100)
BRILLO_BAJO = 10                # 0 = apagada; de 1 a 5 puede titilar
PIN_DESPERTAR = 13              # GPIO 0 a 21 unido al TX de la pantalla
USAR_SLEEP = True               # False: desactiva el modo reposo

# PULL_UP: evita que el ESP32 se despierte solo por ruido en el cable
pin_despertar = Pin(PIN_DESPERTAR, Pin.IN, Pin.PULL_UP)
esp32.wake_on_ext0(pin=pin_despertar, level=esp32.WAKEUP_ALL_LOW)


# =====================================================================
# 3. PANTALLA: PAGINAS, BOTONES Y CAMPOS DE TEXTO
# ---------------------------------------------------------------------
# Cada campo de texto es (VP, largo en bytes). El largo es el espacio
# que hay hasta el VP del campo siguiente (cada VP guarda 2 caracteres)
# y tiene que coincidir con el Text Length del control en DGUS.
# Si un campo es mas largo que su espacio, pisa al campo siguiente.
# =====================================================================

def campos_seguidos(vp_inicial, largo, cantidad=10):
    # Campos del mismo largo, uno a continuacion del otro
    return [(vp_inicial + (largo // 2) * i, largo) for i in range(cantidad)]


# Paginas 13 y 26: los campos van creciendo (8, 8, 12, 12, ... 24)
LARGOS_CRECIENTES = [8, 8, 12, 12, 16, 16, 20, 20, 24, 24]


def campos_crecientes(vp_inicial):
    campos = []
    vp = vp_inicial

    for largo in LARGOS_CRECIENTES:
        campos.append((vp, largo))
        vp += largo // 2

    return campos


# Botones que vuelven a la pagina 1
VP_VOLVER_1 = (0x0000, 0x0300, 0x0500, 0x0600, 0x0601,
               0x0E01, 0x2801, 0x1B01, 0x3501)

# Configuracion de cada modo. Para todos funciona igual:
#   vp_iniciar   boton de la pagina 1 que arranca el lote
#   vp_medir     boton que mide un componente y pasa a la pagina siguiente
#   paginas      primera y ultima pagina de medicion
#   vp_valores   boton que abre la pagina con los 10 valores
#   vp_resultado boton que abre la pagina con el resultado del lote
#   valores_esperan_ollama  True: el boton de los 10 valores queda
#                bloqueado hasta que Ollama responde (en todos los modos)
MODOS = {
    "resistencias": {
        "nombre": "RESISTENCIA",
        "vp_iniciar": 0x0100,
        "vp_medir": 0x0201,
        "paginas": (2, 11),
        "vp_valores": 0x0C01,
        "pagina_valores": 13,
        "campos_valores": campos_crecientes(0x8D01),
        "vp_resultado": 0x0D01,
        "pagina_resultado": 14,
        "campos_resultado": [(0x8E01, 8), (0x8E07, 8), (0x8E0D, 12)],
        "valores_esperan_ollama": True,
    },
    "capacitores": {
        "nombre": "CAPACITOR",
        "vp_iniciar": 0x0102,
        "vp_medir": 0x1C01,
        "paginas": (28, 37),
        "vp_valores": 0x2601,
        "pagina_valores": 39,
        "campos_valores": campos_seguidos(0xA701, 8),
        "vp_resultado": 0x2701,
        "pagina_resultado": 40,
        "campos_resultado": campos_seguidos(0xA801, 12, 3),
        "valores_esperan_ollama": True,
    },
    "picocapacitores": {
        "nombre": "PICOCAPACITOR",
        "vp_iniciar": 0x0103,
        "vp_medir": 0x2901,
        "paginas": (41, 50),
        "vp_valores": 0x3301,
        "pagina_valores": 52,
        "campos_valores": campos_seguidos(0xB401, 8),
        "vp_resultado": 0x3401,
        "pagina_resultado": 53,
        "campos_resultado": campos_seguidos(0xB501, 12, 3),
        "valores_esperan_ollama": True,
    },
    "diodos": {
        "nombre": "DIODO",
        "vp_iniciar": 0x0101,
        "vp_medir": 0x0F01,
        "paginas": (15, 24),
        "vp_valores": 0x1901,
        "pagina_valores": 26,
        "campos_valores": campos_crecientes(0x9A01),
        "vp_resultado": 0x1A01,
        "pagina_resultado": 27,
        "campos_resultado": campos_seguidos(0x9B01, 12, 3),
        "valores_esperan_ollama": True,
    },
}

# Datos del ultimo lote de cada modo (se borran al iniciar uno nuevo)
for m in MODOS.values():
    m["pagina"] = m["paginas"][0]   # pagina de medicion actual
    m["mediciones"] = []
    m["resultado"] = None           # (promedio, comercial, coincide)
    m["ollama_listo"] = False       # True cuando Ollama respondio bien

# Estado general compartido con la interrupcion de la pantalla
estado = {
    "modo_pendiente": None,   # modo que se eligio en la pagina 1
    "ocupado": False,         # True mientras se mide un lote
    "medir_pendiente": False, # True cuando se toco el boton de medir
    "ultimo_toque": ticks_ms(),
    "pantalla_baja": False,   # True si se bajo el brillo sin dormir
}


# =====================================================================
# 4. HARDWARE DE MEDICION
# =====================================================================

# --- Resistencias: divisor con 5 resistencias de referencia ---
# (GPIO que alimenta la escala, resistencia de referencia en ohm)
ESCALAS_R = [(5, 464), (6, 2164), (7, 9900), (8, 46300), (9, 265300)]
ADC_MIN_R, ADC_MAX_R = 265, 3225   # zona util del ADC
MUESTRAS_R = 12
T_ESTABLE_R = 20                   # ms de espera antes de leer

adc_r = ADC(Pin(1))
adc_r.atten(ADC.ATTN_11DB)
pines_r = {g: Pin(g, Pin.IN) for g, r in ESCALAS_R}

# --- Picocapacitores: divisor capacitivo ---
GPIO_EXC_C = 47
GPIO_ADC_C = 2
C_REF = 115        # capacidad de referencia (pF)
C_P = 85           # capacidad parasita del circuito (pF)
MUESTRAS_C = 20
ADC_MIN_C, ADC_MAX_C = 0, 4095

exc_c = Pin(GPIO_EXC_C, Pin.OUT, value=0)

# --- Capacitores RC: tiempo de carga con 4 resistencias ---
ESCALAS_RC = [(3, 47000), (8, 10000), (18, 2200), (17, 470)]
GPIO_DESCARGA = 17
ADC_UMBRAL = 2428        # lectura del ADC al ~63 % de la carga (1 tau)
ADC_DESCARGADO = 40
TIEMPO_MIN = 2500        # us: por debajo, el capacitor es muy chico
TIEMPO_MAX = 150000      # us: por encima, se pasa a la escala siguiente
TIMEOUT_FINAL = 60000000 # us: limite en la ultima escala
MUESTRAS_RC = 3

adc_rc = ADC(Pin(4))
adc_rc.atten(ADC.ATTN_11DB)
pines_rc = {g: Pin(g, Pin.IN) for g, r in ESCALAS_RC}
descarga = Pin(GPIO_DESCARGA, Pin.OUT, value=0)

# --- Diodos: GPIO 40 -> 2164 ohm -> anodo (GPIO 10); catodo a GND ---
R_REF_DIODO = 2164.0
MUESTRAS_DIODO = 32
ADC_MIN_DIODO, ADC_MAX_DIODO = 80, 4000

exc_diodo = Pin(40, Pin.OUT, value=0)
adc_diodo = ADC(Pin(10))
adc_diodo.atten(ADC.ATTN_11DB)

# Unidades para mostrar los valores
UN_R = [(1e6, " MOhm"), (1e3, " kOhm"), (1, " Ohm")]   # valores en ohm
UN_C = [(1e6, " uF"), (1e3, " nF"), (1, " pF")]        # valores en pF
UN_UF = [(1, " uF"), (0.001, " nF")]                   # valores en uF


# =====================================================================
# 5. COMUNICACION CON LA PANTALLA DWIN
# ---------------------------------------------------------------------
# Trama de escritura: 5A A5 <largo> 82 <VP alto> <VP bajo> <datos...>
# =====================================================================

def escribir_vp(vp, datos):
    uart.write(bytes([0x5A, 0xA5, len(datos) + 3, 0x82,
                      (vp >> 8) & 0xFF, vp & 0xFF]) + datos)


def escribir_texto(campo, texto):
    # Completa con espacios hasta el largo del campo: asi se borra
    # lo que hubiera escrito antes en ese lugar.
    vp, largo = campo
    d = str(texto).encode("ascii", "replace")[:largo]
    escribir_vp(vp, d + b" " * (largo - len(d)))
    sleep_ms(50)


def cambiar_pagina(pagina):
    # VP 0x0084: 5A 01 + numero de pagina
    escribir_vp(0x0084, bytes([0x5A, 0x01, (pagina >> 8) & 0xFF,
                               pagina & 0xFF]))


def ajustar_brillo(nivel):
    # VP 0x0082: brillo de 0 a 100
    nivel = max(0, min(100, nivel))
    escribir_vp(0x0082, bytes([nivel]))
    print("[ESP32 -> DWIN] Brillo:", nivel)


# =====================================================================
# 6. FORMATO DE LOS VALORES PARA LA PANTALLA
# =====================================================================

def formato(v, un):
    # Elige la unidad segun el tamano: 0.0047 uF -> "4.7 nF"
    if v is None:
        return "Ninguno"

    for f, s in un:
        if v >= f:
            t = str(round(v / f, 2))
            if t.endswith(".0"):
                t = t[:-2]
            return t + s

    return str(round(v, 2)) + un[-1][1]


def formato_cap(v, un, largo):
    # Igual que formato(), pero si no entra le saca el espacio y lo corta
    t = formato(v, un)
    if len(t) > largo:
        t = t.replace(" ", "")
    return t[:largo]


def formato_ohm(v, largo):
    # Resistencias en la pantalla: 4690 -> "4.7k ohm"
    f, s = 1, ""
    for ff, ss in ((1e6, "M"), (1e3, "k"), (1, "")):
        if v >= ff:
            f, s = ff, ss
            break

    t = ("%.1f" % (v / f)) + s + " ohm"
    if len(t) > largo:
        t = str(round(v / f)) + s + " ohm"
    return t[:largo]


def texto_diodo(dato):
    # Diodos en la pantalla: "1.809 V", o el motivo si no se pudo medir
    if dato["vf"] is not None:
        return "%.3f V" % dato["vf"]
    if dato["estado"] == "abierto":
        return "ABIERTO"
    if dato["estado"] == "corto":
        return "CORTO"
    return "ERROR"


def nombre_corto(tipo):
    # Nombre del tipo de diodo para la pantalla (max 12 letras)
    return str(tipo.get("corto", tipo["familia"]))[:12]


def texto_valor(nombre_modo, v, largo):
    # Convierte un valor guardado (numero) en el texto con unidad
    if v is None:
        return "---"
    if nombre_modo == "resistencias":
        return formato_ohm(v, largo)
    if nombre_modo == "capacitores":
        return formato_cap(v, UN_UF, largo)
    if nombre_modo == "picocapacitores":
        return formato_cap(v, UN_C, largo)
    return texto_diodo(v)

# -----------------------------------------------------------------------
def enviar_lista_mqtt(nombre_modo):
    m = MODOS[nombre_modo]
    # lista_valores: Lista de strings (ej: ["220 Ω", "1 kΩ", "4.7 kΩ"])
    mediciones = []									 # Armar lista de diccionarios
    for indice, valor in enumerate(lista_valores, start=1):
        mediciones.append({"id": indice, "valor_texto": str(valor) })
    
    paquete = {"mediciones": mediciones} 			# Estructura principal esperada por Node-RED
    payload = json.dumps(paquete).encode('utf-8')	# Formato JSON con codificacion utf-8
    client.publish(TOPIC_PUB, payload) 				# Envio a TOPIC_PUB
    print(f"[MQTT TX] Enviadas '{len('lista_valores')}' mediciones a '{TOPIC_PUB}'")
    


# =====================================================================
# 7. PAGINAS DE VALORES Y DE RESULTADO (iguales para todos los modos)
# ---------------------------------------------------------------------
# Primero se cambia de pagina y despues se escriben los textos.
# =====================================================================

def mostrar_valores(nombre_modo):
    m = MODOS[nombre_modo]

    cambiar_pagina(m["pagina_valores"])
    sleep_ms(300)

    for campo, v in zip(m["campos_valores"], m["mediciones"]):
        escribir_texto(campo, texto_valor(nombre_modo, v, campo[1]))
        
        
        
        
def mostrar_valores_mqtt(nombre_modo):
    m = MODOS[nombre_modo]

    cambiar_pagina(m["pagina_valores"])
    sleep_ms(300)
    
    mediciones = []									 # Armar lista de diccionarios
        
    for campo, v in zip(m["campos_valores"], m["mediciones"]):
        escribir_texto(campo, texto_valor(nombre_modo, v, campo[1]))
        mediciones.append({"valor_texto": texto_valor(nombre_modo, v, campo[1])})
        
    paquete = {"tipo_componente": m["nombre"], "mediciones": mediciones} 			# Estructura principal esperada por Node-RED
    payload = json.dumps(paquete).encode('utf-8')	# Formato JSON con codificacion utf-8
    client.publish(TOPIC_PUB, payload) 				# Envio a TOPIC_PUB
    print(f"[MQTT TX] Enviadas '{len(mediciones)}' mediciones a '{TOPIC_PUB}'")





def mostrar_resultado(nombre_modo):
    m = MODOS[nombre_modo]
    prom, com, ok = m["resultado"]
    c_prom, c_com, c_ok = m["campos_resultado"]

    cambiar_pagina(m["pagina_resultado"])
    sleep_ms(300)

    if nombre_modo == "diodos":
        escribir_texto(c_prom, "%.3f V" % prom)
        escribir_texto(c_com, nombre_corto(com) if com else "DESCONOCIDO")
    else:
        escribir_texto(c_prom, texto_valor(nombre_modo, prom, c_prom[1]))
        escribir_texto(c_com, texto_valor(nombre_modo, com, c_com[1]))

    escribir_texto(c_ok, "COINCIDE" if ok else "NO COINCIDE")


# =====================================================================
# 8. MODO REPOSO
# =====================================================================

def verificar_inactividad(permitir_dormir=True):
    if not USAR_SLEEP:
        return

    if ticks_diff(ticks_ms(), estado["ultimo_toque"]) < TIEMPO_INACTIVIDAD_MS:
        return

    if not permitir_dormir:
        # Durante un lote: solo baja el brillo (vuelve con el proximo toque)
        if not estado["pantalla_baja"]:
            ajustar_brillo(BRILLO_BAJO)
            estado["pantalla_baja"] = True
        return

    ajustar_brillo(BRILLO_BAJO)
    sleep_ms(100)          # deja salir la trama del brillo
    lightsleep()           # duerme hasta que la pantalla mande algo

    # --- Al tocar un boton, el ESP32 sigue desde aca ---
    sleep_ms(50)
    uart.read()            # descarta el toque que lo desperto
    ajustar_brillo(BRILLO_ALTO)
    estado["pantalla_baja"] = False
    estado["ultimo_toque"] = ticks_ms()


# =====================================================================
# 9. BOTONES DE LA PANTALLA (INTERRUPCION DE LA UART)
# ---------------------------------------------------------------------
# Al tocar un boton, la pantalla manda:
#   5A A5 <largo> 83 <VP alto> <VP bajo> <palabras> <valor>
# Solo importa el VP: dice que boton se toco.
# =====================================================================

def handler_uart(uart_obj):
    if not uart_obj.any():
        return

    sleep_ms(30)              # espera a que llegue la trama completa
    datos = uart_obj.read()

    if (not datos or len(datos) < 9 or datos[0] != 0x5A or
            datos[1] != 0xA5 or datos[3] != 0x83):
        return                # no es un toque (por ejemplo un ACK)

    vp = (datos[4] << 8) | datos[5]
    estado["ultimo_toque"] = ticks_ms()

    # Si solo se habia bajado el brillo, el toque sirve para subirlo
    if estado["pantalla_baja"]:
        ajustar_brillo(BRILLO_ALTO)
        estado["pantalla_baja"] = False
        return

    if vp in VP_VOLVER_1:
        cambiar_pagina(1)
        return

    for nombre_modo, m in MODOS.items():

        # Iniciar un lote nuevo
        if vp == m["vp_iniciar"]:
            if not estado["ocupado"]:
                m["pagina"] = m["paginas"][0]
                m["mediciones"] = []
                m["resultado"] = None
                m["ollama_listo"] = False
                cambiar_pagina(m["pagina"])
                estado["modo_pendiente"] = nombre_modo
            return

        # Medir un componente y pasar a la pagina siguiente
        if vp == m["vp_medir"]:
            if m["paginas"][0] <= m["pagina"] <= m["paginas"][1]:
                estado["medir_pendiente"] = True
                m["pagina"] += 1
                cambiar_pagina(m["pagina"])
            return

        # Pagina con los 10 valores medidos
        if vp == m["vp_valores"]:
            if len(m["mediciones"]) == N and (
                    m["ollama_listo"] or not m["valores_esperan_ollama"]):
                mostrar_valores_mqtt(nombre_modo)
            return

        # Pagina con el resultado del lote (solo si Ollama respondio)
        if vp == m["vp_resultado"]:
            if m["ollama_listo"] and m["resultado"] is not None:
                mostrar_resultado(nombre_modo)
            return


# =====================================================================
# 10. WI-FI, ARCHIVOS JSON Y OLLAMA
# =====================================================================

wlan = network.WLAN(network.STA_IF)


def conectar_wifi():
    wlan.active(True)
    wlan.config(pm=network.WLAN.PM_NONE)   # sin ahorro de energia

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
    print("Wi-Fi conectado, IP:", wlan.ifconfig()[0])


def cargar_json(archivo):
    with open(archivo, "r") as f:
        datos = json.load(f)

    if not isinstance(datos, dict):
        raise Exception(archivo + " debe contener un objeto JSON.")

    return datos


def cargar_lista_json(archivo, claves):
    # Devuelve la primera lista no vacia que encuentre con esas claves
    datos = cargar_json(archivo)

    for clave in claves:
        if isinstance(datos.get(clave), list) and datos[clave]:
            lista = datos[clave]
            lista.sort()
            return lista

    raise Exception("No se encontro una lista valida en " + archivo)


def cargar_tabla_diodos():
    base = cargar_json("diodos_comerciales.json")

    tabla = [
        d for d in base.get("diodos", [])
        if None not in (d.get("familia"), d.get("vf_min"),
                        d.get("vf_tipica"), d.get("vf_max"))
    ]

    if not tabla:
        raise Exception("No hay tipos validos en diodos_comerciales.json")

    return tabla


def decodificar_chunked(c):
    # Ollama a veces manda la respuesta en partes ("chunked")
    out = b""
    pos = 0

    while pos < len(c):
        fin = c.find(b"\r\n", pos)
        if fin < 0:
            break

        try:
            tam = int(c[pos:fin].decode("ascii"), 16)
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
    # Manda el prompt a Ollama por HTTP y devuelve el texto de la respuesta
    if not wlan.isconnected():
        conectar_wifi()

    cuerpo = json.dumps({
        "model": MODELO,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "10m",
        "options": {"num_predict": 300}
    }).encode()

    s = None

    try:
        for i in range(3):                  # 3 intentos de conexion
            s = socket.socket()
            s.settimeout(10)
            try:
                s.connect((IP_PC, PUERTO))
                break
            except OSError:
                s.close()
                s = None
                sleep_ms(2000)

        if s is None:
            raise Exception("No conecta con Ollama")

        s.settimeout(180)   # la primera consulta tarda: carga el modelo

        s.write((
            "POST /api/generate HTTP/1.1\r\nHost: " +
            IP_PC + ":" + str(PUERTO) +
            "\r\nContent-Type: application/json\r\nContent-Length: " +
            str(len(cuerpo)) + "\r\nConnection: close\r\n\r\n"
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

        encabezado = resp[:sep].decode("utf-8", "ignore")
        contenido = resp[sep + 4:]

        if "200" not in encabezado.split("\r\n")[0]:
            raise Exception("Ollama devolvio un error")

        if "transfer-encoding: chunked" in encabezado.lower():
            contenido = decodificar_chunked(contenido)

        contenido = contenido.strip()
        if not contenido:
            raise Exception("Respuesta vacia")

        res = json.loads(contenido.decode("utf-8", "ignore"))
        if "response" not in res:
            raise Exception("Falta el campo response")

        return res["response"]

    finally:
        if s is not None:
            s.close()


def respuesta_tiene_10(respuesta, etiqueta):
    # Verifica que Ollama haya respondido las 10 lineas pedidas:
    # "RESISTENCIA 1: ...", ..., "RESISTENCIA 10: ..."
    texto = respuesta.upper()

    for n in range(1, N + 1):
        ini = texto.find(etiqueta + " " + str(n) + ":")
        if ini < 0:
            return False

        fin = texto.find("\n", ini)
        dato = texto[ini:fin if fin >= 0 else len(texto)].split(":", 1)[1]

        if dato.strip() in ("", "-"):
            return False

    return True


def extraer_numero(texto):
    # Primer numero que aparece en el texto ("1,808 V" -> 1.808)
    num = ""
    for c in texto:
        if c.isdigit() or (c in ".," and num):
            num += "." if c == "," else c
        elif num:
            break
    try:
        return float(num)
    except:
        return None


def buscar_tipo(texto, tabla):
    # Busca en la tabla el tipo que nombro Ollama (exacto o parecido)
    t = texto.upper().strip()
    if not t:
        return None

    for d in tabla:
        if d["familia"].upper() == t:
            return d

    mejor = None
    for d in tabla:
        f = d["familia"].upper()
        if f in t or t in f or nombre_corto(d).upper() == t:
            if mejor is None or len(f) > len(mejor["familia"]):
                mejor = d
    return mejor


def respuesta_diodos_valida(respuesta, tabla):
    # Ollama tiene que contestar las 3 lineas: un PROMEDIO numerico,
    # un COMERCIAL que exista en la tabla y LOTE: COINCIDE / NO COINCIDE
    prom = com = ok = None

    for linea in respuesta.split("\n"):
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

    return prom is not None and com is not None and ok is not None


# =====================================================================
# 11. MEDICIONES
# =====================================================================

def adc_a_voltios(n):
    # Calibracion del ADC del ESP32 (lectura -> voltios)
    return -2.09174616e-8 * n**2 + 9.05325625e-4 * n - 0.00144014


# ---------------- Resistencias ----------------

def desactivar_escalas_r():
    for g in pines_r:
        pines_r[g].init(Pin.IN)


def medir_adc_r(g):
    # Alimenta una escala y promedia varias lecturas del ADC
    desactivar_escalas_r()
    pines_r[g].init(Pin.OUT)
    pines_r[g].value(1)
    sleep_ms(T_ESTABLE_R)

    s = 0
    for i in range(MUESTRAS_R):
        s += adc_r.read()
        sleep_ms(2)

    desactivar_escalas_r()
    return s / MUESTRAS_R


def medir_resistencia():
    # Prueba las 5 escalas y se queda con la que deja la tension mas
    # cerca de la mitad (ahi el divisor es mas preciso).
    mejor = None
    mejor_d = 1000000

    for g, rref in ESCALAS_R:
        c = medir_adc_r(g)

        if ADC_MIN_R <= c <= ADC_MAX_R:
            v = adc_a_voltios(c)

            if 0 < v < V_EXC:
                d = abs(v - V_EXC / 2)
                if d < mejor_d:
                    rx = rref * v / (V_EXC - v)
                    if rx > 0:
                        mejor = rx
                        mejor_d = d

    desactivar_escalas_r()
    return None if mejor is None else round(mejor, 2)


def elegir_comercial(r, comerciales):
    # Primer valor comercial igual o mayor (lista ordenada)
    for v in comerciales:
        if v >= r:
            return v
    return None


def cercano(x, lista):
    # Valor de la lista mas cercano a x
    mejor = None
    for v in lista:
        if mejor is None or abs(v - x) < abs(mejor - x):
            mejor = v
    return mejor


# ---------------- Picocapacitores ----------------

def leer_adc_c():
    exc_c.value(0)
    exc_diodo.value(0)

    Pin(GPIO_ADC_C, Pin.OUT, value=0)   # descarga la entrada
    sleep_ms(20)

    a = ADC(Pin(GPIO_ADC_C))
    a.atten(ADC.ATTN_11DB)

    exc_c.value(1)
    lectura = a.read()

    Pin(GPIO_ADC_C, Pin.OUT, value=0)
    exc_c.value(0)
    return lectura


def medir_picocapacitor():
    lect = [leer_adc_c() for i in range(MUESTRAS_C)]
    prom = sum(lect) / MUESTRAS_C

    if min(lect) < ADC_MIN_C or max(lect) > ADC_MAX_C:
        return None

    v = adc_a_voltios(prom)
    if v <= 0 or v >= V_EXC:
        return None

    # Divisor capacitivo: Cx = (Cref + Cp) * V / (Vexc - V)
    return round((C_REF + C_P) * v / (V_EXC - v), 2)


# ---------------- Capacitores RC ----------------

def desactivar_escalas_rc():
    for g in pines_rc:
        pines_rc[g].init(Pin.IN)


def descargar_rc():
    desactivar_escalas_rc()
    descarga.init(Pin.OUT, value=0)
    sleep_ms(10)

    t0 = ticks_ms()
    ok = True

    while adc_rc.read() > ADC_DESCARGADO:
        if ticks_diff(ticks_ms(), t0) > 5000:
            ok = False
            break
        sleep_ms(10)

    if ok:
        sleep_ms(30)

    desactivar_escalas_rc()
    descarga.value(0)
    return ok


def tiempo_carga(g, timeout):
    # Tiempo (us) que tarda el capacitor en llegar al umbral (1 tau)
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
    # 1) Busca la escala en la que el capacitor carga a tiempo
    sel = None

    for i, (g, rref) in enumerate(ESCALAS_RC):
        if not descargar_rc():
            return None

        tmo = TIMEOUT_FINAL if i == len(ESCALAS_RC) - 1 else TIEMPO_MAX
        t = tiempo_carga(g, tmo)

        if t is None:
            continue
        if t < TIEMPO_MIN:
            return None          # capacitor demasiado chico

        sel = (g, rref, t)
        break

    if sel is None:
        return None              # fuera de rango

    # 2) Repite la medicion en esa escala y promedia
    g, rref, t = sel
    tiempos = [t]

    for i in range(MUESTRAS_RC - 1):
        if not descargar_rc():
            return None
        t = tiempo_carga(g, TIMEOUT_FINAL)
        if t is None:
            return None
        tiempos.append(t)

    # tau = R * C  ->  C (uF) = t (us) / R (ohm)
    return round(sum(tiempos) / len(tiempos) / rref, 4)


# ---------------- Diodos ----------------

def medir_diodo():
    exc_diodo.value(0)
    sleep_ms(10)
    exc_diodo.value(1)
    sleep_ms(30)

    suma = 0
    for i in range(MUESTRAS_DIODO):
        suma += adc_diodo.read()
        sleep_ms(2)

    exc_diodo.value(0)
    prom = suma / MUESTRAS_DIODO

    dato = {"estado": "medido", "adc": round(prom, 1),
            "vf": None, "corriente_mA": None}

    if prom < ADC_MIN_DIODO:
        dato["estado"] = "corto"            # o Vf muy baja
    elif prom > ADC_MAX_DIODO:
        dato["estado"] = "abierto"          # no conduce
        dato["corriente_mA"] = 0
    else:
        vf = adc_a_voltios(prom)
        if 0 <= vf <= V_EXC:
            dato["vf"] = round(vf, 3)
            dato["corriente_mA"] = round(
                (V_EXC - vf) / R_REF_DIODO * 1000, 3)
        else:
            dato["estado"] = "error"

    return dato


def clasificar_vf(vf, tabla):
    # Tipo cuya Vf tipica esta mas cerca, entre los que contienen a vf
    if vf is None:
        return None

    candidatos = [(abs(vf - d["vf_tipica"]), d) for d in tabla
                  if d["vf_min"] <= vf <= d["vf_max"]]

    if not candidatos:
        return None

    candidatos.sort(key=lambda x: x[0])
    return candidatos[0][1]


def texto_tipo(vf, tabla):
    tipo = clasificar_vf(vf, tabla)
    return tipo["familia"] if tipo else "DESCONOCIDO"


# =====================================================================
# 12. LOTES DE MEDICION
# =====================================================================

def esperar_boton():
    sleep_ms(800)                     # ignora el rebote del toque anterior
    estado["medir_pendiente"] = False

    while not estado["medir_pendiente"]:
        verificar_inactividad(permitir_dormir=False)
        sleep_ms(50)


def medir_lote(nombre, medir, es_valida, texto, cancelar_si_falla=True):
    # Mide N componentes (uno por cada toque del boton de medir).
    # Si una medicion falla, se reintenta 3 veces mas.
    lote = []

    for n in range(1, N + 1):
        esperar_boton()

        v = medir()
        intentos = 0

        while not es_valida(v) and intentos < 3:
            sleep_ms(300)
            v = medir()
            intentos += 1

        if not es_valida(v) and cancelar_si_falla:
            print("%s %d: no se pudo medir, lote cancelado" % (nombre, n))
            return None

        print("%s %d: %s" % (nombre, n, texto(v)))
        lote.append(v)

    return lote


def preguntar_ollama(prompt, es_valida):
    # Manda el prompt a Ollama, muestra la respuesta y dice si sirve
    print("\nEnviando las 10 mediciones a Ollama...")

    try:
        respuesta = consultar(prompt)
        print("\n=== RESPUESTA DE OLLAMA ===\n" + respuesta)
        return es_valida(respuesta)

    except Exception as e:
        print("Error al consultar Ollama:", e)
        return False


def formato_respuesta(etiqueta, componente):
    # Final del prompt: el formato exacto de respuesta que se le pide
    texto = ("\nResponde exactamente con este formato, " + componente +
             " por linea:\n\n")
    for n in range(1, N + 1):
        texto += etiqueta + " " + str(n) + ": valor medido - valor comercial\n"
    return texto


def lote_resistencias(m, comerciales):
    med = medir_lote(m["nombre"], medir_resistencia,
                     lambda v: v is not None, lambda v: formato(v, UN_R))
    if med is None:
        return

    com = [elegir_comercial(r, comerciales) for r in med]
    prom = sum(med) / N

    # El lote coincide si las 10 tienen el mismo valor comercial
    m["mediciones"] = med
    m["resultado"] = (prom, elegir_comercial(prom, comerciales),
                      all(c == com[0] for c in com))

    filas = "".join(
        "Resistencia %d: %s ohmios. Comercial: %s ohmios.\n" %
        (i + 1, med[i], com[i]) for i in range(N))

    prompt = (
        "Analiza estas 10 resistencias. Para cada una, informa "
        "solamente el numero, el valor medido y el valor comercial "
        "proporcionado. No escribas COINCIDE ni NO COINCIDE. "
        "No evalues el lote completo. No inventes ni cambies "
        "los valores comerciales.\n\n" + filas +
        formato_respuesta("RESISTENCIA", "una resistencia"))

    m["ollama_listo"] = preguntar_ollama(
        prompt, lambda r: respuesta_tiene_10(r, "RESISTENCIA"))


def lote_capacitores(m, comerciales, medir, un, unidad):
    # Sirve para capacitores RC (uF) y picocapacitores (pF)
    med = medir_lote(m["nombre"], medir,
                     lambda v: v is not None, lambda v: formato(v, un))
    if med is None:
        return

    com = [cercano(c, comerciales) for c in med]
    prom = sum(med) / N

    m["mediciones"] = med
    m["resultado"] = (prom, cercano(prom, comerciales),
                      all(c == com[0] for c in com))

    filas = "".join("Capacitor %d: %s %s.\n" % (i + 1, med[i], unidad)
                    for i in range(N))

    prompt = (
        "MODO DE MEDICION: " +
        ("PICOCAPACITORES" if unidad == "pF" else "CAPACITORES RC") +
        "\nLa lista de valores comerciales esta expresada en " +
        unidad + ":\n" + json.dumps(comerciales) + "\n\n"
        "Para cada capacitor medido, elegi el valor comercial de "
        "la lista mas cercano al valor medido. Usa unicamente "
        "valores de la lista, conserva las unidades y no inventes "
        "valores. No mezcles este modo con resistencias ni con "
        "el otro modo de capacitores. No evalues el lote completo.\n\n" +
        filas + formato_respuesta("CAPACITOR", "un capacitor"))

    m["ollama_listo"] = preguntar_ollama(
        prompt, lambda r: respuesta_tiene_10(r, "CAPACITOR"))


def lote_diodos(m, tabla):
    def texto(d):
        if d["vf"] is None:
            return texto_diodo(d)
        return "Vf = %.3f V  I = %.3f mA  -> %s" % (
            d["vf"], d["corriente_mA"], texto_tipo(d["vf"], tabla))

    # En diodos el lote no se cancela: una medicion fallida queda
    # guardada como ABIERTO / CORTO / ERROR.
    lote = medir_lote(m["nombre"], medir_diodo,
                      lambda d: d["vf"] is not None, texto,
                      cancelar_si_falla=False)

    exc_diodo.value(0)
    m["mediciones"] = lote

    # Resultado propio con la tabla del JSON: asi el tipo del lote es
    # siempre el mismo que el de cada diodo (Ollama a veces se equivoca).
    vfs = [d["vf"] for d in lote if d["vf"] is not None]

    if vfs:
        prom = sum(vfs) / len(vfs)
        tipos = [clasificar_vf(d["vf"], tabla) for d in lote]
        ok = (len(vfs) == N and tipos[0] is not None and
              all(t is tipos[0] for t in tipos))
        m["resultado"] = (prom, clasificar_vf(prom, tabla), ok)

    tabla_txt = "".join(
        "- %s: Vf minima %s V, Vf tipica %s V, Vf maxima %s V\n" %
        (d["familia"], d["vf_min"], d["vf_tipica"], d["vf_max"])
        for d in tabla)

    medidas_txt = "".join(
        ("DIODO %d: sin medicion (%s)\n" % (i + 1, d["estado"]))
        if d["vf"] is None else
        ("DIODO %d: Vf = %.3f V, tipo = %s\n" %
         (i + 1, d["vf"], texto_tipo(d["vf"], tabla)))
        for i, d in enumerate(lote))

    prompt = (
        "Sos un clasificador de diodos y LEDs. Usa SOLO esta tabla "
        "de tipos (la Vf se midio en directa a 1 mA aprox.):\n" +
        tabla_txt +
        "\nMediciones de un lote de 10 diodos:\n" + medidas_txt +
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
        "LOTE: COINCIDE o NO COINCIDE\n")

    m["ollama_listo"] = preguntar_ollama(
        prompt, lambda r: respuesta_diodos_valida(r, tabla))


# =====================================================================
# 13. PROGRAMA PRINCIPAL
# =====================================================================

try:
    conectar_wifi()
    uart.irq(handler=handler_uart, trigger=UART.IRQ_RX)
    ajustar_brillo(BRILLO_ALTO)

    client = MQTTClient(CLIENT_ID, MQTT_BROKER, port = MQTT_PORT)
    client.connect()
    print(f"[MQTT] Conectado al broker {MQTT_BROKER}")
    
    # Valores comerciales de cada tipo de componente
    com_r = cargar_lista_json("datos.json", [
        "valores_comerciales_ohms", "valores_comerciales", "valores_ohmios"])
    com_pf = cargar_lista_json("pico.json", [
        "valores_picocapacitores_faradios", "valores_picocapacitores_pf",
        "valores_picocapacitores", "valores_comerciales_pf"])
    com_uf = cargar_lista_json("capacitores.json", [
        "valores_capacitores_uf", "valores_comerciales_uf",
        "valores_capacitores"])
    tabla_diodos = cargar_tabla_diodos()

    while True:
        # Sin lote pendiente: se puede dormir si no tocan la pantalla
        if estado["modo_pendiente"] is None:
            verificar_inactividad()
            sleep_ms(50)
            continue

        nombre_modo = estado["modo_pendiente"]
        estado["modo_pendiente"] = None
        estado["ocupado"] = True
        m = MODOS[nombre_modo]

        if nombre_modo == "resistencias":
            lote_resistencias(m, com_r)
        elif nombre_modo == "capacitores":
            lote_capacitores(m, com_uf, medir_rc, UN_UF, "uF")
        elif nombre_modo == "picocapacitores":
            lote_capacitores(m, com_pf, medir_picocapacitor, UN_C, "pF")
        else:
            lote_diodos(m, tabla_diodos)

        estado["ocupado"] = False
        estado["ultimo_toque"] = ticks_ms()

finally:
    # Deja todas las salidas apagadas si el programa se detiene
    desactivar_escalas_r()
    desactivar_escalas_rc()
    descarga.init(Pin.OUT, value=0)
    exc_c.value(0)
    exc_diodo.value(0)
    Pin(GPIO_ADC_C, Pin.OUT, value=0)
