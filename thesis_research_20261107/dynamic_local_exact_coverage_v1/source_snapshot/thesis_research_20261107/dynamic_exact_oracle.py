"""Exact tiny-state oracle for a two-vehicle rolling decision.

The oracle is deliberately exponential and is only a correctness reference for
small projected states.  Executed operations and the currently committed next
operation must already have been projected into each ``VehicleState``.  Onboard
orders remain on their named vehicle; accepted but unpicked orders and one new
order may be assigned to either vehicle.  Every precedence-feasible suffix is
then replayed under the complete physical model.
"""

from dataclasses import dataclass, replace
import itertools

from dynamic_suffix import (InfeasibleSuffix, SuffixCertificate, SuffixPlan,
                            VehicleState, replay_suffix)


@dataclass(frozen=True)
class ExactTwoVehicleOption:
    new_vehicle_id: int
    vehicle_a_orders: tuple[int, ...]
    vehicle_b_orders: tuple[int, ...]
    vehicle_a_suffix: tuple[int, ...]
    vehicle_b_suffix: tuple[int, ...]
    vehicle_a_certificate: SuffixCertificate
    vehicle_b_certificate: SuffixCertificate


def _precedence_sequences(n, onboard, unpicked, max_nodes):
    """Yield all node permutations with pickup before delivery."""
    onboard = frozenset(onboard)
    unpicked = frozenset(unpicked)
    nodes = tuple(sorted(unpicked)) + tuple(
        order + n for order in sorted(onboard | unpicked))
    if len(nodes) > max_nodes:
        raise ValueError("exact oracle node limit exceeded")

    def visit(prefix, remaining, picked):
        if not remaining:
            yield tuple(prefix)
            return
        for node in sorted(remaining):
            if node > n and node - n not in onboard | picked:
                continue
            next_picked = picked | ({node} if node <= n else set())
            yield from visit(prefix + [node], remaining - {node}, next_picked)

    yield from visit([], set(nodes), set())


def exact_two_vehicle_options(engine, state_a: VehicleState, plan_a: SuffixPlan,
                              state_b: VehicleState, plan_b: SuffixPlan,
                              new_order: int, minimum_orders: int = 4,
                              max_total_nodes: int = 10):
    """Enumerate the exact feasible two-vehicle decision for a tiny state.

    This reference allows every accepted-unpicked order appearing as a complete
    pickup-delivery pair in either suffix to change vehicle.  Orders already
    onboard never change vehicle.  The new order must be accepted by one of the
    two vehicles.  Results are ranked by maximum return, summed return, distance,
    vehicle assignment, and node tuples.
    """
    if plan_a.next_node is not None or plan_b.next_node is not None:
        raise ValueError("project each committed operation before exact search")
    if state_a.vehicle_id == state_b.vehicle_id:
        raise ValueError("the two exact-oracle vehicles must differ")
    n = engine.n
    if not 1 <= new_order <= n:
        raise ValueError("invalid new order")

    onboard_a = {item.order for item in state_a.onboard}
    onboard_b = {item.order for item in state_b.onboard}
    if onboard_a & onboard_b:
        raise ValueError("an onboard order appears on both vehicles")

    def complete_unpicked(state, plan):
        future = set(plan.flexible)
        return {order for order in state.required
                if order not in state.completed
                and order not in {item.order for item in state.onboard}
                and order in future and order + n in future}

    old_a = complete_unpicked(state_a, plan_a)
    old_b = complete_unpicked(state_b, plan_b)
    movable = tuple(sorted(old_a | old_b))
    if old_a & old_b:
        raise ValueError("an accepted-unpicked order appears on both vehicles")
    if (new_order in set(movable) | onboard_a | onboard_b
            | set(state_a.completed) | set(state_b.completed)):
        return []

    represented_a = set(itertools.chain(
        onboard_a, old_a, (node - n for node in plan_a.flexible if node > n)))
    represented_b = set(itertools.chain(
        onboard_b, old_b, (node - n for node in plan_b.flexible if node > n)))
    if any((node - 1) % n + 1 not in represented_a for node in plan_a.flexible):
        raise ValueError("vehicle A suffix contains an unexplained order")
    if any((node - 1) % n + 1 not in represented_b for node in plan_b.flexible):
        raise ValueError("vehicle B suffix contains an unexplained order")

    total_future_nodes = (len(onboard_a) + len(onboard_b)
                          + 2 * (len(movable) + 1))
    if total_future_nodes > max_total_nodes:
        raise ValueError("exact oracle total node limit exceeded")

    preserved_a = set(state_a.required) - set(movable)
    preserved_b = set(state_b.required) - set(movable)
    options = []
    decision_orders = movable + (new_order,)
    for assignment in itertools.product((0, 1), repeat=len(decision_orders)):
        assigned_a = {order for order, side in zip(decision_orders, assignment)
                      if side == 0}
        assigned_b = set(decision_orders) - assigned_a
        trial_a = replace(
            state_a, required=tuple(sorted(preserved_a | assigned_a)))
        trial_b = replace(
            state_b, required=tuple(sorted(preserved_b | assigned_b)))
        feasible_a = []
        for suffix in _precedence_sequences(
                n, onboard_a, assigned_a, max_total_nodes):
            try:
                certificate = replay_suffix(
                    engine, trial_a, SuffixPlan(None, None, suffix),
                    minimum_orders)
            except InfeasibleSuffix:
                continue
            feasible_a.append((suffix, certificate))
        if not feasible_a:
            continue
        feasible_b = []
        for suffix in _precedence_sequences(
                n, onboard_b, assigned_b, max_total_nodes):
            try:
                certificate = replay_suffix(
                    engine, trial_b, SuffixPlan(None, None, suffix),
                    minimum_orders)
            except InfeasibleSuffix:
                continue
            feasible_b.append((suffix, certificate))
        for (suffix_a, certificate_a), (suffix_b, certificate_b) in (
                itertools.product(feasible_a, feasible_b)):
            options.append(ExactTwoVehicleOption(
                state_a.vehicle_id if new_order in assigned_a
                else state_b.vehicle_id,
                tuple(sorted(assigned_a)), tuple(sorted(assigned_b)),
                suffix_a, suffix_b, certificate_a, certificate_b))

    return sorted(options, key=lambda item: (
        max(item.vehicle_a_certificate.returned,
            item.vehicle_b_certificate.returned),
        item.vehicle_a_certificate.returned
        + item.vehicle_b_certificate.returned,
        item.vehicle_a_certificate.flexible_distance
        + item.vehicle_b_certificate.flexible_distance,
        item.new_vehicle_id, item.vehicle_a_orders, item.vehicle_b_orders,
        item.vehicle_a_suffix, item.vehicle_b_suffix))
