from machine import Pin, UART, lightsleep
import time
import esp32

contador = 0

# CONFIGURCIÓN ---------------------------------------------------------------------------------------------

uart = UART(1, baudrate=115200, tx=2, rx=1)

# Configurar el pin RX (GPIO1) para despertar al ESP32 cuando baje la señal (Start bit de la UART)
pin_rx = Pin(1, Pin.IN)
esp32.wake_on_ext0(pin=pin_rx, level=esp32.WAKEUP_ALL_LOW)

# 1 minuto en milisegundos (1 min * 60 seg * 1000 ms = 300000)
TIEMPO_INACTIVIDAD_MS = 60000 

# Guardar la marca de tiempo inicial
ultimo_toque = time.ticks_ms()


# FUNCIONES ------------------------------------------------------------------------------------------------
        
def escribir_vp_pantalla(vp, valor):
    trama = bytes([0x5A, 0xA5, 0x05, 0x82, (vp >> 8) & 0xFF, vp & 0xFF,(valor >> 8) & 0xFF, valor & 0xFF])
    uart.write(trama)
    print(f"[ESP32 -> DWIN] Orden de escritura enviada (VP: 0x{vp:04X}, Valor: {valor})")


def entrar_en_reposo():
    print("\n[ESP32] Entrando en modo de bajo consumo...")
    ajustar_brillo(0)       # 1. Poner brillo al mínimo/apagado
    time.sleep_ms(50)
    
    # 2. Suspender el ESP32 (se congela el micro, pero la RAM mantiene todas las variables)
    machine.lightsleep()
    # --- Al tocar la pantalla, la línea RX recibe datos y el programa despierta AQUÍ ---
    print("[ESP32] ¡Pantalla tocada! Despertando...")
    ajustar_brillo(100)     # 3. Restaurar brillo al 100%
   
    
def cambiar_pagina(id_pagina):
    """ Envia la orden a la VP 0x0084 para cambiar a la página deseada """
    # VP del sistema para cambio de página   # ID de la página objetivo (ej: 1, 2, 3...)
    trama = bytes([0x5A, 0xA5, 0x05, 0x82, 0x00, 0x84, (id_pagina >> 8) & 0xFF, id_pagina & 0xFF])
    uart.write(trama)
    print(f"[ESP32 -> DWIN] Solicitando cambio a página {id_pagina}")

def ajustar_brillo(nivel_porcentaje):
    """ Ajusta el brillo de la pantalla (0 a 100%) escribiendo en la VP 0x0082 """
    # Limita el valor entre 0 y 100
    brillo = max(0, min(100, nivel_porcentaje))
    trama = bytes([0x5A, 0xA5,0x04,0x82,0x00, 0x82, brillo & 0xFF])      # VP de control de brillo del sistema		Valor de brillo (0x00 = Apagado/Mínimo, 0x64 = 100%)
    uart.write(trama)
    print(f"[ESP32 -> DWIN] Brillo ajustado a {brillo}%")

    
def handler_uart(uart_obj):
    global ultimo_toque
    # Reinicia el contador de 1 minuto ante cualquier evento o toque en la pantalla
    ultimo_toque = time.ticks_ms()
    if not uart_obj.any():
        return
    time.sleep_ms(30)    # Demora para garantizar lectura
    datos = uart_obj.read()
    
    # Validar que al menos tenga la cabecera 0x5A 0xA5 y el byte de comando
    if not datos or len(datos) < 4 or datos[0] != 0x5A or datos[1] != 0xA5:
        return

    comando = datos[3]

    # 1. RESPUESTA A ESCRITURA (Comando 0x82 -> ACK de la pantalla)
    if comando == 0x82:
        hex_ack = " ".join("{:02X}".format(b) for b in datos)
        print(f"[DWIN -> ESP32] ACK de Escritura Recibido: {hex_ack}\n")
        return

    # 2. EVENTO TÁCTIL (Comando 0x83 -> Auto-upload de botón)
    if comando == 0x83 and len(datos) >= 9:
        vp = (datos[4] << 8) | datos[5]
        valor_recibido = (datos[7] << 8) | datos[8]
        
        print(f"[DWIN -> ESP32] Evento Táctil | VP: 0x{vp:04X} | Valor: {valor_recibido}")
        
        # Filtro para tu botón (VP 0x1000 y Valor 0)
        if vp == 0x1000 and valor_recibido == 0:
            global contador
            contador += 1
            print(f"[ACCION] Botón detectado. Incrementando contador a: {contador}")
            escribir_vp_pantalla(0x2000, contador)
    else:
        # Otra trama no clasificada
        hex_otro = " ".join("{:02X}".format(b) for b in datos)
        print(f"[DWIN -> ESP32] Trama recibida (Cmd 0x{comando:02X}): {hex_otro}\n")
        

def verificar_inactividad():
    global ultimo_toque
    
    # Tiempo transcurrido desde el último toque
    tiempo_transcurrido = time.ticks_diff(time.ticks_ms(), ultimo_toque)
    
    # Si pasaron los 5 minutos (300.000 ms)
    if tiempo_transcurrido >= TIEMPO_INACTIVIDAD_MS:
        print("\n[ESP32] 1 minuto de inactividad. Entrando en Light Sleep...")
        ajustar_brillo(1)       # 1. Poner pantalla en brillo mínimo (1%)
        time.sleep_ms(50)
        
        # 2. Dormir de forma indefinida (sin parámetro). 
        # Solo despertará cuando el pin RX detecte una pulsación táctil en la pantalla.
        lightsleep()
        
        time.sleep_ms(100)
        
        # --- Al tocar cualquier parte de la pantalla, despierta AQUÍ ---
        print("[ESP32] ¡Pantalla tocada! Despertando de Light Sleep...")
        ajustar_brillo(100)     # 3. Restaurar brillo al 100%
        
        # 4. Reiniciar el contador a 5 minutos
        ultimo_toque = time.ticks_ms()
        
        
#------------------------------------------------------------------------------------------------

# Activar interrupción
uart.irq(handler=handler_uart, trigger=UART.IRQ_RX)
print("Sistema bidireccional activo en TX=2, RX=1...")

ajustar_brillo(100)
escribir_vp_pantalla(0x2000, contador)

while True:
    # Chequear si transcurrio el minuto sin actividad
    verificar_inactividad()
    time.sleep(1)