"""Fail-closed input boundary for the archived independent static auditors."""

import importlib.util
import math
from numbers import Integral, Real
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_euclidean = _load("legacy_euclidean_audit", "experiments/reject_ablation_20261029/route_audit.py")
_road = _load("legacy_road_audit", "experiments/shenzhen_real_road_20261112/road_audit.py")


def _plain(value):
    if hasattr(value, "detach"):
        return value.detach().cpu().tolist()
    if hasattr(value, "tolist"):
        return value.tolist()
    return value


def _number(value, label, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError(f"{label}: expected a finite real number")
    if minimum is not None and value < minimum:
        raise ValueError(f"{label}: below {minimum}")
    return value


def _integer(value, label, *, minimum=None):
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise ValueError(f"{label}: expected an integer")
    if minimum is not None and value < minimum:
        raise ValueError(f"{label}: below {minimum}")
    return int(value)


def _sequence(value, size, label):
    if not isinstance(value, (list, tuple)) or len(value) != size:
        raise ValueError(f"{label}: expected length {size}")
    return value


def validate_sample(sample, *, road=False):
    """Validate shapes, finite geometry and paired demands before replay."""
    s = {key: _plain(value) for key, value in sample.items()}
    loc = s.get("loc")
    if not isinstance(loc, (list, tuple)) or not loc or len(loc) % 2:
        raise ValueError("loc: expected nonempty even pickup/delivery count")
    n = len(loc) // 2
    if "n_orders" in s and _integer(s["n_orders"], "n_orders") != n:
        raise ValueError("n_orders: inconsistent with loc")
    for label, point in [("depot", s.get("depot")), *[(f"loc[{i}]", p) for i, p in enumerate(loc)]]:
        for axis, value in enumerate(_sequence(point, 2, label)):
            _number(value, f"{label}[{axis}]")
    fields = ("time_windows", "node_type", "demand_passenger", "demand_cargo")
    for key in fields:
        _sequence(s.get(key), 2 * n, key)
    for i, window in enumerate(s["time_windows"]):
        lo, hi = _sequence(window, 2, f"time_windows[{i}]")
        if _number(lo, "window start") > _number(hi, "window end"):
            raise ValueError(f"time_windows[{i}]: reversed")
    for i in range(n):
        t = _number(s["node_type"][i], f"node_type[{i}]")
        other = _number(s["node_type"][i+n], f"node_type[{i+n}]")
        if t not in (0, 1) or other != t:
            raise ValueError(f"order {i+1}: inconsistent type")
        for key, active in (("demand_passenger", t == 1), ("demand_cargo", t == 0)):
            p = _number(s[key][i], f"{key}[{i}]", minimum=0)
            d = _number(s[key][i+n], f"{key}[{i+n}]")
            if not math.isclose(p, -d, rel_tol=0, abs_tol=1e-7):
                raise ValueError(f"order {i+1}: unbalanced {key}")
            if (active and p <= 0) or (not active and p != 0):
                raise ValueError(f"order {i+1}: inconsistent {key}")
    if road:
        for key in ("road_distance_matrix_km", "road_travel_time_matrix_hours"):
            matrix = _sequence(s.get(key), 2*n+1, key)
            for i, row in enumerate(matrix):
                for value in _sequence(row, 2*n+1, f"{key}[{i}]"):
                    _number(value, key, minimum=0)
    return s, n


def _check_config(cfg, names, counts):
    for name in names:
        _number(cfg[name], name, minimum=0)
    for name, minimum in counts.items():
        _integer(cfg[name], name, minimum=minimum)


def audit(sample, actions, cfg):
    s, n = validate_sample(sample)
    _check_config(cfg, ("start", "end", "area", "speed", "trip", "service", "ride", "excess"),
                  {"min_dispatch": 1, "max_open": 1, "vehicles": 0})
    if cfg["end"] <= cfg["start"] or min(cfg["speed"], cfg["area"], cfg["trip"]) <= 0:
        raise ValueError("invalid operation interval, speed, area or duration")
    sequence = _plain(actions)
    if not isinstance(sequence, (list, tuple)):
        raise ValueError("actions: expected a sequence")
    checked = [_integer(node, f"actions[{i}]") for i, node in enumerate(sequence)]
    return _euclidean.audit(s, checked, cfg)


def audit_routes(sample, routes, config, vehicles=None):
    s, n = validate_sample(sample, road=True)
    _check_config(config, ("OPERATION_START", "OPERATION_END", "SERVICE_TIME", "MAX_TRIP_TIME",
                           "PASSENGER_MAX_RIDE_TIME_MINUTES", "PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"), {})
    if config["OPERATION_END"] <= config["OPERATION_START"] or config["MAX_TRIP_TIME"] <= 0:
        raise ValueError("invalid operation interval or duration")
    if vehicles is not None:
        _integer(vehicles, "vehicles", minimum=0)
    if not isinstance(routes, (list, tuple)):
        raise ValueError("routes: expected a sequence")
    checked = []
    for i, route in enumerate(routes):
        if not isinstance(route, (list, tuple)):
            raise ValueError(f"routes[{i}]: expected a sequence")
        nodes = [_integer(node, f"routes[{i}] node") for node in route]
        if any(not 1 <= node <= 2*n for node in nodes):
            raise ValueError(f"routes[{i}]: node outside service range")
        checked.append(nodes)
    result = _road.audit_routes(s, checked, config, vehicles)
    # The archived road auditor interprets zero as the default cap.
    if vehicles == 0 and any(checked):
        result["valid"] = False
        result["violations"].append({"kind": "vehicle_limit", "observed": len([r for r in checked if r]), "limit": 0})
    return result
