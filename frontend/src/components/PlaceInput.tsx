import { useEffect, useId, useState } from 'react'
import { findPlaces } from '../api'
import type { Place } from '../types'

type Props = {
  label: string
  placeholder: string
  text: string
  onChange: (text: string, place: Place | null) => void
}

export function PlaceInput({ label, placeholder, text, onChange }: Props) {
  const id = useId()
  const [query, setQuery] = useState('') // only set by typing, so choosing a place does not search again
  const [places, setPlaces] = useState<Place[]>([])
  const [active, setActive] = useState(-1)

  useEffect(() => {
    if (query.trim().length < 3) return
    const abort = new AbortController()
    const timer = setTimeout(() => {
      findPlaces(query, abort.signal)
        .then((found) => {
          setPlaces(found)
          setActive(-1)
        })
        .catch(() => undefined) // suggestions are a convenience; submitting reports real errors
    }, 250)
    return () => {
      clearTimeout(timer)
      abort.abort()
    }
  }, [query])

  function close() {
    setQuery('')
    setPlaces([])
    setActive(-1)
  }

  function choose(place: Place) {
    onChange(place.label, place)
    close()
  }

  function onKeyDown(event: React.KeyboardEvent) {
    if (!places.length) return
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault()
      const step = event.key === 'ArrowDown' ? 1 : -1
      setActive((active + step + places.length) % places.length)
    } else if (event.key === 'Enter' && active >= 0) {
      event.preventDefault()
      choose(places[active])
    } else if (event.key === 'Escape') {
      close()
    }
  }

  return (
    <div className="field place">
      <label htmlFor={id}>{label}</label>
      <input
        id={id}
        value={text}
        placeholder={placeholder}
        required
        autoComplete="off"
        role="combobox"
        aria-expanded={places.length > 0}
        aria-controls={`${id}-list`}
        aria-activedescendant={active >= 0 ? `${id}-${active}` : undefined}
        onChange={(event) => {
          onChange(event.target.value, null)
          setQuery(event.target.value)
          if (event.target.value.trim().length < 3) setPlaces([])
        }}
        onKeyDown={onKeyDown}
        onBlur={close}
      />
      {places.length > 0 && (
        <ul id={`${id}-list`} role="listbox" aria-label={`${label} suggestions`}>
          {places.map((place, index) => (
            <li
              key={place.label}
              id={`${id}-${index}`}
              role="option"
              aria-selected={index === active}
              onMouseDown={(event) => {
                event.preventDefault() // keep focus, so blur does not close the list first
                choose(place)
              }}
            >
              {place.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
