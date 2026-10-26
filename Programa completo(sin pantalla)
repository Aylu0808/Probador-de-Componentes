import network, json, socket
from machine import Pin, ADC
from time import sleep_ms, ticks_ms, ticks_us, ticks_diff

# ===== CONFIGURACION WIFI / OLLAMA =====
WIFI = "Aylulinda"
CLAVE = "aylu0808"
IP_PC = "10.41.52.120"   # revisar con ipconfig en cada hotspot
PUERTO = 11434
MODELO = "qwen2.5:3b"

wlan = network.WLAN(network.STA_IF)

N = 10
V_EXC = 3.280

# ===== RESISTENCIAS =====
ADC_MIN = 265
ADC_MAX = 3225
MUESTRAS = 12
T_EST = 20
ESCALAS = [(5, 464), (6, 2164), (7, 9900),
           (8, 46300), (9, 265300)]

adc_r = ADC(Pin(1))
adc_r.atten(ADC.ATTN_11DB)
pines = {g: Pin(g, Pin.IN) for g, r in ESCALAS}

# ===== PICOCAPACITORES =====
GPIO_EXC = 47
GPIO_ADC_C = 2
C_REF = 115
C_P = 85
MUESTRAS_C = 20
ADC_MIN_C = 0
ADC_MAX_C = 4095

exc = Pin(GPIO_EXC, Pin.OUT, value=0)

# ===== CAPACITORES RC =====
# GPIO 3, 8, 18 y 17 seleccionan las escalas RC.
# GPIO 16 se utiliza para descargar el capacitor.
ESCALAS_C = [(3, 47000), (8, 10000), (18, 2200), (17, 470)]
GPIO_DESCARGA = 17
GPIO_ADC_RC = 4

adc_rc = ADC(Pin(GPIO_ADC_RC))
adc_rc.atten(ADC.ATTN_11DB)

pines_rc = {g: Pin(g, Pin.IN) for g, r in ESCALAS_C}
descarga = Pin(GPIO_DESCARGA, Pin.OUT, value=0)

ADC_UMBRAL = 2428
ADC_DESCARGADO = 40
TIEMPO_MIN = 2500
TIEMPO_MAX = 150000
TIMEOUT_FINAL = 60000000
MUESTRAS_RC = 3

# ===== DIODOS =====
# GPIO 40: excitacion del circuito.
# GPIO 10: lectura analogica de Vf.
# Circuito: GPIO40 -> resistencia de 2164 ohm -> nodo GPIO10
# y anodo del diodo. Catodo del diodo -> GND.

GPIO_EXC_DIODO = 40
GPIO_ADC_DIODO = 10
R_REF_DIODO = 2164.0
MUESTRAS_DIODO = 32
ADC_MIN_DIODO = 80
ADC_MAX_DIODO = 4000

exc_diodo = Pin(GPIO_EXC_DIODO, Pin.OUT, value=0)
adc_diodo = ADC(Pin(GPIO_ADC_DIODO))
adc_diodo.atten(ADC.ATTN_11DB)

# ===== PULSADOR GPIO 11 A GND =====
pulsador = Pin(11, Pin.IN, Pin.PULL_UP)

UN_R = [(1e6, " MOhm"), (1e3, " kOhm"), (1, " Ohm")]
UN_C = [(1e6, " uF"), (1e3, " nF"), (1, " pF")]
UN_UF = [(1, " uF"), (0.001, " nF")]


# ===== FUNCIONES COMUNES =====

def adc_a_voltios(n):
    # Calibracion utilizada por el programa original.
    # La exactitud depende de que esta calibracion sea valida
    # para la entrada ADC y el circuito que se esta midiendo.
    return -2.09174616e-8 * n**2 + 9.05325625e-4 * n - 0.00144014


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

    sleep_ms(2000)   # deja estabilizar la conexion
    print("Wi-Fi conectado, IP:", wlan.ifconfig()[0])


def elegir_modo():
    # Pulsacion corta: resistencias.
    # 1 a menos de 3 segundos: picocapacitores.
    # 3 a menos de 5 segundos: capacitores RC.
    # 5 segundos o mas: diodos.

    while pulsador.value() == 1:
        sleep_ms(20)

    t = ticks_ms()

    while pulsador.value() == 0:
        sleep_ms(20)

    sleep_ms(40)
    d = ticks_diff(ticks_ms(), t)

    if d >= 5000:
        return 3

    if d >= 3000:
        return 2

    if d >= 1000:
        return 1

    return 0


# ===== RESISTENCIAS =====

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
    # Devuelve el primer valor comercial igual o superior.
    for v in comerciales:
        if v >= r:
            return v

    return None


# ===== PICOCAPACITORES =====

def leer_adc_c():
    exc.value(0)
    exc_diodo.value(0)

    # Descarga momentanea de la entrada de medicion.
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
    lect = [leer_adc_c() for i in range(MUESTRAS_C)]
    prom = sum(lect) / MUESTRAS_C

    if min(lect) < ADC_MIN_C or max(lect) > ADC_MAX_C:
        return None

    v = adc_a_voltios(prom)

    if v <= 0 or v >= V_EXC:
        return None

    return round((C_REF + C_P) * v / (V_EXC - v), 2)


# ===== CAPACITORES RC =====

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

    # Tiempo en microsegundos dividido por resistencia en ohmios.
    # El resultado es capacidad aproximada en microfaradios.
    return round(sum(tiempos) / len(tiempos) / rref, 4)


def cercano(x, lista):
    mejor = None

    for v in lista:
        if mejor is None or abs(v - x) < abs(mejor - x):
            mejor = v

    return mejor


# ===== MEDICION DE DIODOS =====

def medir_diodo():
    # El circuito debe tener una resistencia de 2164 ohmios
    # entre GPIO40 y el nodo de medicion.
    # El nodo va al GPIO10 y al anodo del diodo.
    # El catodo del diodo va a GND.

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


# ===== CLASIFICACION LOCAL CON EL JSON =====

def candidatos_diodo(vf, base_diodos):
    candidatos = []

    for d in base_diodos["diodos"]:
        if not d.get("identificable_con_vf_directa", True):
            continue

        minimo = d.get("vf_min")
        tipico = d.get("vf_tipica")
        maximo = d.get("vf_max")

        if minimo is None or tipico is None or maximo is None:
            continue

        if minimo <= vf <= maximo:
            candidatos.append((abs(vf - tipico), d))

    candidatos.sort(key=lambda x: x[0])

    return candidatos


def clasificar_diodo(dato, base_diodos):
    # La clasificacion se valida con el JSON.
    # Ollama no puede reemplazar la medicion ni inventar modelos.

    if dato["vf"] is None:
        return "No clasificable: " + dato["estado"]

    vf = dato["vf"]
    candidatos = candidatos_diodo(vf, base_diodos)

    if not candidatos:
        return "Sin familia compatible con el JSON; revisar medicion y calibracion"

    distancia, elegido = candidatos[0]

    familia = elegido["familia"]
    modelos = ", ".join(elegido.get("modelos", []))

    otras = []

    for dist, d in candidatos[1:]:
        otras.append(d["familia"])

    if otras:
        return (
            familia +
            " (probable; Vf mas cercana al valor tipico). "
            "Otras familias compatibles: " +
            ", ".join(otras) +
            ". Modelos posibles de la familia elegida: " +
            modelos
        )

    return familia + ". Modelos posibles: " + modelos


def prompt_diodos(lote, base_diodos):
    p = (
        "Analiza estas mediciones de diodos usando exclusivamente el JSON. "
        "No inventes modelos. La medicion es Vf en polarizacion directa; "
        "no permite conocer la tension Zener inversa. "
        "No clasifiques como 1N400x una Vf superior a 1.5 V. "
        "Para LEDs con rangos superpuestos, informa que el color es "
        "probable, no seguro.\n\n"
        "BASE JSON:\n" + json.dumps(base_diodos) + "\n\nMEDICIONES:\n"
    )

    for i, dato in enumerate(lote):
        p += (
            "DIODO " + str(i + 1) +
            ": estado=" + str(dato["estado"]) +
            ", ADC=" + str(dato["adc"]) +
            ", Vf=" + str(dato["vf"]) +
            ", corriente_mA=" + str(dato["corriente_mA"]) + "\n"
        )

    p += (
        "\nResponde una linea por diodo: "
        "DIODO n: Vf=... V - corriente=... mA - "
        "familia probable=... - modelos posibles=... . "
        "No afirmes certeza cuando haya solapamiento."
    )

    return p


def lote_diodos(base_diodos):
    lote = []

    for i in range(1, N + 1):
        print("\n--------------------------------")
        print("DIODO", i, "DE", N)

        dato = medir_diodo()
        intentos = 0

        while dato["vf"] is None and intentos < 3:
            print("Lectura no valida; reintentando...")
            sleep_ms(300)
            dato = medir_diodo()
            intentos += 1

        if dato["vf"] is None:
            print("Estado:", dato["estado"])
        else:
            print("Vf medida:", dato["vf"], "V")
            print("Corriente estimada:", dato["corriente_mA"], "mA")

        lote.append(dato)
        sleep_ms(350)

    print("\n=== LOTE DE 10 DIODOS ===")

    for i, dato in enumerate(lote):
        print(
            "D%d: estado=%s - Vf=%s V - I=%s mA" %
            (i + 1, dato["estado"], str(dato["vf"]),
             str(dato["corriente_mA"]))
        )

    print("\nEnviando las 10 mediciones y el JSON a Ollama...")

    try:
        respuesta = consultar(prompt_diodos(lote, base_diodos))
        print("Ollama recibio el lote correctamente.")
        print("Respuesta de Ollama recibida.")
    except Exception as e:
        print("ERROR AL CONSULTAR OLLAMA PARA DIODOS:", e)
        print("Se muestra la clasificacion local basada en el JSON.")

    print("\n=== CLASIFICACION VALIDADA POR JSON ===")

    for i, dato in enumerate(lote):
        if dato["vf"] is None:
            print(
                "DIODO %d: %s" %
                (i + 1, clasificar_diodo(dato, base_diodos))
            )
        else:
            print(
                "DIODO %d: Vf=%s V - I=%s mA - %s" %
                (i + 1, str(dato["vf"]),
                 str(dato["corriente_mA"]),
                 clasificar_diodo(dato, base_diodos))
            )

    exc_diodo.value(0)


# ===== COMUNICACION CON OLLAMA =====

def decodificar_chunked(c):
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
    if not wlan.isconnected():   # reconecta si se cayo
        conectar_wifi()

    cuerpo = json.dumps({
        "model": MODELO,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "10m",   # deja el modelo cargado
        "options": {"num_predict": 300}
    }).encode()

    s = None

    try:
        for i in range(3):   # 3 intentos de conexion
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

        s.settimeout(180)   # la primera consulta carga el modelo

        s.write((
            "POST /api/generate HTTP/1.1\r\nHost: " +
            IP_PC + ":" + str(PUERTO) +
            "\r\nContent-Type: application/json\r\nContent-Length: " +
            str(len(cuerpo)) +
            "\r\nConnection: close\r\n\r\n"
        ).encode())

        s.write(cuerpo)   # write envia todo, send puede cortar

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

        res = json.loads(cont.decode("utf-8", "ignore"))

        if "response" not in res:
            raise Exception("Falta el campo response")

        return res["response"]

    finally:
        if s is not None:
            s.close()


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


def prompt_resistencias(lote):
    txt = ""

    for i in range(len(lote)):
        txt += (
            "Resistencia " + str(i + 1) + ": " +
            str(lote[i]["medicion"]) +
            " ohmios. Comercial: " +
            str(lote[i]["comercial"]) + " ohmios.\n"
        )

    p = (
        "Analiza estas 10 resistencias. Para cada una, informa "
        "solamente el numero, el valor medido y el valor comercial "
        "proporcionado. No escribas COINCIDE ni NO COINCIDE. "
        "No evalues el lote completo. No inventes ni cambies "
        "los valores comerciales.\n\n" + txt +
        "\nResponde exactamente con este formato, una resistencia "
        "por linea:\n\n"
    )

    for i in range(1, 11):
        p += (
            "RESISTENCIA " + str(i) +
            ": valor medido - valor comercial\n"
        )

    return p


def prompt_capacitores(lote, comerciales, unidad):
    txt = ""

    for i in range(len(lote)):
        txt += (
            "Capacitor " + str(i + 1) + ": " +
            str(lote[i]) + " " + unidad + ".\n"
        )

    p = (
        "MODO DE MEDICION: " +
        ("PICOCAPACITORES" if unidad == "pF" else "CAPACITORES RC") +
        "\nLa lista de valores comerciales esta expresada en " +
        unidad + ":\n" + json.dumps(comerciales) + "\n\n"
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


# ===== LOTES DE MEDICION =====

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
            print("No se pudo medir este elemento luego de 4 intentos.")
            print("Lote cancelado para evitar enviar datos incompletos.")
            return None

        print("Valor medido:", formato(v, un))
        lote.append(v)
        sleep_ms(250)

    return lote


def lote_resistencias(comerciales):
    med = medir_lote("RESISTENCIA", medir_resistencia, UN_R)

    if med is None:
        return

    lote = [{
        "medicion": m,
        "comercial": elegir_comercial(m, comerciales)
    } for m in med]

    print("\n=== LOTE DE 10 RESISTENCIAS ===")

    for i in range(N):
        print(
            "R%d: %s - %s" %
            (i + 1,
             formato(lote[i]["medicion"], UN_R),
             formato(lote[i]["comercial"], UN_R))
        )

    print("\nEnviando a Ollama...")

    try:
        r = limpiar(
            consultar(prompt_resistencias(lote)),
            "RESISTENCIA"
        )
        print("\n=== RESULTADO DE OLLAMA ===\n" + r)

    except Exception as e:
        print("ERROR AL CONSULTAR OLLAMA:", e)

    c0 = lote[0]["comercial"]
    ok = all(x["comercial"] == c0 for x in lote)

    print("\n=== RESULTADO DEL LOTE ===")

    if ok:
        print("VALOR COMERCIAL DEL LOTE:", formato(c0, UN_R))
        print("LOTE: COINCIDE")
    else:
        print("LOTE: NO COINCIDE")


def lote_capacitores(comerciales, medir, un, unidad):
    med = medir_lote("CAPACITOR", medir, un)

    if med is None:
        return

    print("\n=== LOTE DE 10 CAPACITORES ===")

    for i in range(N):
        print("C%d: %s" % (i + 1, formato(med[i], un)))

    print("\nEnviando a Ollama con el JSON de valores comerciales...")

    try:
        r = limpiar(
            consultar(prompt_capacitores(med, comerciales, unidad)),
            "CAPACITOR"
        )
        print("\n=== RESULTADO DE OLLAMA ===\n" + r)

    except Exception as e:
        print("ERROR AL CONSULTAR OLLAMA:", e)

    prom = sum(med) / N
    com = [cercano(m, comerciales) for m in med]
    ok = all(c == com[0] for c in com)

    print("\n=== RESULTADO DEL LOTE ===")
    print("Promedio:", formato(prom, un))
    print("Min:", formato(min(med), un), "Max:", formato(max(med), un))

    if ok:
        print("VALOR COMERCIAL DEL LOTE:", formato(com[0], un))
        print("LOTE: COINCIDE")
    else:
        print(
            "VALOR COMERCIAL MAS CERCANO AL PROMEDIO:",
            formato(cercano(prom, comerciales), un)
        )
        print("LOTE: NO COINCIDE")


# ===== PROGRAMA PRINCIPAL =====

try:
    conectar_wifi()

    com_r = cargar_lista_json("datos.json", [
        "valores_comerciales_ohms",
        "valores_comerciales",
        "valores_ohmios"
    ])
    com_r.sort()

    # Los valores del archivo pico.json estan expresados en pF.
    com_pf = cargar_lista_json("pico.json", [
        "valores_picocapacitores_faradios",
        "valores_picocapacitores_pf",
        "valores_picocapacitores",
        "valores_comerciales_pf"
    ])
    com_pf.sort()

    com_uf = cargar_lista_json("capacitores.json", [
        "valores_capacitores_uf",
        "valores_comerciales_uf",
        "valores_capacitores"
    ])
    com_uf.sort()

    base_diodos = cargar_json("diodos_comerciales.json")

    if ("diodos" not in base_diodos or
            not isinstance(base_diodos["diodos"], list)):
        raise Exception(
            "diodos_comerciales.json debe tener una lista llamada 'diodos'."
        )

    while True:
        print("\n================================")
        print("SISTEMA LISTO")
        print("Pulsacion CORTA (<1 s): resistencias")
        print("Pulsacion 1 a 3 s: picocapacitores")
        print("Pulsacion 3 a menos de 5 s: capacitores RC")
        print("Pulsacion MUY LARGA (5 s o mas): diodos")
        print("Cada seleccion inicia un lote de 10 mediciones.")
        print("================================")

        m = elegir_modo()

        if m == 3:
            print("MODO: DIODOS")
            lote_diodos(base_diodos)

        elif m == 2:
            print("MODO: CAPACITORES RC")
            lote_capacitores(com_uf, medir_rc, UN_UF, "uF")

        elif m == 1:
            print("MODO: PICOCAPACITORES")
            lote_capacitores(com_pf, medir_capacitor, UN_C, "pF")

        else:
            lote_resistencias(com_r)

        print("\n=== LOTE TERMINADO ===")

finally:
    desactivar_escalas()
    desactivar_escalas_rc()
    descarga.init(Pin.OUT, value=0)
    exc.value(0)
    exc_diodo.value(0)
    Pin(GPIO_ADC_C, Pin.OUT, value=0)
