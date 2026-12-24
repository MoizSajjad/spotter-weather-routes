"""Three distinct routes from the free OSRM API.

OSRM returns its own alternatives, but often only one or two. The rest are found by asking for
routes through a point to one side of the direct line, then dropping any that are slow or similar.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np
from django.conf import settings
from django.core.cache import cache

from .errors import PlanError, UpstreamError
from .geo import decode_polyline, miles_between
from .http import get_json

WANTED = 3
MAX_SLOWDOWN = 1.5  # an alternative may take up to 50% longer than the fastest route
MAX_SHARED = 0.8  # and may share up to 80% of its miles with another route
METERS_PER_MILE = 1609.344
# (how far along the trip, how far to the side as a share of the trip length)
DETOURS = [
    [(0.5, 0.15), (0.5, -0.15), (0.35, 0.12), (0.65, -0.12)],
    [(0.5, 0.3), (0.5, -0.3), (0.35, -0.2), (0.65, 0.2)],
]


@dataclass
class Route:
    roads: list[str]  # the longest stretches first
    lats: np.ndarray
    lons: np.ndarray
    miles: np.ndarray  # driven so far at each point
    hours: np.ndarray  # elapsed so far at each point

    @property
    def distance(self):
        return float(self.miles[-1])

    @property
    def duration(self):
        return float(self.hours[-1])

    def at(self, miles):
        """Latitude, longitude and elapsed hours at the given distances."""
        return tuple(np.interp(miles, self.miles, v) for v in (self.lats, self.lons, self.hours))


def find_routes(origin, destination):
    key = "routes:" + ",".join(f"{p[k]:.4f}" for p in (origin, destination) for k in ("lat", "lon"))
    if (routes := cache.get(key)) is None:
        routes = _find_routes(origin, destination)
        cache.set(key, routes)
    return routes


def _find_routes(origin, destination):
    if miles_between(origin["lat"], origin["lon"], destination["lat"], destination["lon"]) < 1:
        raise PlanError("Origin and destination are the same place.")
    with ThreadPoolExecutor(1 + max(map(len, DETOURS))) as pool:
        direct = pool.submit(_request, [origin, destination], WANTED)
        chosen = []
        for detours in DETOURS:  # the first batch runs alongside the direct request to save time
            found = list(pool.map(lambda d: _via(origin, destination, *d), detours))
            chosen = _pick(direct.result(), chosen)
            chosen = _pick([route for route in found if route], chosen)
            if len(chosen) == WANTED:
                break
    return chosen


def _pick(candidates, chosen):
    """Add the fastest candidates that are not too slow and not too similar to a chosen route."""
    chosen = list(chosen)
    for route in sorted(candidates, key=lambda r: r.duration):
        if len(chosen) == WANTED:
            break
        fast_enough = not chosen or route.duration <= MAX_SLOWDOWN * min(r.duration for r in chosen)
        if fast_enough and all(shared(route, other) <= MAX_SHARED for other in chosen):
            chosen.append(route)
    return chosen


def names(routes):
    """Name each route after its main roads, choosing a different second road if two would match."""
    used = []
    for route in routes:
        first, *others = route.roads
        choices = [f"via {first} and {road}" for road in others] or [f"via {first}"]
        used.append(next((name for name in choices if name not in used), choices[0]))
    return used


def shared(route, other):
    """Share of `route` that runs within a mile of `other`."""
    step = max(1.0, route.distance / 400)
    lat, lon, _ = route.at(np.arange(0, route.distance, step))
    other_lat, other_lon, _ = other.at(np.arange(0, other.distance, min(step, 1.0)))
    gaps = miles_between(lat[:, None], lon[:, None], other_lat[None], other_lon[None])
    return float((gaps.min(axis=1) < 1).mean())


def _via(origin, destination, along, aside):
    """A route through a point beside the direct line, or None if there is no sensible one."""
    dlat, dlon = destination["lat"] - origin["lat"], destination["lon"] - origin["lon"]
    squeeze = np.cos(np.radians((origin["lat"] + destination["lat"]) / 2))  # a degree of longitude is shorter
    point = {
        "lat": origin["lat"] + along * dlat + aside * dlon * squeeze,
        "lon": origin["lon"] + along * dlon - aside * dlat / squeeze,
    }
    try:
        routes = _request([origin, point, destination])
    except PlanError:
        return None
    return None if doubles_back(routes[0]) else routes[0]


def doubles_back(route):
    """True if the route drives the same road twice for more than 3% of its length."""
    step = max(0.5, route.distance / 800)
    lat, lon, _ = route.at(np.arange(0, route.distance, step))
    gaps = miles_between(lat[:, None], lon[:, None], lat[None], lon[None])
    far_apart = np.abs(np.subtract.outer(np.arange(len(lat)), np.arange(len(lat)))) * step > 4
    return float(((gaps < 0.3) & far_apart).any(axis=1).mean()) > 0.03


def _request(points, alternatives=None):
    path = ";".join(f"{p['lon']:.5f},{p['lat']:.5f}" for p in points)
    params = {"overview": "false", "steps": "true", "geometries": "polyline"}
    if alternatives:
        params["alternatives"] = alternatives
    body = get_json(f"{settings.OSRM_URL}/route/v1/driving/{path}", params, "routing", allow=(400,))
    if body.get("code") in {"NoRoute", "NoSegment"}:
        raise PlanError("There is no driving route between these places.")
    if body.get("code") != "Ok":
        raise UpstreamError("The routing service returned an error. Please try again.")
    return [trim_spur(*parse(route)) for route in body["routes"]]


def parse(data):
    """Build a Route from OSRM steps. Each step has its own speed, which keeps ETAs realistic."""
    lats, lons, miles, hours = [], [], [0.0], [0.0]
    highways, streets, via_mile = Counter(), Counter(), None
    for number, leg in enumerate(data["legs"]):
        if number == 1:
            via_mile = miles[-1]
        for step in leg["steps"]:
            lat, lon = decode_polyline(step["geometry"])
            if not lats:
                lats, lons = [lat[0]], [lon[0]]
            if step["distance"] <= 0 or len(lat) < 2:
                continue
            done = np.cumsum(miles_between(lat[:-1], lon[:-1], lat[1:], lon[1:]))
            done = done / done[-1] if done[-1] > 0 else np.linspace(0, 1, len(done))
            start_mile, start_hour = miles[-1], hours[-1]
            lats.extend(lat[1:])
            lons.extend(lon[1:])
            miles.extend(start_mile + done * step["distance"] / METERS_PER_MILE)
            hours.extend(start_hour + done * step["duration"] / 3600)
            if ref := step.get("ref", "").split(";")[0].removesuffix(" Expr").strip():
                highways[ref] += step["distance"]
            elif step.get("name"):
                streets[step["name"]] += step["distance"]
    roads = [road for road, meters in highways.most_common(6) if meters > 0.03 * data["distance"]]
    roads = roads or [road for road, _ in streets.most_common(3)] or ["local roads"]
    return Route(roads, *(np.array(v, dtype=float) for v in (lats, lons, miles, hours))), via_mile


def trim_spur(route, via_mile):
    """Cut the out-and-back stretch that appears when a detour point sits off the main road."""
    if via_mile is None:
        return route
    reach, step = 0.0, 0.1
    while via_mile - reach - step > 0 and via_mile + reach + step < route.distance:
        lat, lon, _ = route.at(np.array([via_mile - reach - step, via_mile + reach + step]))
        if miles_between(lat[0], lon[0], lat[1], lon[1]) > 0.15:
            break
        reach += step
    if reach == 0:
        return route
    start, end = via_mile - reach, via_mile + reach
    before, after = route.miles < start, route.miles > end
    _, _, hours = route.at(np.array([start, end]))
    return Route(
        route.roads,
        np.concatenate([route.lats[before], route.lats[after]]),
        np.concatenate([route.lons[before], route.lons[after]]),
        np.concatenate([route.miles[before], route.miles[after] - (end - start)]),
        np.concatenate([route.hours[before], route.hours[after] - (hours[1] - hours[0])]),
    )
