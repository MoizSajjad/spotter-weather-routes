import httpx

from .errors import UpstreamError

client = httpx.Client(timeout=25, headers={"User-Agent": "truck-weather-router/1.0"})


def get_json(url, params, service, allow=()):
    """GET a JSON body. Statuses in `allow` are returned so the caller can explain them."""
    try:
        response = client.get(url, params=params)
        if response.status_code not in allow:
            response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise UpstreamError(f"The {service} service did not respond. Please try again in a minute.") from exc
