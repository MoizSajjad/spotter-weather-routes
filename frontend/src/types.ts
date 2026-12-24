export type Place = { label: string; lat: number; lon: number }

export type Checkpoint = {
  mile: number
  lat: number
  lon: number
  eta: string
  wind_mph: number
  gust_mph: number
  rain_in_hr: number
  snow_in_hr: number
  level: number
  causes: string[]
}

export type RouteOption = {
  id: number
  name: string
  distance_miles: number
  duration_hours: number
  arrival: string
  summary: {
    miles_by_level: number[]
    average_risk: number
    worst_level: number
    max_wind_mph: number
    max_rain_in_hr: number
    max_snow_in_hr: number
  }
  checkpoints: Checkpoint[]
  line: [lon: number, lat: number, hours: number][]
}

export type Heatmap = { points: [lon: number, lat: number][]; values: number[][] }

export type Plan = {
  departure: string
  routes: RouteOption[]
  recommendation: { route_id: number; safe_to_travel: boolean; reason: string }
  notice: string | null
  heatmap: Heatmap
}

export type TripRequest = {
  origin: Place
  destination: Place
  departure: string
  load_lbs: number
  interval: number
}
