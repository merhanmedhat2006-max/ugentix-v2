import { useId } from 'react';
import './charts.css';

export interface Datum { label: string; value: number; color?: string }

/** Plain table with the same numbers as a chart, for screen readers and for checking exact values. */
export function ChartData({ caption, head, rows }: { caption: string; head: string[]; rows: (string | number)[][] }) {
  return (
    <details className="chart-data">
      <summary>View data as a table</summary>
      <div className="table-wrap">
        <table className="data-table">
          <caption className="sr-only">{caption}</caption>
          <thead><tr>{head.map((h) => <th key={h} scope="col">{h}</th>)}</tr></thead>
          <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => (j === 0 ? <th key={j} scope="row">{c}</th> : <td key={j}>{c}</td>))}</tr>)}</tbody>
        </table>
      </div>
    </details>
  );
}

/** Horizontal bars. Responsive: bars use percentages of the container. */
export function HBarChart({ title, data, unit = '', max }: { title: string; data: Datum[]; unit?: string; max?: number }) {
  const top = max ?? Math.max(1, ...data.map((d) => d.value));
  const summary = `${title}: ${data.map((d) => `${d.label} ${d.value}${unit}`).join(', ')}`;
  return (
    <figure className="chart" aria-label={summary}>
      <ul className="hbars" role="img" aria-label={summary}>
        {data.map((d) => (
          <li key={d.label} className="hbars__row">
            <span className="hbars__label">{d.label}</span>
            <span className="hbars__track"><span className="hbars__bar" style={{ width: `${(d.value / top) * 100}%`, background: d.color ?? 'var(--color-navy)' }} /></span>
            <span className="hbars__value">{d.value}{unit}</span>
          </li>
        ))}
      </ul>
      <ChartData caption={title} head={['Item', `Value${unit ? ` (${unit.trim()})` : ''}`]} rows={data.map((d) => [d.label, d.value])} />
    </figure>
  );
}

/** One bar split into labelled shares. */
export function StackedBar({ title, parts }: { title: string; parts: Datum[] }) {
  const total = parts.reduce((a, p) => a + p.value, 0);
  const summary = `${title}: ${parts.map((p) => `${p.label} ${p.value}`).join(', ')}`;
  return (
    <figure className="chart" aria-label={summary}>
      <div className="stack" role="img" aria-label={summary}>
        {parts.filter((p) => p.value > 0).map((p) => <span key={p.label} style={{ width: `${(p.value / total) * 100}%`, background: p.color }} title={`${p.label}: ${p.value}`} />)}
      </div>
      <ul className="legend">{parts.map((p) => <li key={p.label}><i style={{ background: p.color }} aria-hidden="true" />{p.label}: {p.value}</li>)}</ul>
    </figure>
  );
}

/** Vertical columns in a scalable SVG. */
export function ColumnChart({ title, data, yLabel }: { title: string; data: Datum[]; yLabel: string }) {
  const W = 640, H = 240, L = 36, B = 34, T = 12;
  const top = Math.max(1, ...data.map((d) => d.value));
  const step = (W - L) / data.length;
  const bw = Math.min(48, step * 0.6);
  const summary = `${title}: ${data.map((d) => `${d.label} ${d.value}`).join(', ')}`;
  return (
    <figure className="chart" aria-label={summary}>
      <svg viewBox={`0 0 ${W} ${H}`} className="svg-chart" role="img" aria-label={summary}>
        <title>{title}</title>
        {[0, 0.5, 1].map((f) => { const y = T + (H - B - T) * (1 - f); return <g key={f}><line x1={L} x2={W} y1={y} y2={y} stroke="var(--color-border)" /><text x={L - 6} y={y + 4} textAnchor="end" className="svg-chart__tick">{Math.round(top * f * 10) / 10}</text></g>; })}
        {data.map((d, i) => {
          const h = ((H - B - T) * d.value) / top;
          const x = L + step * i + (step - bw) / 2;
          return (
            <g key={d.label + i}>
              <rect x={x} y={H - B - h} width={bw} height={h} rx={6} fill="var(--color-navy)"><title>{`${d.label}: ${d.value}`}</title></rect>
              <text x={x + bw / 2} y={H - 12} textAnchor="middle" className="svg-chart__tick">{d.label}</text>
            </g>
          );
        })}
      </svg>
      <p className="chart__axis">{yLabel}</p>
      <ChartData caption={title} head={['Week starting', yLabel]} rows={data.map((d) => [d.label, d.value])} />
    </figure>
  );
}

/** Line chart in a scalable SVG. */
export function LineChart({ title, points, unit }: { title: string; points: { x: string; y: number; label: string }[]; unit: string }) {
  const uid = useId();
  const W = 640, H = 240, L = 48, B = 34, T = 14, R = 14;
  const ys = points.map((p) => p.y);
  const lo = Math.min(...ys), hi = Math.max(...ys);
  const pad = hi === lo ? Math.max(1, hi * 0.1) : (hi - lo) * 0.15;
  const min = Math.max(0, lo - pad), max = hi + pad;
  const px = (i: number) => (points.length === 1 ? (L + W - R) / 2 : L + ((W - L - R) * i) / (points.length - 1));
  const py = (y: number) => T + (H - B - T) * (1 - (y - min) / (max - min));
  const path = points.map((p, i) => `${i ? 'L' : 'M'}${px(i)},${py(p.y)}`).join(' ');
  const fmt = (iso: string) => new Date(iso).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
  const summary = `${title}: ${points.map((p) => `${p.label} ${p.y} ${unit}`).join(', ')}`;
  return (
    <figure className="chart" aria-label={summary}>
      <svg viewBox={`0 0 ${W} ${H}`} className="svg-chart" role="img" aria-labelledby={`${uid}-t`}>
        <title id={`${uid}-t`}>{summary}</title>
        {[0, 0.5, 1].map((f) => { const v = min + (max - min) * f; return <g key={f}><line x1={L} x2={W - R} y1={py(v)} y2={py(v)} stroke="var(--color-border)" /><text x={L - 6} y={py(v) + 4} textAnchor="end" className="svg-chart__tick">{Math.round(v)}</text></g>; })}
        {points.length > 1 && <path d={path} fill="none" stroke="var(--color-navy)" strokeWidth={2.5} strokeLinejoin="round" />}
        {points.map((p, i) => (
          <g key={p.label}>
            <circle cx={px(i)} cy={py(p.y)} r={5} fill="var(--color-coral)" stroke="#fff" strokeWidth={2}><title>{`${p.label}: ${p.y} ${unit}`}</title></circle>
            {(points.length <= 8 || i % Math.ceil(points.length / 8) === 0) && <text x={px(i)} y={H - 12} textAnchor="middle" className="svg-chart__tick">{fmt(p.x)}</text>}
          </g>
        ))}
      </svg>
      <p className="chart__axis">Average per simulation, in {unit}</p>
      <ChartData caption={title} head={['Simulation', 'Date', `Average (${unit})`]} rows={points.map((p) => [p.label, fmt(p.x), p.y])} />
    </figure>
  );
}
