"""Directed OD travel in minutes. Keep the passenger contract independent of forecasts."""
from copy import copy
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class TravelMinutes:
    forecast: tuple
    direct: tuple

    @classmethod
    def build(cls, n, forecast, *, direct):
        size = 2 * n + 1
        def matrix(rows):
            out = tuple(tuple(float(x) for x in row) for row in rows)
            if len(out) != size or any(len(row) != size for row in out):
                raise ValueError("expected depot and 2n nodes")
            if any(not isfinite(x) or x < 0 for row in out for x in row):
                raise ValueError("travel times must be finite nonnegative minutes")
            return out
        return cls(matrix(forecast), matrix(direct))

    def bind(self, engine):
        """Return a shallow view. Do not mutate the archived engine or its physical data."""
        if len(self.forecast) != engine.n * 2 + 1:
            raise ValueError("travel and order dimensions differ")
        view = copy(engine)
        view.dynamic_times = self
        return view


def minutes(engine, source, target, *, direct=False):
    times = getattr(engine, 'dynamic_times', None)
    if times is None:  # Original constant-speed experiment
        return (60 / engine.c['VEHICLE_SPEED']) * engine.distance[source][target]
    return (times.direct if direct else times.forecast)[source][target]
