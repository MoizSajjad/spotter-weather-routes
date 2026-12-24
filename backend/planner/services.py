"""Routes -> checkpoints with ETAs -> weather at each ETA -> risk -> recommendation."""
from datetime import timedelta

import numpy as np
from django.conf import settings
from django.utils import timezone

from . import risk, weather
from .routing import WANTED, find_routes, names

HEATMAP_HOURS = 48
LINE_POINTS = 3000


def plan(origin, destination, departure, load_lbs, interval):
    routes = find_routes(origin, destination)
    marks = [checkpoint_miles(route.distance, interval) for route in routes]
    positions = [route.at(m) for route, m in zip(routes, marks)]

    lats, lons = (np.concatenate([p[i] for p in positions]) for i in (0, 1))
    point_lats, point_lons, index = weather.group(lats, lons, settings.MAX_WEATHER_POINTS)
    last_hour = max(HEATMAP_HOURS, max(route.duration for route in routes))
    forecast = weather.fetch(
        point_lats, point_lons, departure, departure + timedelta(hours=last_hour), timezone.now()
    )

    options, used = [], 0
    for route, name, miles, (lat, lon, hours) in zip(routes, names(routes), marks, positions):
        points = index[used : used + len(miles)]
        used += len(miles)
        checkpoints = [
            _checkpoint(forecast, point, mile, la, lo, departure + timedelta(hours=float(hour)), load_lbs)
            for point, mile, la, lo, hour in zip(points, miles, lat, lon, hours)
        ]
        options.append(
            {
                "name": name,
                "distance_miles": round(route.distance, 1),
                "duration_hours": round(route.duration, 2),
                "arrival": departure + timedelta(hours=route.duration),
                "summary": summarize(checkpoints, route.distance),
                "checkpoints": checkpoints,
                "line": _line(route),
            }
        )
    options.sort(key=ranking)  # best first
    for number, option in enumerate(options):
        option["id"] = number
    return {
        "departure": departure,
        "routes": options,
        "recommendation": recommend(options),
        "notice": None if len(options) == WANTED else f"Only {len(options)} sensible route(s) exist for this trip.",
        "heatmap": _heatmap(forecast, departure, load_lbs),
    }


def checkpoint_miles(distance, interval):
    """0, interval, 2 x interval ... and always the destination."""
    miles = np.arange(0, distance, interval)
    if len(miles) > 1 and distance - miles[-1] < interval * 0.1:
        miles = miles[:-1]  # avoid two checkpoints almost on top of each other
    return np.append(miles, distance)


def _checkpoint(forecast, point, mile, lat, lon, eta, load_lbs):
    wind, gust, rain, snow = forecast.at(point, eta)
    level, causes = risk.assess(wind, rain, snow, load_lbs)
    return {
        "mile": round(float(mile), 1),
        "lat": round(float(lat), 5),
        "lon": round(float(lon), 5),
        "eta": eta,
        "wind_mph": round(wind, 1),
        "gust_mph": round(gust, 1),
        "rain_in_hr": round(rain, 2),
        "snow_in_hr": round(snow, 2),
        "level": level,
        "causes": causes,
    }


def summarize(checkpoints, distance):
    """Each checkpoint stands for the road halfway to its neighbours on both sides."""
    miles = np.array([c["mile"] for c in checkpoints])
    levels = np.array([c["level"] for c in checkpoints])
    edges = np.concatenate([[0], (miles[1:] + miles[:-1]) / 2, [distance]])
    lengths = np.diff(edges)
    return {
        "miles_by_level": [round(float(lengths[levels == level].sum()), 1) for level in range(5)],
        "average_risk": round(float((levels * lengths).sum() / lengths.sum()), 2),
        "worst_level": int(levels.max()),
        "max_wind_mph": max(c["wind_mph"] for c in checkpoints),
        "max_rain_in_hr": max(c["rain_in_hr"] for c in checkpoints),
        "max_snow_in_hr": max(c["snow_in_hr"] for c in checkpoints),
    }


def ranking(option):
    """The brief's order of preference. No Travel miles come first because they rule a route out."""
    _, _, high, severe, no_travel = option["summary"]["miles_by_level"]
    return no_travel, severe, high, option["summary"]["average_risk"], option["duration_hours"]


def recommend(ranked):
    best = ranked[0]
    blocked = best["summary"]["miles_by_level"][risk.NO_TRAVEL] > 0
    if blocked:
        reason = "Every route has No Travel conditions at the time you would arrive there. Delay the departure."
    elif len(ranked) == 1:
        reason = "This is the only sensible route."
    else:
        labels = ["No Travel miles", "Severe miles", "High risk miles", "average risk", "travel time"]
        pairs = zip(labels, ranking(best), ranking(ranked[1]))
        label = next((name for name, mine, other in pairs if mine != other), None)
        tied = {"average risk": "No route has fewer Severe or High miles, and this one has the lowest average risk.",
                "travel time": f"It ties with {ranked[1]['name']} on weather risk and is faster."}
        reason = tied.get(label, f"It has the fewest {label}.") if label else "The best routes are equal."
        extra = round(60 * (best["duration_hours"] - min(option["duration_hours"] for option in ranked)))
        if extra > 0:
            reason += f" It takes {extra // 60} h {extra % 60} min longer than the fastest route."
    return {"route_id": best["id"], "safe_to_travel": not blocked, "reason": reason}


def _heatmap(forecast, departure, load_lbs):
    """Risk at each weather point for every hour from 0 to 48 after departure."""
    hours = [departure + timedelta(hours=h) for h in range(HEATMAP_HOURS + 1)]
    values = []
    for point in range(len(forecast.lats)):
        row = []
        for moment in hours:
            wind, _, rain, snow = forecast.at(point, moment)
            row.append(risk.heat(wind, rain, snow, load_lbs))
        values.append(row)
    return {
        "points": [[round(float(a), 3), round(float(b), 3)] for a, b in zip(forecast.lons, forecast.lats)],
        "values": values,
    }


def _line(route):
    """[lon, lat, hours since departure] along the route, thinned for the browser."""
    keep = np.unique(np.linspace(0, len(route.lats) - 1, min(LINE_POINTS, len(route.lats))).astype(int))
    return [[round(float(route.lons[i]), 5), round(float(route.lats[i]), 5), round(float(route.hours[i]), 3)] for i in keep]
