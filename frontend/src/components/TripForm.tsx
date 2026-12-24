import { useState } from 'react'
import { findPlaces } from '../api'
import { localInput } from '../format'
import type { Place, TripRequest } from '../types'
import { PlaceInput } from './PlaceInput'

type End = { text: string; place: Place | null }
type Props = { busy: boolean; onPlan: (trip: TripRequest) => void; onError: (message: string) => void }

const EMPTY: End = { text: '', place: null }
const named = (label: string, lat: number, lon: number): End => ({ text: label, place: { label, lat, lon } })

async function locate({ text, place }: End) {
  const found = place ?? (await findPlaces(text))[0]
  if (!found) throw new Error(`Could not find "${text}" in the USA.`)
  return found
}

export function TripForm({ busy, onPlan, onError }: Props) {
  const [origin, setOrigin] = useState(EMPTY)
  const [destination, setDestination] = useState(EMPTY)
  const [departure, setDeparture] = useState(() => localInput(new Date(Date.now() + 3_600_000)))
  const [earliest] = useState(() => localInput(new Date()))
  const [load, setLoad] = useState('42000')
  const [interval, setInterval] = useState(25)

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    try {
      const [from, to] = await Promise.all([locate(origin), locate(destination)])
      onPlan({
        origin: from,
        destination: to,
        departure: new Date(departure).toISOString(),
        load_lbs: Number(load),
        interval,
      })
    } catch (error) {
      onError((error as Error).message)
    }
  }

  function example() {
    setOrigin(named('Chicago, Illinois', 41.8756, -87.6244))
    setDestination(named('Denver, Colorado', 39.7392, -104.9849))
  }

  return (
    <form className="trip" onSubmit={submit}>
      <PlaceInput
        label="Origin"
        placeholder="City or address"
        text={origin.text}
        onChange={(text, place) => setOrigin({ text, place })}
      />
      <PlaceInput
        label="Destination"
        placeholder="City or address"
        text={destination.text}
        onChange={(text, place) => setDestination({ text, place })}
      />
      <div className="pair">
        <div className="field">
          <label htmlFor="departure">Departure (your time)</label>
          <input
            id="departure"
            type="datetime-local"
            required
            value={departure}
            min={earliest}
            onChange={(event) => setDeparture(event.target.value)}
          />
        </div>
        <div className="field">
          <label htmlFor="load">Load weight (lb)</label>
          <input
            id="load"
            type="number"
            required
            min={0}
            max={80000}
            step="any"
            value={load}
            onChange={(event) => setLoad(event.target.value)}
          />
        </div>
      </div>
      <fieldset>
        <legend>Check weather every</legend>
        {[10, 25, 50].map((value) => (
          <label key={value} className={value === interval ? 'choice on' : 'choice'}>
            <input type="radio" name="interval" checked={value === interval} onChange={() => setInterval(value)} />
            {value} mi
          </label>
        ))}
      </fieldset>
      <div className="actions">
        <button className="primary" disabled={busy}>
          {busy ? 'Checking the weather…' : 'Compare routes'}
        </button>
        <button type="button" className="link" onClick={example}>
          Use an example
        </button>
      </div>
    </form>
  )
}
