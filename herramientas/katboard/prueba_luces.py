"""Primera prueba de control del KatBoard Neo (VID 0x1A2C / PID 0xB820).

1. Pregunta el estado al teclado. Es una consulta: no cambia nada.
2. Solo si responde en el formato esperado y se identifica como 1A2C:B820,
   y tras pedir permiso, cambia la iluminacion cuatro veces.

No toca teclas, macros, firmware ni el restablecimiento de fabrica.
Formato de paquetes: proyecto kbm-driver (licencia MIT), hecho para el
EvoFox Ronin, que usa el mismo fabricante (Shinetek) y el mismo canal HID.
El resultado queda en prueba_luces.txt, junto a este archivo.
"""
import os
import time

import hid

VID, PID = 0x1A2C, 0xB820
CABECERA = [0xAA, 0x55, 0xCC, 0x33]
OP_LUZ, OP_ESTADO = 0x07, 0x0E
SALIDA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prueba_luces.txt")

# nombre, efecto (1-20), brillo (1-5), velocidad (1-5), color (0 rojo, 2 azul, 7 multicolor)
PRUEBAS = [
    ("rojo fijo, brillo maximo", 7, 5, 3, 0),
    ("azul fijo, brillo maximo", 7, 5, 3, 2),
    ("azul fijo, brillo minimo", 7, 1, 3, 2),
    ("efecto Flow multicolor", 1, 5, 3, 7),
]
lineas = []


def log(texto=""):
    print(texto)
    lineas.append(texto)


def paquete(op, *datos):
    """Report ID 0 + 64 bytes: cabecera, comando, datos y ceros."""
    cuerpo = CABECERA + [op, *datos]
    return bytes([0] + cuerpo + [0] * (64 - len(cuerpo)))


def paquete_luz(efecto, brillo, velocidad, color):
    return paquete(OP_LUZ, efecto - 1, brillo - 1, velocidad - 1, 0, color)


def enviar(dev, pkt):
    n = dev.write(pkt)
    log(f"  enviado ({n}): {pkt[1:12].hex()}")
    return n > 0


def leer(dev, segundos):
    respuestas, fin = [], time.monotonic() + segundos
    while time.monotonic() < fin:
        r = dev.read(64, 200)
        if r:
            respuestas.append(bytes(r))
            log(f"  recibido: {bytes(r).hex()}")
    return respuestas


def compatible(respuestas):
    for r in respuestas:
        if len(r) >= 12 and list(r[:4]) == CABECERA and r[4] == OP_ESTADO:
            vid, pid = int.from_bytes(r[8:10], "big"), int.from_bytes(r[10:12], "big")
            log(f"  el teclado se identifica como {vid:04X}:{pid:04X}")
            return (vid, pid) == (VID, PID)
    return False


def probar(dev):
    log("\n1) Consulta de estado")
    if not enviar(dev, paquete(OP_ESTADO)):
        log("  Windows no ha aceptado el envio. No sigo.")
        return
    respuestas = leer(dev, 2)
    if not respuestas:
        log("  Sin respuesta. No envio nada mas.")
        return
    if not compatible(respuestas):
        log("  Ha respondido, pero no como esperaba. No envio nada mas.")
        return
    log("  Mismo protocolo.")
    print("\nAhora puedo cambiar las luces cuatro veces. Se pierde el efecto que tengas")
    print("puesto, pero lo puedes volver a elegir con las teclas Fn.")
    if input("Escribe s y pulsa Enter para seguir: ").strip().lower() not in ("s", "si", "sí"):
        log("\n2) Luces: la persona ha preferido no seguir")
        return
    log("\n2) Luces")
    for nombre, *valores in PRUEBAS:
        log(f"\n- {nombre}")
        enviar(dev, paquete_luz(*valores))
        leer(dev, 0.5)
        log(f"  se ve: {input('  Que ves en el teclado? (escribe y Enter): ')}")


def main():
    canales = [d for d in hid.enumerate(VID, PID)
               if d["usage_page"] == 0xFF02 and d["usage"] == 0x02]
    log(f"Prueba KatBoard. Canales de configuracion: {len(canales)}")
    if len(canales) != 1:
        log("Esperaba exactamente uno. No sigo.")
        return
    dev = hid.device()
    dev.open_path(canales[0]["path"])
    try:
        probar(dev)
    finally:
        dev.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"Error: {e!r}")
    with open(SALIDA, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas) + "\n")
    print(f"\nListo. Resultado guardado en {SALIDA}")
