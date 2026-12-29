"""KatBoard simulado. Como el real, contesta a cada orden con la luz anterior a ella."""


class FakeKeyboard:
    blocked = False

    def __init__(self, present=True):
        self.present = present
        self.stuck = False                  # acepta órdenes pero no las aplica
        self.light = [9, 0, 1, 0, 0]        # efecto, color, brillo, velocidad, dirección
        self.sent = []
        self.replies = []
        self.keys = {}                      # tecla cambiada -> destino
        self.leds = bytearray(324)
        self.saved = None

    def open(self):
        self.replies.clear()
        return self if self.present else None

    def close(self):
        pass

    def write(self, packet):
        if not self.present:
            raise OSError("desconectado")
        assert len(packet) == 65 and packet[:5] == bytes.fromhex("00aa55cc33")
        self.sent.append(packet)
        self.replies.append(bytes.fromhex("aa55cc330e6403021a2cb8200009") + bytes(self.light) + bytes(45))
        if packet[5] == 7 and not self.stuck:
            effect, brightness, speed, direction, color = packet[6:11]
            self.light = [20 if effect == 22 else effect, color, brightness, speed, direction]
        elif packet[5] == 4:
            layer, source, target = packet[6:9]
            assert layer == 1
            self.keys[source] = target
            if source == target:
                del self.keys[source]
        elif 0xF6 <= packet[5] <= 0xFB:
            at = 54 * (packet[5] - 0xF6)
            self.leds[at:at + 54] = packet[6:60]
        elif packet[5] == 0x0A:
            self.saved = bytes(self.leds)
        return 65

    def read(self, _size, _timeout):
        if not self.present:
            raise OSError("desconectado")
        return list(self.replies.pop(0)) if self.replies else []

    def lit(self):
        """Posiciones encendidas -> color."""
        return {i // 3: "#" + self.leds[i:i + 3].hex() for i in range(0, 324, 3) if any(self.leds[i:i + 3])}
