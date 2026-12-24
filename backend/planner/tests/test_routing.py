from unittest.mock import patch

import numpy as np
from django.test import SimpleTestCase

from planner import routing
from planner.errors import PlanError
from planner.routing import Route, doubles_back, shared, trim_spur


def straight(lat=40.0, lon_from=-100.0, lon_to=-99.0, name="r", hours=1.0):
    lons = np.linspace(lon_from, lon_to, 200)
    miles = np.linspace(0, abs(lon_to - lon_from) * 52.9, 200)
    return Route([name], np.full(200, lat), lons, miles, np.linspace(0, hours, 200))


class Routing(SimpleTestCase):
    def test_shared_miles(self):
        self.assertEqual(shared(straight(), straight()), 1.0)
        self.assertEqual(shared(straight(), straight(lat=41.0)), 0.0)

    def test_picks_fastest_distinct_routes(self):
        copy = straight(name="copy", hours=1.1)
        slow = straight(lat=42.0, name="slow", hours=1.6)
        other = straight(lat=41.0, name="other", hours=1.2)
        names = [r.roads[0] for r in routing._pick([slow, copy, other, straight(name="best")], [])]
        self.assertEqual(names, ["best", "other"])

    def test_out_and_back_spur_is_removed(self):
        # 20 miles east, 5 miles north and back, then 20 miles east.
        miles = np.arange(0, 50.1, 0.1)
        east = np.where(miles < 20, miles, np.where(miles < 30, 20, miles - 10))
        north = np.where((miles > 20) & (miles < 30), 5 - np.abs(miles - 25), 0)
        route = Route(["r"], 40 + north / 69.09, -100 + east / 52.9, miles, miles / 50)
        self.assertTrue(doubles_back(route))
        trimmed = trim_spur(route, 25.0)
        self.assertAlmostEqual(trimmed.distance, 40, delta=0.5)
        self.assertAlmostEqual(trimmed.duration, 0.8, delta=0.01)
        self.assertFalse(doubles_back(trimmed))

    def test_steps_keep_their_own_speed(self):
        # Two steps of equal length, the second three times slower.
        step = {"geometry": "_p~iF~ps|U_ulLnnqC", "distance": 1609.344, "ref": "I 1"}
        data = {"distance": 3218.7, "legs": [{"steps": [{**step, "duration": 900}, {**step, "duration": 2700}]}]}
        route, via = routing.parse(data)
        self.assertIsNone(via)
        self.assertEqual(route.roads, ["I 1"])
        self.assertAlmostEqual(route.duration, 1.0)
        self.assertAlmostEqual(float(route.at(1.0)[2]), 0.25)

    def test_routes_with_the_same_main_roads_get_different_names(self):
        first, second = straight(), straight()
        first.roads, second.roads = ["I 80", "I 76"], ["I 80", "I 76", "US 6"]
        self.assertEqual(routing.names([first, second]), ["via I 80 and I 76", "via I 80 and US 6"])

    def test_same_place_is_rejected(self):
        with self.assertRaises(PlanError), patch.object(routing, "_request") as request:
            routing._find_routes({"lat": 40, "lon": -100}, {"lat": 40, "lon": -100})
        request.assert_not_called()
