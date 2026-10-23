
from machine import Pin, ADC
from time import sleep_ms

# ====================================
# CONFIGURACION DEL MEDIDOR
# ====================================

# GPIO y resistencias reales (ohms)
ESCALAS = [
    (5, 464),
    (6, 2164),
    (7, 9900),
    (8, 46300),
    (9, 265300)
]

# Tension de excitacion provisional
V_EXC = 3.280

# Intervalo experimental calibrado
ADC_MIN = 265
ADC_MAX = 3225

# Numero de muestras
MUESTRAS = 64

# ====================================
# INICIALIZACION
# ====================================

pines = {}

for gpio, rref in ESCALAS:
    pines[gpio] = Pin(gpio, Pin.IN, pull=None)

adc = ADC(Pin(1))
adc.atten(ADC.ATTN_11DB)


# ====================================
# CALIBRACION DEL ADC
# ====================================

def adc_a_voltios(n):
    return (
        -2.09174616e-8 * n**2
        + 9.05325625e-4 * n
        - 0.00144014
    )


# ====================================
# CONTROL DE ESCALAS
# ====================================

def desactivar_escalas():
    for pin in pines.values():
        pin.init(Pin.IN, pull=None)


def medir_adc(gpio):

    desactivar_escalas()

    # Activar escala
    pines[gpio].init(Pin.OUT, value=1)

    # Estabilizacion del circuito
    sleep_ms(120)

    # Descartar primeras conversiones
    for i in range(4):
        adc.read()

    # Promediar muestras
    suma = 0

    for i in range(MUESTRAS):
        suma += adc.read()
        sleep_ms(2)

    promedio = suma / MUESTRAS

    desactivar_escalas()

    return promedio


# ====================================
# MEDICION AUTOMATICA
# ====================================

def medir_resistencia():

    resultados = []

    for gpio, rref in ESCALAS:

        cuentas = medir_adc(gpio)

        # Aceptar solo intervalo calibrado
        if ADC_MIN <= cuentas <= ADC_MAX:

            voltaje = adc_a_voltios(cuentas)

            if 0 < voltaje < V_EXC:

                resultados.append(
                    (gpio, rref, cuentas, voltaje)
                )

    if not resultados:
        print("Fuera del rango calibrado")
        return

    # Escala mas cercana a V_EXC / 2
    mejor = min(
        resultados,
        key=lambda x: abs(x[3] - V_EXC / 2)
    )

    gpio, rref, cuentas, voltaje = mejor

    # Calculo de resistencia desconocida
    rx = rref * voltaje / (V_EXC - voltaje)

    # ====================================
    # PRESENTACION DE RESULTADOS
    # ====================================

    print("\n===== MEDIDOR ESP32-S3 =====")

    print("GPIO seleccionado:", gpio)
    print("Rref:", rref, "ohms")
    print("ADC:", round(cuentas, 2))
    print("Tension:", round(voltaje, 4), "V")

    if rx < 1000:
        print("Rx = {:.2f} ohms".format(rx))

    elif rx < 1000000:
        print("Rx = {:.3f} kohms".format(rx / 1000))

    else:
        print("Rx = {:.4f} Mohms".format(rx / 1000000))

    print("============================")


# ====================================
# PROGRAMA PRINCIPAL
# ====================================

try:
    while True:
        medir_resistencia()
        sleep_ms(1500)

finally:
    desactivar_escalas()

