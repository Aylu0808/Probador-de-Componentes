
from machine import Pin, ADC
from time import sleep_ms

# =====================================
# CONFIGURACION
# =====================================

GPIO_EXC = 47
GPIO_ADC = 2

# Capacidad de referencia en pF
C_REF = 115
C_P = 0

# Tension de excitacion
V_EXC = 3.280

# Numero de mediciones
MUESTRAS = 20

# Intervalo calibrado del ADC
ADC_MIN = 0       #265
ADC_MAX = 4095      #3225


# GPIO de excitacion
exc = Pin(GPIO_EXC, Pin.OUT, value=0)


# =====================================
# CALIBRACION ADC
# =====================================

def adc_a_voltios(n):

    return (
        -2.09174616e-8 * n**2
        + 9.05325625e-4 * n
        - 0.00144014
    )


# =====================================
# MEDICION INDIVIDUAL
# =====================================

def leer_adc():

    # Descargar capacitores
    exc.value(0)
    Pin(GPIO_ADC, Pin.OUT, value=0)

    sleep_ms(20)

    # Configurar entrada ADC
    adc = ADC(Pin(GPIO_ADC))
    adc.atten(ADC.ATTN_11DB)

    # Aplicar escalon de tension
    exc.value(1)

    # Una sola lectura por excitacion
    lectura = adc.read()

    # Descargar nuevamente
    Pin(GPIO_ADC, Pin.OUT, value=0)
    exc.value(0)

    return lectura


# =====================================
# CALCULO DE CAPACIDAD
# =====================================

def calcular_capacidad(voltaje):

    if voltaje <= 0 or voltaje >= V_EXC:
        return None

    capacidad = (
        (C_REF + C_P)* voltaje / (V_EXC - voltaje)
    )

    return capacidad


# =====================================
# MEDICION COMPLETA
# =====================================

def medir_capacitor():

    lecturas = []

    for i in range(MUESTRAS):
        lecturas.append(leer_adc())

    promedio = sum(lecturas) / MUESTRAS

    print("\n===== PICOCAPACIMETRO =====")
    print("ADC:", round(promedio, 2))
    print("Min:", min(lecturas))
    print("Max:", max(lecturas))

    if min(lecturas) < ADC_MIN or max(lecturas) > ADC_MAX:
        print("Fuera del intervalo calibrado")
        return

    voltaje = adc_a_voltios(promedio)

    capacidad = calcular_capacidad(voltaje)

    if capacidad is None:
        print("Medicion no valida")
        return

    print("Tension:", round(voltaje, 4), "V")

    if capacidad < 1000:
        print("Cx estimada: {:.2f} pF".format(capacidad))
    else:
        print("Cx estimada: {:.4f} nF".format(
            capacidad / 1000
        ))

    print("==========================")


# =====================================
# PROGRAMA PRINCIPAL
# =====================================
try:
    while True:
        medir_capacitor()
        sleep_ms(1500)

finally:
    exc.value(0)
    Pin(GPIO_ADC, Pin.OUT, value=0)

