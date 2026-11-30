import network
import time
import json
import socket

WIFI = "TeleCentro-2c0c"
CLAVE = "KTNZYGZETYXM"

# Cambiar por la IP real de tu PC
IP_PC = "192.168.0.111"
PUERTO = 11434

wifi = network.WLAN(network.STA_IF)
wifi.active(True)
wifi.connect(WIFI, CLAVE)

print("Conectando al Wi-Fi...")

while not wifi.isconnected():
    time.sleep(1)

print("Wi-Fi conectado")
print("IP del ESP32:", wifi.ifconfig()[0])

# Leer el JSON guardado en el ESP32
with open("datos.json", "r") as archivo:
    datos = json.load(archivo)

texto = datos["texto"]

prompt = (
    "Convierte el numero escrito en español a cifras. "
    "Responde solamente con el numero, sin explicaciones. "
    "Texto: " + texto
)

cuerpo = json.dumps({
    "model": "llama3.2",
    "prompt": prompt,
    "stream": False
})

peticion = (
    "POST /api/generate HTTP/1.1\r\n"
    "Host: " + IP_PC + ":" + str(PUERTO) + "\r\n"
    "Content-Type: application/json\r\n"
    "Content-Length: " + str(len(cuerpo.encode())) + "\r\n"
    "Connection: close\r\n"
    "\r\n" + cuerpo
)

try:
    direccion = socket.getaddrinfo(
        IP_PC, PUERTO
    )[0][-1]

    conexion = socket.socket()
    conexion.settimeout(120)
    conexion.connect(direccion)
    conexion.send(peticion.encode())

    respuesta = b""

    while True:
        parte = conexion.recv(1024)
        if not parte:
            break
        respuesta += parte

    conexion.close()

    # Separar las cabeceras HTTP del contenido
    contenido = respuesta.split(b"\r\n\r\n", 1)[1]
    resultado = json.loads(contenido)

    print("Número:", resultado["response"].strip())

except Exception as error:
    print("Error:", error)
