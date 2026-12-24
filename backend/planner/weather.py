"""Hourly forecasts from Open-Meteo, shared between nearby checkpoints to stay fast and within quota."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta

import numpy as np
from django.conf import settings
from django.core.cache import cache

from .errors import PlanError
from .http import get_json

FORECAST_DAYS = 15
CHUNK = 50
FIELDS = ["wind_speed_10m", "wind_gusts_10m", "rain", "showers", "snowfall"]


@dataclass
class Forecast:
    start: object  # the time of column 0
    lats: np.ndarray
    lons: np.ndarray
    wind: np.ndarray  # one row per point, one column per hour
    gust: np.ndarray
    rain: np.ndarray
    snow: np.ndarray

    def at(self, point, moment):
        """Wind, gust, rain and snow at one point and time."""
        hour = (moment - self.start).total_seconds() / 3600
        columns = np.arange(self.wind.shape[1])
        # Open-Meteo reports rain and snow as the total of the hour before each timestamp.
        ending = min(int(np.ceil(hour)), len(columns) - 1)
        return (
            float(np.interp(hour, columns, self.wind[point])),
            float(np.interp(hour, columns, self.gust[point])),
            float(self.rain[point, ending]),
            float(self.snow[point, ending]),
        )


def group(lats, lons, limit):
    """Merge checkpoints into at most `limit` weather points. Returns (lats, lons, index per checkpoint)."""
    for size in (0.05, 0.1, 0.15, 0.25, 0.4, 0.6, 1.0, 2.0):
        cells = np.round(np.column_stack([lats, lons]) / size).astype(int)
        unique, index = np.unique(cells, axis=0, return_inverse=True)
        if len(unique) <= limit:
            break
    index = index.reshape(-1)
    count = np.bincount(index)
    return np.bincount(index, lats) / count, np.bincount(index, lons) / count, index


def fetch(lats, lons, start, end, now):
    """Forecast for every point, for each hour from `start` to `end`."""
    start = start.replace(minute=0, second=0, microsecond=0)
    end = end.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    if end > now + timedelta(days=FORECAST_DAYS):
        raise PlanError(f"Weather is only forecast {FORECAST_DAYS} days ahead. Choose an earlier departure.")
    chunks = [(lats[i : i + CHUNK], lons[i : i + CHUNK], start, end) for i in range(0, len(lats), CHUNK)]
    with ThreadPoolExecutor(6) as pool:
        places = [place for chunk in pool.map(lambda c: _fetch_chunk(*c), chunks) for place in chunk]
    wind, gust, rain, showers, snow = (
        np.array([[v if v is not None else np.nan for v in p["hourly"][f]] for p in places]) for f in FIELDS
    )
    if np.isnan(wind).any() or np.isnan(rain + showers).any() or np.isnan(snow).any():
        raise PlanError("The weather forecast has gaps for this trip. Choose an earlier departure.")
    return Forecast(start, lats, lons, wind, np.nan_to_num(gust), rain + showers, snow)


def _fetch_chunk(lats, lons, start, end):
    params = {
        "latitude": ",".join(f"{v:.3f}" for v in lats),
        "longitude": ",".join(f"{v:.3f}" for v in lons),
        "hourly": ",".join(FIELDS),
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "GMT",
        "start_hour": start.strftime("%Y-%m-%dT%H:%M"),
        "end_hour": end.strftime("%Y-%m-%dT%H:%M"),
    }
    key = f"weather:{hash(tuple(params.values()))}"
    if (places := cache.get(key)) is None:
        places = get_json(f"{settings.OPEN_METEO_URL}/v1/forecast", params, "weather")
        places = places if isinstance(places, list) else [places]
        cache.set(key, places)
    return places
