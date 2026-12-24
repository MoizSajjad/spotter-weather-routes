from datetime import timedelta
from unittest.mock import patch

import numpy as np
from django.core.cache import cache
from django.test import SimpleTestCase
from django.utils import timezone

from planner import services, weather
from planner.errors import UpstreamError
from planner.services import checkpoint_miles, ranking, recommend, summarize

from .test_routing import straight


def forecast(start, hours=6, **values):
    def grid(name):
        return np.array([values.get(name, [0.0] * hours)], dtype=float)

    return weather.Forecast(start, np.array([40.0]), np.array([-100.0]), grid("wind"), grid("gust"), grid("rain"), grid("snow"))


def option(number, miles, average=0.0, hours=10.0):
    return {"id": number, "name": f"via {number}", "duration_hours": hours, "summary": {"miles_by_level": miles, "average_risk": average}}


class Weather(SimpleTestCase):
    start = timezone.now().replace(minute=0, second=0, microsecond=0)

    def test_wind_is_interpolated_and_rain_belongs_to_the_hour_it_fell_in(self):
        data = forecast(self.start, hours=3, wind=[10, 20, 40], rain=[0, 0.3, 0.6])
        wind, _, rain, _ = data.at(0, self.start + timedelta(minutes=30))
        self.assertAlmostEqual(wind, 15)
        self.assertEqual(rain, 0.3)
        self.assertEqual(data.at(0, self.start + timedelta(minutes=61))[2], 0.6)

    def test_nearby_checkpoints_share_points_within_the_limit(self):
        lats, lons = np.linspace(30, 45, 900), np.linspace(-120, -80, 900)
        point_lats, _, index = weather.group(lats, lons, 100)
        self.assertLessEqual(len(point_lats), 100)
        self.assertEqual(len(index), 900)


class Planning(SimpleTestCase):
    def test_checkpoints_always_end_at_the_destination(self):
        self.assertEqual(checkpoint_miles(60, 25).tolist(), [0, 25, 50, 60])
        self.assertEqual(checkpoint_miles(51, 25).tolist(), [0, 25, 51])
        self.assertEqual(checkpoint_miles(5, 25).tolist(), [0, 5])

    def test_miles_by_level_add_up_to_the_route(self):
        points = [
            {"mile": m, "level": level, "wind_mph": 0, "rain_in_hr": 0, "snow_in_hr": 0}
            for m, level in [(0, 0), (25, 3), (50, 0), (60, 0)]
        ]
        summary = summarize(points, 60)
        self.assertEqual(summary["miles_by_level"], [35.0, 0, 0, 25.0, 0])
        self.assertEqual(summary["average_risk"], 1.25)

    def test_order_of_preference(self):
        options = [
            option("no-travel", [50, 0, 0, 0, 1]),
            option("severe", [50, 0, 0, 10, 0], hours=5),
            option("high", [50, 0, 10, 0, 0], hours=6),
            option("riskier", [50, 0, 0, 0, 0], average=0.5, hours=7),
            option("slow", [50, 0, 0, 0, 0], average=0.1, hours=9),
            option("best", [50, 0, 0, 0, 0], average=0.1, hours=8),
        ]
        ranked = sorted(options, key=ranking)
        self.assertEqual([o["id"] for o in ranked], ["best", "slow", "riskier", "high", "severe", "no-travel"])
        self.assertIn("ties with via slow", recommend(ranked)["reason"])
        self.assertIn("3 h 0 min longer", recommend(ranked)["reason"])

    def test_no_safe_route_is_said_plainly(self):
        result = recommend([option(0, [0, 0, 0, 0, 9]), option(1, [0, 0, 0, 0, 20])])
        self.assertFalse(result["safe_to_travel"])
        self.assertIn("Delay", result["reason"])


class Api(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.trip = {
            "origin": {"lat": 40, "lon": -100},
            "destination": {"lat": 40, "lon": -99},
            "departure": timezone.now().isoformat(),
            "load_lbs": 42000,
            "interval": 10,
        }

    def post(self, **changes):
        return self.client.post("/api/plan/", {**self.trip, **changes}, content_type="application/json")

    def test_storm_on_one_route_changes_the_recommendation(self):
        routes = [straight(hours=1.0), straight(lat=41.0, hours=1.3), straight(lat=42.0, hours=1.4)]

        def stormy(lats, lons, start, end, now):
            hours = 50
            wind = np.where(np.abs(lats - 40)[:, None] < 0.1, 36.0, 5.0) * np.ones((1, hours))
            calm = np.zeros((len(lats), hours))
            return weather.Forecast(start.replace(minute=0, second=0, microsecond=0), lats, lons, wind, wind, calm, calm)

        with patch.object(services, "find_routes", return_value=routes), patch.object(weather, "fetch", stormy):
            body = self.post().json()
        self.assertEqual(body["recommendation"]["route_id"], 0)
        self.assertEqual([r["duration_hours"] for r in body["routes"]], [1.3, 1.4, 1.0])  # the fastest is stormy
        # 36 mph is High, but Severe for a load above 40,000 lb.
        self.assertEqual({c["level"] for c in body["routes"][2]["checkpoints"]}, {3})
        self.assertEqual(len(body["heatmap"]["values"][0]), 49)
        etas = [c["eta"] for c in body["routes"][0]["checkpoints"]]
        self.assertEqual(etas, sorted(etas))

    def test_bad_input(self):
        yesterday = (timezone.now() - timedelta(days=1)).isoformat()
        for change in ({"interval": 5}, {"load_lbs": -1}, {"departure": yesterday}, {"origin": {"lat": 51, "lon": 0}}):
            self.assertEqual(self.post(**change).status_code, 400, change)

    def test_service_failure_is_explained(self):
        with patch.object(services, "find_routes", side_effect=UpstreamError("The routing service did not respond.")):
            response = self.post()
        self.assertEqual(response.status_code, 502)
        self.assertIn("routing", response.json()["error"])

    def test_departure_beyond_the_forecast(self):
        late = (timezone.now() + timedelta(days=20)).isoformat()
        with patch.object(services, "find_routes", return_value=[straight()]):
            response = self.post(departure=late)
        self.assertEqual(response.status_code, 422)
