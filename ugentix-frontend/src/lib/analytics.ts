import type { AgentType } from '../config/agents';
import { agentIdFor, getAgentById } from '../config/agentDetails';
import type { SimulationDetails } from '../types/simulation';

export interface DateRange { from: string; to: string } // yyyy-mm-dd, empty = open

const day = (iso: string) => iso.slice(0, 10);

export function filterByRange(sims: SimulationDetails[], r: DateRange) {
  return sims.filter((s) => (!r.from || day(s.started_at) >= r.from) && (!r.to || day(s.started_at) <= r.to));
}

const pct = (n: number, d: number) => (d === 0 ? null : Math.round((n / d) * 1000) / 10);

/** Every figure is counted from the records. A rate is null (not 0) when there is nothing to divide by. */
export function summarize(sims: SimulationDetails[]) {
  const count = (st: string) => sims.filter((s) => s.simulation_status === st).length;
  const completed = count('completed'), failed = count('failed');
  const finished = completed + failed;
  return {
    total: sims.length, completed, failed, running: count('running'), queued: count('queued'), finished,
    completed_rate: pct(completed, finished), failed_rate: pct(failed, finished),
  };
}

export function issueDistribution(sims: SimulationDetails[]) {
  const issues = sims.flatMap((s) => s.issues);
  const by = (key: (i: (typeof issues)[number]) => string) => {
    const m = new Map<string, number>();
    issues.forEach((i) => m.set(key(i), (m.get(key(i)) ?? 0) + 1));
    return [...m.entries()].map(([label, value]) => ({ label, value })).sort((a, b) => b.value - a.value);
  };
  return { total: issues.length, bySeverity: by((i) => i.severity), byType: by((i) => i.issue_type) };
}

/** Average of each metric per simulation, grouped by metric name (without the page in brackets). */
export function metricTrends(sims: SimulationDetails[]) {
  const series = new Map<string, { unit: string; points: { x: string; y: number; label: string; n: number }[] }>();
  [...sims].sort((a, b) => a.started_at.localeCompare(b.started_at)).forEach((s) => {
    const groups = new Map<string, { unit: string; values: number[] }>();
    s.performance_metrics.forEach((m) => {
      const name = m.metric_name.replace(/\s*\(.*\)$/, '');
      const g = groups.get(name) ?? { unit: m.unit, values: [] };
      g.values.push(m.metric_value);
      groups.set(name, g);
    });
    groups.forEach((g, name) => {
      const entry = series.get(name) ?? { unit: g.unit, points: [] };
      entry.points.push({ x: s.started_at, y: Math.round((g.values.reduce((a, b) => a + b, 0) / g.values.length) * 10) / 10, label: s.simulation_id, n: g.values.length });
      series.set(name, entry);
    });
  });
  return [...series.entries()].map(([name, v]) => ({ name, ...v }));
}

export function agentComparison(sims: SimulationDetails[]) {
  const rows = new Map<AgentType, { agent_type: AgentType; simulations: number; actions: number; successes: number; issues: number; feedback: number }>();
  sims.forEach((s) => {
    s.test_configuration.selected_agents.forEach((a) => {
      const r = rows.get(a.agent_type) ?? { agent_type: a.agent_type, simulations: 0, actions: 0, successes: 0, issues: 0, feedback: 0 };
      const id = a.agent_id;
      r.simulations += 1;
      const acts = s.actions.filter((x) => x.agent_id === id);
      r.actions += acts.length;
      r.successes += acts.filter((x) => x.action_result === 'success').length;
      r.issues += s.issues.filter((i) => i.related_agent === id).length;
      r.feedback += s.agent_feedback.filter((f) => f.agent_id === id).length;
      rows.set(a.agent_type, r);
    });
  });
  return [...rows.values()]
    .map((r) => ({ ...r, action_success_rate: pct(r.successes, r.actions), id: agentIdFor(r.agent_type), name: getAgentById(agentIdFor(r.agent_type))?.name ?? r.agent_type }))
    .sort((a, b) => a.name.localeCompare(b.name));
}

/** Simulations started per week (weeks start on Monday, UTC). Empty weeks in between are zero. */
export function activityByWeek(sims: SimulationDetails[]) {
  if (sims.length === 0) return [];
  const weekStart = (iso: string) => {
    const d = new Date(`${day(iso)}T00:00:00Z`);
    d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7));
    return d.getTime();
  };
  const counts = new Map<number, number>();
  sims.forEach((s) => counts.set(weekStart(s.started_at), (counts.get(weekStart(s.started_at)) ?? 0) + 1));
  const keys = [...counts.keys()];
  const out: { label: string; value: number }[] = [];
  for (let t = Math.min(...keys); t <= Math.max(...keys); t += 7 * 86400000) {
    out.push({ label: new Date(t).toLocaleDateString('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' }), value: counts.get(t) ?? 0 });
  }
  return out;
}
