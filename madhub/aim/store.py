"""Ajustes y resultados de «Puntería», en %APPDATA%\\MadHub\\aim.json."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

from ..store import data_dir
from .estimate import Estimate, Row, estimate
from .geometry import GAMES, cm_per_360, dpi_for, sens_for
from .play import Play

KEEP = 6                  # pruebas por juego que se tienen en cuenta


def _number(value, low, high, default):
    ok = isinstance(value, (int, float)) and not isinstance(value, bool) and low <= value <= high
    return value if ok else default


def _clean_session(raw) -> dict | None:
    try:
        runs = [[float(x), str(kind), float(score), float(t), int(block)]
                for x, kind, score, t, block in raw["runs"]]
        session = {"game": raw["game"], "date": str(raw["date"]), "cm": float(raw["cm"]), "runs": runs}
    except (KeyError, TypeError, ValueError):
        return None
    good = (session["game"] in GAMES and 0 < session["cm"] < 10000
            and {r[1] for r in runs} == {"flick", "track"}
            and all(0 < r[0] < 100 and 0 < r[2] < math.inf and 0 <= r[3] <= 1 for r in runs)
            and len({r[0] for r in runs}) > 2)
    return session if good else None


class AimStore:
    def __init__(self, path: Path | None = None):
        self.path = path or data_dir() / "aim.json"
        raw = self._read()
        self.game_id = raw.get("game") if raw.get("game") in GAMES else "fortnite"
        self.dpi = int(_number(raw.get("dpi"), 50, 100000, 800))
        games = raw.get("games") if isinstance(raw.get("games"), dict) else {}
        self.games = {}
        for key, game in GAMES.items():
            saved = games.get(key) if isinstance(games.get(key), dict) else {}
            self.games[key] = {"sens": _number(saved.get("sens"), 0.001, 200, game.default),
                               "factor": _number(saved.get("factor"), 0.4, 2.5, 1.0)}
        sessions = raw.get("sessions") if isinstance(raw.get("sessions"), list) else []
        self.sessions = [s for s in map(_clean_session, sessions) if s]
        best = raw.get("best") if isinstance(raw.get("best"), dict) else {}
        self.best = {k: _number(best.get(k), 0, 1e6, 0) for k in ("flick", "track")}

    def _read(self) -> dict:
        try:
            data = json.loads(self.path.read_text("utf-8"))
            return data if isinstance(data, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            try:                    # se aparta el archivo dañado en vez de sobrescribirlo
                self.path.replace(self.path.with_name(f"aim-dañado-{int(time.time())}.json"))
            except OSError:
                pass
            return {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {"version": 1, "game": self.game_id, "dpi": self.dpi, "games": self.games,
                "sessions": self.sessions, "best": self.best}
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
        temp.replace(self.path)

    # ---- ajuste actual ----

    @property
    def game(self):
        return GAMES[self.game_id]

    @property
    def sens(self) -> float:
        return self.games[self.game_id]["sens"]

    @sens.setter
    def sens(self, value: float) -> None:
        self.games[self.game_id]["sens"] = value

    @property
    def factor(self) -> float:
        """Corrección medida con «Comprobar giro»."""
        return self.games[self.game_id]["factor"]

    @factor.setter
    def factor(self, value: float) -> None:
        self.games[self.game_id]["factor"] = value

    @property
    def scale(self) -> float:
        """Grados que gira la cámara por cada cuenta del ratón."""
        return self.game.yaw * self.factor * self.sens

    def cm(self, dpi: float) -> float:
        return cm_per_360(dpi, self.scale)

    # ---- resultados ----

    def add_session(self, play: Play, cm: float) -> None:
        results = [(step, score) for step, score in play.results if step.block]
        last = max(1, len(results) - 1)
        self.sessions.append({
            "game": self.game_id, "date": time.strftime("%Y-%m-%d %H:%M"), "cm": round(cm, 3),
            "runs": [[step.multiplier, step.kind, round(score, 4), round(i / last, 3), step.block]
                     for i, (step, score) in enumerate(results)]})
        mine = [s for s in self.sessions if s["game"] == self.game_id]
        for old in mine[:-KEEP]:
            self.sessions.remove(old)

    def mine(self) -> list[dict]:
        return [s for s in self.sessions if s["game"] == self.game_id]

    def result(self) -> "Result | None":
        """Une las pruebas del juego. Todo se compara con la sensibilidad de la última."""
        mine = self.mine()
        if not mine:
            return None
        base = mine[-1]["cm"]
        rows = [Row(math.log(multiplier * base / s["cm"]), kind, math.log(score), t, (n, block), n)
                for n, s in enumerate(mine) for multiplier, kind, score, t, block in s["runs"]]
        weight = self.game.click_weight
        return Result(base, estimate(rows, {"flick": weight, "track": 1 - weight}), len(mine))

    def sens_for(self, cm: float, dpi: float) -> float:
        value = sens_for(cm, dpi, self.game.yaw * self.factor)
        return max(10 ** -self.game.decimals, round(value, self.game.decimals))

    def dpi_for(self, cm: float) -> float:
        return dpi_for(cm, self.scale)


class Result:
    def __init__(self, base_cm: float, found: Estimate, sessions: int):
        self.base_cm, self.found, self.sessions = base_cm, found, sessions

    @property
    def cm(self) -> float:
        """Recorrido por vuelta recomendado."""
        return self.at(self.found.x) if self.found.change else self.base_cm

    def at(self, x: float) -> float:
        return self.base_cm * math.exp(-x)
