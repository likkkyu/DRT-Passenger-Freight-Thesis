"""Cached route evaluation with the strict insertion's deterministic loop order."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "experiments/hard4_lns_20261106"))
from route_engine import RouteEngine


def best_insertion(engine, routes, order, *, existing_only=False):
    best = None
    upper = len(routes) + (not existing_only and len(routes) < engine.k)
    for route_id in range(upper):
        old = routes[route_id] if route_id < len(routes) else ()
        for p in range(len(old)+1):
            first = old[:p] + (order,) + old[p:]
            for q in range(p+1, len(first)+1):
                candidate = first[:q] + (order+engine.n,) + first[q:]
                if engine.route(candidate) is None:
                    continue
                trial = routes.copy()
                if route_id == len(routes):
                    trial.append(candidate)
                else:
                    trial[route_id] = candidate
                cost = engine.cost(trial, strict=False)
                if cost is None:
                    continue
                score = cost["objective"]
                if best is None or score < best[0]:
                    best = (score, trial)
    return None if best is None else best[1]


def make_start(engine):
    routes = []
    windows = engine.s["time_windows"]
    for order in sorted(range(1, engine.n+1), key=lambda i: (windows[i-1][1], i)):
        trial = best_insertion(engine, routes, order)
        if trial is not None:
            routes = trial
    while any(len(r)//2 < 4 for r in routes):
        idx = min((i for i, r in enumerate(routes) if len(r)//2 < 4),
                  key=lambda i: (len(routes[i]), i))
        dropped = routes.pop(idx)
        for order in (node for node in dropped if node <= engine.n):
            trial = best_insertion(engine, routes, order, existing_only=True)
            if trial is not None:
                routes = trial
    if engine.cost(routes) is None:
        raise ValueError("Cached initial route plan is not hard-four feasible")
    return routes
