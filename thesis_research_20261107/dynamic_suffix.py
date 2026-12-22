"""Stateful feasibility checks for en-route suffix reoptimization.

Times are minutes from the opening of the operating horizon.  The module is
deliberately independent of the rolling policy: it verifies one named vehicle's
locked next stop, flexible suffix, carried load, commitments, trip minimum and
return-to-depot time.  It does not generate a complete dynamic solution.
"""
from dynamic_travel import minutes as travel_minutes

from dataclasses import dataclass, replace
import itertools
import math
from numbers import Integral


TIME_TOLERANCE_MINUTES = 0.006 + 1e-7
EPS = 1e-7


class InfeasibleSuffix(ValueError):
    """Raised when an en-route plan cannot be executed from its stated state."""


@dataclass(frozen=True)
class OnboardOrder:
    order: int
    pickup_finish: float


@dataclass(frozen=True)
class VehicleState:
    vehicle_id: int
    node: int
    ready_time: float
    trip_departure: float
    passenger_load: float = 0.0
    cargo_load: float = 0.0
    onboard: tuple[OnboardOrder, ...] = ()
    completed: tuple[int, ...] = ()
    required: tuple[int, ...] = ()


@dataclass(frozen=True)
class SuffixPlan:
    """The active arc destination is separate from the reorderable suffix."""

    next_node: int | None
    next_arrival: float | None
    flexible: tuple[int, ...]


@dataclass(frozen=True)
class SuffixCertificate:
    vehicle_id: int
    nodes: tuple[int, ...]
    arrivals: tuple[float, ...]
    starts: tuple[float, ...]
    returned: float
    completed: tuple[int, ...]
    passenger_lateness: float
    cargo_lateness: float
    flexible_distance: float
    minimum_hard_slack: float
    total_hard_slack: float


@dataclass(frozen=True)
class CrossVehicleOption:
    moved_order: int
    new_vehicle_id: int
    source_suffix: tuple[int, ...]
    target_suffix: tuple[int, ...]
    source_certificate: SuffixCertificate
    target_certificate: SuffixCertificate


def _lists(engine):
    return {key: value.tolist() if hasattr(value, "tolist") else value
            for key, value in engine.s.items()}


def _validate_state(engine, state, sample):
    n = engine.n
    if (not isinstance(state.node, Integral) or isinstance(state.node, bool)
            or not 0 <= state.node <= 2 * n
            or not isinstance(state.vehicle_id, Integral)
            or isinstance(state.vehicle_id, bool) or state.vehicle_id < 0):
        raise InfeasibleSuffix("invalid vehicle or current node")
    if not all(math.isfinite(value) for value in (
            state.ready_time, state.trip_departure,
            state.passenger_load, state.cargo_load)):
        raise InfeasibleSuffix("non-finite vehicle state")
    if state.trip_departure > state.ready_time + EPS:
        raise InfeasibleSuffix("trip departure is after the decision state")
    onboard_ids = [item.order for item in state.onboard]
    for orders in (onboard_ids, state.completed, state.required):
        if (any(not isinstance(order, Integral) or isinstance(order, bool)
                or not 1 <= order <= n for order in orders)
                or len(set(orders)) != len(orders)):
            raise InfeasibleSuffix("invalid order in vehicle ledger")
    onboard, completed, required = map(set, (onboard_ids, state.completed, state.required))
    if onboard & completed or not (onboard | completed) <= required:
        raise InfeasibleSuffix("inconsistent vehicle commitment ledger")
    if any(not math.isfinite(item.pickup_finish)
           or item.pickup_finish < state.trip_departure - EPS
           or item.pickup_finish > state.ready_time + EPS
           for item in state.onboard):
        raise InfeasibleSuffix("invalid onboard pickup clock")
    expected_passenger = sum(sample["demand_passenger"][order - 1] for order in onboard_ids)
    expected_cargo = sum(sample["demand_cargo"][order - 1] for order in onboard_ids)
    if (abs(expected_passenger - state.passenger_load) > 1e-5
            or abs(expected_cargo - state.cargo_load) > 1e-5):
        raise InfeasibleSuffix("load does not agree with onboard orders")
    if not (-1e-4 <= state.passenger_load <= 1 + 1e-4
            and -1e-4 <= state.cargo_load <= 1 + 1e-4
            and len(onboard_ids) <= 6):
        raise InfeasibleSuffix("initial capacity")


def replay_suffix(engine, state: VehicleState, plan: SuffixPlan,
                  minimum_orders: int = 4) -> SuffixCertificate:
    """Replay a complete remaining trip while preserving the active arc.

    ``next_arrival`` is authoritative because the decision may occur partway
    through an arc.  Travel is recomputed only after that locked destination.
    The flexible suffix must finish every onboard and required order and then
    return to the depot.
    """
    if minimum_orders < 1:
        raise ValueError("minimum_orders must be positive")
    if (plan.next_node is None) != (plan.next_arrival is None):
        raise InfeasibleSuffix("next node and arrival must be supplied together")
    sample = _lists(engine)
    _validate_state(engine, state, sample)
    c, n = engine.c, engine.n
    opening = c["OPERATION_START"]
    closing = 60 * (c["OPERATION_END"] - opening)
    service = 60 * c["SERVICE_TIME"]
    nodes = (() if plan.next_node is None else (plan.next_node,)) + tuple(plan.flexible)
    if any(not isinstance(node, int) or not 1 <= node <= 2 * n for node in nodes):
        raise InfeasibleSuffix("invalid future node")

    onboard = {item.order: item.pickup_finish for item in state.onboard}
    completed = set(state.completed)
    required = set(state.required)
    picked_after_decision = set()
    passenger_load, cargo_load = state.passenger_load, state.cargo_load
    clock, previous = state.ready_time, state.node
    arrivals = []
    starts = []
    hard_slacks = []
    passenger_lateness = cargo_lateness = flexible_distance = 0.0

    for position, node in enumerate(nodes):
        j = node - 1
        order = j % n + 1
        pickup = node <= n
        if position == 0 and plan.next_node is not None:
            arrival = plan.next_arrival
            if arrival < state.ready_time - EPS:
                raise InfeasibleSuffix("locked arrival precedes the decision state")
        else:
            km = engine.distance[previous][node]
            flexible_distance += km
            arrival = clock + travel_minutes(engine, previous, node)
        early, late = ((value - opening) * 60 for value in sample["time_windows"][j])
        start = max(arrival, early)
        passenger = sample["node_type"][j] == 1
        if pickup:
            if order in onboard or order in completed or order in picked_after_decision:
                raise InfeasibleSuffix("duplicate pickup")
            if ((passenger or c["HARD_CARGO_PICKUP_TIMEWINDOW"])
                    and start > late + TIME_TOLERANCE_MINUTES):
                raise InfeasibleSuffix("late pickup")
            if passenger or c["HARD_CARGO_PICKUP_TIMEWINDOW"]:
                hard_slacks.append(late - start)
            picked_after_decision.add(order)
            onboard[order] = start + service
        else:
            if order not in onboard:
                raise InfeasibleSuffix("delivery without an onboard order")
            if passenger:
                ride = start - onboard[order]
                direct = travel_minutes(engine, order, node, direct=True)
                ride_limit = min(c["PASSENGER_MAX_RIDE_TIME_MINUTES"],
                                 direct + c["PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES"])
                if ride > ride_limit + TIME_TOLERANCE_MINUTES:
                    raise InfeasibleSuffix("passenger ride time")
                hard_slacks.append(ride_limit - ride)
                passenger_lateness += max(0.0, arrival - late)
            else:
                cargo_lateness += max(0.0, arrival - late)
            del onboard[order]
            completed.add(order)

        passenger_load += sample["demand_passenger"][j]
        cargo_load += sample["demand_cargo"][j]
        if not (-1e-4 <= passenger_load <= 1 + 1e-4
                and -1e-4 <= cargo_load <= 1 + 1e-4
                and len(onboard) <= 6):
            raise InfeasibleSuffix("capacity or simultaneous-order limit")
        clock, previous = start + service, node
        arrivals.append(arrival)
        starts.append(start)

    if onboard:
        raise InfeasibleSuffix("trip returns with undelivered orders")
    if not required <= completed:
        raise InfeasibleSuffix("an accepted order is missing from the suffix")
    if len(completed) < minimum_orders:
        raise InfeasibleSuffix("trip minimum is not met")
    back = travel_minutes(engine, previous, 0)
    flexible_distance += engine.distance[previous][0]
    returned = clock + back
    if (returned > closing + TIME_TOLERANCE_MINUTES
            or returned - state.trip_departure > 60 * c["MAX_TRIP_TIME"] + TIME_TOLERANCE_MINUTES):
        raise InfeasibleSuffix("closing or maximum trip duration")
    hard_slacks.extend((closing - returned,
                        state.trip_departure + 60 * c["MAX_TRIP_TIME"] - returned))
    if not all(math.isfinite(value) for value in (*starts, returned)):
        raise InfeasibleSuffix("non-finite timing certificate")
    return SuffixCertificate(state.vehicle_id, nodes, tuple(arrivals),
                             tuple(starts), returned,
                             tuple(sorted(completed)), passenger_lateness,
                             cargo_lateness, flexible_distance,
                             min(hard_slacks), sum(hard_slacks))


def insertion_options(engine, state: VehicleState, plan: SuffixPlan, order: int,
                      minimum_orders: int = 4, *, keep_searching=None):
    """Enumerate pair insertions strictly after the locked next destination."""
    n = engine.n
    if not 1 <= order <= n:
        raise ValueError("invalid order")
    existing = {(node - 1) % n + 1 for node in plan.flexible}
    if plan.next_node is not None:
        existing.add((plan.next_node - 1) % n + 1)
    if order in existing or order in state.completed or any(x.order == order for x in state.onboard):
        return []
    options = []
    def ranked():
        return sorted(options, key=lambda item: (item[0], item[1], item[2]))

    base = tuple(plan.flexible)
    for pickup_position in range(len(base) + 1):
        with_pickup = base[:pickup_position] + (order,) + base[pickup_position:]
        for delivery_position in range(pickup_position + 1, len(with_pickup) + 1):
            if keep_searching is not None and not keep_searching():
                return ranked()
            candidate = (with_pickup[:delivery_position] + (order + n,)
                         + with_pickup[delivery_position:])
            trial = SuffixPlan(plan.next_node, plan.next_arrival, candidate)
            try:
                certificate = replay_suffix(engine, state, trial, minimum_orders)
            except InfeasibleSuffix:
                continue
            if keep_searching is not None and not keep_searching():
                return ranked()
            options.append((certificate.returned, certificate.flexible_distance, candidate, certificate))
    return ranked()


def resequence_options_small(engine, state: VehicleState, plan: SuffixPlan,
                             order: int, minimum_orders: int = 4,
                             max_nodes: int = 8):
    """Exact tiny-case oracle that may reorder every flexible future node.

    This is intentionally exponential and is not a production D2 operator.  It
    establishes whether a hand case has a feasible flexible-suffix ordering
    that order-preserving insertion cannot reach.
    """
    n = engine.n
    if plan.next_node is not None:
        raise ValueError("project the locked operation before using the tiny oracle")
    if not 1 <= order <= n:
        raise ValueError("invalid order")
    nodes = tuple(plan.flexible) + (order, order + n)
    if len(nodes) > max_nodes:
        raise ValueError("tiny resequencing oracle node limit exceeded")
    if len(set(nodes)) != len(nodes):
        return []
    onboard = {item.order for item in state.onboard}
    completed = set(state.completed)
    if order in onboard or order in completed:
        return []
    required_state = replace(
        state, required=tuple(sorted(set(state.required) | {order})))
    options = []
    for candidate in itertools.permutations(nodes):
        positions = {node: index for index, node in enumerate(candidate)}
        valid = True
        for node in candidate:
            if node <= n:
                continue
            request = node - n
            if request not in onboard:
                pickup = request
                if pickup not in positions or positions[pickup] > positions[node]:
                    valid = False
                    break
        if not valid:
            continue
        trial = SuffixPlan(None, None, candidate)
        try:
            certificate = replay_suffix(
                engine, required_state, trial, minimum_orders)
        except InfeasibleSuffix:
            continue
        options.append((certificate.returned, certificate.flexible_distance,
                        candidate, certificate))
    return sorted(options, key=lambda item: (item[0], item[1], item[2]))


def relocate_one_pair_options(engine, state: VehicleState, plan: SuffixPlan,
                              order: int, minimum_orders: int = 4, *,
                              keep_searching=None):
    """D2 neighborhood: insert the new pair and relocate one old unpicked pair.

    Unlike ``resequence_options_small``, this neighborhood is polynomial in a
    fixed route length and can be used as a bounded search operator.  Repeated
    application can explore broader suffix reorderings while every returned
    candidate has a complete feasibility certificate.
    """
    if plan.next_node is not None:
        raise ValueError("project the locked operation before relocating pairs")
    n = engine.n
    required = set(state.required)
    original = tuple(plan.flexible)
    candidates = {
        item[2]: item for item in insertion_options(
            engine, state, plan, order, minimum_orders,
            keep_searching=keep_searching)
    }
    onboard = {item.order for item in state.onboard}
    movable = [old for old in range(1, n + 1)
               if old != order and old not in onboard
               and old in original and old + n in original]
    for old in movable:
        if keep_searching is not None and not keep_searching():
            break
        reduced = tuple(node for node in original if node not in {old, old + n})
        intermediate_state = replace(
            state, required=tuple(sorted(required - {old})))
        first_stage = insertion_options(
            engine, intermediate_state, SuffixPlan(None, None, reduced),
            order, minimum_orders=1, keep_searching=keep_searching)
        final_state = replace(
            state, required=tuple(sorted(required | {order})))
        for _, _, with_new, _ in first_stage:
            if keep_searching is not None and not keep_searching():
                break
            for item in insertion_options(
                    engine, final_state, SuffixPlan(None, None, with_new),
                    old, minimum_orders, keep_searching=keep_searching):
                candidates[item[2]] = item
    return sorted(candidates.values(), key=lambda item: (item[0], item[1], item[2]))


def relocate_one_onboard_delivery_options(
        engine, state: VehicleState, plan: SuffixPlan, order: int,
        minimum_orders: int = 4):
    """Insert a new pair while relocating one flexible onboard delivery.

    This is the bounded D2-O fallback.  The already picked request remains on
    its named vehicle and its destination is unchanged; only the position of
    its not-yet-executed delivery node may change after the projected locked
    operation.  Every candidate is replayed under the full physical model,
    including passenger ride time and the final per-trip minimum.
    """
    if plan.next_node is not None:
        raise ValueError("project the locked operation before relocating a delivery")
    n = engine.n
    if not 1 <= order <= n:
        raise ValueError("invalid order")
    original = tuple(plan.flexible)
    existing = {(node - 1) % n + 1 for node in original}
    if (order in existing or order in state.completed
            or any(item.order == order for item in state.onboard)):
        return []
    onboard = {item.order for item in state.onboard}
    movable = [old + n for old in sorted(onboard) if old + n in original]
    final_state = replace(
        state, required=tuple(sorted(set(state.required) | {order})))
    candidates = {}
    for delivery in movable:
        position = original.index(delivery)
        reduced = original[:position] + original[position + 1:]
        for new_position in range(len(reduced) + 1):
            repositioned = (reduced[:new_position] + (delivery,)
                            + reduced[new_position:])
            for item in insertion_options(
                    engine, final_state,
                    SuffixPlan(None, None, repositioned), order,
                    minimum_orders):
                candidates[item[2]] = item
    return sorted(candidates.values(),
                  key=lambda item: (item[0], item[1], item[2]))


def relocate_existing_pair_options(engine, state: VehicleState,
                                   plan: SuffixPlan,
                                   minimum_orders: int = 4, *,
                                   keep_searching=None):
    """Generate feasible background variants by relocating one unpicked pair."""
    if plan.next_node is not None:
        raise ValueError("project the locked operation before relocating pairs")
    n = engine.n
    required = set(state.required)
    original = tuple(plan.flexible)
    base_certificate = replay_suffix(engine, state, plan, minimum_orders)
    candidates = {
        original: (base_certificate.returned,
                   base_certificate.flexible_distance,
                   original, base_certificate)
    }
    onboard = {item.order for item in state.onboard}
    movable = [old for old in range(1, n + 1)
               if old not in onboard and old in original and old + n in original]
    for old in movable:
        if keep_searching is not None and not keep_searching():
            break
        reduced = tuple(node for node in original if node not in {old, old + n})
        final_state = replace(state, required=tuple(sorted(required)))
        for item in insertion_options(
                engine, final_state, SuffixPlan(None, None, reduced), old,
                minimum_orders, keep_searching=keep_searching):
            candidates[item[2]] = item
    return sorted(candidates.values(),
                  key=lambda item: (item[0], item[1], item[2]))


def cross_vehicle_reassign_options(engine, source_state: VehicleState,
                                   source_plan: SuffixPlan,
                                   target_state: VehicleState,
                                   target_plan: SuffixPlan,
                                   new_order: int,
                                   minimum_orders: int = 4,
                                   stage_limit: int = 4):
    """Move one accepted-unpicked order and place one newly released order.

    The source and target are named active vehicles.  Onboard orders are never
    movable.  To keep the online neighborhood bounded, the transferred and new
    pairs use order-preserving insertion into the two existing suffixes; D2 has
    already failed before this D3 fallback is called.  Every returned option
    contains full feasible suffix certificates for both trips, including the
    hard per-trip completion minimum.
    """
    if source_plan.next_node is not None or target_plan.next_node is not None:
        raise ValueError("project locked operations before cross-vehicle search")
    if source_state.vehicle_id == target_state.vehicle_id:
        raise ValueError("source and target vehicles must differ")
    if stage_limit < 1:
        raise ValueError("stage limit must be positive")
    n = engine.n
    if not 1 <= new_order <= n:
        raise ValueError("invalid new order")
    source_required = set(source_state.required)
    target_required = set(target_state.required)
    source_onboard = {item.order for item in source_state.onboard}
    original_source = tuple(source_plan.flexible)
    original_target = tuple(target_plan.flexible)
    movable = [order for order in sorted(source_required)
               if order not in source_onboard
               and order in original_source and order + n in original_source]
    found = {}

    def add(moved, new_vehicle, source_item, target_item):
        source_suffix, source_certificate = source_item
        target_suffix, target_certificate = target_item
        key = (moved, new_vehicle, source_suffix, target_suffix)
        found[key] = CrossVehicleOption(
            moved, new_vehicle, source_suffix, target_suffix,
            source_certificate, target_certificate)

    for moved in movable:
        reduced = tuple(node for node in original_source
                        if node not in {moved, moved + n})
        reduced_state = replace(
            source_state,
            required=tuple(sorted(source_required - {moved})))
        try:
            # Removing an order is an intermediate search state.  It may fall
            # below the trip minimum when the new order will replace the moved
            # order on the source vehicle; enforce hard-four on final plans.
            replay_suffix(engine, reduced_state,
                          SuffixPlan(None, None, reduced),
                          minimum_orders=1)
        except InfeasibleSuffix:
            continue
        try:
            reduced_certificate = replay_suffix(
                engine, reduced_state, SuffixPlan(None, None, reduced),
                minimum_orders)
        except InfeasibleSuffix:
            reduced_certificate = None

        target_old = insertion_options(
            engine, target_state, target_plan, moved, minimum_orders)[:stage_limit]
        source_new = insertion_options(
            engine, reduced_state, SuffixPlan(None, None, reduced),
            new_order, minimum_orders)[:stage_limit]
        for source_item in source_new:
            for target_item in target_old:
                add(moved, source_state.vehicle_id,
                    (source_item[2], source_item[3]),
                    (target_item[2], target_item[3]))

        # Both the moved and new order may be assigned to the target vehicle.
        if reduced_certificate is not None:
            target_after_old = replace(
                target_state,
                required=tuple(sorted(target_required | {moved})))
            for old_item in target_old:
                new_options = insertion_options(
                    engine, target_after_old,
                    SuffixPlan(None, None, old_item[2]), new_order,
                    minimum_orders)[:stage_limit]
                for new_item in new_options:
                    add(moved, target_state.vehicle_id,
                        (reduced, reduced_certificate),
                        (new_item[2], new_item[3]))

            target_new = insertion_options(
                engine, target_state, target_plan, new_order,
                minimum_orders)[:stage_limit]
            target_after_new = replace(
                target_state,
                required=tuple(sorted(target_required | {new_order})))
            for new_item in target_new:
                old_options = insertion_options(
                    engine, target_after_new,
                    SuffixPlan(None, None, new_item[2]), moved,
                    minimum_orders)[:stage_limit]
                for old_item in old_options:
                    add(moved, target_state.vehicle_id,
                        (reduced, reduced_certificate),
                        (old_item[2], old_item[3]))

    return sorted(
        found.values(),
        key=lambda item: (
            max(item.source_certificate.returned,
                item.target_certificate.returned),
            item.source_certificate.returned
            + item.target_certificate.returned,
            item.source_certificate.flexible_distance
            + item.target_certificate.flexible_distance,
            item.moved_order, item.new_vehicle_id,
            item.source_suffix, item.target_suffix))


def depot_available_time(returned: float, turnaround: float) -> float:
    if turnaround < 0:
        raise ValueError("turnaround must be nonnegative")
    return returned + turnaround
