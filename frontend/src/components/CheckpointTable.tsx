import { shortTime } from '../format'
import { LEVELS } from '../risk'
import type { Checkpoint } from '../types'

type Props = { checkpoints: Checkpoint[]; onPick: (checkpoint: Checkpoint) => void }

export function CheckpointTable({ checkpoints, onPick }: Props) {
  return (
    <div className="table">
      <table>
        <thead>
          <tr>
            <th>Mile</th>
            <th>ETA</th>
            <th>Wind</th>
            <th>Rain</th>
            <th>Snow</th>
            <th>Risk</th>
          </tr>
        </thead>
        <tbody>
          {checkpoints.map((point) => (
            <tr key={point.mile} onClick={() => onPick(point)}>
              <td>
                <button onClick={() => onPick(point)}>{Math.round(point.mile)}</button>
              </td>
              <td>{shortTime(point.eta)}</td>
              <td>{Math.round(point.wind_mph)}</td>
              <td>{point.rain_in_hr.toFixed(2)}</td>
              <td>{point.snow_in_hr.toFixed(2)}</td>
              <td className="risk">
                <i className="dot" style={{ background: LEVELS[point.level].color }} />
                {LEVELS[point.level].name}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
