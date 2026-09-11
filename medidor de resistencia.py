from machine import Pin, ADC
from time import sleep

# --------------------------------
# RESISTENCIA DE REFERENCIA
# --------------------------------

RREF = 1000


# --------------------------------
# CONFIGURACION DEL ADC
# --------------------------------

# GPIO 1 como entrada analogica
adc = ADC(Pin(1))

# Configuracion de atenuacion del ADC
adc.atten(ADC.ATTN_11DB)


# --------------------------------
# VALORES COMERCIALES E24
# --------------------------------

valores_e24 = [
    10, 11, 12, 13, 15, 16,
    18, 20, 22, 24, 27, 30,
    33, 36, 39, 43, 47, 51,
    56, 62, 68, 75, 82, 91
]


# --------------------------------
# ULTIMO VALOR MOSTRADO
# --------------------------------

ultimo_comercial = 0


# --------------------------------
# BUSCAR VALOR COMERCIAL
# --------------------------------

def buscar_comercial(resistencia):

    mejor_valor = 0
    menor_diferencia = resistencia

    multiplicador = 1

    while multiplicador <= 1000000:

        i = 0

        while i < 24:

            valor = valores_e24[i] * multiplicador

            diferencia = resistencia - valor

            if diferencia < 0:
                diferencia = diferencia * (-1)

            if diferencia < menor_diferencia:

                menor_diferencia = diferencia
                mejor_valor = valor

            i = i + 1

        multiplicador = multiplicador * 10

    return mejor_valor


# --------------------------------
# MOSTRAR RESISTENCIA
# --------------------------------

def mostrar_resistencia(valor):

    if valor >= 1000000:

        print(valor / 1000000, "M ohm")

    elif valor >= 1000:

        print(valor / 1000, "k ohm")

    else:

        print(valor, "ohm")


# --------------------------------
# PROGRAMA PRINCIPAL
# --------------------------------

while True:

    # Leer tension del ADC
    voltaje = adc.read_uv() / 1000000


    # --------------------------------
    # COMPROBAR SI HAY UNA RESISTENCIA
    # --------------------------------

    if voltaje > 0.05 and voltaje < 3.25:

        # Calcular resistencia
        resistencia = RREF * voltaje / (3.3 - voltaje)

        # Buscar el valor comercial mas cercano
        comercial = buscar_comercial(resistencia)


        # --------------------------------
        # MOSTRAR SOLO SI CAMBIO
        # --------------------------------

        if comercial != ultimo_comercial:

            print("-----------------------------")

            print("Valor comercial:")

            mostrar_resistencia(comercial)

            print("-----------------------------")

            # Guardamos el ultimo valor mostrado
            ultimo_comercial = comercial


    else:

        # No hay resistencia conectada
        # Preparamos el programa para
        # detectar una nueva resistencia.
        ultimo_comercial = 0


    # Esperar medio segundo
    sleep(0.5)

