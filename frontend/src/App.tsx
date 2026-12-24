import { useCallback, useRef, useState } from 'react'
import { planTrip } from './api'
import { CheckpointTable } from './components/CheckpointTable'
import { RouteCard } from './components/RouteCard'
import { RouteMap } from './components/RouteMap'
import { Timeline } from './components/Timeline'
import { TripForm } from './components/TripForm'
import type { Checkpoint, Plan, TripRequest } from './types'

export default function App() {
  const [plan, setPlan] = useState<Plan | null>(null)
  const [selected, setSelected] = useState(0)
  const [hour, setHour] = useState(0)
  const [focus, setFocus] = useState<Checkpoint | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const request = useRef<AbortController | null>(null)

  const compare = useCallback(async (trip: TripRequest) => {
    request.current?.abort()
    const current = (request.current = new AbortController())
    setBusy(true)
    setError('')
    try {
      const result = await planTrip(trip, current.signal)
      setSelected(result.recommendation.route_id)
      setHour(0)
      setFocus(null)
      setPlan(result)
    } catch (problem) {
      if (!current.signal.aborted) setError((problem as Error).message)
    } finally {
      if (request.current === current) setBusy(false)
    }
  }, [])

  const best = plan?.recommendation
  const route = plan?.routes[selected]
  return (
    <div className={plan ? 'app planned' : 'app'}>
      <main className="panel">
        <h1>Weather-aware truck routing</h1>
        <TripForm busy={busy} onPlan={compare} onError={setError} />
        {error && <p className="message bad" role="alert">{error}</p>}
        <div aria-live="polite" className={busy ? 'results dim' : 'results'}>
          {plan && best && route && (
            <>
              <p className={best.safe_to_travel ? 'message' : 'message bad'}>
                <strong>
                  {best.safe_to_travel ? `Take route ${best.route_id + 1}, ${plan.routes[best.route_id].name}.` : 'Do not travel yet.'}
                </strong>{' '}
                {best.reason}
              </p>
              {plan.notice && <p className="notice">{plan.notice}</p>}
              <h2>Routes</h2>
              {plan.routes.map((option) => (
                <RouteCard
                  key={option.id}
                  route={option}
                  recommended={best.safe_to_travel && option.id === best.route_id}
                  selected={option.id === selected}
                  onSelect={() => setSelected(option.id)}
                />
              ))}
              <h2>Checkpoints on route {route.id + 1}</h2>
              <p className="units">Wind in mph, rain and snow in inches per hour, at the time the truck arrives.</p>
              <CheckpointTable checkpoints={route.checkpoints} onPick={(point) => setFocus({ ...point })} />
            </>
          )}
        </div>
      </main>
      <div className="stage">
        <RouteMap plan={plan} selected={selected} hour={hour} focus={focus} onSelect={setSelected} />
        {plan && <Timeline departure={plan.departure} hour={hour} onChange={setHour} />}
      </div>
    </div>
  )
}
