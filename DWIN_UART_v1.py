from machine import UART
import time

def handler_uart(uart_obj):
    time.sleep_ms(15)
    datos = uart_obj.read()
    
    # Verificar que existan datos y tengan al menos cabecera y longitud
    if datos and len(datos) >= 3:
        if datos[0] == 0x5A and datos[1] == 0xA5:
            longitud = datos[2]
            comando = datos[3] if len(datos) >= 3 else None
            
            # Si tiene la longitud mínima de una respuesta de VP (al menos 6 bytes)
            if len(datos) >= 6:
                vp = (datos[4] << 8) | datos[5]  # Combina los 2 bytes de la dirección VP
                payload = datos[6:]               # Resto de bytes con la información
                
                print("---------------------------")
                print("--- Trama DWIN Filtrada ---")
                print(f"Comando : 0x{comando:02X}")
                print(f"VP      : 0x{vp:04X}")
                print(f"Valor   : {' '.join('{:02X}'.format(b) for b in payload)}")
                print("---------------------------\n")
            else:
                print("Trama recibida pero incompleta.")
        else:
            print("Datos ignorados: Cabecera no coincide con 0x5A 0xA5.")

# Configuración UART1 con tus pines (TX=2, RX=1)
uart = UART(1, baudrate=115200, tx=2, rx=1)
uart.irq(handler=handler_uart, trigger=UART.IRQ_RX)

print("Escuchando y filtrando tramas DWIN en TX=2, RX=1...")