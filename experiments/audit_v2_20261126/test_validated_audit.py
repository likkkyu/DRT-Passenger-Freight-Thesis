import copy
import unittest

from validated_audit import audit, audit_routes


def fixture():
    sample = dict(n_orders=4, depot=[0.5, 0.5], loc=[[0.5, 0.5] for _ in range(8)],
                  time_windows=[[10., 16.] for _ in range(8)], node_type=[1, 0, 1, 0]*2,
                  demand_passenger=[.1, 0, .1, 0, -.1, 0, -.1, 0],
                  demand_cargo=[0, .1, 0, .1, 0, -.1, 0, -.1])
    cfg = dict(start=10., end=16., area=10., speed=25., trip=3., service=.05,
               min_dispatch=4, hard_cargo=True, ride=70/60, excess=.5, max_open=6, vehicles=1)
    return sample, cfg, [1, 5, 2, 6, 3, 7, 4, 8, 0]


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.sample, self.cfg, self.actions = fixture()

    def test_valid(self):
        result = audit(self.sample, self.actions, self.cfg)
        self.assertFalse(result["violations"])
        self.assertEqual(result["completed"], 4)
        self.assertEqual(result["unfulfilled"], 0)

    def test_physical_failures(self):
        for name, actions in [
            ("min_dispatch", [1, 5, 2, 6, 3, 7, 0, 9]),
            ("return_with_open_orders", [1, 0]),
            ("pickup_status", [1, 5, 1, 5, 2, 6, 3, 7, 4, 8, 0]),
            ("delivery_precedence", [5, 1, 0]),
            ("final_depot", self.actions[:-1]),
        ]:
            with self.subTest(name=name):
                self.assertIn(name, {v["kind"] for v in audit(self.sample, actions, self.cfg)["violations"]})

    def test_invalid_actions(self):
        for node in (1.9, 1.0, True, "1", float("nan")):
            with self.subTest(node=node), self.assertRaises(ValueError):
                audit(self.sample, [node, *self.actions[1:]], self.cfg)

    def test_malformed_samples(self):
        for key, index, value in [
            ("loc", 0, [float("nan"), .5]), ("loc", 0, [float("inf"), .5]),
            ("time_windows", 0, [16, 10]), ("node_type", 4, 0),
            ("demand_passenger", 4, -.2), ("demand_cargo", 0, .1),
            ("demand_cargo", 1, -1), ("demand_passenger", 0, 0),
        ]:
            with self.subTest(key=key, index=index, value=value), self.assertRaises(ValueError):
                s = copy.deepcopy(self.sample)
                s[key][index] = value
                audit(s, self.actions, self.cfg)

    def test_invalid_config(self):
        for key, value in [("speed", 0), ("end", 10), ("service", float("nan")), ("vehicles", .5)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                audit(self.sample, self.actions, dict(self.cfg, **{key: value}))

    def test_road(self):
        matrix = [[0.0]*9 for _ in range(9)]
        s = dict(self.sample, road_distance_matrix_km=matrix, road_travel_time_matrix_hours=copy.deepcopy(matrix))
        cfg = dict(OPERATION_START=10., OPERATION_END=16., SERVICE_TIME=.05, MAX_TRIP_TIME=3.,
                   PASSENGER_MAX_RIDE_TIME_MINUTES=70., PASSENGER_MAX_EXCESS_RIDE_TIME_MINUTES=30.,
                   HARD_CARGO_PICKUP_TIMEWINDOW=True)
        routes = [self.actions[:-1]]
        self.assertTrue(audit_routes(s, routes, cfg, vehicles=1)["valid"])
        self.assertFalse(audit_routes(s, routes, cfg, vehicles=0)["valid"])
        with self.assertRaises(ValueError):
            audit_routes(s, [[1.9, *routes[0][1:]]], cfg, vehicles=1)
        s["road_travel_time_matrix_hours"][0][1] = float("nan")
        with self.assertRaises(ValueError):
            audit_routes(s, routes, cfg, vehicles=1)


if __name__ == "__main__":
    unittest.main()
