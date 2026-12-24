from django.conf import settings
from django.core.cache import cache

from .http import get_json


def search(text):
    """Places in the contiguous USA that match `text`, best first."""
    key = "places:" + text.strip().lower().encode().hex()[:200]
    if (places := cache.get(key)) is not None:
        return places
    params = {"q": text, "limit": 8, "lang": "en", "bbox": "-125,24,-66,50"}
    places, seen = [], set()
    for feature in get_json(f"{settings.PHOTON_URL}/api/", params, "address search")["features"]:
        info = feature["properties"]
        if info.get("countrycode") != "US" or info.get("type") in {"county", "state", "country"}:
            continue
        street = " ".join(filter(None, [info.get("housenumber"), info.get("street")]))
        parts = [info.get("name") or street, street if info.get("name") else None, info.get("city"), info.get("state")]
        label = ", ".join(dict.fromkeys(filter(None, parts)))
        if label not in seen:
            seen.add(label)
            lon, lat = feature["geometry"]["coordinates"]
            places.append({"label": label, "lat": lat, "lon": lon})
    cache.set(key, places[:5])
    return places[:5]
