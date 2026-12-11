import { Link, useParams } from 'react-router-dom';
import { BackLink } from '../../components/applications/DetailLists';
import { SeverityBadge } from '../../components/applications/StatusBadges';
import { JourneyTimeline } from '../../components/simulations/parts';
import { Alert, Button, Card, EmptyState, ErrorState, LoadingState } from '../../components/ui';
import { useAsyncData } from '../../hooks/useAsyncData';
import { findingSentence } from '../../i18n/findings';
import { useLanguage } from '../../i18n/LanguageContext';
import { formatDateTime } from '../../lib/format';
import { issueService } from '../../services/issues';
import { errorText } from '../../services/simulations';
import '../../components/applications/applications.css';
import '../../components/simulations/simulations.css';

export function IssueDetailsPage() {
  const { id = '' } = useParams();
  const { language } = useLanguage();
  const ar = language === 'ar';
  const { data, error, loading, reload } = useAsyncData(() => issueService.getIssue(id), [id]);

  if (loading && !data) return <div className="page"><LoadingState label="Loading issue…" /></div>;
  if (error != null || !data) {
    return (
      <div className="page">
        <BackLink to="/issues">Back to issues</BackLink>
        <ErrorState title="Issue not found" message={errorText(error)} onRetry={reload} />
      </div>
    );
  }
  const { issue, simulation } = data;
  return (
    <div className="page">
      <BackLink to="/issues">Back to issues</BackLink>
      <div className="page-head">
        <div>
          <h1>Issue {issue.issue_id}</h1>
          <SeverityBadge severity={issue.severity} />
        </div>
        <div className="page-head__actions">
          <Button to={`/simulations/${simulation.simulation_id}`} variant="secondary">View simulation</Button>
          <Button to={`/applications/${simulation.application_id}`} variant="secondary">View application</Button>
        </div>
      </div>
      <div className="details-grid">
        <div className="details-col">
          <Card title="Description">
            <p style={{ marginTop: 0 }}>
              {ar ? findingSentence(issue.code ?? '', issue.params, true, issue.description) : issue.description}
            </p>
            <dl className="info-list">
              <div><dt>Issue type</dt><dd style={{ textTransform: 'capitalize' }}>{issue.issue_type.replace(/_/g, ' ')}</dd></div>
              <div><dt>Severity</dt><dd><SeverityBadge severity={issue.severity} /></dd></div>
              <div><dt>Affected page</dt><dd>{issue.page_url}</dd></div>
              <div><dt>Detected</dt><dd>{formatDateTime(issue.detected_at)}</dd></div>
            </dl>
          </Card>
          <Card title="Evidence">
            {data.evidence.length === 0
              ? <EmptyState title="No evidence recorded" description="No evidence is available for this issue. It will appear here when the backend provides it." />
              : <ul className="plain-list">{data.evidence.map((e) => <li key={e}>{e}</li>)}</ul>}
          </Card>
          <Card title="Related journey steps">
            <p className="settings-note" style={{ marginBottom: 'var(--space-3)' }}>
              These are the steps taken by the related agent in this simulation. The draft data does not link an issue to specific steps.
            </p>
            <JourneyTimeline steps={data.related_steps} />
          </Card>
        </div>
        <div className="details-col">
          <Card title="Seen by"><p style={{ margin: 0 }}>One of the simulated visitors hit this on {issue.page_url}.</p></Card>
          <Card title="Related simulation">
            <dl className="info-list">
              <div><dt>Simulation</dt><dd><Link className="link" to={`/simulations/${simulation.simulation_id}`} style={{ textDecoration: 'underline' }}>{simulation.simulation_id}</Link></dd></div>
              <div><dt>Test</dt><dd>{simulation.test_id}</dd></div>
              <div><dt>Application</dt><dd>{data.application_name}</dd></div>
              <div><dt>Target URL</dt><dd>{data.target_url}</dd></div>
            </dl>
          </Card>
          <Card title="Recommendation">
            {data.recommendation
              ? <><Alert tone="warning"><strong>Demo recommendation.</strong> Example text, not produced by an agent.</Alert><p>{data.recommendation}</p></>
              : <p style={{ margin: 0 }}>No recommendation is available for this issue.</p>}
          </Card>
        </div>
      </div>
    </div>
  );
}
