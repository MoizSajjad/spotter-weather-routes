import { duration, longTime, miles } from '../format'
import { LEVELS } from '../risk'
import type { RouteOption } from '../types'

type Props = { route: RouteOption; recommended: boolean; selected: boolean; onSelect: () => void }

export function RouteCard({ route, recommended, selected, onSelect }: Props) {
  const { summary } = route
  const risky = summary.miles_by_level.map((value, level) => ({ value, level })).filter((r) => r.level && r.value)
  return (
    <button className={selected ? 'card on' : 'card'} aria-pressed={selected} onClick={onSelect}>
      <span className="card-top">
        <span className="number">{route.id + 1}</span>
        <span className="name">{route.name}</span>
        {recommended && <span className="badge">Recommended</span>}
      </span>
      <span className="figures">
        <strong>{duration(route.duration_hours)}</strong>
        <span>{miles(route.distance_miles)}</span>
        <span>Arrive {longTime(route.arrival)}</span>
      </span>
      <span className="bar" aria-hidden="true">
        {summary.miles_by_level.map(
          (value, level) => value > 0 && <i key={level} style={{ flexGrow: value, background: LEVELS[level].color }} />,
        )}
      </span>
      <span className="risks">
        {risky.length === 0 && 'Low risk all the way'}
        {risky.reverse().map(({ value, level }) => (
          <span key={level}>
            <i className="dot" style={{ background: LEVELS[level].color }} />
            {miles(value)} {LEVELS[level].name}
          </span>
        ))}
      </span>
      <span className="detail">
        Average risk {summary.average_risk.toFixed(2)} of 4 · Wind up to {Math.round(summary.max_wind_mph)} mph
        {summary.max_rain_in_hr > 0 && ` · Rain up to ${summary.max_rain_in_hr} in/hr`}
        {summary.max_snow_in_hr > 0 && ` · Snow up to ${summary.max_snow_in_hr} in/hr`}
      </span>
    </button>
  )
}
