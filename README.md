# Weather-Aware Truck Routing

A React and Django app that compares three truck routes by weather risk and travel time, and recommends one.

Enter an origin, destination, departure time and load weight. The app shows each route with its checkpoints, arrival times, risk levels and a summary, plus a weather heatmap for the 48 hours after departure.

## Run it

Needs Python 3.12+ and Node 20+. No API keys.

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

Tests: `python manage.py test` in `backend`.

Live: https://spotter-weather-routes-three.vercel.app. Hosted on Vercel. `vercel.json` deploys the React app and the Django API as two services on one address. The API needs `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` and `DJANGO_ALLOWED_HOSTS`.

## How it works

1. **Routes** (`routing.py`). OSRM returns its own alternatives, often only one or two. The rest come from routing through points beside the direct line. Routes that are over 50% slower than the fastest, share more than 80% of their miles with another, or double back are dropped.
2. **Checkpoints** (`services.py`). One every 10, 25 or 50 miles, plus the destination. ETAs use OSRM's speed for each road, not one average speed.
3. **Weather** (`weather.py`). Hourly wind, rain and snow from Open-Meteo at each checkpoint's ETA. Nearby checkpoints share a forecast point, so even a coast-to-coast trip needs at most 300 points.
4. **Risk** (`risk.py`). The brief's thresholds and load rules. The worst condition sets the level.
5. **Recommendation** (`services.py`). Fewest Severe miles, then fewest High miles, lowest average risk and shortest time. No Travel miles are compared before all of these. If every route has them, the app says not to travel yet.
6. **Heatmap** (`heat.ts`). Colours are a distance-weighted average of nearby forecast points, painted on a canvas. A standard density heatmap adds points together, which would make a cluster of calm points look dangerous. Moving the slider only repaints this image and makes no request.

## Choices and limits

- Wind risk uses sustained wind. Gusts are shown but do not change the level.
- Where the table's ranges meet, the higher level starts at the boundary: 25 mph is Moderate. Exactly 1.00 in/hr of rain and 3.0 in/hr of snow are Severe, because No Travel is "more than".
- The slider starts at the departure time.
- ETAs assume non-stop driving. Rest breaks and hours-of-service limits are not included.
- OSRM's public server routes for cars, so low bridges and truck restrictions are not checked. A truck-specific routing service could replace it in `routing.py`.
- Trips must finish within the 15-day forecast. The search covers the contiguous USA.

Data: [OSRM](https://project-osrm.org), [Open-Meteo](https://open-meteo.com), [Photon](https://photon.komoot.io), [OpenFreeMap](https://openfreemap.org) and OpenStreetMap contributors.
