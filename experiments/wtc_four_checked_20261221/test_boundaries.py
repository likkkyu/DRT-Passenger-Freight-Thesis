"""Synthetic unit tests for the shared route audit. These are never benchmark cases.

Run with python3 -B experiments/wtc_four_checked_20261221/test_boundaries.py -v
from the project root. Isolate each limit with artificial positions and windows.
Only the normalization coefficients are read from the N25 experiment.
"""
import unittest

from protocol import config, replay


SECOND = 1 / 3600
PROFILE = config(25)['profile']


def fixture(n=4, passengers=None, kg=1):
    """Coordinates in normalized units. Order IDs start at 1."""
    passengers = passengers or {}
    h = [passengers.get(i, 0) / 15 for i in range(1, n + 1)]
    f = [0.0 if people else kg / 20 for people in h]
    return dict(depot=[0., 0.], loc=[[0., 0.] for _ in range(2 * n)],
                node_type=[int(x > 0) for x in h] * 2,
                demand_passenger=h + [-x for x in h],
                demand_cargo=f + [-x for x in f],
                time_windows=[[10., 16.] for _ in range(2 * n)])


def trip(n, orders):
    return [a for i in orders for a in (i, i + n)] + [0]


def check(sample, sequence):
    return replay(sample, sequence, len(sample['loc']) // 2, PROFILE)


class RouteBoundaries(unittest.TestCase):
    def invalid(self, sample, sequence):
        with self.assertRaises(AssertionError):
            check(sample, sequence)

    def test_pair_order_uniqueness_and_empty_return(self):
        s = fixture()
        good = trip(4, [1, 2, 3, 4])
        self.assertEqual(check(s, good)['total'], 4)
        for bad in ([5, 1] + good[2:], [1] + good, [1, 5, 5] + good[2:],
                    [1, 0, 5] + good[2:], good[:-1], good + [0], [10] + good):
            with self.subTest(sequence=bad):
                self.invalid(s, bad)

    def test_minimum_four_including_last_trip(self):
        s = fixture(8)
        first = trip(8, [1, 2, 3, 4])
        self.assertEqual(check(s, first + trip(8, [5, 6, 7, 8]))['trips4'], 2)
        self.invalid(s, first + trip(8, [5, 6, 7]) + [17])
        self.invalid(s, trip(8, [1, 2, 3]) + trip(8, [4, 5, 6, 7, 8]))

    def test_vehicle_ceiling(self):
        s = fixture(25)
        five = sum((trip(25, range(i, i + 4)) for i in range(1, 21, 4)), [])
        self.assertEqual(check(s, five + [51] * 5)['trips'], 5)
        self.invalid(s, five + trip(25, [21, 22, 23, 24]) + [51])

    def test_reject_earliest_deadline_then_smallest_id(self):
        s = fixture(5)
        s['time_windows'][1][1] = s['time_windows'][3][1] = 11.
        good = [11] + trip(5, [1, 3, 4, 5])
        self.assertEqual(check(s, good)['unserved'], 1)
        self.invalid(s, [11] + trip(5, [1, 2, 3, 5]))
        self.invalid(s, trip(5, [1, 3, 4, 5]))
        self.invalid(s, good + [11])
        self.invalid(s, [1, 6, 11] + trip(5, [3, 4, 5]))
        self.invalid(s, [1, 11, 6] + trip(5, [3, 4, 5]))
        self.assertEqual(check(s, [11] * 5)['objective'], 5 * 575)

    def test_passenger_capacity(self):
        route = list(range(1, 9)) + [0]
        full = {1: 4, 2: 4, 3: 4, 4: 3}
        self.assertEqual(check(fixture(passengers=full), route)['passenger'], 4)
        self.invalid(fixture(passengers={**full, 4: 4}), route)

    def test_open_orders_and_cargo_units(self):
        # At most 6 * 3 = 18 kg in the data, below the 20 kg cargo compartment.
        route = list(range(1, 13)) + [0]
        self.assertEqual(check(fixture(6, kg=3), route)['cargo'], 6)
        self.invalid(fixture(6, kg=4), route)  # outside the per-order data domain
        self.invalid(fixture(7), list(range(1, 15)) + [0])  # only 7 kg

    def test_hard_pickup_windows_for_both_classes(self):
        for passengers in ({}, {2: 1}):
            with self.subTest(passenger=bool(passengers)):
                s = fixture(passengers=passengers)
                route = trip(4, [1, 2, 3, 4])
                s['time_windows'][1][1] = 10.10  # two three-minute services
                self.assertAlmostEqual(check(s, route)['margin_secs'], 0., places=6)
                s['time_windows'][1][1] -= SECOND
                self.invalid(s, route)

    def test_excess_ride_includes_wait_before_drop_service(self):
        s = fixture(passengers={1: 1})
        route = trip(4, [1, 2, 3, 4])
        s['loc'][4] = [.25, 0.]  # six minutes direct
        s['time_windows'][4][0] = 10.05 + .10 + .50
        self.assertAlmostEqual(check(s, route)['margin_secs'], 0., places=6)
        s['time_windows'][4][0] += SECOND
        self.invalid(s, route)

    def test_seventy_minute_ride_limit_in_isolation(self):
        # The 10 km square makes direct + 30 tighter than 70. Only this test
        # extends the geometry to isolate the independent total ride limit.
        s = fixture(passengers={1: 1})
        for index in range(1, 8):
            s['loc'][index] = [1.75, 0.]  # 42 minutes direct
        route = trip(4, [1, 2, 3, 4])
        s['time_windows'][4][0] = 10.05 + 70 / 60
        self.assertAlmostEqual(check(s, route)['margin_secs'], 0., places=6)
        s['time_windows'][4][0] += SECOND
        self.invalid(s, route)

    def test_trip_clock_and_operating_end_include_return(self):
        for first, end in [(11., 13.9), (14., 16.)]:
            with self.subTest(first_pickup=first):
                s = fixture()
                # Six minutes each way. The first trip departs at 10:54 so
                # the tight return is 13:54. The later trip must return by 16.
                s['loc'][0] = s['loc'][7] = [.25, 0.]
                s['time_windows'][0][0] = first
                s['time_windows'][7][0] = end - .05 - .10
                route = trip(4, [1, 2, 3, 4])
                self.assertAlmostEqual(check(s, route)['margin_secs'], 0., places=6)
                s['time_windows'][7][0] += SECOND
                self.invalid(s, route)

    def test_soft_cargo_lateness_is_priced_across_orders(self):
        route = list(range(1, 9)) + [0]
        for minutes, charge in [(30, 1.8), (60, 7.2), (90, 18.)]:
            with self.subTest(total_minutes=minutes):
                s = fixture()
                s['time_windows'][2][0] = 11.5
                # First two deliveries arrive at 11:36 and 11:39.
                for index, arrival in [(4, 11.60), (5, 11.65)]:
                    s['time_windows'][index][1] = arrival - minutes / 120
                out = check(s, route)
                self.assertEqual((out['total'], out['ontime_cargo']), (4, 2))
                self.assertAlmostEqual(out['cargo_late_min'], minutes)
                expected = 60 / PROFILE['vehicle_cost_norm'] + 2.5 * charge / PROFILE['cargo_delay_cost_raw']
                self.assertAlmostEqual(out['objective'], expected)

    def test_lateness_tiers_persist_across_trips(self):
        s = fixture(8)
        for offset in (0, 4):
            s['time_windows'][offset + 2][0] = 11.5
            s['time_windows'][offset + 8][1] = 11.1
        out = check(s, [1, 2, 3, 4, 9, 10, 11, 12, 0, 5, 6, 7, 8, 13, 14, 15, 16, 0])
        self.assertAlmostEqual(out['cargo_late_min'], 60.)
        expected = 120 / PROFILE['vehicle_cost_norm'] + 2.5 * 7.2 / PROFILE['cargo_delay_cost_raw']
        self.assertAlmostEqual(out['objective'], expected)

    def test_load_weighted_energy_and_co_travel(self):
        s = fixture(passengers={1: 2}, kg=3)
        s['loc'] = [[x, 0.] for x in [.1, .1, .3, .3, .2, .3, .3, .3]]
        out = check(s, [1, 2, 5, 6, 3, 7, 4, 8, 0])
        self.assertEqual((out['passenger'], out['cargo']), (1, 3))
        self.assertAlmostEqual(out['km'], 6.)
        self.assertAlmostEqual(out['co_km'], 1.)
        # One km with 133 kg, one km with 3 kg, four km empty.
        self.assertAlmostEqual(out['energy'], .18 * (6 + 136 / 10000))


if __name__ == '__main__':
    unittest.main()
