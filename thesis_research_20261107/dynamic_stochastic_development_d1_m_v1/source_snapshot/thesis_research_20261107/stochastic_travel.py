"""Deterministic-key stochastic travel fields for dynamic execution tests."""

from dataclasses import dataclass
import hashlib
import json
import math


@dataclass(frozen=True)
class TravelDraw:
    nominal: float
    actual: float
    multiplier: float
    block: int
    common_normal: float
    leg_normal: float


@dataclass(frozen=True)
class LognormalTravelField:
    """Mean-one lognormal travel multiplier with a shared block shock.

    Random values are functions of semantic keys rather than draw order.  This
    keeps a physical leg reproducible when another policy evaluates a different
    number of candidates or visits unrelated legs.
    """

    case_seed: int
    replication: int
    coefficient_of_variation: float
    correlation: float = 0.5
    block_minutes: float = 30.0

    def __post_init__(self):
        if self.coefficient_of_variation < 0:
            raise ValueError("coefficient of variation must be nonnegative")
        if not 0 <= self.correlation <= 1:
            raise ValueError("correlation must lie in [0, 1]")
        if self.block_minutes <= 0:
            raise ValueError("block length must be positive")

    @property
    def enabled(self):
        return self.coefficient_of_variation > 0

    def _normal(self, namespace, *parts):
        payload = json.dumps(
            [int(self.case_seed), int(self.replication), namespace, *parts],
            separators=(",", ":"), ensure_ascii=True).encode("ascii")
        digest = hashlib.sha256(payload).digest()
        scale = float(1 << 64)
        u1 = (int.from_bytes(digest[:8], "big") + 0.5) / scale
        u2 = (int.from_bytes(digest[8:16], "big") + 0.5) / scale
        return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)

    def draw(self, nominal, departure, source, target, vehicle, trip,
             traversal_index):
        nominal = float(nominal)
        if nominal < 0:
            raise ValueError("nominal travel time must be nonnegative")
        block = math.floor(float(departure) / self.block_minutes)
        if not self.enabled or nominal == 0:
            return TravelDraw(nominal, nominal, 1.0, block, 0.0, 0.0)
        common = self._normal("block", block)
        leg = self._normal(
            "leg", block, int(source), int(target), int(vehicle), int(trip),
            int(traversal_index))
        sigma = math.sqrt(math.log1p(self.coefficient_of_variation ** 2))
        shock = (math.sqrt(self.correlation) * common
                 + math.sqrt(1.0 - self.correlation) * leg)
        multiplier = math.exp(-0.5 * sigma ** 2 + sigma * shock)
        return TravelDraw(
            nominal, nominal * multiplier, multiplier, block, common, leg)
