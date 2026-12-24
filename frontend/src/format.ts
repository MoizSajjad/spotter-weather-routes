const clock = new Intl.DateTimeFormat('en-US', { weekday: 'short', hour: 'numeric', minute: '2-digit' })
const full = new Intl.DateTimeFormat('en-US', {
  weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit',
})

export const shortTime = (value: string | number) => clock.format(new Date(value))
export const longTime = (value: string | number) => full.format(new Date(value))
export const miles = (value: number) => `${Math.round(value).toLocaleString('en-US')} mi`

export function duration(hours: number) {
  const minutes = Math.round(hours * 60)
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`
}

/** A Date as the local "YYYY-MM-DDTHH:mm" that a datetime-local input expects. */
export function localInput(date: Date) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}
