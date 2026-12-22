"""Independent SCIP time model for weighted selection from a supplied trip pool.

Candidate visits are fixed. The model jointly chooses trips, schedules service,
and chains trips; shared orders are allowed in the pool, but served at most once.
"""

from pyscipopt import Model, quicksum

from chain_timing import audit_chain


def solve_trip_pool(trips, order_sets, cap, turnaround, closing, seconds=20.):
    n = len(trips)
    if len(order_sets) != n or any(not t.stops or t.back + sum(s.travel + s.service for s in t.stops) <= 0 for t in trips):
        raise ValueError("Expected positive-duration trips with known order sets")
    if any(not orders or len(orders) != len(set(orders)) for orders in order_sets):
        raise ValueError("Each candidate must have a nonempty and unique order set")
    m = Model("fleet_trip_oracle")
    m.hideOutput()
    m.setRealParam("limits/time", seconds)
    m.setRealParam("numerics/feastol", 1e-9)
    m.setIntParam("parallel/maxnthreads", 1)
    used = [m.addVar(vtype="B") for _ in trips]
    first = [m.addVar(vtype="B") for _ in trips]
    last = [m.addVar(vtype="B") for _ in trips]
    arcs = {(i, j): m.addVar(vtype="B") for i in range(n) for j in range(n) if i != j}
    dep = [m.addVar(lb=0, ub=closing) for _ in trips]
    ret = [m.addVar(lb=0, ub=closing) for _ in trips]
    starts = [[m.addVar(lb=0, ub=closing) for _ in t.stops] for t in trips]

    def when(expression, active):
        m.addConsIndicator(expression, binvar=active)

    for i, trip in enumerate(trips):
        m.addCons(first[i] + quicksum(arcs[j, i] for j in range(n) if i != j) == used[i])
        m.addCons(last[i] + quicksum(arcs[i, j] for j in range(n) if i != j) == used[i])
        when(-dep[i] <= -trip.departure_window[0], used[i])
        when(dep[i] <= trip.departure_window[1], used[i])
        when(ret[i] - dep[i] <= trip.max_duration, used[i])
        ready = dep[i]
        for stop, start in zip(trip.stops, starts[i]):
            moving = m.addVar(vtype="B")
            waiting = m.addVar(vtype="B")
            m.addCons(moving + waiting == used[i])
            when(ready - start <= -stop.travel, used[i])
            when(-start <= -stop.earliest, used[i])
            when(start - ready <= stop.travel, moving)
            when(start <= stop.earliest, waiting)
            if stop.latest is not None:
                when(start <= stop.latest, used[i])
            ready = start + stop.service
        when(ret[i] - ready <= trip.back, used[i])
        when(ready - ret[i] <= -trip.back, used[i])
        for p, d, limit in trip.rides:
            when(starts[i][d] - starts[i][p] <= limit + trip.stops[p].service, used[i])
    for (i, j), arc in arcs.items():
        when(ret[i] - dep[j] <= -turnaround, arc)
    for order in set().union(*map(set, order_sets)):
        m.addCons(quicksum(used[i] for i, orders in enumerate(order_sets) if order in orders) <= 1)
    m.addCons(quicksum(first) <= cap)
    base = n + 1
    m.setObjective(quicksum((base ** 2 * len(orders) - 1) * y for orders, y in zip(order_sets, used))
                   - base * quicksum(first), "maximize")
    m.optimize()
    result = dict(status=str(m.getStatus()), seconds=m.getSolvingTime(), upper_bound=m.getDualbound())
    if not m.getNSols():
        return result
    sol = m.getBestSol()
    chains = []
    successor = {i: j for (i, j), a in arcs.items() if sol[a] > .5}
    for i in range(n):
        if sol[first[i]] <= .5:
            continue
        chain = []
        while i is not None:
            chain.append((i, (sol[dep[i]], tuple(sol[s] for s in starts[i]), sol[ret[i]])))
            i = successor.get(i)
        audit_chain([trips[j] for j, _ in chain], [timing for _, timing in chain],
                    turnaround, closing, tolerance=1e-7)
        chains.append(chain)
    indices = sorted(j for chain in chains for j, _ in chain)
    if indices != [i for i in range(n) if sol[used[i]] > .5] or len(chains) > cap:
        raise ValueError("SCIP chain extraction disagrees with selected trips")
    orders = [o for i in indices for o in order_sets[i]]
    if len(orders) != len(set(orders)):
        raise ValueError("SCIP served duplicate orders")
    result.update(score=[len(orders), -len(chains), -len(indices)], chains=chains,
                  objective=m.getSolObjVal(sol))
    return result
