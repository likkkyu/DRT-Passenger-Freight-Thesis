"""Stage 1. Pure, strict planar route evaluation. Hours, kilometres, persons and kg."""
from dataclasses import dataclass
from math import dist, isfinite


class Invalid(ValueError):
    """The original trajectory is retained by the caller. Never silently repair it."""


def require(condition, message):
    if not condition:
        raise Invalid(message)


@dataclass(frozen=True)
class Scenario:
    n: int
    cap: int
    priority: str = 'total'
    weights: tuple = (1., 1., 1.)  # explicit sensitivity scenario, not fitted prices

    tie: str = 'physical'

    def __post_init__(self):
        require(type(self.n) is int and self.n >= 4, 'order count')
        require(type(self.cap) is int and 1 <= self.cap <= self.n, 'dispatch limit')
        require(self.tie in ('physical','ontime'), 'tie policy')
        require(self.priority in ('total', 'passenger'), 'priority')
        require(len(self.weights) == 3 and all(isfinite(w) and w >= 0 for w in self.weights)
                and isfinite(sum(self.weights)) and sum(self.weights) > 0, 'weights')

    def limits(self):
        # 3 hours/trip, 25 km/h; maximum total lateness is bounded by the six-hour day.
        return (self.cap * 75 * .18 * (1 + (65*15 + 20)/10000), 360*self.n, self.cap)


def cargo_fee(minutes):
    require(isfinite(minutes) and minutes >= 0, 'lateness')
    return .06*minutes + .12*max(0, minutes-30) + .18*max(0, minutes-60)


def score(row, spec):
    """One rejected order dominates secondary differences for a single feasible solution."""
    require(row['n'] == spec.n and row['cap'] == spec.cap, 'wrong scenario')
    ratios = [v/u for v, u in zip((row['energy_kwh'], row['cargo_late_min'], row['trips']), spec.limits())]
    require(all(0 <= x <= 1 + 1e-10 for x in ratios), 'physical bound')
    secondary = sum(w*x for w, x in zip(spec.weights, ratios))/(1+sum(spec.weights))
    if spec.tie == 'ontime':
        require(tuple(spec.weights)==(1.,1.,1.),'do not mix weights and lexicographic tie-break')
        require(0 <= row['cargo_late'] <= spec.n, 'late count')
        # Mixed-radix tie-break. No estimated currency or utility weights.
        trip_fraction = (row['trips']+row['energy_kwh']/(1+spec.limits()[0]))/(spec.cap+1)
        secondary = (row['cargo_late']+trip_fraction)/(spec.n+1)
    require(0 <= secondary < 1, 'secondary range')
    if spec.priority == 'passenger':
        return row['pax_rejected'] + (row['cargo_rejected'] + secondary)/(spec.n+1)
    return row['rejected'] + secondary


def legacy(row, p):
    """Only for reconciliation with the archived, frozen historical objective."""
    require(p['graph_size'] == row['n'] and p['num_vehicles'] == row['cap'], 'profile mismatch')
    return (row['energy_kwh']/p['energy_cost_raw'] +
            2.5*(.6*row['pax_late_min']/p['passenger_delivery_delay_cost_raw'] +
                 cargo_fee(row['cargo_late_min'])/p['cargo_delay_cost_raw']) +
            60*row['trips']/p['vehicle_cost_norm'] + 575*row['rejected'])


def check_sample(s, n):
    require(not any(k.startswith('road_') for k in s), 'planar instances only')
    require(len(s['loc']) == len(s['time_windows']) == len(s['node_type']) ==
            len(s['demand_passenger']) == len(s['demand_cargo']) == 2*n, 'shape')
    require(all(len(x) == 2 and all(isfinite(y) and 0 <= y <= 1 for y in x)
                for x in [s['depot'], *s['loc']]), 'coordinates')
    require(all(isfinite(a) and isfinite(b) and 10 <= a <= b <= 16
                for a, b in s['time_windows']), 'time windows')
    loads = []
    for i in range(n):
        tp = s['node_type'][i]
        require(tp in (0, 1) and tp == s['node_type'][n+i], 'pair type')
        q = []
        for field, limit in [('demand_passenger', 15), ('demand_cargo', 20)]:
            x, y = s[field][i]*limit, s[field][n+i]*limit
            require(isfinite(x) and isfinite(y) and abs(x-round(x)) < 1e-5 and abs(x+y) < 1e-5,
                    'pair quantity')
            q.append(round(x))
        h, f = q
        require((1 <= h <= 4 and f == 0) if tp else (h == 0 and 1 <= f <= 3), 'demand')
        loads.append((h, f))
    return loads


def evaluate(s, actions, spec, committed=()):
    """IDs 1..n, dropoff i+n, 0 depot, 2n+1 explicit rejection by earliest pickup deadline."""
    n = spec.n
    loads = check_sample(s, n)
    tw = s['time_windows']
    xy = [s['depot'], *s['loc']]
    pax = {i for i, (h, _) in enumerate(loads, 1) if h}
    mandatory = set(committed)
    require(mandatory <= pax, 'unknown passenger commitment')
    pending = set(range(1, n+1))
    onboard, served, rejected = {}, set(), set()
    h = f = previous = count = trips = late_orders = 0
    km = kwh = pax_late = freight_late = 0.
    rides, departures, returns = {}, [], []
    eps = 1e-12  # hours, numerical round-off only
    for a in actions:
        require(type(a) is int and 0 <= a <= 2*n+1, 'action')
        if a == 2*n+1:
            require(previous == 0 and pending, 'invalid rejection')
            i = min(pending, key=lambda j: (tw[j-1][1], j))
            require(i not in mandatory, 'committed passenger rejected')
            pending.remove(i)
            rejected.add(i)
            continue
        if not previous and a == 0:
            require(not pending, 'depot loop')
            continue  # right padding of an already complete batch row
        length = 10*dist(xy[previous], xy[a])
        if not previous:
            require(a in pending, 'first pickup')
            trips += 1
            require(trips <= spec.cap, 'dispatch limit')
            clock = departure = max(10., tw[a-1][0] - length/25)
            departures.append(departure)
        km += length
        kwh += length*.18*(1+(65*h+f)/10000)
        arrival = clock + length/25
        previous = a
        if a == 0:
            require(not onboard and h == f == 0, 'return with load')
            require(count >= 4, 'underfilled trip')
            require(arrival <= 16+eps, 'late return')
            require(arrival <= departure+3+eps, 'trip overtime')
            returns.append(arrival)
            count = 0
            continue
        i = (a-1) % n + 1
        start = max(arrival, tw[a-1][0])
        clock = start+.05
        require(clock <= 16+eps, 'service past close')
        dh, df = loads[i-1]
        if a <= n:
            require(i in pending, 'duplicate or rejected pickup')
            require(start <= tw[a-1][1]+eps, 'pickup late')
            pending.remove(i)
            onboard[i] = clock
            h, f = h+dh, f+df
            require(h <= 15 and f <= 20 and len(onboard) <= 6, 'capacity')
        else:
            require(i in onboard, 'unpaired delivery')
            ride = start-onboard.pop(i)
            late = max(0., arrival-tw[a-1][1])*60
            if i in pax:
                require(ride <= 70/60+eps, 'passenger ride')
                require(ride <= .5+10*dist(xy[i], xy[a])/25+eps, 'passenger detour')
                pax_late += late
                rides[i] = ride*60
            else:
                freight_late += late
                late_orders += int(late > 0)
            h, f = h-dh, f-df
            served.add(i)
            count += 1
    require(not previous and not onboard, 'open route')
    require(not pending and len(served)+len(rejected) == n, 'unresolved orders')
    require(mandatory <= served, 'missing commitment')
    require(pax_late <= 1e-10, 'passenger window outside planar protocol')
    record = dict(n=n, cap=spec.cap, trips=trips, km=km, energy_kwh=kwh,
                  pax_late_min=pax_late, cargo_late_min=freight_late, cargo_late=late_orders,
                  pax=len(served & pax), cargo=len(served-pax), cargo_ontime=len(served-pax)-late_orders,
                  pax_rejected=len(pax & rejected), cargo_rejected=len(rejected-pax), rejected=len(rejected),
                  rejected_ids=sorted(rejected), ride_minutes=rides, departures=departures, returns=returns,
                  scenario_electricity=kwh, scenario_dispatch=20*trips,
                  scenario_cargo_fee=cargo_fee(freight_late), scenario_passenger_fee=.6*pax_late)
    record['loss_cost'] = score(record, spec)
    return record
