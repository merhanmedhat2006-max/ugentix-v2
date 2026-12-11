import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { SIMULATION_STATUS_COLOR } from '../../components/applications/StatusBadges';
import { ColumnChart, HBarChart, LineChart, StackedBar } from '../../components/charts/charts';
import { Alert, Button, Card, EmptyState, ErrorState, Input, LoadingState, Select } from '../../components/ui';
import { useAsyncData } from '../../hooks/useAsyncData';
import { activityByWeek, agentComparison, filterByRange, issueDistribution, metricTrends, summarize } from '../../lib/analytics';
import { analyticsService } from '../../services/analytics';
import { errorText } from '../../services/simulations';
import '../../components/applications/applications.css';
import '../../components/simulations/simulations.css';
import '../../components/charts/charts.css';

const SEV_COLOR = { high: 'var(--color-danger)', medium: 'var(--chart-5)', low: 'var(--color-text-secondary)' } as Record<string, string>;
const iso = (d: Date) => d.toISOString().slice(0, 10);
const label = (t: string) => t.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
const rate = (v: number | null) => (v === null ? 'Not available' : `${v}%`);

export function AnalyticsPage() {
  const { data, error, loading, reload } = useAsyncData(() => analyticsService.listSimulationRecords(), []);
  const [params, setParams] = useSearchParams();
  const from = params.get('from') ?? '';
  const to = params.get('to') ?? '';
  const [metricName, setMetricName] = useState('');
  const invalid = from !== '' && to !== '' && from > to;

  const setRange = (f: string, t: string) => {
    const next = new URLSearchParams();
    if (f) next.set('from', f);
    if (t) next.set('to', t);
    setParams(next, { replace: true });
  };
  const preset = (days: number) => { const end = new Date(); const start = new Date(); start.setDate(end.getDate() - days); setRange(iso(start), iso(end)); };

  const view = useMemo(() => {
    if (!data || invalid) return null;
    const sims = filterByRange(data, { from, to });
    return { sims, sum: summarize(sims), issues: issueDistribution(sims), trends: metricTrends(sims), agents: agentComparison(sims), weeks: activityByWeek(sims) };
  }, [data, from, to, invalid]);

  const trend = view?.trends.find((t) => t.name === metricName) ?? view?.trends[0];

  return (
    <div className="page">
      <div className="page-head"><div><h1>Analytics</h1><p>Totals and trends counted from recorded simulations.</p></div></div>
      {loading && <LoadingState label="Loading analytics…" />}
      {error != null && <ErrorState message={errorText(error)} onRetry={reload} />}
      {data && data.length === 0 && (
        <EmptyState
          title="No simulations yet"
          description="Analytics are counted from finished simulations. Start a test to collect the first results."
          action={<Button to="/tests/new" icon="simulation">Start a test</Button>}
        />
      )}
      {data && data.length > 0 && (
        <>
          <Card title="Date range">
            <div className="an-range" role="group" aria-label="Date range filter">
              <Input label="From" type="date" value={from} max={to || undefined} onChange={(e) => setRange(e.target.value, to)} />
              <Input label="To" type="date" value={to} min={from || undefined} onChange={(e) => setRange(from, e.target.value)} />
              <div className="an-presets">
                <Button variant="secondary" size="sm" onClick={() => preset(30)}>Last 30 days</Button>
                <Button variant="secondary" size="sm" onClick={() => preset(90)}>Last 90 days</Button>
                <Button variant="secondary" size="sm" disabled={!from && !to} onClick={() => setRange('', '')}>All time</Button>
              </div>
            </div>
            {invalid && <div style={{ marginTop: 'var(--space-3)' }}><Alert tone="error">The start date must be on or before the end date.</Alert></div>}
          </Card>

          {view && view.sims.length === 0 && <EmptyState title="No simulations in this range" description="Choose a different date range." action={<Button variant="secondary" onClick={() => setRange('', '')}>Show all time</Button>} />}
          {view && view.sims.length > 0 && (
            <>
              <p className="filters__count" role="status" style={{ margin: 0 }}>Showing {view.sims.length} of {data.length} simulations.</p>
              <Card title="Total simulations">
                <dl className="sim-facts">
                  <div className="sim-fact"><dt>Total</dt><dd>{view.sum.total}</dd></div>
                  <div className="sim-fact"><dt>Completed</dt><dd>{view.sum.completed}</dd></div>
                  <div className="sim-fact"><dt>Failed</dt><dd>{view.sum.failed}</dd></div>
                  <div className="sim-fact"><dt>Running or queued</dt><dd>{view.sum.running + view.sum.queued}</dd></div>
                </dl>
              </Card>

              <div className="an-grid an-grid--2">
                <Card title="Success and failure rates">
                  <p style={{ marginTop: 0 }}>Counted over finished simulations only ({view.sum.finished}). Running and queued ones are left out.</p>
                  {view.sum.finished === 0 ? <EmptyState title="No finished simulations" description="Rates need at least one completed or failed simulation." /> : (
                    <>
                      <dl className="sim-facts" style={{ marginBottom: 'var(--space-4)' }}>
                        <div className="sim-fact"><dt>Completed rate</dt><dd>{rate(view.sum.completed_rate)}</dd></div>
                        <div className="sim-fact"><dt>Failed rate</dt><dd>{rate(view.sum.failed_rate)}</dd></div>
                      </dl>
                      <StackedBar title="Finished simulations" parts={[{ label: 'Completed', value: view.sum.completed, color: SIMULATION_STATUS_COLOR.completed }, { label: 'Failed', value: view.sum.failed, color: SIMULATION_STATUS_COLOR.failed }]} />
                    </>
                  )}
                </Card>

                <Card title="Issues distribution">
                  {view.issues.total === 0 ? <EmptyState title="No issues in this range" description="No simulation in this range reported an issue." /> : (
                    <div style={{ display: 'grid', gap: 'var(--space-5)' }}>
                      <div><h3>By severity ({view.issues.total} total)</h3><HBarChart title="Issues by severity" data={view.issues.bySeverity.map((d) => ({ label: d.label, value: d.value, color: SEV_COLOR[d.label] }))} /></div>
                      <div><h3>By type</h3><HBarChart title="Issues by type" data={view.issues.byType.map((d) => ({ label: label(d.label), value: d.value }))} /></div>
                    </div>
                  )}
                </Card>
              </div>

              <Card title="Performance trends">
                {view.trends.length === 0 || !trend ? <EmptyState title="No performance measurements" description="No simulation in this range recorded performance measurements." /> : (
                  <div style={{ display: 'grid', gap: 'var(--space-3)' }}>
                    {view.trends.length > 1 && <Select label="Measurement" options={view.trends.map((t) => ({ value: t.name, label: t.name }))} value={trend.name} onChange={(e) => setMetricName(e.target.value)} />}
                    <h3 style={{ margin: 0 }}>{trend.name}</h3>
                    <LineChart title={`${trend.name} trend`} points={trend.points} unit={trend.unit} />
                    {trend.points.length === 1 && <p style={{ margin: 0 }}>Only one simulation has this measurement, so there is no trend line yet.</p>}
                  </div>
                )}
              </Card>

              <Card title="Testing activity over time">
                <p style={{ marginTop: 0 }}>Simulations started per week.</p>
                <ColumnChart title="Simulations started per week" data={view.weeks} yLabel="Simulations" />
              </Card>
            </>
          )}
        </>
      )}
    </div>
  );
}
