import { LEVELS } from './risk'
import type { Heatmap } from './types'

const RADIUS_MILES = 40
const LONGEST_SIDE = 420 // pixels; the map smooths it when it scales the image up
const mercator = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360))
const inverse = (y: number) => (Math.atan(Math.exp(y)) * 360) / Math.PI - 90

/**
 * Paints risk along the corridor. Colour is the distance-weighted average of nearby forecast points,
 * so it shows the real risk value. (A density heatmap would turn many calm points into a hot spot.)
 */
export class HeatPainter {
  readonly canvas = document.createElement('canvas')
  readonly corners: [[number, number], [number, number], [number, number], [number, number]]
  private readonly context: CanvasRenderingContext2D
  private readonly image: ImageData
  private readonly total: Float32Array
  private readonly weight: Float32Array
  private readonly cover: Float32Array
  private readonly pixels: { x: number; y: number; perMile: number }[]
  private readonly heatmap: Heatmap

  constructor(heatmap: Heatmap) {
    this.heatmap = heatmap
    const lons = heatmap.points.map((p) => p[0])
    const lats = heatmap.points.map((p) => p[1])
    const west = Math.min(...lons) - 1
    const east = Math.max(...lons) + 1
    const top = mercator(Math.max(...lats) + 0.7)
    const bottom = mercator(Math.min(...lats) - 0.7)
    const wide = ((east - west) * Math.PI) / 180
    const scale = LONGEST_SIDE / Math.max(wide, top - bottom)
    const width = (this.canvas.width = Math.round(wide * scale))
    const height = (this.canvas.height = Math.round((top - bottom) * scale))
    this.corners = [[west, inverse(top)], [east, inverse(top)], [east, inverse(bottom)], [west, inverse(bottom)]]
    this.context = this.canvas.getContext('2d')!
    this.image = this.context.createImageData(width, height)
    this.total = new Float32Array(width * height)
    this.weight = new Float32Array(width * height)
    this.cover = new Float32Array(width * height)
    this.pixels = heatmap.points.map(([lon, lat]) => ({
      x: (((lon - west) * Math.PI) / 180) * scale,
      y: (top - mercator(lat)) * scale,
      perMile: scale / 3958.8 / Math.cos((lat * Math.PI) / 180),
    }))
  }

  /** Draw the corridor `hour` hours after departure. Values between two hours are blended. */
  draw(hour: number) {
    const { total, weight, cover, image } = this
    const { width, height } = this.canvas
    total.fill(0)
    weight.fill(0)
    cover.fill(0)
    this.pixels.forEach(({ x, y, perMile }, index) => {
      const row = this.heatmap.values[index]
      const from = Math.min(Math.floor(hour), row.length - 1)
      const to = Math.min(from + 1, row.length - 1)
      const value = row[from] + (row[to] - row[from]) * (hour - from)
      const radius = RADIUS_MILES * perMile
      for (let py = Math.max(0, Math.ceil(y - radius)); py <= Math.min(height - 1, y + radius); py++) {
        for (let px = Math.max(0, Math.ceil(x - radius)); px <= Math.min(width - 1, x + radius); px++) {
          const near = 1 - Math.hypot(px - x, py - y) / radius
          if (near <= 0) continue
          const share = (near / (1.02 - near)) ** 2
          const at = py * width + px
          total[at] += share * value
          weight[at] += share
          if (near > cover[at]) cover[at] = near
        }
      }
    })
    for (let i = 0; i < total.length; i++) {
      const value = weight[i] ? total[i] / weight[i] : 0
      const low = Math.min(Math.floor(value), 3)
      const mix = Math.min(value - low, 1) ** 2 // keep each level's own colour until the next one is close
      const a = LEVELS[low].rgb
      const b = LEVELS[low + 1].rgb
      image.data[i * 4] = a[0] + (b[0] - a[0]) * mix
      image.data[i * 4 + 1] = a[1] + (b[1] - a[1]) * mix
      image.data[i * 4 + 2] = a[2] + (b[2] - a[2]) * mix
      image.data[i * 4 + 3] = 255 * Math.min(1, cover[i] * 2) * Math.min(0.75, 0.22 + value * 0.3)
    }
    this.context.putImageData(image, 0, 0)
  }
}
