import { Link } from 'react-router-dom';
import { Card, EmptyState } from '../ui';
import { formatDate } from '../../lib/format';
import type { ApplicationStats, DetectedIssue, SimulationSummary } from '../../types/application';
import { SeverityBadge, SimulationStatusBadge } from './StatusBadges';
import './applications.css';

export function SimulationList({ simulations }: { simulations: SimulationSummary[] }) {
  if (simulations.length === 0) {
    return <EmptyState title="No simulations yet" description="Simulations for this application will appear here." />;
  }
  return (
    <div className="table-wrap">
      <table className="data-table">
        <caption className="sr-only">Previous simulations</caption>
        <thead><tr><th scope="col">Test</th><th scope="col">Status</th><th scope="col">Started</th><th scope="col">Agents</th><th scope="col">Issues</th></tr></thead>
        <tbody>
          {simulations.map((s) => (
            <tr key={s.simulation_id}>
              <th scope="row">{s.test_id}</th>
              <td><SimulationStatusBadge status={s.simulation_status} /></td>
              <td>{formatDate(s.started_at)}</td>
              <td>{s.agent_count}</td>
              <td>{s.issue_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function IssueList({ issues }: { issues: DetectedIssue[] }) {
  if (issues.length === 0) {
    return <EmptyState title="No issues recorded" description="Detected issues for this application will appear here." />;
  }
  return (
    <ul className="issue-list">
      {issues.map((i) => (
        <li key={i.issue_id} className="issue-list__item">
          <div className="issue-list__head">
            <SeverityBadge severity={i.severity} />
            <span className="issue-list__type">{i.issue_type.replace(/_/g, ' ')}</span>
            <span className="issue-list__date">{formatDate(i.detected_at)}</span>
          </div>
          <p className="issue-list__desc"><Link to={`/issues/${i.issue_id}`} style={{ textDecoration: 'underline' }}>{i.description}</Link></p>
          <p className="issue-list__url">{i.page_url}</p>
        </li>
      ))}
    </ul>
  );
}

export function StatsPanel({ stats }: { stats: ApplicationStats }) {
  const rows: [string, string | number][] = [
    ['Total simulations', stats.total_simulations],
    ['Completed', stats.completed_simulations],
    ['Failed', stats.failed_simulations],
    ['Issues detected', stats.total_issues],
    ['High severity', stats.issues_by_severity.high],
    ['Medium severity', stats.issues_by_severity.medium],
    ['Low severity', stats.issues_by_severity.low],
    ['Last tested', formatDate(stats.last_tested_at)],
  ];
  return (
    <Card title="Testing statistics">
      <dl className="stats-list">
        {rows.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
      </dl>
    </Card>
  );
}

export function BackLink({ to, children }: { to: string; children: string }) {
  return <Link to={to} className="back-link">← {children}</Link>;
}
