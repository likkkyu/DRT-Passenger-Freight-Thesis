"""Independent event-log audit for the dynamic routing prototype."""
from dynamic_travel import minutes as travel_minutes

from math import isfinite


TIME_TOL = 0.006 + 1e-7
EPS = 1e-7
EVENT_TIME_FIELDS = {
    "leg_start": ("arrival", "nominal_travel", "actual_travel", "traffic_multiplier"),
    "service": ("arrival", "start", "finish"),
    "return_leg_start": ("returned", "nominal_travel", "actual_travel",
                         "traffic_multiplier"),
}


def audit_dynamic_log(engine, releases, log, vehicle_count,
                      minimum_orders=4, turnaround=5.0,
                      answer_deadlines=None,
                      allow_realized_time_violations=False):
    sample = {key: value.tolist() if hasattr(value, "tolist") else value
              for key, value in engine.s.items()}
    n = engine.n
    opening = engine.c["OPERATION_START"]
    service_duration = 60 * engine.c["SERVICE_TIME"]
    answer_deadlines = answer_deadlines or releases
    if not all(map(isfinite, (opening, service_duration, turnaround,
                             engine.c["OPERATION_END"], engine.c["MAX_TRIP_TIME"]))) or any(
            not isfinite(release) or not isfinite(answer_deadlines[order])
            for order, release in releases.items()):
        raise ValueError("nonfinite temporal input to the event auditor")

    requests = {order: dict(status="unreleased", vehicle=None, trip=None,
                            pickup_finish=None)
                for order in releases}
    vehicles = {vehicle: dict(node=0, phase="depot", trip=None,
                              departure=None, expected_arrival=None,
                              target=None, passenger=0.0, cargo=0.0,
                              onboard={}, completed=set(), required=set(),
                              returned=None)
                for vehicle in range(vehicle_count)}
    last_time = -float("inf")
    expected_sequence = 0
    realized_violations = {
        "pickup_window": 0,
        "passenger_ride_time": 0,
        "return_horizon": 0,
    }

    def travel(source, target):
        minutes = travel_minutes(engine, source, target)
        if not isfinite(minutes):
            raise ValueError("nonfinite nominal travel time")
        return minutes

    for row in log:
        if row["sequence"] != expected_sequence:
            raise ValueError("event sequence gap")
        expected_sequence += 1
        when = row["time"]
        event = row["event"]
        if not isfinite(when):
            raise ValueError(f"nonfinite event time at {event}")
        for field in EVENT_TIME_FIELDS.get(event, ()):
            if field in row and not isfinite(row[field]):
                raise ValueError(f"nonfinite {event}.{field}")
        if when < last_time - EPS:
            raise ValueError("event time moved backward")
        last_time = when

        if event == "release":
            order = row["order"]
            request = requests[order]
            if request["status"] != "unreleased" or abs(when - releases[order]) > EPS:
                raise ValueError("release mismatch")
            request["status"] = "released"
        elif event == "accept":
            order, vehicle_id, trip = row["order"], row["vehicle"], row["trip"]
            request = requests[order]
            vehicle = vehicles[vehicle_id]
            if request["status"] != "released" or when < releases[order] - EPS:
                raise ValueError("acceptance before release or duplicate acceptance")
            if when > answer_deadlines[order] + EPS:
                raise ValueError("acceptance after the answer deadline")
            request.update(status="accepted", vehicle=vehicle_id, trip=trip)
            vehicle["required"].add(order)
        elif event == "reassign":
            order = row["order"]
            source_id, target_id = row["from_vehicle"], row["to_vehicle"]
            source, target = vehicles[source_id], vehicles[target_id]
            request = requests[order]
            if (request["status"] != "accepted"
                    or request["vehicle"] != source_id
                    or request["trip"] != row["from_trip"]
                    or source["trip"] != row["from_trip"]
                    or target["trip"] != row["to_trip"]
                    or order not in source["required"]
                    or order in source["onboard"]
                    or source_id == target_id):
                raise ValueError("invalid cross-vehicle reassignment")
            source["required"].remove(order)
            target["required"].add(order)
            request.update(vehicle=target_id, trip=row["to_trip"])
        elif event == "reject":
            order = row["order"]
            if requests[order]["status"] != "released":
                raise ValueError("invalid rejection transition")
            if when > answer_deadlines[order] + EPS:
                raise ValueError("rejection after the answer deadline")
            requests[order]["status"] = "rejected"
        elif event == "trip_start":
            vehicle = vehicles[row["vehicle"]]
            if vehicle["phase"] != "depot" or vehicle["trip"] is not None:
                raise ValueError("vehicle starts an overlapping trip")
            if (len(vehicle["required"]) < minimum_orders
                    or any(requests[order]["trip"] != row["trip"]
                           for order in vehicle["required"])):
                raise ValueError("invalid predeparture trip commitments")
            vehicle.update(phase="ready", trip=row["trip"], departure=when)
        elif event == "leg_start":
            vehicle = vehicles[row["vehicle"]]
            if (vehicle["phase"] != "ready" or vehicle["trip"] != row["trip"]
                    or vehicle["node"] != row["source"]):
                raise ValueError("invalid leg start")
            nominal = travel(row["source"], row["target"])
            actual = row.get("actual_travel", nominal)
            if nominal < 0 or actual < 0:
                raise ValueError("negative realized travel")
            if "actual_travel" in row:
                zero_arc = nominal <= EPS
                fields_invalid = (
                    abs(row["nominal_travel"] - nominal) > EPS
                    or (zero_arc and (abs(actual) > EPS
                                      or abs(row["traffic_multiplier"] - 1.0)
                                      > EPS))
                    or (not zero_arc and
                        (actual <= 0
                         or abs(row["traffic_multiplier"]
                                - actual / nominal) > EPS)))
                if fields_invalid:
                    raise ValueError("stochastic travel fields")
            expected = when + actual
            if abs(expected - row["arrival"]) > EPS:
                raise ValueError("travel certificate")
            vehicle.update(phase="committed", expected_arrival=expected,
                           target=row["target"])
        elif event == "service":
            vehicle = vehicles[row["vehicle"]]
            node = row["node"]
            if (vehicle["phase"] != "committed" or vehicle["target"] != node
                    or vehicle["trip"] != row["trip"]
                    or abs(vehicle["expected_arrival"] - row["arrival"]) > EPS):
                raise ValueError("service does not follow its locked leg")
            early, late = ((value - opening) * 60
                           for value in sample["time_windows"][node - 1])
            if not isfinite(early) or not isfinite(late):
                raise ValueError("nonfinite service time window")
            if (abs(row["start"] - max(row["arrival"], early)) > EPS
                    or abs(row["finish"] - row["start"] - service_duration) > EPS
                    or abs(when - row["finish"]) > EPS):
                raise ValueError("service timing")
            j = node - 1
            order = j % n + 1
            request = requests[order]
            passenger = sample["node_type"][j] == 1
            if node <= n:
                if (request["status"] != "accepted"
                        or request["vehicle"] != row["vehicle"]
                        or request["trip"] != row["trip"]):
                    raise ValueError("invalid pickup or pickup commitment")
                pickup_late = bool(
                    (passenger or engine.c["HARD_CARGO_PICKUP_TIMEWINDOW"])
                    and row["start"] > late + TIME_TOL)
                if pickup_late and not allow_realized_time_violations:
                    raise ValueError("invalid pickup or pickup commitment")
                realized_violations["pickup_window"] += int(pickup_late)
                request["status"] = "onboard"
                request["pickup_finish"] = row["finish"]
                vehicle["onboard"][order] = row["finish"]
            else:
                if (request["status"] != "onboard"
                        or request["vehicle"] != row["vehicle"]
                        or request["trip"] != row["trip"]
                        or order not in vehicle["onboard"]):
                    raise ValueError("delivery is not on the pickup vehicle")
                if passenger:
                    ride = row["start"] - request["pickup_finish"]
                    direct = travel_minutes(engine, order, node, direct=True)
                    limit = min(engine.c["PASSENGER_MAX_RIDE_TIME_MINUTES"],
                                direct + engine.c["PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"])
                    ride_late = ride > limit + TIME_TOL
                    if ride_late and not allow_realized_time_violations:
                        raise ValueError("passenger ride time")
                    realized_violations["passenger_ride_time"] += int(ride_late)
                request["status"] = "delivered"
                del vehicle["onboard"][order]
                vehicle["completed"].add(order)
            vehicle["passenger"] += sample["demand_passenger"][j]
            vehicle["cargo"] += sample["demand_cargo"][j]
            if not (-1e-4 <= vehicle["passenger"] <= 1 + 1e-4
                    and -1e-4 <= vehicle["cargo"] <= 1 + 1e-4
                    and len(vehicle["onboard"]) <= 6):
                raise ValueError("capacity or simultaneous orders")
            vehicle.update(node=node, phase="ready", expected_arrival=None,
                           target=None)
        elif event == "return_leg_start":
            vehicle = vehicles[row["vehicle"]]
            if (vehicle["phase"] != "ready" or vehicle["trip"] != row["trip"]
                    or vehicle["node"] != row["source"]
                    or vehicle["onboard"]):
                raise ValueError("invalid return start")
            nominal = travel(row["source"], 0)
            actual = row.get("actual_travel", nominal)
            if nominal < 0 or actual < 0:
                raise ValueError("negative realized return travel")
            if "actual_travel" in row:
                zero_arc = nominal <= EPS
                fields_invalid = (
                    abs(row["nominal_travel"] - nominal) > EPS
                    or (zero_arc and (abs(actual) > EPS
                                      or abs(row["traffic_multiplier"] - 1.0)
                                      > EPS))
                    or (not zero_arc and
                        (actual <= 0
                         or abs(row["traffic_multiplier"]
                                - actual / nominal) > EPS)))
                if fields_invalid:
                    raise ValueError("stochastic return fields")
            expected = when + actual
            if abs(expected - row["returned"]) > EPS:
                raise ValueError("return travel certificate")
            vehicle.update(phase="returning", returned=expected)
        elif event == "return":
            vehicle = vehicles[row["vehicle"]]
            if (vehicle["phase"] != "returning" or vehicle["trip"] != row["trip"]
                    or abs(vehicle["returned"] - when) > EPS
                    or len(vehicle["completed"]) < minimum_orders
                    or not vehicle["required"] <= vehicle["completed"]):
                raise ValueError("return, commitment, or trip minimum")
            closing = 60 * (engine.c["OPERATION_END"] - opening)
            return_late = bool(
                when > closing + TIME_TOL
                or when - vehicle["departure"]
                > 60 * engine.c["MAX_TRIP_TIME"] + TIME_TOL)
            if return_late and not allow_realized_time_violations:
                raise ValueError("closing or trip duration")
            realized_violations["return_horizon"] += int(return_late)
            vehicle["phase"] = "turnaround"
        elif event == "turnaround_complete":
            vehicle = vehicles[row["vehicle"]]
            if (vehicle["phase"] != "turnaround"
                    or abs(when - vehicle["returned"] - turnaround) > EPS):
                raise ValueError("turnaround certificate")
            vehicle.update(node=0, phase="depot", trip=None, departure=None,
                           passenger=0.0, cargo=0.0, onboard={}, completed=set(),
                           required=set(), returned=None)
        else:
            raise ValueError(f"unknown event {event}")

    if any(request["status"] not in {"delivered", "rejected"}
           for request in requests.values()):
        raise ValueError("nonterminal request")
    if any(vehicle["phase"] != "depot" for vehicle in vehicles.values()):
        raise ValueError("vehicle did not finish turnaround")
    delivered = sorted(order for order, request in requests.items()
                       if request["status"] == "delivered")
    rejected = sorted(order for order, request in requests.items()
                      if request["status"] == "rejected")
    result = dict(events=len(log), delivered=delivered, rejected=rejected,
                  vehicles=vehicle_count, passed=True)
    if allow_realized_time_violations:
        result["realized_time_violations"] = realized_violations
    return result
