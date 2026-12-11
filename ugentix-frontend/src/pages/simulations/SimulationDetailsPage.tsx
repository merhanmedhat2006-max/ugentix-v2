import { useParams, useSearchParams } from 'react-router-dom';
import { BackLink, IssueList } from '../../components/applications/DetailLists';
import { SimulationStatusBadge } from '../../components/applications/StatusBadges';
import { AgentFeedbackChat } from '../../components/feedback/AgentFeedbackChat';
import { ActionsTable, JourneyTimeline, MetricsTable, RunStatusBadge } from '../../components/simulations/parts';
import { Button, Card, ErrorState, LoadingState, Tabs } from '../../components/ui';
import { useAsyncData } from '../../hooks/useAsyncData';
import { formatDateTime } from '../../lib/format';
import { errorText, simulationService } from '../../services/simulations';
import '../../components/applications/applications.css';
import '../../components/simulations/simulations.css';

const TABS = [
  { id: 'overview', label: 'Overview' },
  { id: 'actions', label: 'Recorded actions' },
  { id: 'journey', label: 'Journey steps' },
  { id: 'issues', label: 'Issues' },
  { id: 'performance', label: 'Performance' },
  { id: 'feedback', label: 'Agent feedback' },
];

export function SimulationDetailsPage() {
  const { id = '' } = useParams();
  const [params, setParams] = useSearchParams();
  const tab = TABS.some((t) => t.id === params.get('tab')) ? (params.get('tab') as string) : 'overview';
  const { data: d, error, loading, reload } = useAsyncData(() => simulationService.getSimulation(id), [id]);

  if (loading && !d) return <div className="page"><LoadingState label="Loading simulation…" /></div>;
  if (error != null || !d) {
    return (
      <div className="page">
        <BackLink to="/simulations">Back to simulations</BackLink>
        <ErrorState title="Simulation not found" message={errorText(error)} onRetry={reload} />
      </div>
    );
  }

  const cfg = d.test_configuration;
  const panel = () => {
    switch (tab) {
      case 'actions': return <Card title="Recorded actions"><ActionsTable actions={d.actions} /></Card>;
      case 'journey': return <Card title="Journey steps"><JourneyTimeline steps={d.journey_steps} /></Card>;
      case 'issues': return <Card title="Issues"><IssueList issues={d.issues} /></Card>;
      case 'performance': return <Card title="Performance measurements"><MetricsTable metrics={d.performance_metrics} /></Card>;
      case 'feedback':
        return (
          <Card title="Agent feedback">
            <AgentFeedbackChat messages={d.agent_feedback} agentIds={cfg.selected_agents.map((a) => a.agent_id)} statusByAgent={d.agent_run_status} issues={d.issues} />
          </Card>
        );
      default:
        return (
          <div style={{ display: 'grid', gap: 'var(--space-4)' }}>
            <Card title="Simulation overview">
              <dl className="sim-facts">
                <div className="sim-fact"><dt>Simulation ID</dt><dd>{d.simulation_id}</dd></div>
                <div className="sim-fact"><dt>Application</dt><dd>{d.application_name}</dd></div>
                <div className="sim-fact"><dt>Started</dt><dd>{formatDateTime(d.started_at)}</dd></div>
                <div className="sim-fact"><dt>Ended</dt><dd>{formatDateTime(d.ended_at, 'Not ended')}</dd></div>
                <div className="sim-fact"><dt>Visitor runs</dt><dd>{cfg.selected_agents.length}</dd></div>
                <div className="sim-fact"><dt>Steps</dt><dd>{d.journey_steps.length}</dd></div>
                <div className="sim-fact"><dt>Findings</dt><dd>{d.finding_count ?? d.issues.length}</dd></div>
                <div className="sim-fact"><dt>Test ID</dt><dd>{cfg.test_id}</dd></div>
              </dl>
            </Card>
            <Card title="Test configuration">
              <dl className="info-list">
                <div><dt>Target URL</dt><dd>{cfg.target_url}</dd></div>
                <div><dt>Simulation settings</dt><dd>{Object.keys(cfg.simulation_settings).length === 0 ? 'None defined' : JSON.stringify(cfg.simulation_settings)}</dd></div>
              </dl>
            </Card>
            <Card title="How the visitors went">
              {cfg.selected_agents.length === 0 ? <p>No visitor runs were recorded.</p> : (
                <dl className="info-list">
                  {cfg.selected_agents.map((a, index) => (
                    <div key={a.agent_id}>
                      <dt>{`Visitor ${index + 1}`}</dt>
                      <dd><RunStatusBadge status={d.agent_run_status[a.agent_id]} /></dd>
                    </div>
                  ))}
                </dl>
              )}
            </Card>
            <Card title="Testing goals"><ol className="plain-list">{cfg.testing_goals.map((g) => <li key={g}>{g}</li>)}</ol></Card>
          </div>
        );
    }
  };

  return (
    <div className="page">
      <BackLink to="/simulations">Back to simulations</BackLink>
      <div className="page-head">
        <div><h1>Simulation {d.simulation_id}</h1><SimulationStatusBadge status={d.simulation_status} /></div>
        <div className="page-head__actions">
          {d.simulation_status === 'running' && <Button to={`/simulations/${d.simulation_id}/live`} icon="activity">Live monitor</Button>}
          <Button to={`/applications/${d.application_id}`} variant="secondary">View application</Button>
        </div>
      </div>
      <Tabs label="Simulation sections" idPrefix="sim" tabs={TABS} active={tab} onChange={(t) => setParams(t === 'overview' ? {} : { tab: t }, { replace: true })} />
      <div id="sim-panel" role="tabpanel" aria-labelledby={`sim-tab-${tab}`}>{panel()}</div>
    </div>
  );
}
