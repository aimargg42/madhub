"""Ejercicios y su orden: prueba a ciegas, entrenamiento y comprobación del giro.

No dibuja nada. La ventana llama a ``tick`` en cada imagen y muestra ``target`` y los textos.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from statistics import median

from .geometry import angle_between

MULTIPLIERS = (0.64, 0.8, 1.0, 1.25, 1.57)
PASSES = 2
BLOCKS = len(MULTIPLIERS) * PASSES
COUNTDOWN = 3.0
FLICK_SECONDS, TRACK_SECONDS = 24.0, 20.0
TRAIN_SECONDS = 60.0
NAMES = {"flick": "Dianas", "track": "Seguimiento"}
HOW = {"flick": "Dispara a cada diana en cuanto aparezca",
       "track": "Mantén la mira sobre la diana, sin disparar"}


class Flick:
    """Dianas de una en una. El puntaje es dificultad por segundo, rebajada por los fallos."""

    LEAD = 4.0            # lo del principio no cuenta: es para hacerse a la sensibilidad

    def __init__(self, seconds: float, rng: random.Random):
        self.seconds, self.rng = seconds, rng
        self.hits = self.misses = 0
        self.difficulty = 0.0
        self.times: list[float] = []

    def start(self, now, yaw, pitch):
        self.begun = now
        self._spawn(now, yaw, pitch)

    def _spawn(self, now, yaw, pitch):
        self.radius = self.rng.choice((0.7, 1.2))
        for _ in range(100):
            self.target = self.rng.uniform(-40, 40), self.rng.uniform(-8, 12)
            jump = angle_between(yaw, pitch, *self.target)
            if 10 <= jump <= 34:
                break
        self.bits = math.log2(jump / (2 * self.radius) + 1)
        self.spawned = now

    def click(self, now, yaw, pitch):
        if now < self.spawned:
            return
        counted = self.spawned - self.begun >= self.LEAD
        if angle_between(yaw, pitch, *self.target) > self.radius:
            self.misses += counted
            return
        if counted:
            self.hits += 1
            self.difficulty += self.bits
            self.times.append(now - self.spawned)
        self._spawn(now, yaw, pitch)

    def update(self, now, yaw, pitch):
        pass

    @property
    def valid(self) -> bool:
        return self.hits >= 3

    @property
    def accuracy(self) -> float:
        return self.hits / max(1, self.hits + self.misses)

    @property
    def score(self) -> float:
        return self.difficulty / sum(self.times) * self.accuracy

    @property
    def summary(self) -> str:
        return (f"{self.hits} dianas, {median(self.times) * 1000:.0f} ms por diana, "
                f"{self.accuracy:.0%} de acierto".replace("%", " %"))


class Track:
    """Una diana en movimiento. El puntaje es lo cerca que se mantiene la mira."""

    LEAD = 2.0
    radius = 1.6

    def __init__(self, seconds: float, rng: random.Random):
        self.seconds = seconds
        self.phases = [rng.uniform(0, 2 * math.pi) for _ in range(3)]
        self.time = self.near = self.inside = 0.0
        self.last = None

    def start(self, now, yaw, pitch):
        self.begun = now
        self.update(now, yaw, pitch)

    def update(self, now, yaw, pitch):
        t = now - self.begun
        a, b, c = self.phases
        self.target = (16 * math.sin(1.1 * t + a) + 7 * math.sin(2.3 * t + b),
                       2 + 3 * math.sin(1.7 * t + c))
        if t >= self.LEAD:
            if self.last is not None:
                step = now - self.last
                error = angle_between(yaw, pitch, *self.target) / self.radius
                self.time += step
                self.near += step / (1 + error * error)
                self.inside += step * (error <= 1)
            self.last = now

    def click(self, now, yaw, pitch):
        pass

    @property
    def share(self) -> float:
        return self.inside / self.time if self.time else 0.0

    @property
    def valid(self) -> bool:
        return self.share >= 0.05

    @property
    def score(self) -> float:
        return self.near / self.time

    @property
    def summary(self) -> str:
        return f"{self.share:.0%} del tiempo sobre la diana".replace("%", " %")


EXERCISES = {"flick": Flick, "track": Track}


@dataclass
class Step:
    kind: str
    seconds: float
    multiplier: float = 1.0
    block: int = 0            # 0 es el calentamiento


class Play:
    """Recorre una lista de ejercicios. Se puede dejar a medias y seguir."""

    def __init__(self, steps: list[Step], scale: float, title: str, seed=None):
        self.steps, self.scale, self.title = steps, scale, title
        self.rng = random.Random(seed)
        self.index = 0
        self.stage = "wait"               # wait | count | run | done
        self.exercise = None
        self.results: list[tuple[Step, float]] = []
        self.note = ""
        self.last_summary = ""
        self.mouse = None

    # ---- lo que muestra la ventana ----

    @property
    def step(self) -> Step:
        return self.steps[min(self.index, len(self.steps) - 1)]

    @property
    def target(self):
        """(guiñada, cabeceo, radio), o None si no hay diana."""
        return (*self.exercise.target, self.exercise.radius) if self.stage == "run" else None

    @property
    def tracking(self) -> bool:
        return self.step.kind == "track"

    def heading(self, now: float) -> str:
        if self.stage == "count":
            return f"{NAMES[self.step.kind]}: {math.ceil(self.until - now)}"
        if self.stage == "run":
            return f"{max(0, math.ceil(self.step.seconds - now + self.exercise.begun))} s"
        return self.title if len(self.steps) == 1 else self.place

    @property
    def place(self) -> str:
        return f"Bloque {self.step.block} de {BLOCKS}" if self.step.block else "Calentamiento"

    def hint(self) -> str:
        if self.stage == "count":
            return HOW[self.step.kind]
        if self.stage != "wait":
            return ""
        if self.note:
            return self.note
        rest = "Descansa si quieres. " if self.index else ""
        return rest + "Haz clic para empezar. Esc para salir."

    # ---- avance ----

    def attach(self, mouse) -> None:
        self.mouse = mouse
        self.suspend()

    def suspend(self) -> None:
        """Deja a medias el ejercicio en curso; se repetirá entero."""
        if self.stage != "done":
            self.stage, self.exercise = "wait", None
            self.mouse.reset(self.scale * self.step.multiplier)

    def _count(self, now: float) -> None:
        self.stage, self.note, self.until = "count", "", now + COUNTDOWN
        self.mouse.reset(self.scale * self.step.multiplier)

    def tick(self, now: float) -> None:
        mouse = self.mouse
        while mouse.clicks:
            when, yaw, pitch = mouse.clicks.popleft()
            if self.stage == "wait":
                self._count(now)
            elif self.stage == "run":
                self.exercise.click(when, yaw, pitch)
        if self.stage == "count" and now >= self.until:
            self.stage = "run"
            self.exercise = EXERCISES[self.step.kind](self.step.seconds, self.rng)
            self.exercise.start(now, mouse.yaw, mouse.pitch)
        elif self.stage == "run":
            self.exercise.update(now, mouse.yaw, mouse.pitch)
            if now - self.exercise.begun >= self.step.seconds:
                self._finish(now)

    def _finish(self, now: float) -> None:
        done, step = self.exercise, self.step
        if not done.valid:
            self.suspend()
            self.note = "Esa ronda no cuenta: casi no hubo aciertos. Haz clic para repetirla."
            return
        self.last_summary = done.summary
        self.results.append((step, done.score))
        self.index += 1
        if self.index == len(self.steps):
            self.stage = "done"
        elif self.step.block == step.block:
            self._count(now)
        else:
            self.suspend()


def sensitivity_test(scale: float, seed=None) -> Play:
    rng = random.Random(seed)
    steps = [Step("flick", 15), Step("track", 12)]
    order = [m for _ in range(PASSES) for m in rng.sample(MULTIPLIERS, len(MULTIPLIERS))]
    for block, multiplier in enumerate(order, 1):
        pair = [Step("flick", FLICK_SECONDS, multiplier, block),
                Step("track", TRACK_SECONDS, multiplier, block)]
        steps += pair if block % 2 else reversed(pair)
    return Play(steps, scale, "Prueba", rng.random())


def training(kind: str, scale: float, seed=None) -> Play:
    return Play([Step(kind, TRAIN_SECONDS)], scale, NAMES[kind], seed)


class TurnCheck:
    """Mide cuánto gira la cámara entre dos clics."""

    target = None
    tracking = False

    def __init__(self, scale: float):
        self.scale = scale
        self.stage = "wait"
        self.degrees = 0.0

    def attach(self, mouse) -> None:
        self.mouse = mouse
        mouse.reset(self.scale)

    def suspend(self) -> None:
        self.stage = "wait"

    def heading(self, now: float) -> str:
        return "Comprobar giro"

    def hint(self) -> str:
        if self.stage == "wait":
            return "Pon el ratón en la primera marca y haz clic. Esc para salir."
        return "Llévalo a la segunda marca, sin levantarlo, y haz clic."

    def tick(self, now: float) -> None:
        while self.mouse.clicks and self.stage != "done":
            _, yaw, _ = self.mouse.clicks.popleft()
            if self.stage == "wait":
                self.stage, self._from = "run", yaw
            elif abs(yaw - self._from) >= 45:       # un doble clic sin querer no cuenta
                self.stage, self.degrees = "done", abs(yaw - self._from)
