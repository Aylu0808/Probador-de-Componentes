import network
import time
import json
from machine import Pin
from umqtt.simple import MQTTClient

# DASHBOARD Node-red:   	http://localhost:1880/ui

# Configuración de Wi-Fi
WIFI_SSID = "RealmeC67"
WIFI_PASS = "Marauder"

# Configuración del Broker MQTT 
MQTT_BROKER   = "broker.hivemq.com"		# broker público de prueba
MQTT_PORT     = 1883
CLIENT_ID     = "ESP32_Prowler_Client"
TOPIC_PUB     = "esp32/componentes"



# -----------------------------------------------------------------------------------
def conectar_wifi():
    wlan = network.WLAN(network.STA_IF)
    
    if wlan.isconnected():			# Desconectar y desactivar para limpiar cualquier estado previo colgado
        wlan.disconnect()
    wlan.active(False)
    time.sleep_ms(200)
    
    wlan.active(True)    			# Activar la interfaz y dar tiempo al hardware para inicializar
    time.sleep_ms(500)  			# Pausa para evitar 'Internal State Error'
    
    if not wlan.isconnected():		# Intentar la conexión con timeout
        print(f"[WIFI] Conectando a '{WIFI_SSID}'...")
        wlan.connect(WIFI_SSID, WIFI_PASS)
        intento = 0
        while not wlan.isconnected() and intento < 10:
            print(".", end="")
            time.sleep(1)
            intento += 1
            
    if wlan.isconnected():
        print(f"\n[WIFI] ¡Conectado con éxito! IP: {wlan.ifconfig()[0]}")
    else:
        print("\n[WIFI] Error: No se pudo establecer la conexión.")
        
# -----------------------------------------------------------------------------------
def formato_mqtt(dato):
    vp, largo = campos[i]

    d = str(texto).encode("ascii", "replace")

    # Recortar si supera la longitud configurada
    if len(d) > largo:
        d = d[:largo]

    # Completar con espacios hasta alcanzar la longitud exacta
    while len(d) < largo:
        d += b" "

    sleep_ms(50)
def enviar_lista_mqtt(datos):
    payload = json.dumps(datos) 								# Convertir el diccionario a string JSON
    client.publish(TOPIC_PUB, payload.encode('utf-8'))  		# Publicar en el tópico acordado
    print(f"[MQTT TX] Enviadas 10 mediciones de '{datos['tipo_componente']}' a '{TOPIC_PUB}'")
    
# -----------------------------------------------------------------------------------

# ===================================================================================
# MAIN
# ===================================================================================

conectar_wifi()

# Configurar MQTT
client = MQTTClient(CLIENT_ID, MQTT_BROKER, port = MQTT_PORT)
client.connect()

print(f"[MQTT] Conectado al broker {MQTT_BROKER}")


# ESTRUCTURA DE DATOS DE COMPONENTES
datos_componentes = {
    "tipo_componente": "Resistencias",
    "mediciones":
    [
        {"id": 1,  "valor_texto": "220 Ω"},
        {"id": 2,  "valor_texto": "1 kΩ"},
        {"id": 3,  "valor_texto": "4.7 kΩ"},
        {"id": 4,  "valor_texto": "10 kΩ"},
        {"id": 5,  "valor_texto": "47 kΩ"},
        {"id": 6,  "valor_texto": "100 kΩ"},
        {"id": 7,  "valor_texto": "1 MΩ"},
        {"id": 8,  "valor_texto": "330 Ω"},
        {"id": 9,  "valor_texto": "2.2 kΩ"},
        {"id": 10, "valor_texto": "10 MΩ"}
    ]
}

enviar_lista_mqtt(datos_componentes)