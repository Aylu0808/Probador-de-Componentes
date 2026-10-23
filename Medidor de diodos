
from machine import Pin, ADC
from time import sleep_ms

# Configuracion
R_REF = 2164.0
V_EXC = 3.280
MUESTRAS = 32

# Desactivar las otras escalas
for gpio in [5, 7, 8, 9]:
    Pin(gpio, Pin.IN, pull=None)

# GPIO de excitacion
exc = Pin(6, Pin.OUT, value=0)

# ADC
adc = ADC(Pin(1))
adc.atten(ADC.ATTN_11DB)


def adc_a_voltios(n):
    return (
        -2.09174616e-8 * n**2
        + 9.05325625e-4 * n
        - 0.00144014
    )


def medir_diodo():

    exc.value(1)
    sleep_ms(30)

    lecturas = []

    for i in range(MUESTRAS):
        lecturas.append(adc.read())
        sleep_ms(2)

    exc.value(0)

    promedio = sum(lecturas) / MUESTRAS

    print("\n===== MEDIDOR DIODOS =====")
    print("ADC:", round(promedio, 2))

    # Limites de calibracion del ADC
    if promedio < 265:
        print("Tension demasiado baja")
        print("Posible corto o diodo de baja Vf")
        return

    if promedio > 3225:
        print("Sin conduccion detectable")
        print("Inverso, abierto o Vf elevada")
        return

    vf = adc_a_voltios(promedio)

    corriente = (V_EXC - vf) / R_REF

    print("Vf: {:.4f} V".format(vf))
    print("Id: {:.3f} mA".format(
        corriente * 1000
    ))

    print("=========================")


try:
    while True:
        medir_diodo()
        sleep_ms(1000)

finally:
    exc.value(0)

