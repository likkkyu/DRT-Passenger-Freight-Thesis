"""Discrete-event prototype for finite-fleet rolling-route controls.

This is a deliberately small policy harness.  It executes named vehicles,
records an event log, and supports three dynamic controls:

* ``locked``: an active trip cannot accept a newly released order;
* ``insertion``: a new pickup-delivery pair may be inserted after the operation
  that the vehicle is currently committed to, without reordering old nodes.
* ``resequence``: compare preserving insertion with relocating at most one old
  unpicked pair whenever a request is considered; repeated epochs give a
  bounded D2 search.
* ``onboard_resequence``: run D2 first and, only when it has no candidate,
  relocate one future delivery of an already onboard order on the same vehicle
  while inserting the new pair (D2-O).
* ``vehicle_onboard_resequence``: apply D2-O separately to each vehicle whose
  own D2 set is empty, then rank all vehicle-level candidates globally (D2-OV).
* ``reassign``: use D2 during the response window; only at the request's answer
  deadline, if D2 still fails, move at most one accepted but unpicked order
  between two active trips and place the new order (deadline-escalated D3).

The independent log auditor lives in ``audit_dynamic_events.py``.
"""
from dynamic_travel import minutes as travel_minutes

from dataclasses import dataclass, field
import heapq
import math
from numbers import Integral
import time

from dynamic_suffix import (InfeasibleSuffix, OnboardOrder, SuffixPlan, VehicleState,
                            cross_vehicle_reassign_options,
                            depot_available_time, insertion_options,
                            relocate_existing_pair_options,
                            relocate_one_onboard_delivery_options,
                            relocate_one_pair_options)
from dynamic_suffix import replay_suffix
from stochastic_travel import LognormalTravelField
from stochastic_scenario_guard import ConditionalScenarioGuard


EPS = 1e-7
ADMISSION_HOLD_FRACTIONS = {
    "immediate": 0.0,
    "batch_first": 0.0,
    "hold_25": 0.25,
    "hold_50": 0.50,
    "hold_75": 0.75,
    "deadline_hold": 1.0,
    "critical_survival": None,
}


@dataclass
class RequestRuntime:
    order: int
    release: float
    status: str = "unreleased"
    vehicle_id: int | None = None
    trip_id: int | None = None
    pickup_finish: float | None = None


@dataclass
class VehicleRuntime:
    vehicle_id: int
    phase: str = "depot"
    node: int = 0
    passenger_load: float = 0.0
    cargo_load: float = 0.0
    onboard: dict[int, float] = field(default_factory=dict)
    completed: set[int] = field(default_factory=set)
    required: set[int] = field(default_factory=set)
    remaining: list[int] = field(default_factory=list)
    alternatives: list[tuple[int, ...]] = field(default_factory=list)
    trip_id: int | None = None
    trip_departure: float | None = None
    locked_node: int | None = None
    locked_arrival: float | None = None
    locked_start: float | None = None
    locked_finish: float | None = None
    departure_generation: int = 0
    waiting_until: float | None = None
    wait_started: float | None = None
    intentional_wait: float = 0.0
    traversal_index: int = 0


class DynamicSimulator:
    keep_searching = None

    def __init__(self, engine, releases, initial_routes, policy,
                 minimum_orders=4, turnaround=5.0, answer_deadlines=None,
                 admission="immediate", slack_reserve=None,
                 plan_pool_size=1, reassign_timing="deadline",
                 scheduling="earliest", commitment_diagnostics=False,
                 commitment_guard=False, commitment_tolerance=0.006,
                 commitment_budget=0.0, traffic_field=None,
                 scenario_guard=None, wait_for_initial_pickup=False,
                 initial_times=None):
        if policy not in {"locked", "insertion", "resequence",
                          "onboard_resequence",
                          "vehicle_onboard_resequence", "reassign"}:
            raise ValueError(
                "policy must be locked, insertion, resequence, "
                "onboard_resequence, vehicle_onboard_resequence, "
                "or reassign")
        if (not isinstance(minimum_orders, Integral) or minimum_orders < 1
                or not math.isfinite(turnaround) or turnaround < 0):
            raise ValueError("invalid minimum or turnaround")
        if admission not in ADMISSION_HOLD_FRACTIONS:
            raise ValueError(f"unknown admission strategy: {admission}")
        if slack_reserve is not None and (
                not math.isfinite(slack_reserve) or slack_reserve < 0):
            raise ValueError("slack reserve must be nonnegative")
        if plan_pool_size < 1:
            raise ValueError("plan pool size must be positive")
        if reassign_timing not in {"immediate", "deadline"}:
            raise ValueError("reassign timing must be immediate or deadline")
        if scheduling not in {"earliest", "mdw"}:
            raise ValueError("scheduling must be earliest or mdw")
        if commitment_guard and policy != "resequence":
            raise ValueError("the first-promise guard is defined only for resequence")
        if not math.isfinite(commitment_tolerance) or commitment_tolerance < 0:
            raise ValueError("commitment tolerance must be nonnegative")
        if math.isnan(commitment_budget) or commitment_budget < 0:
            raise ValueError("commitment budget must be nonnegative")
        if traffic_field is not None and not isinstance(
                traffic_field, LognormalTravelField):
            raise TypeError("traffic_field must be a LognormalTravelField")
        if scenario_guard is not None and not isinstance(
                scenario_guard, ConditionalScenarioGuard):
            raise TypeError("scenario_guard must be a ConditionalScenarioGuard")
        if (scenario_guard is not None
                and (not commitment_guard or policy != "resequence"
                     or traffic_field is None or not traffic_field.enabled)):
            raise ValueError(
                "scenario guard requires stochastic guarded resequence")
        self.engine = engine
        self.sample = {key: value.tolist() if hasattr(value, "tolist") else value
                       for key, value in engine.s.items()}
        self.policy = policy
        self.admission = admission
        self.slack_reserve = slack_reserve
        self.plan_pool_size = plan_pool_size
        self.reassign_timing = reassign_timing
        self.scheduling = scheduling
        self.commitment_diagnostics = bool(commitment_diagnostics)
        self.commitment_guard = bool(commitment_guard)
        self.commitment_tolerance = float(commitment_tolerance)
        self.commitment_budget = float(commitment_budget)
        self.traffic_field = traffic_field
        self.scenario_guard = scenario_guard
        self.stochastic_execution = bool(
            traffic_field is not None and traffic_field.enabled)
        self.stochastic_stats = {
            "travel_draws": 0,
            "realized_commitment_violations": 0,
            "guard_exhaustions": 0,
            "guard_primary_only": 0,
        }
        self.scenario_guard_stats = {
            "active_decisions": 0,
            "active_candidates_checked": 0,
            "active_candidates_passed": 0,
            "active_timeouts": 0,
            "background_decisions": 0,
            "background_candidates_checked": 0,
            "background_candidates_passed": 0,
            "background_timeouts": 0,
            "minimum_empirical_rate": 1.0,
            "maximum_screen_seconds": 0.0,
        }
        self.scenario_decision_sequence = 0
        self.minimum_orders = minimum_orders
        self.turnaround = turnaround
        answer_deadlines = answer_deadlines or {}
        self.answer_deadlines = {
            order: float(answer_deadlines.get(order, release))
            for order, release in releases.items()
        }
        self.requests = {order: RequestRuntime(order, float(release))
                         for order, release in releases.items()}
        if any(not math.isfinite(request.release)
               or not math.isfinite(self.answer_deadlines[order])
               for order, request in self.requests.items()):
            raise ValueError("release times and answer deadlines must be finite")
        if any(self.answer_deadlines[order] < request.release - EPS
               for order, request in self.requests.items()):
            raise ValueError("answer deadline precedes release")
        self.vehicles = {vehicle_id: VehicleRuntime(vehicle_id)
                         for vehicle_id in range(len(initial_routes))}
        self.queue = []
        self.counter = 0
        self.log = []
        self.decision_timings = []
        self.cross_reassign_timings = []
        self.onboard_relocation_timings = []
        self.commitment_decisions = []
        self.commitment_trace = []
        self.service_promises = {}
        self.commitment_guard_stats = {
            "candidates_checked": 0,
            "candidates_filtered": 0,
            "pickup_violations": 0,
            "delivery_violations": 0,
            "onboard_delivery_violations": 0,
            "active_candidates_filtered": 0,
            "postpromise_pool_filtered": 0,
            "background_pool_filtered": 0,
        }
        self.sequence = 0
        self.next_trip_id = len(initial_routes)

        # Certify imported bookings on their original clock. All online decisions
        # and execution use self.engine, including the very first road leg.
        initial_engine = engine if initial_times is None else initial_times.bind(engine)
        if initial_times is not None and not wait_for_initial_pickup:
            raise ValueError("an imported timetable requires reserved departures")
        assigned = set()
        initial_certificates = {}
        for vehicle_id, route in enumerate(initial_routes):
            if not route:
                continue
            if any(not isinstance(node, Integral) or not 1 <= node <= 2 * engine.n
                   for node in route):
                raise ValueError("invalid node in initial route")
            route = tuple(int(node) for node in route)
            orders = {(node - 1) % engine.n + 1 for node in route}
            if len(route) < 2 * minimum_orders or len(orders) < minimum_orders:
                raise ValueError("initial trip does not meet its minimum")
            if assigned & orders or any(order not in self.requests for order in orders):
                raise ValueError("duplicate or unknown initial order")
            if any(self.requests[order].release > EPS for order in orders):
                raise ValueError("initial trip contains an unreleased order")
            assigned |= orders
            departure = 0.0
            if wait_for_initial_pickup:
                if scheduling != "earliest":
                    raise ValueError("preplanned first departure requires earliest execution")
                departure = max(0.0, self._window(route[0])[0] - travel_minutes(initial_engine, 0, route[0]))
            vehicle = VehicleRuntime(vehicle_id, phase="ready", trip_id=vehicle_id,
                                     trip_departure=departure, required=orders,
                                     remaining=list(route))
            initial_certificates[vehicle_id] = replay_suffix(
                initial_engine, self._current_state(vehicle, departure),
                SuffixPlan(None, None, route), self.minimum_orders)
            self.vehicles[vehicle_id] = vehicle

        for order, request in sorted(self.requests.items()):
            if request.release <= EPS:
                request.status = "released"
                self._record(0.0, "release", order=order)
            else:
                self._schedule(request.release, "release", order=order)
            self._schedule(self.answer_deadlines[order], "deadline", order=order)
            gate = self._admission_gate(order)
            if (gate is not None
                    and request.release + EPS < gate
                    < self.answer_deadlines[order] - EPS):
                self._schedule(gate, "review", order=order)
        for vehicle_id, vehicle in self.vehicles.items():
            if not vehicle.required:
                continue
            for order in sorted(vehicle.required):
                request = self.requests[order]
                request.status = "accepted"
                request.vehicle_id = vehicle_id
                request.trip_id = vehicle.trip_id
                self._record(0.0, "accept", order=order, vehicle=vehicle_id,
                             trip=vehicle.trip_id, initial=True)
            if self.commitment_diagnostics or self.commitment_guard:
                self._diagnostic_accept(
                    0.0, vehicle, initial_certificates[vehicle_id],
                    sorted(vehicle.required),
                    source="initial_route")
            if wait_for_initial_pickup:
                vehicle.phase = "reserved_at_depot"
                if vehicle.trip_departure > EPS:
                    self._schedule(vehicle.trip_departure, "initial_departure", vehicle=vehicle_id)
            else:
                self._record(0.0, "trip_start", vehicle=vehicle_id, trip=vehicle.trip_id)
        self._decision_epoch(0.0)
        self._dispatch_ready(0.0)

    def _record(self, when, kind, **fields):
        row = dict(sequence=self.sequence, time=float(when), event=kind, **fields)
        self.sequence += 1
        self.log.append(row)

    def _schedule(self, when, kind, **fields):
        heapq.heappush(self.queue, (float(when), self.counter, kind, fields))
        self.counter += 1

    def _travel_minutes(self, source, target):
        return travel_minutes(self.engine, source, target)

    def _execution_travel(self, vehicle, source, target, departure):
        nominal = self._travel_minutes(source, target)
        if not self.stochastic_execution:
            return nominal, None
        draw = self.traffic_field.draw(
            nominal, departure, source, target, vehicle.vehicle_id,
            vehicle.trip_id, vehicle.traversal_index)
        vehicle.traversal_index += 1
        self.stochastic_stats["travel_draws"] += 1
        scenario_guard = getattr(self, "scenario_guard", None)
        if scenario_guard is not None:
            scenario_guard.observe(draw.block, draw.multiplier)
        return draw.actual, draw

    def _screen_active_scenarios(self, now, order, candidates):
        scenario_guard = getattr(self, "scenario_guard", None)
        if scenario_guard is None or not candidates:
            return candidates
        config = scenario_guard.config
        decision = self.scenario_decision_sequence
        self.scenario_decision_sequence += 1
        stats = self.scenario_guard_stats
        stats["active_decisions"] += 1
        started = time.perf_counter()
        passed = []
        for candidate in candidates[:config.maximum_active_candidates]:
            if time.perf_counter() - started > config.time_limit_seconds:
                stats["active_timeouts"] += 1
                break
            vehicle = self.vehicles[candidate[2]]
            state = self._current_state(vehicle, now)
            projection = self._certificate_projection(candidate[4])
            statuses = {item: request.status
                        for item, request in self.requests.items()}
            report = scenario_guard.evaluate(
                self.engine, self.sample, state, candidate[4].nodes,
                projection, self.service_promises, statuses, order,
                self.commitment_budget, self.commitment_tolerance, decision)
            stats["active_candidates_checked"] += 1
            if time.perf_counter() - started > config.time_limit_seconds:
                stats["active_timeouts"] += 1
                break
            stats["minimum_empirical_rate"] = min(
                stats["minimum_empirical_rate"], report["minimum_rate"])
            if report["passed"]:
                passed.append(candidate)
                stats["active_candidates_passed"] += 1
                if len(passed) >= self.plan_pool_size:
                    break
        elapsed = time.perf_counter() - started
        stats["maximum_screen_seconds"] = max(
            stats["maximum_screen_seconds"], elapsed)
        return passed

    def _screen_background_scenarios(self, now, vehicle, state, ranked):
        scenario_guard = getattr(self, "scenario_guard", None)
        if scenario_guard is None or not ranked:
            return ranked
        config = scenario_guard.config
        decision = self.scenario_decision_sequence
        self.scenario_decision_sequence += 1
        stats = self.scenario_guard_stats
        stats["background_decisions"] += 1
        started = time.perf_counter()
        passed = []
        statuses = {item: request.status
                    for item, request in self.requests.items()}
        for candidate in ranked[:config.maximum_background_candidates]:
            if time.perf_counter() - started > config.time_limit_seconds:
                stats["background_timeouts"] += 1
                break
            certificate = candidate[3]
            projection = self._certificate_projection(certificate)
            report = scenario_guard.evaluate(
                self.engine, self.sample, state, certificate.nodes,
                projection, self.service_promises, statuses, None,
                self.commitment_budget, self.commitment_tolerance, decision)
            stats["background_candidates_checked"] += 1
            if time.perf_counter() - started > config.time_limit_seconds:
                stats["background_timeouts"] += 1
                break
            stats["minimum_empirical_rate"] = min(
                stats["minimum_empirical_rate"], report["minimum_rate"])
            if report["passed"]:
                passed.append(candidate)
                stats["background_candidates_passed"] += 1
        elapsed = time.perf_counter() - started
        stats["maximum_screen_seconds"] = max(
            stats["maximum_screen_seconds"], elapsed)
        return passed

    def _window(self, node):
        opening = self.engine.c["OPERATION_START"]
        return tuple((value - opening) * 60 for value in self.sample["time_windows"][node - 1])

    def _certificate_projection(self, certificate):
        """Return per-order pickup-start and delivery-arrival predictions."""
        projection = {}
        n = self.engine.n
        for node, arrival, start in zip(
                certificate.nodes, certificate.arrivals, certificate.starts):
            order = (node - 1) % n + 1
            item = projection.setdefault(
                order, {"pickup_start": None, "delivery_arrival": None})
            if node <= n:
                item["pickup_start"] = float(start)
            else:
                item["delivery_arrival"] = float(arrival)
        return projection

    def _diagnostic_accept(self, now, vehicle, certificate, new_orders, source):
        if not (self.commitment_diagnostics or self.commitment_guard):
            return
        projection = self._certificate_projection(certificate)
        created = {}
        for order in new_orders:
            predicted = projection.get(order)
            if predicted is None or predicted["delivery_arrival"] is None:
                raise RuntimeError("accepted order lacks a delivery prediction")
            if order in self.service_promises:
                raise RuntimeError("duplicate first service promise")
            promise = {
                "accept_time": float(now),
                "vehicle": int(vehicle.vehicle_id),
                "trip": int(vehicle.trip_id),
                "pickup_start": predicted["pickup_start"],
                "delivery_arrival": predicted["delivery_arrival"],
            }
            self.service_promises[order] = promise
            created[str(order)] = promise
        if self.commitment_diagnostics:
            self.commitment_trace.append({
                "time": float(now), "event": "promise_created", "source": source,
                "vehicle": int(vehicle.vehicle_id), "trip": int(vehicle.trip_id),
                "route": list(certificate.nodes), "new_orders": list(new_orders),
                "promises": created,
            })

    def _commitment_violations(self, vehicle, certificate):
        """Return first-promise violations for one certified vehicle suffix."""
        if not self.commitment_guard:
            return []
        projection = self._certificate_projection(certificate)
        locked_metric = None
        locked_order = None
        if vehicle.phase == "committed" and vehicle.locked_node is not None:
            node = vehicle.locked_node
            order = (node - 1) % self.engine.n + 1
            locked_order = order
            item = projection.setdefault(
                order, {"pickup_start": None, "delivery_arrival": None})
            if node <= self.engine.n:
                item["pickup_start"] = float(vehicle.locked_start)
                locked_metric = "pickup_start"
            else:
                item["delivery_arrival"] = float(vehicle.locked_arrival)
                locked_metric = "delivery_arrival"
        violations = []
        limit = self.commitment_budget + self.commitment_tolerance + EPS
        for order in sorted(vehicle.required):
            promise = self.service_promises.get(order)
            if promise is None:
                continue
            request = self.requests[order]
            predicted = projection.get(order, {})
            if request.status == "accepted":
                pickup = predicted.get("pickup_start")
                if pickup is None:
                    raise RuntimeError("guarded accepted order lacks pickup prediction")
                if (pickup > promise["pickup_start"] + limit
                        and not (getattr(self, "stochastic_execution", False)
                                 and order == locked_order
                                 and locked_metric == "pickup_start")):
                    violations.append({
                        "order": order, "metric": "pickup_start",
                        "promised": promise["pickup_start"],
                        "predicted": float(pickup),
                        "onboard": False,
                    })
            if request.status in {"accepted", "onboard"}:
                delivery = predicted.get("delivery_arrival")
                if delivery is None:
                    raise RuntimeError("guarded order lacks delivery prediction")
                if (delivery > promise["delivery_arrival"] + limit
                        and not (getattr(self, "stochastic_execution", False)
                                 and order == locked_order
                                 and locked_metric == "delivery_arrival")):
                    violations.append({
                        "order": order, "metric": "delivery_arrival",
                        "promised": promise["delivery_arrival"],
                        "predicted": float(delivery),
                        "onboard": request.status == "onboard",
                    })
        return violations

    def _guard_candidate(self, now, vehicle, certificate, source, route):
        """Apply the runtime guard and record aggregate filtering diagnostics."""
        if not self.commitment_guard:
            return True
        stats = self.commitment_guard_stats
        stats["candidates_checked"] += 1
        violations = self._commitment_violations(vehicle, certificate)
        if not violations:
            return True
        stats["candidates_filtered"] += 1
        stats[f"{source}_filtered"] += 1
        stats["pickup_violations"] += sum(
            item["metric"] == "pickup_start" for item in violations)
        stats["delivery_violations"] += sum(
            item["metric"] == "delivery_arrival" for item in violations)
        stats["onboard_delivery_violations"] += sum(
            item["metric"] == "delivery_arrival" and item["onboard"]
            for item in violations)
        if self.commitment_diagnostics:
            self.commitment_trace.append({
                "time": float(now), "event": "guard_filter", "source": source,
                "vehicle": int(vehicle.vehicle_id),
                "trip": int(vehicle.trip_id), "route": list(route),
                "violations": violations,
            })
        return False

    def _diagnostic_plan_update(self, now, vehicle, before_route,
                                before_certificate, after_route,
                                after_certificate, source):
        if not self.commitment_diagnostics or tuple(before_route) == tuple(after_route):
            return
        before = self._certificate_projection(before_certificate)
        after = self._certificate_projection(after_certificate)
        changes = {}
        for order in sorted(vehicle.required):
            if order not in self.service_promises:
                continue
            old = before.get(order, {})
            new = after.get(order, {})
            changes[str(order)] = {
                "pickup_before": old.get("pickup_start"),
                "pickup_after": new.get("pickup_start"),
                "delivery_before": old.get("delivery_arrival"),
                "delivery_after": new.get("delivery_arrival"),
                "pickup_change": (
                    None if old.get("pickup_start") is None
                    or new.get("pickup_start") is None
                    else new["pickup_start"] - old["pickup_start"]),
                "delivery_change": (
                    None if old.get("delivery_arrival") is None
                    or new.get("delivery_arrival") is None
                    else new["delivery_arrival"] - old["delivery_arrival"]),
            }
        self.commitment_trace.append({
            "time": float(now), "event": "plan_update", "source": source,
            "vehicle": int(vehicle.vehicle_id), "trip": int(vehicle.trip_id),
            "before_route": list(before_route), "after_route": list(after_route),
            "changes": changes,
        })

    def _diagnostic_service(self, when, fields):
        if not (self.commitment_diagnostics or self.commitment_guard):
            return
        node = int(fields["node"])
        order = (node - 1) % self.engine.n + 1
        promise = self.service_promises.get(order)
        if promise is None:
            raise RuntimeError("service lacks a first service promise")
        if node <= self.engine.n:
            promised = promise["pickup_start"]
            actual = float(fields["start"])
            metric = "pickup_start"
        else:
            promised = promise["delivery_arrival"]
            actual = float(fields["arrival"])
            metric = "delivery_arrival"
        over_budget = bool(
            self.commitment_guard
            and actual > promised + self.commitment_budget
            + self.commitment_tolerance + EPS)
        if over_budget:
            if not getattr(self, "stochastic_execution", False):
                raise RuntimeError(
                    f"first-promise guard violated at service for order {order}")
            self.stochastic_stats["realized_commitment_violations"] += 1
        if self.commitment_diagnostics:
            item = {
                "time": float(when), "event": "service_realized",
                "vehicle": int(fields["vehicle"]), "trip": int(fields["trip"]),
                "order": order, "node": node, "metric": metric,
                "promised": promised, "actual": actual,
                "change_from_first_promise": actual - promised,
            }
            if getattr(self, "stochastic_execution", False):
                planned = float(fields[
                    "planned_start" if node <= self.engine.n
                    else "planned_arrival"])
                item.update(
                    planned_at_departure=planned,
                    planned_shift_from_first=planned - promised,
                    traffic_residual=actual - planned,
                    decomposition_error=(actual - promised)
                    - (planned - promised) - (actual - planned),
                    over_budget=over_budget)
            self.commitment_trace.append(item)

    def _dispatch_ready(self, now):
        service = 60 * self.engine.c["SERVICE_TIME"]
        for vehicle in self.vehicles.values():
            if vehicle.phase == "reserved_at_depot" and now + EPS >= vehicle.trip_departure:
                vehicle.trip_departure = now
                self._record(now, "trip_start", vehicle=vehicle.vehicle_id, trip=vehicle.trip_id)
                vehicle.phase = "ready"
            if vehicle.phase not in {"ready", "waiting"}:
                continue
            if vehicle.remaining:
                node = vehicle.remaining[0]
                nominal_travel = self._travel_minutes(vehicle.node, node)
                early, _ = self._window(node)
                desired_departure = max(now, early - nominal_travel)
                if (self.scheduling == "mdw"
                        and desired_departure > now + EPS):
                    if vehicle.phase != "waiting":
                        vehicle.phase = "waiting"
                        vehicle.wait_started = now
                    if (vehicle.waiting_until is None
                            or abs(vehicle.waiting_until
                                   - desired_departure) > EPS):
                        vehicle.departure_generation += 1
                        vehicle.waiting_until = desired_departure
                        self._schedule(
                            desired_departure, "depart_ready",
                            vehicle=vehicle.vehicle_id,
                            generation=vehicle.departure_generation)
                    continue
                if vehicle.phase == "waiting":
                    vehicle.intentional_wait += now - vehicle.wait_started
                    vehicle.wait_started = vehicle.waiting_until = None
                    vehicle.departure_generation += 1
                    vehicle.phase = "ready"
                node = vehicle.remaining.pop(0)
                surviving = []
                for alternative in vehicle.alternatives:
                    if alternative and alternative[0] == node:
                        suffix = alternative[1:]
                        if suffix != tuple(vehicle.remaining):
                            surviving.append(suffix)
                vehicle.alternatives = list(dict.fromkeys(surviving))[
                    :max(0, self.plan_pool_size - 1)]
                source = vehicle.node
                travel, draw = self._execution_travel(
                    vehicle, source, node, now)
                planned_arrival = now + nominal_travel
                planned_start = max(planned_arrival, early)
                arrival = now + travel
                start = max(arrival, early)
                finish = start + service
                vehicle.phase = "committed"
                vehicle.locked_node = node
                vehicle.locked_arrival = arrival
                vehicle.locked_start = start
                vehicle.locked_finish = finish
                leg_fields = dict(
                    vehicle=vehicle.vehicle_id, trip=vehicle.trip_id,
                    source=source, target=node, arrival=arrival)
                if draw is not None:
                    leg_fields.update(
                        nominal_travel=draw.nominal,
                        actual_travel=draw.actual,
                        traffic_multiplier=draw.multiplier,
                        traffic_block=draw.block,
                        traffic_traversal=vehicle.traversal_index - 1)
                self._record(now, "leg_start", **leg_fields)
                self._schedule(finish, "service_finish", vehicle=vehicle.vehicle_id,
                               trip=vehicle.trip_id, node=node, arrival=arrival,
                               start=start, finish=finish,
                               planned_arrival=planned_arrival,
                               planned_start=planned_start)
            else:
                if (vehicle.onboard or vehicle.completed != vehicle.required
                        or len(vehicle.completed) < self.minimum_orders):
                    raise RuntimeError("cannot return with an incomplete trip ledger")
                source = vehicle.node
                travel, draw = self._execution_travel(
                    vehicle, source, 0, now)
                returned = now + travel
                vehicle.phase = "returning"
                return_fields = dict(
                    vehicle=vehicle.vehicle_id, trip=vehicle.trip_id,
                    source=source, returned=returned)
                if draw is not None:
                    return_fields.update(
                        nominal_travel=draw.nominal,
                        actual_travel=draw.actual,
                        traffic_multiplier=draw.multiplier,
                        traffic_block=draw.block,
                        traffic_traversal=vehicle.traversal_index - 1)
                self._record(now, "return_leg_start", **return_fields)
                self._schedule(returned, "return", vehicle=vehicle.vehicle_id,
                               trip=vehicle.trip_id)

    def _apply_node(self, vehicle, node, finish):
        n = self.engine.n
        j = node - 1
        order = j % n + 1
        request = self.requests[order]
        if node <= n:
            if request.status != "accepted":
                raise RuntimeError("pickup without acceptance")
            request.status = "onboard"
            request.pickup_finish = finish
            vehicle.onboard[order] = finish
        else:
            if request.status != "onboard" or order not in vehicle.onboard:
                raise RuntimeError("delivery without this vehicle's pickup")
            request.status = "delivered"
            del vehicle.onboard[order]
            vehicle.completed.add(order)
        vehicle.passenger_load += self.sample["demand_passenger"][j]
        vehicle.cargo_load += self.sample["demand_cargo"][j]
        vehicle.node = node

    def _project_committed(self, vehicle):
        """Return the state immediately after the already-fixed operation."""
        passenger_load = vehicle.passenger_load
        cargo_load = vehicle.cargo_load
        onboard = dict(vehicle.onboard)
        completed = set(vehicle.completed)
        node = vehicle.locked_node
        n = self.engine.n
        j = node - 1
        order = j % n + 1
        if node <= n:
            onboard[order] = vehicle.locked_finish
        else:
            if order not in onboard:
                raise RuntimeError("committed delivery lacks its pickup")
            del onboard[order]
            completed.add(order)
        passenger_load += self.sample["demand_passenger"][j]
        cargo_load += self.sample["demand_cargo"][j]
        return VehicleState(
            vehicle_id=vehicle.vehicle_id, node=node,
            ready_time=vehicle.locked_finish,
            trip_departure=vehicle.trip_departure,
            passenger_load=passenger_load, cargo_load=cargo_load,
            onboard=tuple(OnboardOrder(order_id, pickup_finish)
                          for order_id, pickup_finish in sorted(onboard.items())),
            completed=tuple(sorted(completed)),
            required=tuple(sorted(vehicle.required)))

    def _current_state(self, vehicle, now):
        if vehicle.phase == "committed":
            return self._project_committed(vehicle)
        if vehicle.phase not in {"ready", "waiting"}:
            return None
        return VehicleState(
            vehicle_id=vehicle.vehicle_id, node=vehicle.node,
            ready_time=now, trip_departure=vehicle.trip_departure,
            passenger_load=vehicle.passenger_load,
            cargo_load=vehicle.cargo_load,
            onboard=tuple(OnboardOrder(order, pickup_finish)
                          for order, pickup_finish in sorted(vehicle.onboard.items())),
            completed=tuple(sorted(vehicle.completed)),
            required=tuple(sorted(vehicle.required)))

    def _active_options(self, state, plan, order):
        if self.policy in {
                "resequence", "onboard_resequence",
                "vehicle_onboard_resequence", "reassign"}:
            operator = relocate_one_pair_options
        else:
            operator = insertion_options
        return operator(self.engine, state, plan, order, self.minimum_orders,
                        keep_searching=self.keep_searching)

    def _enumerate_candidates(self, now, order):
        """Return ranked active-trip candidates without committing one.

        Candidate generation is separated from state mutation so admission
        controls can inspect the same certified D1/D2 neighborhood before
        deciding whether to accept a request.  Timing diagnostics for optional
        fallback neighborhoods are still collected here because they measure
        the enumeration work itself.
        """
        request = self.requests[order]
        if request.status != "released":
            raise RuntimeError("decision on a request that is not released")
        if self.policy == "locked":
            return []

        candidates = []
        for vehicle in self.vehicles.values():
            if self.keep_searching is not None and not self.keep_searching():
                break
            state = self._current_state(vehicle, now)
            if state is None or vehicle.trip_id is None:
                continue
            plans = [tuple(vehicle.remaining), *vehicle.alternatives]
            replayable_plans = []
            vehicle_candidates = []
            for flexible in dict.fromkeys(plans):
                if self.keep_searching is not None and not self.keep_searching():
                    break
                plan = SuffixPlan(None, None, flexible)
                try:
                    baseline = replay_suffix(
                        self.engine, state, plan, self.minimum_orders)
                except InfeasibleSuffix:
                    # A retained alternative can expire while MDW keeps the
                    # vehicle at its current node.  It is no longer a valid
                    # decision baseline and must be discarded.
                    continue
                replayable_plans.append((plan, baseline))
                options = self._active_options(state, plan, order)
                for returned, distance, suffix, certificate in options:
                    if self.slack_reserve is not None:
                        protected = min(
                            baseline.minimum_hard_slack, self.slack_reserve)
                        if certificate.minimum_hard_slack < protected - EPS:
                            continue
                    if not self._guard_candidate(
                            now, vehicle, certificate,
                            "active_candidates", suffix):
                        continue
                    vehicle_candidates.append((
                        returned, distance, vehicle.vehicle_id, suffix,
                        certificate, False))
            if (not vehicle_candidates and state.onboard
                    and self.policy == "vehicle_onboard_resequence"):
                started = time.perf_counter()
                for plan, baseline in replayable_plans:
                    options = relocate_one_onboard_delivery_options(
                        self.engine, state, plan, order, self.minimum_orders)
                    for returned, distance, suffix, certificate in options:
                        if self.slack_reserve is not None:
                            protected = min(
                                baseline.minimum_hard_slack,
                                self.slack_reserve)
                            if certificate.minimum_hard_slack < protected - EPS:
                                continue
                        if not self._guard_candidate(
                                now, vehicle, certificate,
                                "active_candidates", suffix):
                            continue
                        vehicle_candidates.append((
                            returned, distance, vehicle.vehicle_id, suffix,
                            certificate, True))
                self.onboard_relocation_timings.append(dict(
                    scope="vehicle", vehicle=vehicle.vehicle_id,
                    time=float(now), order=order,
                    seconds=time.perf_counter() - started,
                    candidates=len(vehicle_candidates),
                    feasible=bool(vehicle_candidates), selected=False))
            candidates.extend(vehicle_candidates)
        used_onboard_fallback = False
        if not candidates and self.policy == "onboard_resequence":
            started = time.perf_counter()
            for vehicle in self.vehicles.values():
                state = self._current_state(vehicle, now)
                if state is None or vehicle.trip_id is None:
                    continue
                plans = [tuple(vehicle.remaining), *vehicle.alternatives]
                for flexible in dict.fromkeys(plans):
                    plan = SuffixPlan(None, None, flexible)
                    try:
                        baseline = replay_suffix(
                            self.engine, state, plan, self.minimum_orders)
                    except InfeasibleSuffix:
                        continue
                    options = relocate_one_onboard_delivery_options(
                        self.engine, state, plan, order, self.minimum_orders)
                    for returned, distance, suffix, certificate in options:
                        if self.slack_reserve is not None:
                            protected = min(
                                baseline.minimum_hard_slack,
                                self.slack_reserve)
                            if certificate.minimum_hard_slack < protected - EPS:
                                continue
                        if not self._guard_candidate(
                                now, vehicle, certificate,
                                "active_candidates", suffix):
                            continue
                        candidates.append((returned, distance,
                                           vehicle.vehicle_id, suffix,
                                           certificate, True))
            used_onboard_fallback = bool(candidates)
            self.onboard_relocation_timings.append(dict(
                scope="global", vehicle=None, time=float(now), order=order,
                seconds=time.perf_counter() - started,
                candidates=len(candidates),
                feasible=used_onboard_fallback, selected=False))
        candidates.sort(key=lambda item: (item[0], item[1], item[2], item[3]))
        return self._screen_active_scenarios(now, order, candidates)

    def _commit_candidate(self, now, order, candidates):
        """Commit the first candidate from a previously ranked list."""
        request = self.requests[order]
        if request.status != "released":
            raise RuntimeError("commitment on a request that is not released")
        if not candidates:
            raise ValueError("cannot commit an empty candidate list")
        _, _, vehicle_id, suffix, certificate, used_onboard_fallback = candidates[0]
        if used_onboard_fallback:
            for timing in reversed(self.onboard_relocation_timings):
                if (timing["order"] == order
                        and abs(timing["time"] - now) <= EPS
                        and (timing["vehicle"] is None
                             or timing["vehicle"] == vehicle_id)
                        and timing["feasible"]):
                    timing["selected"] = True
                    break
        vehicle = self.vehicles[vehicle_id]
        before_route = tuple(vehicle.remaining)
        before_certificate = None
        if self.commitment_diagnostics:
            state = self._current_state(vehicle, now)
            try:
                before_certificate = replay_suffix(
                    self.engine, state, SuffixPlan(None, None, before_route),
                    self.minimum_orders)
            except InfeasibleSuffix:
                if not self.stochastic_execution:
                    raise
                # A realized delay can invalidate the old primary while a
                # retained alternative still yields the certified candidate
                # selected below.  The missing before-certificate affects only
                # the optional plan-change diagnostic, not the decision proof.
                before_certificate = None
        vehicle.remaining = list(suffix)
        vehicle.required.add(order)
        request.status = "accepted"
        request.vehicle_id = vehicle_id
        request.trip_id = vehicle.trip_id
        if before_certificate is not None:
            self._diagnostic_plan_update(
                now, vehicle, before_route, before_certificate,
                suffix, certificate, source="active_acceptance")
        if self.commitment_guard:
            self._diagnostic_accept(
                now, vehicle, certificate, [order], source="active_insertion")

        chosen_plans = []
        for (_, _, candidate_vehicle, candidate_suffix,
             candidate_certificate, _) in candidates:
            if candidate_vehicle != vehicle_id or candidate_suffix in chosen_plans:
                continue
            if not self._guard_candidate(
                    now, vehicle, candidate_certificate,
                    "postpromise_pool", candidate_suffix):
                continue
            chosen_plans.append(candidate_suffix)
            if len(chosen_plans) >= self.plan_pool_size:
                break
        if not chosen_plans or chosen_plans[0] != suffix:
            raise RuntimeError("selected primary failed its first-promise guard")
        vehicle.alternatives = [candidate for candidate in chosen_plans
                                if candidate != suffix]
        accept_fields = dict(
            order=order, vehicle=vehicle_id, trip=vehicle.trip_id,
            initial=False, plan_pool=len(chosen_plans))
        if self.policy in {"onboard_resequence",
                           "vehicle_onboard_resequence"}:
            accept_fields["onboard_relocation"] = used_onboard_fallback
        self._record(now, "accept", **accept_fields)
        if not self.commitment_guard:
            self._diagnostic_accept(
                now, vehicle, certificate, [order], source="active_insertion")
        return True

    def _decide(self, now, order):
        """Apply the legacy feasible-now admission decision."""
        request = self.requests[order]
        if request.status != "released":
            raise RuntimeError("decision on a request that is not released")
        if self.policy == "locked":
            return False
        candidates = self._enumerate_candidates(now, order)
        if candidates:
            return self._commit_candidate(now, order, candidates)
        if (self.policy == "reassign"
                and (self.reassign_timing == "immediate"
                     or now >= self.answer_deadlines[order] - EPS)):
            started = time.perf_counter()
            accepted = self._try_cross_reassign(now, order)
            self.cross_reassign_timings.append(dict(
                time=float(now), order=order,
                seconds=time.perf_counter() - started,
                accepted=bool(accepted)))
            return accepted
        return False

    def _try_cross_reassign(self, now, new_order):
        """D3 fallback: move one accepted-unpicked order between active trips."""
        active = [vehicle for vehicle in self.vehicles.values()
                  if vehicle.trip_id is not None
                  and self._current_state(vehicle, now) is not None]
        candidates = []
        for source in active:
            source_state = self._current_state(source, now)
            source_plan = SuffixPlan(None, None, tuple(source.remaining))
            for target in active:
                if target.vehicle_id == source.vehicle_id:
                    continue
                target_state = self._current_state(target, now)
                target_plan = SuffixPlan(None, None, tuple(target.remaining))
                for option in cross_vehicle_reassign_options(
                        self.engine, source_state, source_plan,
                        target_state, target_plan, new_order,
                        self.minimum_orders, stage_limit=1):
                    candidates.append((
                        max(option.source_certificate.returned,
                            option.target_certificate.returned),
                        option.source_certificate.returned
                        + option.target_certificate.returned,
                        option.source_certificate.flexible_distance
                        + option.target_certificate.flexible_distance,
                        source.vehicle_id, target.vehicle_id,
                        option.moved_order, option.new_vehicle_id,
                        option.source_suffix, option.target_suffix, option))
        if not candidates:
            return False
        candidates.sort(key=lambda item: item[:-1])
        (_, _, _, source_id, target_id, moved_order, new_vehicle_id,
         source_suffix, target_suffix, _) = candidates[0]
        source = self.vehicles[source_id]
        target = self.vehicles[target_id]
        moved = self.requests[moved_order]
        if (moved.status != "accepted" or moved.vehicle_id != source_id
                or moved.trip_id != source.trip_id
                or moved_order not in source.required):
            raise RuntimeError("cross-vehicle candidate moved an invalid order")
        source.required.remove(moved_order)
        target.required.add(moved_order)
        source.remaining = list(source_suffix)
        target.remaining = list(target_suffix)
        source.alternatives = []
        target.alternatives = []
        old_trip = moved.trip_id
        moved.vehicle_id = target_id
        moved.trip_id = target.trip_id
        self._record(now, "reassign", order=moved_order,
                     from_vehicle=source_id, from_trip=old_trip,
                     to_vehicle=target_id, to_trip=target.trip_id)

        new_vehicle = self.vehicles[new_vehicle_id]
        new_vehicle.required.add(new_order)
        request = self.requests[new_order]
        request.status = "accepted"
        request.vehicle_id = new_vehicle_id
        request.trip_id = new_vehicle.trip_id
        self._record(now, "accept", order=new_order,
                     vehicle=new_vehicle_id, trip=new_vehicle.trip_id,
                     initial=False, plan_pool=1, cross_vehicle=True)
        return True

    def _build_depot_route(self, vehicle_id, now, orders):
        """Greedily construct one released-order trip; no future order is used."""
        state = VehicleState(vehicle_id=vehicle_id, node=0, ready_time=now,
                             trip_departure=now)
        route = ()
        included = []
        for order in orders:
            if self.keep_searching is not None and not self.keep_searching():
                break
            options = insertion_options(
                self.engine, state, SuffixPlan(None, None, route), order,
                minimum_orders=1, keep_searching=self.keep_searching)
            if not options:
                continue
            route = options[0][2]
            included.append(order)
        if len(included) < self.minimum_orders:
            return None
        # Recheck the completed route under the actual dispatch threshold.
        options_state = VehicleState(
            vehicle_id=vehicle_id, node=0, ready_time=now,
            trip_departure=now, required=tuple(sorted(included)))
        replay_suffix(self.engine, options_state,
                      SuffixPlan(None, None, route), self.minimum_orders)
        return route, included

    def _launch_depot_batches(self, now):
        pending = [order for order, request in self.requests.items()
                   if request.status == "released"]
        pending.sort(key=lambda order: (self.answer_deadlines[order],
                                        self.requests[order].release, order))
        for vehicle in self.vehicles.values():
            if self.keep_searching is not None and not self.keep_searching():
                break
            if vehicle.phase != "depot" or len(pending) < self.minimum_orders:
                continue
            built = self._build_depot_route(vehicle.vehicle_id, now, pending)
            if built is None:
                continue
            route, included = built
            trip_id = self.next_trip_id
            self.next_trip_id += 1
            vehicle.phase = "ready"
            vehicle.trip_id = trip_id
            vehicle.trip_departure = now
            vehicle.required = set(included)
            vehicle.remaining = list(route)
            if self.commitment_diagnostics or self.commitment_guard:
                state = self._current_state(vehicle, now)
                certificate = replay_suffix(
                    self.engine, state, SuffixPlan(None, None, tuple(route)),
                    self.minimum_orders)
            for order in included:
                request = self.requests[order]
                request.status = "accepted"
                request.vehicle_id = vehicle.vehicle_id
                request.trip_id = trip_id
                self._record(now, "accept", order=order,
                             vehicle=vehicle.vehicle_id, trip=trip_id,
                             initial=False)
            if self.commitment_diagnostics or self.commitment_guard:
                self._diagnostic_accept(
                    now, vehicle, certificate, included,
                    source="depot_batch")
            self._record(now, "trip_start", vehicle=vehicle.vehicle_id,
                         trip=trip_id)
            selected = set(included)
            pending = [order for order in pending if order not in selected]

    def _pending_orders(self):
        pending = [order for order, request in self.requests.items()
                   if request.status == "released"]
        pending.sort(key=lambda order: (self.answer_deadlines[order],
                                        self.requests[order].release, order))
        return pending

    def _admission_gate(self, order):
        request = self.requests[order]
        fraction = ADMISSION_HOLD_FRACTIONS[self.admission]
        if fraction is None:
            return None
        return request.release + fraction * (
            self.answer_deadlines[order] - request.release)

    def _imminent_next_node(self, vehicle, now):
        """Return the operation frozen after this epoch, if one departs now.

        ``None`` means that no physical departure occurs now. ``0`` represents
        the immediate return leg of an active trip with no remaining nodes.
        """
        if vehicle.phase not in {"ready", "waiting"}:
            return None
        if not vehicle.remaining:
            return 0
        node = vehicle.remaining[0]
        if self.scheduling == "mdw":
            travel = self._travel_minutes(vehicle.node, node)
            early, _ = self._window(node)
            if max(now, early - travel) > now + EPS:
                return None
        return node

    def _candidate_survives_imminent_commitment(self, now, candidate):
        """Whether a certified candidate preserves the next frozen operation."""
        vehicle_id, suffix = candidate[2], candidate[3]
        imminent = self._imminent_next_node(self.vehicles[vehicle_id], now)
        if imminent is None:
            return True
        return imminent != 0 and bool(suffix) and suffix[0] == imminent

    def _critical_survival_epoch(self, now):
        """Commit only at a deadline or before all current candidates die.

        This rule is non-anticipative. It only tests whether a certified D2
        candidate can cross the physical next-operation commitment that will
        occur at the end of this event epoch.
        """
        self._refresh_plan_pools(now, preserve_primary=True)
        self._launch_depot_batches(now)
        decision_round = 0
        while True:
            assessments = []
            baseline_next = {
                vehicle_id: self._imminent_next_node(vehicle, now)
                for vehicle_id, vehicle in self.vehicles.items()
            }
            for order in self._pending_orders():
                started = time.perf_counter()
                candidates = self._enumerate_candidates(now, order)
                surviving = [candidate for candidate in candidates
                             if self._candidate_survives_imminent_commitment(
                                 now, candidate)]
                at_deadline = now >= self.answer_deadlines[order] - EPS
                assessments.append(dict(
                    order=order, candidates=candidates,
                    candidate_count=len(candidates),
                    surviving_count=len(surviving),
                    at_deadline=at_deadline,
                    critical=bool(candidates) and not surviving,
                    seconds=time.perf_counter() - started))

            actionable = [item for item in assessments
                          if item["candidate_count"]
                          and (item["at_deadline"] or item["critical"])]
            if not actionable:
                for item in assessments:
                    self.commitment_decisions.append(dict(
                        time=float(now), round=decision_round,
                        order=item["order"],
                        deadline=self.answer_deadlines[item["order"]],
                        candidate_count=item["candidate_count"],
                        surviving_count=item["surviving_count"],
                        imminent_next_nodes=baseline_next,
                        action=("deadline_no_candidate"
                                if item["at_deadline"] else "pending"),
                        seconds=item["seconds"]))
                break

            actionable.sort(key=lambda item: (
                not item["at_deadline"],
                self.answer_deadlines[item["order"]],
                item["candidate_count"],
                self.requests[item["order"]].release,
                item["order"]))
            chosen = actionable[0]
            candidate = chosen["candidates"][0]
            self._commit_candidate(now, chosen["order"], chosen["candidates"])
            self.commitment_decisions.append(dict(
                time=float(now), round=decision_round,
                order=chosen["order"],
                deadline=self.answer_deadlines[chosen["order"]],
                candidate_count=chosen["candidate_count"],
                surviving_count=chosen["surviving_count"],
                imminent_next_nodes=baseline_next,
                action=("accept_deadline" if chosen["at_deadline"]
                        else "accept_last_chance"),
                chosen_vehicle=candidate[2],
                chosen_suffix=tuple(candidate[3]),
                seconds=chosen["seconds"]))
            self.decision_timings.append(dict(
                time=float(now), order=chosen["order"],
                seconds=chosen["seconds"], accepted=True,
                at_deadline=chosen["at_deadline"]))
            decision_round += 1

        self._launch_depot_batches(now)

    def _decision_epoch(self, now):
        """Apply a deterministic admission layer before committing departures.

        ``immediate`` preserves the original feasible-now rule. ``batch_first``
        gives currently idle depot vehicles the first opportunity to form a
        legal hard-minimum trip. ``deadline_hold`` also postpones active-route
        insertion until the request's answer deadline, while depot batches may
        still launch as soon as four compatible released requests are visible.
        """
        if self.admission == "critical_survival":
            self._critical_survival_epoch(now)
            return
        if self.admission != "immediate":
            self._launch_depot_batches(now)
        for order in self._pending_orders():
            if self.keep_searching is not None and not self.keep_searching():
                break
            if now < self._admission_gate(order) - EPS:
                continue
            started = time.perf_counter()
            accepted = self._decide(now, order)
            self.decision_timings.append(dict(
                time=float(now), order=order,
                seconds=time.perf_counter() - started,
                accepted=bool(accepted),
                at_deadline=bool(
                    now >= self.answer_deadlines[order] - EPS)))
        self._launch_depot_batches(now)
        self._refresh_plan_pools(now)

    def _refresh_plan_pools(self, now, preserve_primary=False):
        """Use inter-event time to diversify D2 plans without future data."""
        if (self.policy not in {
                "resequence", "onboard_resequence",
                "vehicle_onboard_resequence", "reassign"}
                or self.plan_pool_size <= 1):
            return
        for vehicle in self.vehicles.values():
            if self.keep_searching is not None and not self.keep_searching():
                break
            state = self._current_state(vehicle, now)
            if state is None or vehicle.trip_id is None:
                continue
            primary = tuple(vehicle.remaining)
            primary_certificate = None
            if self.commitment_diagnostics or self.commitment_guard:
                try:
                    primary_certificate = replay_suffix(
                        self.engine, state, SuffixPlan(None, None, primary),
                        self.minimum_orders)
                except InfeasibleSuffix:
                    primary_certificate = None
            candidates = {}
            plans = [primary, *vehicle.alternatives]
            for flexible in dict.fromkeys(plans):
                if self.keep_searching is not None and not self.keep_searching():
                    break
                try:
                    variants = relocate_existing_pair_options(
                        self.engine, state, SuffixPlan(None, None, flexible),
                        self.minimum_orders, keep_searching=self.keep_searching)
                except InfeasibleSuffix:
                    continue
                for item in variants:
                    if not self._guard_candidate(
                            now, vehicle, item[3],
                            "background_pool", item[2]):
                        continue
                    candidates[item[2]] = item
            ranked = sorted(candidates.values(),
                            key=lambda item: (item[0], item[1], item[2]))
            ranked = self._screen_background_scenarios(
                now, vehicle, state, ranked)
            ranked_routes = {item[2] for item in ranked}
            if preserve_primary and primary in ranked_routes:
                selected = [primary]
                selected.extend(item[2] for item in ranked
                                if item[2] != primary)
                selected = selected[:self.plan_pool_size]
            else:
                selected = [item[2] for item in ranked[:self.plan_pool_size]]
            if selected:
                vehicle.remaining = list(selected[0])
                vehicle.alternatives = selected[1:]
                if (self.commitment_diagnostics
                        and primary_certificate is not None):
                    self._diagnostic_plan_update(
                        now, vehicle, primary, primary_certificate,
                        selected[0], candidates[selected[0]][3],
                        source="background_pool_refresh")
            elif self.commitment_guard:
                if not self.stochastic_execution:
                    raise RuntimeError(
                        "current primary disappeared under the commitment guard")
                # Traffic can consume all remaining promise slack after the
                # trip has become an obligation.  No compliant replan then
                # exists, but accepted orders still have to be delivered.
                # Retain the already announced primary route, discard stale
                # alternatives, and forbid this refresh from inventing a new
                # acceptance opportunity.
                vehicle.alternatives = []
                primary_compliant = bool(
                    primary_certificate is not None
                    and not self._commitment_violations(
                        vehicle, primary_certificate))
                stat = ("guard_primary_only" if primary_compliant
                        else "guard_exhaustions")
                self.stochastic_stats[stat] += 1
                if self.commitment_diagnostics:
                    self.commitment_trace.append({
                        "time": float(now),
                        "event": ("guard_primary_retained"
                                  if primary_compliant
                                  else "guard_exhausted"),
                        "source": "background_pool_refresh",
                        "vehicle": int(vehicle.vehicle_id),
                        "trip": int(vehicle.trip_id),
                        "retained_route": list(primary),
                    })

    def _process_operational(self, when, kind, fields):
        vehicle = self.vehicles[fields["vehicle"]]
        if kind == "initial_departure":
            if vehicle.phase != "reserved_at_depot" or abs(when - vehicle.trip_departure) > EPS:
                raise RuntimeError("invalid preplanned departure")
            # Dispatch follows other decisions at this timestamp.
        elif kind == "service_finish":
            if (vehicle.phase != "committed" or vehicle.locked_node != fields["node"]
                    or abs(vehicle.locked_finish - when) > EPS):
                raise RuntimeError("stale service event")
            self._diagnostic_service(when, fields)
            self._apply_node(vehicle, fields["node"], fields["finish"])
            self._record(when, "service", vehicle=vehicle.vehicle_id,
                         trip=vehicle.trip_id, node=fields["node"],
                         arrival=fields["arrival"], start=fields["start"],
                         finish=fields["finish"])
            vehicle.phase = "ready"
            vehicle.locked_node = vehicle.locked_arrival = None
            vehicle.locked_start = vehicle.locked_finish = None
        elif kind == "return":
            if vehicle.phase != "returning":
                raise RuntimeError("stale return event")
            self._record(when, "return", vehicle=vehicle.vehicle_id,
                         trip=vehicle.trip_id)
            vehicle.phase = "turnaround"
            self._schedule(depot_available_time(when, self.turnaround),
                           "turnaround", vehicle=vehicle.vehicle_id,
                           trip=vehicle.trip_id)
        elif kind == "turnaround":
            if vehicle.phase != "turnaround":
                raise RuntimeError("stale turnaround event")
            self._record(when, "turnaround_complete", vehicle=vehicle.vehicle_id,
                         trip=vehicle.trip_id)
            vehicle.phase = "depot"
            vehicle.node = 0
            vehicle.trip_id = vehicle.trip_departure = None
            vehicle.completed.clear()
            vehicle.required.clear()
            vehicle.passenger_load = vehicle.cargo_load = 0.0
            vehicle.alternatives = []
        elif kind == "depart_ready":
            if (vehicle.phase != "waiting"
                    or fields["generation"] != vehicle.departure_generation):
                return
            vehicle.intentional_wait += when - vehicle.wait_started
            vehicle.phase = "ready"
            vehicle.wait_started = vehicle.waiting_until = None
        else:
            raise RuntimeError(f"unknown operational event {kind}")

    def run(self):
        while self.queue:
            when = self.queue[0][0]
            batch = []
            while self.queue and abs(self.queue[0][0] - when) <= EPS:
                batch.append(heapq.heappop(self.queue))
            operational = [item for item in batch
                           if item[2] not in {"release", "review", "deadline"}]
            releases = [item for item in batch if item[2] == "release"]
            deadlines = [item for item in batch if item[2] == "deadline"]
            for _, _, kind, fields in operational:
                self._process_operational(when, kind, fields)
            for _, _, _, fields in sorted(releases, key=lambda item: item[3]["order"]):
                order = fields["order"]
                request = self.requests[order]
                if request.status != "unreleased":
                    raise RuntimeError("duplicate release")
                request.status = "released"
                self._record(when, "release", order=order)
            self._decision_epoch(when)
            for _, _, _, fields in sorted(deadlines, key=lambda item: item[3]["order"]):
                order = fields["order"]
                request = self.requests[order]
                if request.status == "released":
                    request.status = "rejected"
                    self._record(when, "reject", order=order,
                                 reason="answer_deadline")
            self._dispatch_ready(when)

        if any(request.status not in {"delivered", "rejected"}
               for request in self.requests.values()):
            raise RuntimeError("simulation ended with a nonterminal request")
        return self.log
