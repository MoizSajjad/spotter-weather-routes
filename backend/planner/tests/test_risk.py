from django.test import SimpleTestCase

from planner.risk import HIGH, LOW, MODERATE, NO_TRAVEL, SEVERE, assess, heat, wind_level


class RiskRules(SimpleTestCase):
    def test_wind_thresholds_with_a_light_load(self):
        cases = {0: LOW, 24.9: LOW, 25: MODERATE, 34.9: MODERATE, 35: HIGH, 44.9: HIGH, 45: SEVERE, 54.9: SEVERE, 55: NO_TRAVEL}
        for mph, expected in cases.items():
            self.assertEqual(wind_level(mph, 10_000), expected, mph)

    def test_load_rules_start_strictly_above_their_weight(self):
        self.assertEqual(wind_level(45, 30_000), SEVERE)
        self.assertEqual(wind_level(45, 30_001), NO_TRAVEL)
        self.assertEqual(wind_level(35, 40_000), HIGH)
        self.assertEqual(wind_level(35, 40_001), SEVERE)
        self.assertEqual(wind_level(34, 80_000), MODERATE)

    def test_rain_thresholds(self):
        cases = {0.09: LOW, 0.1: MODERATE, 0.25: HIGH, 0.5: SEVERE, 1.0: SEVERE, 1.01: NO_TRAVEL}
        for rain, expected in cases.items():
            self.assertEqual(assess(0, rain, 0, 0)[0], expected, rain)

    def test_snow_thresholds(self):
        cases = {0.49: LOW, 0.5: MODERATE, 1.0: HIGH, 2.0: SEVERE, 3.0: SEVERE, 3.1: NO_TRAVEL}
        for snow, expected in cases.items():
            self.assertEqual(assess(0, 0, snow, 0)[0], expected, snow)

    def test_worst_condition_wins_and_is_named(self):
        self.assertEqual(assess(30, 0.6, 0.6, 0), (SEVERE, ["rain"]))
        self.assertEqual(assess(5, 0, 0, 0), (LOW, []))

    def test_heat_always_falls_inside_its_level(self):
        for load in (0, 35_000, 45_000):
            for wind in range(70):
                for rain in (0, 0.1, 0.3, 1.0, 1.2):
                    level, _ = assess(wind, rain, 0, load)
                    self.assertEqual(int(heat(wind, rain, 0, load)), level, (wind, rain, load))
