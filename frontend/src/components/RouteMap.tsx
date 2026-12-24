import { useEffect, useRef } from 'react'
import * as maplibregl from 'maplibre-gl'
import type { Feature } from 'geojson'
import { shortTime } from '../format'
import { HeatPainter } from '../heat'
import { LEVELS } from '../risk'
import type { Checkpoint, Plan, RouteOption } from '../types'

const STYLE = 'https://tiles.openfreemap.org/styles/positron'
const COLOR = ['match', ['get', 'level'], ...LEVELS.slice(1).flatMap((l, i) => [i + 1, l.color]), LEVELS[0].color]

type Props = {
  plan: Plan | null
  selected: number
  hour: number
  focus: Checkpoint | null
  onSelect: (id: number) => void
}

/** The route cut halfway between checkpoints, so each piece takes the colour of its own checkpoint. */
function segments(route: RouteOption, departure: number): Feature[] {
  const etas = route.checkpoints.map((c) => (Date.parse(c.eta) - departure) / 3_600_000)
  const pieces: Feature[] = []
  let index = 0
  let line: [number, number][] = []
  const push = () => {
    if (line.length < 2) return
    const { level } = route.checkpoints[index]
    pieces.push({
      type: 'Feature',
      properties: { route: route.id, level },
      geometry: { type: 'LineString', coordinates: line },
    })
  }
  for (const [lon, lat, hours] of route.line) {
    line.push([lon, lat])
    while (index < etas.length - 1 && hours > (etas[index] + etas[index + 1]) / 2) {
      push()
      line = [[lon, lat]]
      index++
    }
  }
  push()
  return pieces
}

/** Where the truck is `hour` hours after departure. */
function truckAt(route: RouteOption, hour: number): [number, number] {
  const { line } = route
  let low = 0
  let high = line.length - 1
  if (hour >= line[high][2]) return [line[high][0], line[high][1]]
  while (high - low > 1) {
    const middle = (low + high) >> 1
    if (line[middle][2] <= hour) low = middle
    else high = middle
  }
  const share = (hour - line[low][2]) / (line[high][2] - line[low][2] || 1)
  return [
    line[low][0] + (line[high][0] - line[low][0]) * share,
    line[low][1] + (line[high][1] - line[low][1]) * share,
  ]
}

function describe(point: Checkpoint) {
  const box = document.createElement('div')
  const title = document.createElement('strong')
  title.textContent = `${LEVELS[point.level].name}${point.causes.length ? `: ${point.causes.join(', ')}` : ''}`
  const lines = [
    `Mile ${Math.round(point.mile)}, arriving ${shortTime(point.eta)}`,
    `Wind ${Math.round(point.wind_mph)} mph, gusts ${Math.round(point.gust_mph)} mph`,
    `Rain ${point.rain_in_hr.toFixed(2)} in/hr, snow ${point.snow_in_hr.toFixed(2)} in/hr`,
  ]
  box.append(title, ...lines.map((text) => Object.assign(document.createElement('p'), { textContent: text })))
  return box
}

function element(className: string, text = '') {
  return Object.assign(document.createElement('div'), { className, textContent: text })
}

export function RouteMap({ plan, selected, hour, focus, onSelect }: Props) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const loaded = useRef<Promise<void>>(Promise.resolve())
  const painter = useRef<HeatPainter | null>(null)
  const truck = useRef<maplibregl.Marker | null>(null)
  const popup = useRef<maplibregl.Popup | null>(null)
  const latest = useRef({ hour, selected, onSelect })
  useEffect(() => {
    latest.current = { hour, selected, onSelect }
  })

  useEffect(() => {
    const instance = new maplibregl.Map({
      container: container.current!,
      style: STYLE,
      bounds: [[-125, 25], [-66, 49.5]],
      attributionControl: { compact: true },
    })
    instance.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    map.current = instance
    popup.current = new maplibregl.Popup({ offset: 10, maxWidth: '260px' })
    loaded.current = new Promise((resolve) => instance.once('load', () => resolve()))
    return () => {
      map.current = null
      instance.remove()
    }
  }, [])

  // Draw a new plan.
  useEffect(() => {
    const instance = map.current
    if (!plan || !instance) return
    let cancelled = false
    const markers: maplibregl.Marker[] = []
    const layers = ['heat', 'casing', 'lines', 'dots']
    loaded.current.then(() => {
      if (cancelled) return
      const departure = Date.parse(plan.departure)
      const heat = (painter.current = new HeatPainter(plan.heatmap))
      heat.draw(latest.current.hour)
      const labels = instance.getStyle().layers.find((layer) => layer.type === 'symbol')?.id
      instance.addSource('heat', { type: 'canvas', canvas: heat.canvas, coordinates: heat.corners, animate: false })
      instance.addLayer(
        { id: 'heat', type: 'raster', source: 'heat', paint: { 'raster-fade-duration': 0 } },
        labels,
      )
      const lines = plan.routes.flatMap((route) => segments(route, departure))
      instance.addSource('lines', { type: 'geojson', data: { type: 'FeatureCollection', features: lines } })
      const round = { 'line-cap': 'round', 'line-join': 'round' } as const
      instance.addLayer(
        { id: 'casing', type: 'line', source: 'lines', layout: round, paint: { 'line-color': '#fff', 'line-width': 5 } },
        labels,
      )
      instance.addLayer(
        { id: 'lines', type: 'line', source: 'lines', layout: round, paint: { 'line-color': COLOR as never } },
        labels,
      )
      instance.addSource('dots', {
        type: 'geojson',
        data: {
          type: 'FeatureCollection',
          features: plan.routes.flatMap((route) =>
            route.checkpoints.map((point, index) => ({
              type: 'Feature' as const,
              properties: { route: route.id, index, level: point.level },
              geometry: { type: 'Point' as const, coordinates: [point.lon, point.lat] },
            })),
          ),
        },
      })
      instance.addLayer({
        id: 'dots',
        type: 'circle',
        source: 'dots',
        paint: { 'circle-color': COLOR as never, 'circle-stroke-color': '#fff' },
      })
      for (const route of plan.routes) {
        const [lon, lat] = route.line[Math.floor(route.line.length * (0.35 + route.id * 0.15))]
        const pin = element('pin', String(route.id + 1))
        pin.dataset.route = String(route.id)
        pin.addEventListener('click', () => latest.current.onSelect(route.id))
        markers.push(new maplibregl.Marker({ element: pin }).setLngLat([lon, lat]).addTo(instance))
      }
      const [start, end] = [plan.routes[0].line[0], plan.routes[0].line.at(-1)!]
      markers.push(new maplibregl.Marker({ element: element('end', 'A') }).setLngLat([start[0], start[1]]).addTo(instance))
      markers.push(new maplibregl.Marker({ element: element('end', 'B') }).setLngLat([end[0], end[1]]).addTo(instance))
      truck.current = new maplibregl.Marker({ element: element('truck') })
        .setLngLat(truckAt(plan.routes[latest.current.selected], latest.current.hour))
        .addTo(instance)
      markers.push(truck.current)
      highlight(instance, latest.current.selected)

      const bounds = new maplibregl.LngLatBounds()
      plan.heatmap.points.forEach((point) => bounds.extend(point))
      instance.fitBounds(bounds, { padding: { top: 50, bottom: 130, left: 50, right: 50 }, duration: 800 })
    })
    const open = (event: maplibregl.MapLayerMouseEvent) => {
      const { route, index } = event.features![0].properties
      latest.current.onSelect(route)
      const point = plan.routes[route].checkpoints[index]
      popup.current!.setLngLat([point.lon, point.lat]).setDOMContent(describe(point)).addTo(instance)
    }
    const pointer = () => (instance.getCanvas().style.cursor = 'pointer')
    const normal = () => (instance.getCanvas().style.cursor = '')
    instance.on('click', 'dots', open)
    instance.on('mouseenter', 'dots', pointer)
    instance.on('mouseleave', 'dots', normal)
    return () => {
      cancelled = true
      instance.off('click', 'dots', open)
      instance.off('mouseenter', 'dots', pointer)
      instance.off('mouseleave', 'dots', normal)
      markers.forEach((marker) => marker.remove())
      truck.current = null
      painter.current = null
      popup.current?.remove()
      if (map.current !== instance) return // the map itself has been removed
      layers.forEach((id) => instance.getLayer(id) && instance.removeLayer(id))
      ;['heat', 'lines', 'dots'].forEach((id) => instance.getSource(id) && instance.removeSource(id))
    }
  }, [plan])

  useEffect(() => {
    if (map.current?.getLayer('lines')) highlight(map.current, selected)
  }, [plan, selected])

  // Move the forecast. This runs on every slider step, so it only repaints the heatmap image.
  useEffect(() => {
    if (!plan || !painter.current) return
    painter.current.draw(hour)
    const source = map.current?.getSource('heat') as maplibregl.CanvasSource | undefined
    source?.play()
    source?.pause()
    truck.current?.setLngLat(truckAt(plan.routes[selected], hour))
  }, [plan, selected, hour])

  useEffect(() => {
    if (!focus || !map.current) return
    map.current.easeTo({ center: [focus.lon, focus.lat], zoom: Math.max(map.current.getZoom(), 7) })
    popup.current!.setLngLat([focus.lon, focus.lat]).setDOMContent(describe(focus)).addTo(map.current)
  }, [focus])

  return <div className="map" ref={container} />
}

function highlight(map: maplibregl.Map, selected: number) {
  const chosen = ['==', ['get', 'route'], selected]
  const when = (yes: number, no: number) => ['case', chosen, yes, no] as never
  map.setLayoutProperty('lines', 'line-sort-key', when(1, 0))
  map.setLayoutProperty('casing', 'line-sort-key', when(1, 0))
  map.setLayoutProperty('dots', 'circle-sort-key', when(1, 0))
  map.setPaintProperty('lines', 'line-width', when(5, 2.5))
  map.setPaintProperty('lines', 'line-opacity', when(1, 0.75))
  map.setPaintProperty('casing', 'line-width', when(9, 5))
  // Smaller when zoomed out, so a long trip still shows its line.
  map.setPaintProperty('dots', 'circle-radius', ['interpolate', ['linear'], ['zoom'], 4, when(3, 1.5), 7, when(6, 4)] as never)
  map.setPaintProperty('dots', 'circle-stroke-width', when(1, 0.5))
  document.querySelectorAll<HTMLElement>('.pin').forEach((pin) => {
    pin.classList.toggle('on', pin.dataset.route === String(selected))
  })
}
