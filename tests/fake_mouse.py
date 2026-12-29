"""Ratón simulado: guarda lo que recibe y emite telemetría."""

import threading

from madhub import protocol as p


class FakeMouse:
    blocked = []

    def __init__(self, pids=(p.PID_DONGLE,), telemetry=True):
        self.pids = list(pids)
        self.telemetry = telemetry
        self.packets = []
        self.answer = True
        self.offline = ()
        self.status = [1, 0, 20, 80, 0, 1, 0, 8, 149]
        self.lock = threading.Lock()

    def connections(self):
        return [{"pid": pid, "input": f"in{pid}", "config": f"cfg{pid}"} for pid in self.pids]

    def open(self, path):
        return FakeHandle(self, path)

    def functions(self):
        return [x[1] for x in self.packets]


class FakeHandle:
    def __init__(self, mouse, path):
        self.mouse, self.path = mouse, path

    def send_feature_report(self, data):
        assert self.path.startswith("cfg") and len(data) == 32
        with self.mouse.lock:
            if self.mouse.answer:
                self.mouse.packets.append(bytes(data))
                if data[1] == 2:
                    self.mouse.status[1] = data[5]
                elif data[1] == 4:
                    self.mouse.status[2] = data[5]
                elif data[1] == 6:
                    self.mouse.status[5] = data[6]
        return 32

    def get_feature_report(self, report, size):
        return [report, 1 if self.mouse.answer else 0] + [0] * 30

    def read(self, size, timeout):
        threading.Event().wait(0.005)
        if not self.mouse.telemetry:
            return []
        online = int(self.path not in {f"in{pid}" for pid in self.mouse.offline})
        return [4, online] + self.mouse.status[1:] + [0] * 22

    def close(self):
        pass
