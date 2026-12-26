"""Segunda prueba del KatBoard Neo: color por tecla y reasignacion de una tecla.

Pide permiso antes de cada parte. Al terminar vuelve a poner la luz que habia y
devuelve Bloq Mayus a su funcion. No toca macros, firmware ni el restablecimiento.
El resultado queda en prueba_teclas.txt. Necesita prueba_luces.py al lado.
"""
import os
import time

import hid

import prueba_luces as base
from prueba_luces import enviar, leer, log, paquete

OP_TECLA, OP_COLOR, BLOQUES = 0x04, 0x0B, 0xF6
EFECTO_PROPIO = 22                  # color elegido tecla a tecla
BLOQ_MAYUS, TECLA_A = 57, 4         # codigos HID
SALIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prueba_teclas.txt")

# Posiciones de las teclas en el EvoFox Ronin; aqui se comprueba si coinciden.
RONIN = set(range(3, 30)) | {32, 41} | set(range(43, 71)) | set(range(78, 96)) | {97, 99, 100, 101}
ROJO, VERDE, AZUL, AMARILLO, BLANCO = (
    (255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 255, 255))


def confirmar(pregunta):
    return input(f"\n{pregunta} (s/n): ").strip().lower() in ("s", "si", "sí")


def preguntar(texto):
    log(f"  {texto} -> {input(f'  {texto}: ')}")


def estado(dev):
    """Los 5 bytes de luz: efecto, color, brillo, velocidad, direccion."""
    enviar(dev, paquete(base.OP_ESTADO))
    respuestas = leer(dev, 0.6)
    return respuestas[-1][14:19] if respuestas and base.compatible(respuestas[-1:]) else None


def colorear(dev, colores):
    datos = bytearray(54 * 6)
    for indice, color in colores.items():
        datos[3 * indice:3 * indice + 3] = bytes(color)
    for _ in range(2):              # el programa original tambien lo envia dos veces
        enviar(dev, paquete(OP_COLOR))
        time.sleep(0.02)
        for n in range(6):
            enviar(dev, paquete(BLOQUES + n, *datos[54 * n:54 * (n + 1)]))
            time.sleep(0.01)
        time.sleep(0.1)
    leer(dev, 0.3)


def prueba_colores(dev):
    log("\n1) Color por tecla")
    enviar(dev, paquete(base.OP_LUZ, EFECTO_PROPIO, 4, 2, 0, 0))
    time.sleep(0.1)
    log("\n- Esc rojo; W A S D verde; Espacio azul; Intro amarillo; el resto apagado")
    colorear(dev, {15: ROJO, 55: VERDE, 59: VERDE, 60: VERDE, 61: VERDE, 94: AZUL, 70: AMARILLO})
    preguntar("Que teclas ves encendidas y de que color?")
    log("\n- azul: posiciones conocidas; rojo: posiciones propias de este teclado")
    colorear(dev, {i: AZUL if i in RONIN else ROJO for i in range(108)})
    preguntar("Que teclas ves en rojo?")
    preguntar("Hay alguna apagada? Cual?")


def prueba_tecla(dev):
    log("\n2) Bloq Mayus pasa a escribir una a")
    try:
        enviar(dev, paquete(OP_TECLA, 1, BLOQ_MAYUS, TECLA_A))
        leer(dev, 0.3)
        preguntar("Pulsa Bloq Mayus una vez y luego Intro")
    finally:
        log("\n- Bloq Mayus vuelve a su funcion")
        enviar(dev, paquete(OP_TECLA, 1, BLOQ_MAYUS, BLOQ_MAYUS))
        leer(dev, 0.3)
    preguntar("Pulsa Bloq Mayus otra vez: vuelve a activar las mayusculas?")


def main():
    canales = [d for d in hid.enumerate(base.VID, base.PID)
               if d["usage_page"] == 0xFF02 and d["usage"] == 0x02]
    log(f"Prueba 2 KatBoard. Canales: {len(canales)}")
    if len(canales) != 1:
        log("Esperaba exactamente uno. No sigo.")
        return
    dev = hid.device()
    dev.open_path(canales[0]["path"])
    try:
        luz = estado(dev)
        if not luz:
            log("El teclado no responde como esperaba. No sigo.")
            return
        if confirmar("Pruebo a dar un color distinto a varias teclas?"):
            try:
                prueba_colores(dev)
            finally:
                log("\n- vuelve la luz de antes")
                efecto, color, brillo, velocidad, direccion = luz
                enviar(dev, paquete(base.OP_LUZ, efecto, brillo, velocidad, direccion, color))
                leer(dev, 0.3)
        if confirmar("Pruebo a que Bloq Mayus escriba una a durante un momento?"):
            prueba_tecla(dev)
    finally:
        dev.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"Error: {e!r}")
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write("\n".join(base.lineas) + "\n")
    print(f"\nListo. Resultado guardado en {SALIDA}")
