from machine import Pin, UART, lightsleep
import time
import esp32

# CONFIGURCIÓN ---------------------------------------------------------------------------------------------

# ACRDARSE DE CAMBIAR BAURATEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEEE

uart = UART(1, baudrate=9600, tx=2, rx=1)
contador = 0
cont = 0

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


# def resaltar_elemento_lista(vp_graphics, pag_origen, xs, ys, xe, ye):
#     """
#     Copia un recuadro de la 'pag_origen' y lo pega en la misma posición (xs, ys) de la página actual.
#     
#     vp_graphics : VP del control Basic Graphics asignado en DGUS
#     pag_origen  : ID de la página que contiene el diseño resaltado
#     xs, ys      : Esquina superior izquierda del recuadro
#     xe, ye      : Esquina inferior derecha del recuadro
#     """
#     trama = bytes([0x5A, 0xA5, 0x17, 0x82,             # Comando de escritura de VP
#         (vp_graphics >> 8) & 0xFF, vp_graphics & 0xFF, # VP del Basic Graphics (ej: 0x5440)
#         0x00, 0x06,       # Subcomando DGUS: Copy & Paste de imagen
#         0x00, 0x01,       # Cantidad de recuadros a copiar (1)
#         (pag_origen >> 8) & 0xFF, pag_origen & 0xFF,   # ID de página origen
#         (xs >> 8) & 0xFF, xs & 0xFF, (ys >> 8) & 0xFF, ys & 0xFF,  # (Xs, Ys) Origen
#         (xe >> 8) & 0xFF, xe & 0xFF, (ye >> 8) & 0xFF, ye & 0xFF,  # (Xe, Ye) Origen
#         (xs >> 8) & 0xFF, xs & 0xFF, (ys >> 8) & 0xFF, ys & 0xFF,  # (Xd, Yd) Destino = (Xs, Ys)
#         0xFF, 0x00])      # Terminador de comando gráfico DGUS
#     
#     uart.write(trama)
#     print(f"[ESP32 -> DWIN] Resaltando área ({xs},{ys})-({xe},{ye}) desde Pág {pag_origen}")


def probar_rectangulo_rojo():
    trama = bytes([0x5A, 0xA5, 0x0F, 0x82, 0x54, 0x40, 0x00, 0x01, 0x00, 0x01, 0x01, 0x68, 0x01, 0x68, 0xF8, 0x00, 0xFF, 0x00])    
    uart.write(trama)
    print("[ESP32 -> DWIN] Enviando prueba gráfica de rectángulo rojo a VP 0x5440...")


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
    global cont
    
    if datos[3] == 0x83 and len(datos) >= 9:
        vp = (datos[4] << 8) | datos[5]
        valor_recibido = (datos[7] << 8) | datos[8]
        
        print(f"\n[DWIN -> ESP32] Evento Táctil | VP: 0x{vp:04X} | Valor: 0x{valor_recibido:04X}")
        

        if vp == 0x0000:	cambiar_pagina(1)
        # #1 Sel. Componente ---------------------
        elif vp == 0x0100:	cambiar_pagina(2)
        elif vp == 0x0101:	cambiar_pagina(15)
        elif vp == 0x0102:	cambiar_pagina(28)
        elif vp == 0x0103:	cambiar_pagina(41)
        
        # #2 Resistencias ------------------------
        elif vp == 0x0200:
            cont = 0
            print(f"[contador]: {cont}")
            cambiar_pagina(1)
        elif vp == 0x0201:
            cont = cont + 1
            print(f"[contador]: {cont}")
            if cont == 1:	cambiar_pagina(3)
            elif cont == 2:	cambiar_pagina(4)
            elif cont == 3:	cambiar_pagina(5)
            elif cont == 4:	cambiar_pagina(6)
            elif cont == 5:	cambiar_pagina(7)
            elif cont == 6:	cambiar_pagina(8)
            elif cont == 7:	cambiar_pagina(9)
            elif cont == 8:	cambiar_pagina(10)
            elif cont == 9:	cambiar_pagina(11)
            elif cont == 10:
                cont = 0
                cambiar_pagina(12)
            
        # #12 Resistencias -----------------------
        elif vp == 0x0C00:	cambiar_pagina(1)
        elif vp == 0x0C01:	cambiar_pagina(13)
        # #13 Resistencias -----------------------
        elif vp == 0x0D00:	cambiar_pagina(1)
        elif vp == 0x0D01:	cambiar_pagina(14)
        # #14 Resistencias -----------------------
        elif vp == 0x0E00:	cambiar_pagina(1)
        elif vp == 0x0E01:	cambiar_pagina(1)
        
        
        # #6 Diodo -------------------------------
        elif vp == 0x0F00:
            cont = 0
            print(f"[contador]: {cont}")
            cambiar_pagina(1)
        elif vp == 0x0F01:
            cont = cont + 1
            print(f"[contador]: {cont}")
            if cont == 1:	cambiar_pagina(16)
            elif cont == 2:	cambiar_pagina(17)
            elif cont == 3:	cambiar_pagina(18)
            elif cont == 4:	cambiar_pagina(19)
            elif cont == 5:	cambiar_pagina(20)
            elif cont == 6:	cambiar_pagina(21)
            elif cont == 7:	cambiar_pagina(22)
            elif cont == 8:	cambiar_pagina(23)
            elif cont == 9:	cambiar_pagina(24)
            elif cont == 10:
                cont = 0
                cambiar_pagina(25)
        # #7 Diodo -------------------------------
        elif vp == 0x1900:	cambiar_pagina(1)
        elif vp == 0x1901:	cambiar_pagina(26)
        # #8 Diodo -------------------------------
        elif vp == 0x1A00:	cambiar_pagina(1)
        elif vp == 0x1A01:	cambiar_pagina(27)
        # #9 Diodo -------------------------------
        elif vp == 0x1B00:	cambiar_pagina(1)
        elif vp == 0x1B01:	cambiar_pagina(1)
        
        
        
        # #10 Capacitor --------------------------
        elif vp == 0x1C00:
            cont = 0
            print(f"[contador]: {cont}")
            cambiar_pagina(1)
        elif vp == 0x1C01:
            cont = cont + 1
            print(f"[contador]: {cont}")
            if cont == 1:	cambiar_pagina(29)
            elif cont == 2:	cambiar_pagina(30)
            elif cont == 3:	cambiar_pagina(31)
            elif cont == 4:	cambiar_pagina(32)
            elif cont == 5:	cambiar_pagina(33)
            elif cont == 6:	cambiar_pagina(34)
            elif cont == 7:	cambiar_pagina(35)
            elif cont == 8:	cambiar_pagina(36)
            elif cont == 9:	cambiar_pagina(37)
            elif cont == 10:
                cont = 0
                cambiar_pagina(38)
        # #11 Capacitor --------------------------
        elif vp == 0x2600:	cambiar_pagina(1)
        elif vp == 0x2601:	cambiar_pagina(39)
        # #12 Capacitor --------------------------
        elif vp == 0x2700:	cambiar_pagina(1)
        elif vp == 0x2701:	cambiar_pagina(40)
        # #13 Capacitor --------------------------
        elif vp == 0x2800:	cambiar_pagina(1)
        elif vp == 0x2801:	cambiar_pagina(1)
        
        
        
        # #14 Capacitor pF -----------------------
        elif vp == 0x2900:
            cont = 0
            print(f"[contador]: {cont}")
            cambiar_pagina(1)
        elif vp == 0x2901:
            cont = cont + 1
            print(f"[contador]: {cont}")
            if cont == 1:	cambiar_pagina(42)
            elif cont == 2:	cambiar_pagina(43)
            elif cont == 3:	cambiar_pagina(44)
            elif cont == 4:	cambiar_pagina(45)
            elif cont == 5:	cambiar_pagina(46)
            elif cont == 6:	cambiar_pagina(47)
            elif cont == 7:	cambiar_pagina(48)
            elif cont == 8:	cambiar_pagina(49)
            elif cont == 9:	cambiar_pagina(50)
            elif cont == 10:
                cont = 0
                cambiar_pagina(51)
        # #15 Capacitor pF -----------------------
        elif vp == 0x3300:	cambiar_pagina(1)
        elif vp == 0x3301:	cambiar_pagina(52)
        # #16 Capacitor pF -----------------------
        elif vp == 0x3400:	cambiar_pagina(1)
        elif vp == 0x3401:	cambiar_pagina(53)
        # #17 Capacitor pF -----------------------
        elif vp == 0x3500:	cambiar_pagina(1)
        elif vp == 0x3501:	cambiar_pagina(1)
        
# MAIN ------------------------------------------------------------------------------------------------

# Activar interrupción
uart.irq(handler=handler_uart, trigger=UART.IRQ_RX)
#print("Sistema bidireccional activo en TX=2, RX=1...")

print("\n")
ajustar_brillo(100)


while True:
    verificar_inactividad()
    time.sleep(1)