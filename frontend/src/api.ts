import type { Place, Plan, TripRequest } from './types'

async function read<T>(response: Response): Promise<T> {
  const body = await response.json().catch(() => null)
  if (response.ok && body) return body
  if (response.status === 429) throw new Error('Too many requests. Please wait a minute and try again.')
  if (body?.error) throw new Error(body.error)
  if (body?.departure) throw new Error(String(body.departure[0]))
  if (body?.load_lbs) throw new Error(`Load weight: ${body.load_lbs[0]}`)
  throw new Error('Something went wrong. Please try again.')
}

export async function findPlaces(text: string, signal?: AbortSignal): Promise<Place[]> {
  return read(await fetch(`/api/places/?q=${encodeURIComponent(text)}`, { signal }))
}

export async function planTrip(trip: TripRequest, signal: AbortSignal): Promise<Plan> {
  return read(
    await fetch('/api/plan/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(trip),
      signal,
    }),
  )
}
