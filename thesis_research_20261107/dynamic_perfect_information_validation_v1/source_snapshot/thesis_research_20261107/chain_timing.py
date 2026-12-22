"""Exact timing of one prescribed chain of already load-feasible depot trips."""

from dataclasses import dataclass

from scipy.optimize import linprog


@dataclass(frozen=True)
class Stop:
    travel: float
    earliest: float
    latest: float | None
    service: float


@dataclass(frozen=True)
class Trip:
    stops: tuple[Stop, ...]
    back: float
    departure_window: tuple[float, float]
    max_duration: float
    # Zero-based pickup and delivery stop indices. Limit is measured from
    # pickup service completion to delivery service start.
    rides: tuple[tuple[int, int, float], ...] = ()


def schedule_chain(trips: tuple[Trip, ...], turnaround: float, closing: float):
    """Return a timed chain, or None if infeasible. Time is in minutes.

    Waiting before service is allowed. The visit order, loads and completed
    requests are supplied by a separately audited route constructor.
    """
    if turnaround < 0 or any(not trip.stops for trip in trips):
        raise ValueError("Nonempty trips and nonnegative turnaround required")
    if not trips:
        return []
    bounds = []
    layout = []
    for trip in trips:
        departure = len(bounds)
        bounds.append(trip.departure_window)
        bounds.extend((stop.earliest, stop.latest) for stop in trip.stops)
        returned = len(bounds)
        bounds.append((None, closing))
        layout.append((departure, returned))
    lhs, rhs, eq, eq_rhs = [], [], [], []

    def constrain(first, second, maximum, rows=lhs, limits=rhs):
        row = [0.0] * len(bounds)
        row[first], row[second] = 1.0, -1.0
        rows.append(row)
        limits.append(maximum)

    for i, (trip, (departure, returned)) in enumerate(zip(trips, layout)):
        for j, stop in enumerate(trip.stops):
            previous_service = trip.stops[j - 1].service if j else 0
            constrain(departure + j, departure + j + 1, -stop.travel - previous_service)
        constrain(returned, returned - 1, trip.stops[-1].service + trip.back, eq, eq_rhs)
        constrain(returned, departure, trip.max_duration)
        for pickup, delivery, limit in trip.rides:
            if not 0 <= pickup < delivery < len(trip.stops):
                raise ValueError("Invalid pickup/delivery indices")
            constrain(departure + delivery + 1, departure + pickup + 1, limit + trip.stops[pickup].service)
        if i:
            constrain(layout[i - 1][1], departure, -turnaround)
    objective = [0.0] * len(bounds)
    objective[-1] = 1.0
    result = linprog(objective, A_ub=lhs, b_ub=rhs, A_eq=eq, b_eq=eq_rhs, bounds=bounds, method="highs")
    if result.status == 2:
        return None
    if not result.success:
        raise RuntimeError(result.message)
    schedule = [
        (float(result.x[start]), tuple(map(float, result.x[start + 1:end])), float(result.x[end]))
        for start, end in layout
    ]
    audit_chain(trips, schedule, turnaround, closing)
    return schedule


def audit_chain(trips, schedule, turnaround, closing, tolerance=1e-7):
    """Independently check the actual output times in physical order."""
    if len(schedule) != len(trips):
        raise ValueError("Missing scheduled trips")
    previous_return = None
    for trip, (departure, starts, returned) in zip(trips, schedule):
        low, high = trip.departure_window
        if not low - tolerance <= departure <= high + tolerance or len(starts) != len(trip.stops):
            raise ValueError("Departure or service count")
        if previous_return is not None and departure < previous_return + turnaround - tolerance:
            raise ValueError("Insufficient depot turnaround")
        ready = departure
        for stop, start in zip(trip.stops, starts):
            if start + tolerance < max(stop.earliest, ready + stop.travel):
                raise ValueError("Arrival or earliest service")
            if stop.latest is not None and start > stop.latest + tolerance:
                raise ValueError("Latest service")
            ready = start + stop.service
        for pickup, delivery, limit in trip.rides:
            if starts[delivery] - starts[pickup] - trip.stops[pickup].service > limit + tolerance:
                raise ValueError("Passenger ride limit")
        if abs(returned - ready - trip.back) > tolerance:
            raise ValueError("Return timing")
        if returned > min(closing, departure + trip.max_duration) + tolerance:
            raise ValueError("Closing or trip duration")
        previous_return = returned
