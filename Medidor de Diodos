from machine import ADC, Pin
import time

# Configuración del pin ADC en ESP32-S3 (GPIO 1 pertenece a ADC1)
adc = ADC(Pin(1))
adc.atten(ADC.ATTN_11DB)  # Rango completo de entrada hasta aprox. 3.3V

V_CC = 3.3      # Voltaje de alimentación
R_LIMIT = 1000  # Resistencia de 1k ohms

def identificar_diodo():
    # La ESP32-S3 lee valores de 12 bits (0 a 4095)
    lectura_raw = adc.read()
    v_f = (lectura_raw / 4095) * V_CC
    
    if v_f < V_CC:
        i_f = ((V_CC - v_f) / R_LIMIT) * 1000
    else:
        i_f = 0

    print(f"--- Medición de Diodo (ESP32-S3) ---")
    print(f"Voltaje directo (V_f): {v_f:.3f} V")
    print(f"Corriente estimada: {i_f:.2f} mA")
    
    if v_f < 0.15:
        print("Estado: Posible cortocircuito o diodo invertido.")
    elif 0.20 <= v_f <= 0.45:
        print("Valor comercial probable: Diodo Schottky (ej. 1N5819) o de Germanio (ej. 1N34A).")
    elif 0.50 <= v_f <= 0.85:
        print("Valor comercial probable: Diodo de Silicio Rectificador (ej. 1N4007) o de Señal (ej. 1N4148).")
    elif v_f > 0.90:
        print("Valor comercial probable: LED o diodo abierto.")
    else:
        print("Estado: Lectura ambigua o fuera de parámetros estándar.")

while True:
    identificar_diodo()
    time.sleep(2)
