
from machine import Pin, ADC
from time import ticks_us, ticks_diff
from time import ticks_ms, sleep_ms

# =====================================
# CONFIGURACION
# =====================================

ESCALAS = [
    (8, 47000),
    (7, 10000),
    (6, 2200),
    (5, 470)
]

GPIO_DESCARGA = 5

# Umbral del 63,21 % de 3,28 V
ADC_UMBRAL = 2428

# ADC cercano a cero
ADC_DESCARGADO = 40

# Ventana de tiempos en microsegundos
TIEMPO_MIN = 2500
TIEMPO_MAX = 150000

# Ultima escala: hasta 0,9 segundos
TIMEOUT_FINAL = 900000

MUESTRAS = 3


# =====================================
# INICIALIZACION
# =====================================

pines = {}

for gpio, resistencia in ESCALAS:
    pines[gpio] = Pin(gpio, Pin.IN, pull=None)

# GPIO9 no utilizado
Pin(9, Pin.IN, pull=None)

adc = ADC(Pin(1))
adc.atten(ADC.ATTN_11DB)


# =====================================
# CONTROL DE GPIO
# =====================================

def desactivar():
    for pin in pines.values():
        pin.init(Pin.IN, pull=None)


# =====================================
# DESCARGA DEL CAPACITOR
# =====================================

def descargar():

    desactivar()

    pin = pines[GPIO_DESCARGA]
    pin.init(Pin.OUT, value=0)

    sleep_ms(10)

    inicio = ticks_ms()

    while adc.read() > ADC_DESCARGADO:

        if ticks_diff(ticks_ms(), inicio) > 5000:
            desactivar()
            return False

        sleep_ms(10)

    sleep_ms(30)
    desactivar()

    return True


# =====================================
# MEDICION DE TIEMPO
# =====================================

def medir_tiempo(gpio, timeout_us):

    desactivar()

    pin = pines[gpio]

    # Preparar salida en LOW
    pin.init(Pin.OUT, value=0)

    # Comenzar carga
    inicio = ticks_us()
    pin.value(1)

    while True:

        valor = adc.read()

        if valor >= ADC_UMBRAL:
            tiempo = ticks_diff(ticks_us(), inicio)
            break

        if ticks_diff(ticks_us(), inicio) > timeout_us:
            tiempo = None
            break

    # Terminar excitacion
    pin.value(0)
    desactivar()

    return tiempo


# =====================================
# AUTORANGO
# =====================================

def medir_capacidad():

    seleccion = None

    # Buscar escala adecuada
    for i, (gpio, rref) in enumerate(ESCALAS):

        if not descargar():
            print("Error de descarga")
            return

        if i == len(ESCALAS) - 1:
            timeout = TIMEOUT_FINAL
        else:
            timeout = TIEMPO_MAX

        tiempo = medir_tiempo(gpio, timeout)

        if tiempo is None:
            continue

        if tiempo < TIEMPO_MIN:
            print("Capacidad demasiado pequena")
            return

        seleccion = (gpio, rref, tiempo)
        break

    if seleccion is None:
        print("Fuera del rango de medicion")
        return

    gpio, rref, primer_tiempo = seleccion

    # Primera medicion ya realizada
    tiempos = [primer_tiempo]

    # Repetir en la escala seleccionada
    for i in range(MUESTRAS - 1):

        if not descargar():
            print("Error de descarga")
            return

        tiempo = medir_tiempo(gpio, TIMEOUT_FINAL)

        if tiempo is None:
            print("Error de tiempo")
            return

        tiempos.append(tiempo)

    # Promedio
    promedio = sum(tiempos) / len(tiempos)

    # t(us) / R(ohms) = C(uF)
    capacidad_uF = promedio / rref

    # =====================================
    # RESULTADOS
    # =====================================

    print("\n===== CAPACIMETRO RC =====")

    print("GPIO:", gpio)
    print("Rref:", rref, "ohms")
    print("Tiempo:", round(promedio, 1), "us")
    print("Min:", min(tiempos))
    print("Max:", max(tiempos))

    if capacidad_uF < 1:
        print("Cx = {:.2f} nF".format(
            capacidad_uF * 1000
        ))
    else:
        print("Cx = {:.3f} uF".format(
            capacidad_uF
        ))

    print("==========================")


# =====================================
# PROGRAMA PRINCIPAL
# =====================================

try:
    while True:
        medir_capacidad()
        sleep_ms(1000)

finally:
    desactivar()
    # Dejar una ruta de descarga
    pines[GPIO_DESCARGA].init(Pin.OUT, value=0)

