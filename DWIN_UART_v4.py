from machine import Pin, UART, lightsleep
import time
import esp32

# CONFIGURCIÓN ---------------------------------------------------------------------------------------------

uart = UART(1, baudrate=115200, tx=2, rx=1)
contador = 0

# Configurar el pin RX (GPIO1) para despertar al ESP32 cuando baje la señal (Start bit de la UART)
pin_rx = Pin(1, Pin.IN)
esp32.wake_on_ext0(pin=pin_rx, level=esp32.WAKEUP_ALL_LOW)

# 1 minuto en milisegundos (1 min * 60 seg * 1000 ms = 300000)
TIEMPO_INACTIVIDAD_MS = 60000 

# Guardar la marca de tiempo inicial
ultimo_toque = time.ticks_ms()


# FUNCIONES ------------------------------------------------------------------------------------------------

def verificar_inactividad():
    global ultimo_toque
       
    tiempo_transcurrido = time.ticks_diff(time.ticks_ms(), ultimo_toque)    # Tiempo transcurrido desde el último toque
    
    if tiempo_transcurrido >= TIEMPO_INACTIVIDAD_MS:    # 1 minuto (60.000 ms) de inactividad
        print(f"\n[ESP32] 1 minuto de inactividad. Entrando en Light Sleep...")
        ajustar_brillo(1)       # Poner pantalla en brillo mínimo
        time.sleep_ms(50)
        
        lightsleep()            # Sleepmode hasta tener RX
        
        print(f"\n[ESP32] ¡Pantalla tocada! Despertando de Light Sleep...")    # Al tocar la pantalla, despierta acá
        ajustar_brillo(100)     # Restaurar brillo al 100%
        
        # 4. Reiniciar el contador a 1 minuto
        ultimo_toque = time.ticks_ms()

def escribir_vp_pantalla(vp, valor):
    trama = bytes([0x5A, 0xA5, 0x05, 0x82, (vp >> 8) & 0xFF, vp & 0xFF,(valor >> 8) & 0xFF, valor & 0xFF])
    uart.write(trama)
    print(f"[ESP32 -> DWIN] Orden de escritura enviada (VP: 0x{vp:04X}, Valor: {valor})")
    
### Python

```
def enviar_texto_ascii(vp, texto, limpiar_resto=True):
    """
    Envía una cadena de texto ASCII desde el ESP32 hacia un recuadro de texto en la pantalla DWIN.
    
    :param vp: Dirección VP asignada al control de texto
    :param texto: Cadena de caracteres a enviar (str)
    :param limpiar_resto: Si es True, añade 0xFFFF al final para ocultar caracteres anteriores
    """
    # 1. Convertir la cadena de texto a bytes ASCII
    datos_ascii = texto.encode('ascii')
    
    # 2. Opcional: Agregar el terminador 0xFFFF de DGUS II
    if limpiar_resto:
        datos_ascii += bytes([0xFF, 0xFF])
    
    # 3. Calcular la longitud: 1 byte (0x82) + 2 bytes (VP) + bytes del texto
    longitud = 1 + 2 + len(datos_ascii)
    
    # 4. Encolar la trama completa
    trama = bytes([
        0x5A, 0xA5,           # Cabecera DGUS II
        longitud,             # Longitud de datos
        0x82,                 # Comando de escritura de VP
        (vp >> 8) & 0xFF,     # Byte alto de la VP
        vp & 0xFF             # Byte bajo de la VP
    ]) + datos_ascii
    
    # 5. Enviar a través de la UART
    uart.write(trama)
    print(f"[ESP32 -> DWIN] Texto enviado a VP 0x{vp:04X}: '{texto}'")
   
    
def cambiar_pagina(id_pagina):
    """ Envia la orden a la VP 0x0084 para cambiar a la página deseada """
    # VP del sistema para cambio de página   # ID de la página objetivo (ej: 1, 2, 3...)
    trama = bytes([0x5A, 0xA5, 0x07, 0x82, 0x00, 0x84, 0x5A, 0x01, (id_pagina >> 8) & 0xFF, id_pagina & 0xFF])
    uart.write(trama)
    print(f"[ESP32 -> DWIN] Solicitando cambio a página {id_pagina}")

def ajustar_brillo(nivel_porcentaje):
    """ Ajusta el brillo de la pantalla (0 a 100%) escribiendo en la VP 0x0082 """
    # Limita el valor entre 0 y 100
    brillo = max(0, min(100, nivel_porcentaje))
    trama = bytes([0x5A, 0xA5, 0x04, 0x82, 0x00, 0x82, brillo & 0xFF])      # VP de control de brillo del sistema		Valor de brillo (0x00 = Apagado/Mínimo, 0x64 = 100%)
    uart.write(trama)
    print(f"[ESP32 -> DWIN] Brillo ajustado a {brillo}%")
    

def resaltar_elemento_lista(vp_graphics, pag_origen, xs, ys, xe, ye, xd, yd):
    """
    Copia un recuadro de la 'pag_origen' y lo pega en (xd, yd) de la página actual.
    
    vp_graphics : VP del control Basic Graphics asignado en DGUS (ej: 0x5440)
    pag_origen  : Página con los elementos de color resaltado (ej: 1)
    xs, ys      : Esquina superior izquierda del elemento a recortar
    xe, ye      : Esquina inferior derecha del elemento a recortar
    xd, yd      : Esquina superior izquierda donde se pegará en la pantalla actual
    """
    trama = bytes([0x5A, 0xA5, 0x17, 0x82,
        (vp_graphics >> 8) & 0xFF, vp_graphics & 0xFF, # VP del Basic Graphics
        0x00, 0x06,       # Subcomando DGUS: Copy & Paste de imagen (0x0006)
        0x00, 0x01,       # Cantidad de recuadros a copiar (1)
        (pag_origen >> 8) & 0xFF, pag_origen & 0xFF,  # ID de página de origen
        (xs >> 8) & 0xFF, xs & 0xFF, (ys >> 8) & 0xFF, ys & 0xFF,  # (Xs, Ys) Origen
        (xe >> 8) & 0xFF, xe & 0xFF, (ye >> 8) & 0xFF, ye & 0xFF,  # (Xe, Ye) Origen
        (xd >> 8) & 0xFF, xd & 0xFF, (yd >> 8) & 0xFF, yd & 0xFF,  # (Xd, Yd) Destino
        0xFF, 0x00])        # Terminador de comando gráfico DGUS
    uart.write(trama)
    print(f"[ESP32 -> DWIN] Resaltando área ({xs},{ys})-({xe},{ye}) desde Pág {pag_origen}")


# INTERRUPCIONES -------------------------------------------------------------------------------------------

def handler_uart(uart_obj):
    if not uart_obj.any():
        return
    
    global ultimo_toque
    ultimo_toque = time.ticks_ms()    # Reinicia el contador por toque en la pantalla
    
    time.sleep_ms(30)         # Demora para garantizar lectura
    datos = uart_obj.read()   # Carga de lista del puerto serie
    
    # 1. VALIDAR CABECERA (0x5A 0xA5)
    if not datos or len(datos) < 4 or datos[0] != 0x5A or datos[1] != 0xA5:
        return

    # 2. FILTRAR ACK DE ESCRITURA (Comando 0x82)
    if datos[3] == 0x82:
        hex_ack = " ".join("{:02X}".format(b) for b in datos[:6])
        print(f"[DWIN -> ESP32] ACK de Escritura Recibido: {hex_ack}")    # El ACK estándar: 5A A5 03 82 4F 4B

    # 3. EVENTO TÁCTIL (Comando 0x83 -> Auto-upload de botón)
    if datos[3] == 0x83 and len(datos) >= 9:
        vp = (datos[4] << 8) | datos[5]
        valor_recibido = (datos[7] << 8) | datos[8]
        
        print(f"\n[DWIN -> ESP32] Evento Táctil | VP: 0x{vp:04X} | Valor: 0x{valor_recibido:04X}")
        
        if vp == 0xFFFF:    # SLEEP TOUCH
            print(f"[EVENTO] Tocada la pantalla (VP Global 0xFFFF)")
            
        elif vp == 0x0000:
            cambiar_pagina(1)
            
        elif vp == 0x0100:
            cambiar_pagina(3)
            
        elif vp == 0x0300:
            cambiar_pagina(1)
            
        elif vp == 0x0301:
            cambiar_pagina(5)
#             contador = 0
#             
#             if contador == 0:
#                 resaltar_elemento_lista(0x8300, 6, 387,125, 757,210, 387,125)
#                 
#             elif contador == 1:
#                 resaltar_elemento_lista(0x8301, 6, 387,209, 756,293, 387,209)
#                 
#             elif contador == 2:
#                 cambiar_pagina(5)
#                 contador = 0
#             
#             contador += 1
            
        elif vp == 0x0500:
            cambiar_pagina(1)
                
        elif vp == 0x0501:
            cambiar_pagina(6)
            
        elif vp == 0x0600:
            cambiar_pagina(1)
            
        elif vp == 0x0601:
            cambiar_pagina(1)

#         else:    # DEFAULT
#             print(f"[INFO] VP sin acción asignada: 0x{vp:04X}")
        
# MAIN ------------------------------------------------------------------------------------------------

# Activar interrupción
uart.irq(handler=handler_uart, trigger=UART.IRQ_RX)
#print("Sistema bidireccional activo en TX=2, RX=1...")

print("\n")
ajustar_brillo(100)

while True:
    verificar_inactividad()
    time.sleep(1)