# Weather-Aware Truck Routing

A React and Django app that helps a truck driver choose the safest route. It compares three routes by the weather the truck will meet on arrival at each point, the load weight and the travel time, then recommends one and says why.

**Live app:** https://spotter-weather-routes-three.vercel.app

![Three routes from Seattle to Salt Lake City with the weather heatmap and forecast slider](docs/screenshot.png)

In this trip the fastest route crosses wind that is Severe for a 42,000 lb load, so the app recommends one that takes 3 h 2 min longer and has no Severe miles.

## Features

| Requirement | In the app |
| --- | --- |
| Trip details | Origin and destination with address suggestions, departure date and time, load weight |
| 3 route options | Three different routes, ranked best first, each with distance, time, arrival and miles at each risk level |
| Weather every 10 / 25 / 50 miles | A checkpoint at each interval and at the destination, using the forecast for the truck's arrival time there |
| Risk and load rules | Low, Moderate, High, Severe or No Travel for each checkpoint, with the condition that caused it |
| Recommendation | The best route, the reason, and the extra time compared with the fastest one |
| Map | All routes coloured by risk. Click a checkpoint for its ETA, wind, gusts, rain and snow |
| Heatmap and 0–48 hour slider | Risk along the corridor for any hour, with a play button and a marker showing where the truck is |

It also works on phones and tablets.

## Tech stack

- **Backend:** Python 3.13, Django 6.1, Django REST Framework, NumPy, HTTPX
- **Frontend:** React 19, TypeScript, Vite, MapLibre GL
- **Data:** OSRM (routes), Open-Meteo (weather), Photon (address search), OpenFreeMap (map tiles). All are free and need no API key.
- **Hosting:** Vercel

There is no database. Nothing a user enters is stored; route and weather results are only cached in memory for 20 minutes.

## Run it locally

Needs Python 3.12+ and Node 20+.

```bash
# Terminal 1: API on http://127.0.0.1:8000
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py runserver

# Terminal 2: app on http://localhost:5173
cd frontend
npm install
npm run dev
```

## How it works

```
Trip form -> 3 routes -> checkpoints with ETAs -> forecast at each ETA -> risk level -> ranking -> map
```

1. **Routes** (`routing.py`). OSRM returns its own alternatives, but often only one or two. The rest come from asking for routes through points on either side of the direct line. A route is dropped if it is over 50% slower than the fastest, shares more than 80% of its miles with another, or doubles back on itself.
2. **Checkpoints** (`services.py`). One every 10, 25 or 50 miles, plus the destination. ETAs use OSRM's speed for each road, not one average speed.
3. **Weather** (`weather.py`). Hourly wind, rain and snow from Open-Meteo, read at each checkpoint's ETA. Nearby checkpoints share a forecast point, so even a coast-to-coast trip needs at most 300 points.
4. **Risk** (`risk.py`). The rules below. The worst condition sets the level.
5. **Recommendation** (`services.py`). The order below.
6. **Heatmap** (`heat.ts`). Each colour is a distance-weighted average of nearby forecast points. A standard density heatmap adds points together, which would make a cluster of calm points look dangerous.

### Risk rules

| Condition | Low | Moderate | High | Severe | No Travel |
| --- | --- | --- | --- | --- | --- |
| Wind (mph) | < 25 | 25–34 | 35–44 | 45–54 | ≥ 55 |
| Rain (in/hr) | < 0.10 | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | > 1.00 |
| Snow (in/hr) | < 0.5 | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | > 3.0 |

Heavy loads raise the wind risk:

- 35–44 mph with more than 40,000 lb becomes **Severe**
- 45–54 mph with more than 30,000 lb becomes **No Travel**

### How routes are ranked

1. Fewest No Travel miles
2. Fewest Severe miles
3. Fewest High miles
4. Lowest average risk
5. Shortest travel time

No Travel comes first because it rules a route out. If every route has No Travel miles, the app advises delaying the trip instead of recommending one. Each checkpoint stands for the road halfway to its neighbours, which is how miles at each level are counted.

## Performance

- Moving the slider makes no request. The plan already holds all 48 hours, so only the heatmap image and the truck marker are redrawn, in about 8 ms on a laptop.
- Route and weather requests run in parallel. Most trips load in 3 to 8 seconds, and repeating one is faster because of the cache.
- Weather is requested in batches of 50 points.

## API

| Endpoint | Purpose |
| --- | --- |
| `GET /api/places/?q=Seattle` | Up to five matching places |
| `POST /api/plan/` | Three routes, a recommendation and heatmap data |

```json
{
  "origin": {"lat": 47.6038, "lon": -122.3301},
  "destination": {"lat": 40.7596, "lon": -111.8868},
  "departure": "2026-12-27T08:00:00Z",
  "load_lbs": 42000,
  "interval": 25
}
```

`departure` must be now or later. Errors come back with a clear message: 400 for invalid input, 422 when a trip cannot be planned (for example, no road between the places), 429 for more than 20 plans a minute, and 502 when a routing or weather service is down.

## Tests

```bash
cd backend
python manage.py test
```

22 tests cover every risk threshold and load rule, the ranking order, checkpoints and ETAs, route selection, invalid input and service failures. One full test puts a storm on a single route and checks that the recommendation changes. They use made-up data, so they need no internet connection.

## Project layout

```
backend/
  config/        settings and URLs
  planner/       routing, weather, risk, recommendation and API views
  planner/tests/
frontend/src/
  App.tsx        page state
  components/    form, route cards, checkpoint table, timeline and map
  heat.ts        heatmap drawing
vercel.json      hosts the app and the API on one address
```

To host it elsewhere, set `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS` for the API.

## Assumptions and limits

- Risk uses sustained wind. Gusts are shown but do not change the level.
- Where the table's ranges meet, the higher level starts at the boundary: 0.25 in/hr of rain is High. Exactly 1.00 in/hr of rain and 3.0 in/hr of snow stay Severe, because No Travel is "more than".
- The slider starts at the departure time.
- ETAs assume non-stop driving. Rest breaks and hours-of-service limits are not included.
- OSRM's public server routes for cars, so low bridges and truck restrictions are not checked.
- Trips must finish within the 15-day forecast, inside the contiguous USA.

**Next steps:** a truck-specific routing service, rest breaks in the ETAs, and suggesting a safer departure time.

Data: [OSRM](https://project-osrm.org), [Open-Meteo](https://open-meteo.com), [Photon](https://photon.komoot.io), [OpenFreeMap](https://openfreemap.org) and OpenStreetMap contributors.
