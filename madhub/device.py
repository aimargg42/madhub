"""Comunicación con el ratón en un hilo propio.

El hilo alterna entre leer la telemetría y enviar los trabajos pendientes, de
modo que la ventana nunca se bloquea esperando al ratón.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import OrderedDict

from . import protocol as p

log = logging.getLogger(__name__)

SCAN_INTERVAL = 2.0
READ_TIMEOUT_MS = 100
MAX_ATTEMPTS = 3
VERIFY_READS = 10        # lecturas en las que esperar la telemetría antes de un envío


class HidTransport:
    """Acceso real por hidapi."""

    def __init__(self):
        self.blocked: list[str] = []    # nombres de los que comparten VID y PID sin ser el ratón

    def connections(self) -> list[dict]:
        """Conexiones disponibles; el cable va primero."""
        import hid

        found, blocked = [], set()
        for pid in (p.PID_USB, p.PID_DONGLE):
            devices = hid.enumerate(p.VID, pid)
            ours = [d for d in devices if (d["product_string"] or "").strip() == p.PRODUCT]
            blocked |= {d["product_string"] or "sin nombre" for d in devices if d not in ours}
            paths = sorted({d["path"] for d in ours if d["usage_page"] == 0x000A})
            # Dos colecciones propias: Col04 da la telemetría y Col05 recibe órdenes.
            if len(paths) >= 2:
                found.append({"pid": pid, "input": paths[0], "config": paths[-1]})
        self.blocked = sorted(blocked)
        return found

    def open(self, path):
        import hid

        device = hid.device()
        device.open_path(path)
        return device


class DeviceThread(threading.Thread):
    """Avisa con ``on_event(nombre, datos)`` desde este mismo hilo."""

    def __init__(self, on_event, transport=None, pause=time.sleep):
        super().__init__(daemon=True, name="madmouse-device")
        self._emit = on_event
        self._transport = transport or HidTransport()
        self._pause = pause
        self._jobs: OrderedDict[str, object] = OrderedDict()
        self._lock = threading.Lock()
        self._stopping = threading.Event()
        self._readers: dict = {}       # pid -> dispositivo abierto para leer
        self._links: list[dict] = []
        self._verified: set = set()    # conexiones cuya telemetría es la de este ratón
        self._blocked: list[str] = []
        self._active_pid = None        # conexión por la que responde el ratón
        self._seq = 1
        self._ask_status = False

    # ---- desde la ventana ----

    def submit(self, name: str, token: int, build) -> None:
        """Encola un trabajo. Uno nuevo con el mismo nombre sustituye al anterior.

        Al terminar se avisa con (nombre, token, si fue bien).
        ``build(next_seq)`` devuelve una lista de (paquete, segundos de espera).
        """
        with self._lock:
            self._jobs.pop(name, None)
            self._jobs[name] = (token, build)

    def request_status(self) -> None:
        self._ask_status = True

    def stop(self) -> None:
        self._stopping.set()

    # ---- hilo ----

    def run(self) -> None:
        next_scan = 0.0
        while not self._stopping.is_set():
            try:
                if time.monotonic() >= next_scan:
                    self._scan()
                    next_scan = time.monotonic() + SCAN_INTERVAL
                if self._ask_status:
                    self._ask_status = False
                    self._poke()
                self._run_next_job()
                self._read_status()
            except Exception:
                log.exception("Error en el hilo del ratón")
                self._pause(0.5)
        for pid in list(self._readers):
            self._close(pid)

    def _next_seq(self) -> int:
        self._seq = (self._seq + 1) & 0xFF
        return self._seq

    def _close(self, pid) -> None:
        self._verified.discard(pid)
        try:
            self._readers.pop(pid).close()
        except Exception:
            pass

    def _scan(self) -> None:
        links = self._transport.connections()
        if self._transport.blocked != self._blocked:
            self._blocked = self._transport.blocked
            log.warning("Dispositivos bloqueados, no son un MadMouse: %s", self._blocked or "ninguno")
            self._emit("blocked", bool(self._blocked))
        present = {link["pid"] for link in links}
        for pid in [x for x in self._readers if x not in present]:
            self._close(pid)
        changed = present != {link["pid"] for link in self._links}
        self._links = links
        if self._active_pid not in present:
            self._active_pid = links[0]["pid"] if links else None
        for link in links:
            if link["pid"] not in self._readers:
                try:
                    self._readers[link["pid"]] = self._transport.open(link["input"])
                except Exception as error:
                    log.warning("No se pudo leer el ratón: %s", error)
        if changed:
            log.info("Conexiones: %s", [hex(x) for x in present] or "ninguna")
            if links:
                self._poke()
            self._emit("link", self._active_pid)

    def _poke(self) -> None:
        """Pide al ratón su estado, como hace la web al conectar."""
        for link in self._links:
            try:
                device = self._transport.open(link["config"])
            except Exception:
                continue
            try:
                device.get_feature_report(p.REPORT_DEVICE, p.PACKET_SIZE)
            except Exception:
                pass
            finally:
                device.close()

    def _read_status(self) -> None:
        if not self._readers:
            self._pause(READ_TIMEOUT_MS / 1000)
            return
        for pid, reader in list(self._readers.items()):
            try:
                data = reader.read(p.PACKET_SIZE, READ_TIMEOUT_MS)
            except Exception:
                self._close(pid)
                self._pause(READ_TIMEOUT_MS / 1000)
                continue
            status = p.parse_status(bytes(data)) if data else None
            if not status:
                continue
            if pid not in self._verified and p.is_known_status(status):
                self._verified.add(pid)
                log.info("Ratón comprobado (%s)", hex(pid))
            if status["online"] and pid != self._active_pid:
                self._active_pid = pid
                self._emit("link", pid)
            if pid == self._active_pid:
                self._emit("status", status)

    def _run_next_job(self) -> None:
        with self._lock:
            if not self._jobs:
                return
            name, (token, build) = self._jobs.popitem(last=False)
        ok = False
        try:
            ok = self._verify() and self._send_all(build(self._next_seq))
        except Exception:
            log.exception("Fallo al enviar «%s»", name)
        log.info("Envío «%s»: %s", name, "correcto" if ok else "sin respuesta")
        self._emit("sent", (name, token, ok))

    def _verify(self) -> bool:
        """Nada se escribe hasta que el dispositivo se comporta como un MadMouse."""
        if self._links and self._active_pid not in self._verified:
            self._poke()
            for _ in range(VERIFY_READS):
                self._read_status()
                if self._active_pid in self._verified:
                    break
        return self._active_pid in self._verified

    def _send_all(self, steps) -> bool:
        for packet, wait in steps:
            if not self._send(packet):
                return False
            if wait:
                self._pause(wait)
        return True

    def _send(self, packet: bytes) -> bool:
        link = next(x for x in self._links if x["pid"] == self._active_pid)
        for attempt in range(MAX_ATTEMPTS):
            self._pause(0.1 + attempt * 0.05)
            try:
                device = self._transport.open(link["config"])
            except Exception as error:
                log.warning("No se pudo abrir el ratón: %s", error)
                continue
            try:
                if device.send_feature_report(packet) <= 0:
                    continue
                self._pause(0.06)
                reply = device.get_feature_report(p.REPORT_CMD, p.PACKET_SIZE)
                if len(reply) > 1 and reply[1] == 1:
                    return True
            except Exception as error:
                log.warning("Error al enviar: %s", error)
            finally:
                device.close()
        return False
