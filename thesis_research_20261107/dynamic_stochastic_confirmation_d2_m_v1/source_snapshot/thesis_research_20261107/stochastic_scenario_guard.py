"""Bounded conditional-scenario screen for first-service promises."""

from dataclasses import dataclass
import hashlib
import json
import math


@dataclass(frozen=True)
class ScenarioGuardConfig:
    scenarios: int = 64
    minimum_successes: int = 61
    maximum_active_candidates: int = 8
    maximum_background_candidates: int = 4
    time_limit_seconds: float = 5.0
    risk_seed: int = 20261112

    def __post_init__(self):
        if self.scenarios < 1:
            raise ValueError("scenario count must be positive")
        if not 1 <= self.minimum_successes <= self.scenarios:
            raise ValueError("invalid scenario success threshold")
        if self.maximum_active_candidates < 1:
            raise ValueError("active candidate limit must be positive")
        if self.maximum_background_candidates < 1:
            raise ValueError("background candidate limit must be positive")
        if self.time_limit_seconds <= 0:
            raise ValueError("scenario time limit must be positive")


class ConditionalScenarioGuard:
    """Empirical marginal-service screen with Gaussian block updating.

    The class only observes realized multipliers.  It never receives the
    execution generator's latent common shock, so future scenarios are
    conditional on information available to the dispatcher.
    """

    def __init__(self, coefficient_of_variation, correlation, block_minutes,
                 case_seed, execution_replication, config=None):
        if coefficient_of_variation <= 0:
            raise ValueError("scenario guard requires stochastic travel")
        if not 0 <= correlation < 1:
            raise ValueError("scenario guard requires correlation in [0, 1)")
        if block_minutes <= 0:
            raise ValueError("block length must be positive")
        self.cv = float(coefficient_of_variation)
        self.correlation = float(correlation)
        self.block_minutes = float(block_minutes)
        self.case_seed = int(case_seed)
        self.execution_replication = int(execution_replication)
        self.config = config or ScenarioGuardConfig()
        self.sigma = math.sqrt(math.log1p(self.cv ** 2))
        self.observations = {}

    def _normal(self, namespace, *parts):
        payload = json.dumps([
            int(self.config.risk_seed), self.case_seed,
            self.execution_replication, namespace, *parts,
        ], separators=(",", ":"), ensure_ascii=True).encode("ascii")
        digest = hashlib.sha256(payload).digest()
        scale = float(1 << 64)
        u1 = (int.from_bytes(digest[:8], "big") + 0.5) / scale
        u2 = (int.from_bytes(digest[8:16], "big") + 0.5) / scale
        return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)

    def observe(self, block, multiplier):
        multiplier = float(multiplier)
        if multiplier <= 0:
            raise ValueError("observed travel multiplier must be positive")
        standardized = (math.log(multiplier) + 0.5 * self.sigma ** 2) / self.sigma
        self.observations.setdefault(int(block), []).append(standardized)

    def posterior(self, block):
        values = self.observations.get(int(block), ())
        if not values or self.correlation == 0:
            return 0.0, 1.0
        precision_increment = self.correlation / (1.0 - self.correlation)
        variance = 1.0 / (1.0 + len(values) * precision_increment)
        mean = (variance * math.sqrt(self.correlation)
                / (1.0 - self.correlation) * sum(values))
        return mean, variance

    def common_normal(self, decision, scenario, block):
        mean, variance = self.posterior(block)
        innovation = self._normal("risk_block", int(decision), int(scenario),
                                  int(block))
        return mean + math.sqrt(variance) * innovation

    def travel_multiplier(self, decision, scenario, block, source, target,
                          occurrence):
        common = self.common_normal(decision, scenario, block)
        leg = self._normal(
            "risk_leg", int(decision), int(scenario), int(block),
            int(source), int(target), int(occurrence))
        shock = (math.sqrt(self.correlation) * common
                 + math.sqrt(1.0 - self.correlation) * leg)
        return math.exp(-0.5 * self.sigma ** 2 + self.sigma * shock)

    def evaluate(self, engine, sample, state, nodes, projection,
                 service_promises, request_statuses, new_order,
                 budget, tolerance, decision):
        """Return empirical per-service reliability for one suffix."""
        n = engine.n
        node_set = set(nodes)
        bounds = {}
        orders = set(state.required)
        if new_order is not None:
            orders.add(int(new_order))
        for order in sorted(orders):
            if order == new_order:
                promise = projection.get(order)
            else:
                promise = service_promises.get(order)
            if promise is None:
                continue
            status = request_statuses.get(order)
            if order == new_order or status == "accepted":
                pickup = promise.get("pickup_start")
                if order in node_set and pickup is not None:
                    bounds[(order, "pickup_start")] = float(pickup) + budget + tolerance
            if order == new_order or status in {"accepted", "onboard"}:
                delivery = promise.get("delivery_arrival")
                if order + n in node_set and delivery is not None:
                    bounds[(order, "delivery_arrival")] = (
                        float(delivery) + budget + tolerance)
        if not bounds:
            return {"passed": True, "successes": {}, "minimum_rate": 1.0,
                    "joint_successes": self.config.scenarios}

        successes = {key: 0 for key in bounds}
        joint_successes = 0
        service = 60.0 * engine.c["SERVICE_TIME"]
        opening = engine.c["OPERATION_START"]

        for scenario in range(self.config.scenarios):
            now = float(state.ready_time)
            source = int(state.node)
            scenario_passed = True
            occurrence = {}
            for node in nodes:
                node = int(node)
                block = math.floor(now / self.block_minutes)
                arc = (source, node)
                index = occurrence.get(arc, 0)
                occurrence[arc] = index + 1
                nominal = (60.0 * engine.distance[source][node]
                           / engine.c["VEHICLE_SPEED"])
                multiplier = self.travel_multiplier(
                    decision, scenario, block, source, node, index)
                arrival = now + nominal * multiplier
                early = (float(sample["time_windows"][node - 1][0])
                         - opening) * 60.0
                start = max(arrival, early)
                order = (node - 1) % n + 1
                metric = "pickup_start" if node <= n else "delivery_arrival"
                actual = start if node <= n else arrival
                key = (order, metric)
                if key in bounds:
                    on_time = actual <= bounds[key] + 1e-9
                    successes[key] += int(on_time)
                    scenario_passed = scenario_passed and on_time
                now = start + service
                source = node
            joint_successes += int(scenario_passed)

        minimum = min(successes.values())
        return {
            "passed": minimum >= self.config.minimum_successes,
            "successes": {f"{order}:{metric}": value
                          for (order, metric), value in successes.items()},
            "minimum_rate": minimum / self.config.scenarios,
            "joint_successes": joint_successes,
        }
