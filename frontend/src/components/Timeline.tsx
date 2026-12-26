import { useEffect, useRef, useState } from 'react'
import { longTime } from '../format'
import { LEVELS } from '../risk'

const HOURS_PER_SECOND = 5
type Props = { departure: string; hour: number; onChange: (hour: number) => void }

export function Timeline({ departure, hour, onChange }: Props) {
  const [playing, setPlaying] = useState(false)
  const current = useRef(hour)
  useEffect(() => {
    current.current = hour
  }, [hour])

  useEffect(() => {
    if (!playing) return
    let last = performance.now()
    let frame = requestAnimationFrame(function tick(now) {
      // The first frame can be stamped slightly before `last`, which must not move the hour below 0.
      const next = Math.min(48, current.current + (Math.max(0, now - last) / 1000) * HOURS_PER_SECOND)
      last = now
      onChange(next)
      if (next < 48) frame = requestAnimationFrame(tick)
      else setPlaying(false)
    })
    return () => cancelAnimationFrame(frame)
  }, [playing, onChange])

  const time = longTime(new Date(departure).getTime() + hour * 3_600_000)
  return (
    <section className="timeline" aria-label="Forecast time">
      <button
        aria-label={playing ? 'Pause forecast' : 'Play forecast'}
        onClick={() => {
          if (!playing && hour >= 48) onChange(0)
          setPlaying(!playing)
        }}
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d={playing ? 'M7 5h4v14H7zM13 5h4v14h-4z' : 'M8 5l11 7-11 7z'} />
        </svg>
      </button>
      <div className="track">
        <div className="when">
          <strong>{time}</strong>
          <span>{Math.floor(hour)} h after departure</span>
        </div>
        <input
          type="range"
          min={0}
          max={48}
          step={0.25}
          value={hour}
          aria-label="Hours after departure"
          aria-valuetext={time}
          onChange={(event) => {
            setPlaying(false)
            onChange(Number(event.target.value))
          }}
        />
        <div className="ticks" aria-hidden="true">
          {[0, 12, 24, 36, 48].map((value) => (
            <span key={value}>{value} h</span>
          ))}
        </div>
      </div>
      <ul className="legend" aria-label="Risk colours">
        {LEVELS.map((level) => (
          <li key={level.name}>
            <i className="dot" style={{ background: level.color }} />
            {level.name}
          </li>
        ))}
      </ul>
    </section>
  )
}
