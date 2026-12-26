"""Sondeo de solo lectura de un dispositivo HID: el primer paso con un teclado o ratón nuevo.

    python sondear_hid.py                    lista los dispositivos HID conectados
    python sondear_hid.py 1A2C B820          detalla las interfaces de uno (VID y PID)
    python sondear_hid.py 1A2C B820 --leer   además lee los Feature Reports de fabricante

No envía órdenes, no lee pulsaciones y no cambia ajustes. No muestra números de serie ni rutas,
para que el resultado se pueda compartir. Necesita hidapi 0.14 o posterior: pip install hidapi
"""

import argparse

import hid

VENDOR_PAGES = 0xFF00           # a partir de aquí, las páginas son propias del fabricante


def report_sizes(descriptor):
    """Bytes de datos por (tipo, Report ID), según el descriptor HID."""
    bits, stack = {}, []
    size = count = report_id = i = 0
    while i < len(descriptor):
        prefix = descriptor[i]
        if prefix == 0xFE:      # elemento largo
            i += 3 + descriptor[i + 1]
            continue
        n = (0, 1, 2, 4)[prefix & 3]
        value = int.from_bytes(bytes(descriptor[i + 1:i + 1 + n]), "little")
        tag = prefix & 0xFC
        if tag == 0x74:
            size = value
        elif tag == 0x94:
            count = value
        elif tag == 0x84:
            report_id = value
        elif tag == 0xA4:
            stack.append((size, count, report_id))
        elif tag == 0xB4 and stack:
            size, count, report_id = stack.pop()
        elif tag in (0x80, 0x90, 0xB0):
            kind = {0x80: "input", 0x90: "output", 0xB0: "feature"}[tag]
            bits[kind, report_id] = bits.get((kind, report_id), 0) + size * count
        i += 1 + n
    return {key: (value + 7) // 8 for key, value in bits.items()}


def list_devices():
    found = {(d["vendor_id"], d["product_id"], d["manufacturer_string"], d["product_string"])
             for d in hid.enumerate()}
    for vid, pid, maker, product in sorted(found, key=str):
        print(f"{vid:04X} {pid:04X}  {maker or '?'} / {product or '?'}")


def inspect(d, read):
    vendor = d["usage_page"] >= VENDOR_PAGES
    print(f"\n=== interfaz {d['interface_number']}  usage_page={d['usage_page']:#06x}  "
          f"usage={d['usage']:#06x}{'  <- del fabricante' if vendor else ''}")
    device = hid.device()
    try:
        device.open_path(d["path"])
        descriptor = list(device.get_report_descriptor())
        print(f"  descriptor: {bytes(descriptor).hex()}")
        for (kind, report_id), size in sorted(report_sizes(descriptor).items()):
            print(f"  {kind:7} id={report_id:#04x}  {size} bytes")
            if read and vendor and kind == "feature":
                try:
                    print(f"      valor: {bytes(device.get_feature_report(report_id, size + 1)).hex()}")
                except (OSError, ValueError) as error:
                    print(f"      no se pudo leer: {error}")
    except (OSError, ValueError) as error:
        print(f"  no se pudo consultar: {error}")
    finally:
        device.close()


def main():
    parser = argparse.ArgumentParser(description="Sondeo HID de solo lectura")
    parser.add_argument("vid", nargs="?", type=lambda x: int(x, 16))
    parser.add_argument("pid", nargs="?", type=lambda x: int(x, 16))
    parser.add_argument("--leer", action="store_true", help="lee los Feature Reports de fabricante")
    args = parser.parse_args()
    if args.vid is None:
        list_devices()
        return
    if args.pid is None:
        parser.error("faltan el VID o el PID")
    interfaces = hid.enumerate(args.vid, args.pid)
    print(f"{args.vid:04X}:{args.pid:04X}, interfaces: {len(interfaces)}")
    for d in sorted(interfaces, key=lambda x: (x["interface_number"], x["path"])):
        inspect(d, args.leer)


if __name__ == "__main__":
    main()
