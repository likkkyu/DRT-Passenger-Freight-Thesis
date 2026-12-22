"""Cooperative wall-clock search limit and a same-vehicle reoptimization baseline."""

from dataclasses import replace
import math
import time

from dynamic_events import DynamicSimulator
from dynamic_suffix import SuffixPlan, relocate_existing_pair_options


class BudgetedDynamicSimulator(DynamicSimulator):
    """Share one budget across depot construction, active search and pool refresh.

    Checks run between candidate replays. A started replay and atomic commit
    may finish after the cutoff. Terminal answers and dispatch of previously
    accepted trips still run outside the timed decision epoch.
    """

    def __init__(self, *args, epoch_seconds, local_reoptimization=False,
                 clock=time.perf_counter, **kwargs):
        if not math.isfinite(epoch_seconds) or epoch_seconds <= 0:
            raise ValueError("epoch_seconds must be finite and positive")
        self.epoch_budget_seconds = epoch_seconds
        self.local_reoptimization = local_reoptimization
        self._wall_clock = clock
        self.epoch_timings = []
        self._deadline = None
        self._truncated = False
        super().__init__(*args, **kwargs)

    def _within_epoch(self):
        if self._wall_clock() < self._deadline:
            return True
        self._truncated = True
        return False

    def _decision_epoch(self, now):
        if (self.admission != "hold_50" or self.scheduling != "earliest"
                or self.policy not in {"locked", "insertion", "resequence"}
                or self.commitment_guard or self.commitment_diagnostics
                or self.traffic_field is not None):
            raise ValueError("this experiment requires nominal hold_50 scheduling")
        if self.local_reoptimization and (self.policy != "resequence"
                                          or self.plan_pool_size != 1):
            raise ValueError("the baseline uses resequence with one retained plan")
        start = self._wall_clock()
        self._deadline = start + self.epoch_budget_seconds
        self.keep_searching = self._within_epoch
        self._truncated = False
        try:
            super()._decision_epoch(now)
        finally:
            elapsed = self._wall_clock() - start
            self.epoch_timings.append(dict(
                time=now, elapsed_seconds=elapsed, search_truncated=self._truncated))
            self._deadline = None
            self.keep_searching = None

    def _active_options(self, state, plan, order):
        if not self.local_reoptimization:
            return super()._active_options(state, plan, order)

        # Spend at most half of the remaining time at this vehicle on initial
        # D2 seeds. The rest permits repeated best-first moves in the wider
        # neighborhood. The candidate still carries a full replay certificate.
        start = self._wall_clock()
        seed_deadline = start + max(0., self._deadline - start) / 2
        self.keep_searching = lambda: self._within_epoch() and self._wall_clock() < seed_deadline
        try:
            initial = super()._active_options(state, plan, order)
        finally:
            self.keep_searching = self._within_epoch
        if not initial:
            return initial

        state = replace(state, required=tuple(sorted({*state.required, order})))
        options = {item[2]: item for item in initial}
        expanded = set()
        while self._within_epoch():
            retained = sorted(options.values(), key=lambda item: item[:3])[:4]
            seed = next((item for item in retained if item[2] not in expanded), None)
            if seed is None:
                break
            expanded.add(seed[2])
            for item in relocate_existing_pair_options(
                    self.engine, state, SuffixPlan(None, None, seed[2]),
                    self.minimum_orders, keep_searching=self._within_epoch):
                options.setdefault(item[2], item)
        return sorted(options.values(), key=lambda item: item[:3])
