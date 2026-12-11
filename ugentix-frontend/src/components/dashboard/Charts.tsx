import type { ChartPoint } from '../../types/application';
import './dashboard.css';

/** Simple SVG-free bar chart. Receives plain data, so a real chart library can replace it later. */
export function BarChart({ points, title }: { points: ChartPoint[]; title: string }) {
  const max = Math.max(1, ...points.map((p) => p.value));
  return (
    <figure className="chart" aria-label={title}>
      <div className="chart__bars" role="img" aria-label={`${title}: ${points.map((p) => `${p.label} ${p.value}`).join(', ')}`}>
        {points.map((p) => (
          <div key={p.label} className="chart__col">
            <span className="chart__value">{p.value}</span>
            <span className="chart__bar" style={{ height: `${(p.value / max) * 100}%` }} />
            <span className="chart__label">{p.label}</span>
          </div>
        ))}
      </div>
    </figure>
  );
}

export interface Segment { label: string; value: number; color: string }

/** One stacked horizontal bar plus a legend with counts. */
export function StackedBar({ segments, title }: { segments: Segment[]; title: string }) {
  const total = segments.reduce((sum, s) => sum + s.value, 0);
  return (
    <div>
      <div className="stacked" role="img" aria-label={`${title}: ${segments.map((s) => `${s.label} ${s.value}`).join(', ')}`}>
        {total === 0
          ? <span className="stacked__empty" />
          : segments.filter((s) => s.value > 0).map((s) => (
              <span key={s.label} className="stacked__seg" style={{ flexGrow: s.value, background: s.color }} />
            ))}
      </div>
      <ul className="legend">
        {segments.map((s) => (
          <li key={s.label}><span className="legend__dot" style={{ background: s.color }} />{s.label}<strong>{s.value}</strong></li>
        ))}
      </ul>
    </div>
  );
}
