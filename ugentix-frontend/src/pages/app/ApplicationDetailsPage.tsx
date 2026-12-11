import { useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { Alert, Button, Card, ConfirmModal, ErrorState, LoadingState, Modal } from '../../components/ui';
import { ApplicationForm } from '../../components/applications/ApplicationForm';
import { BackLink, IssueList, SimulationList, StatsPanel } from '../../components/applications/DetailLists';
import { ApplicationStatusBadge } from '../../components/applications/StatusBadges';
import { useAsyncData } from '../../hooks/useAsyncData';
import { formatDate } from '../../lib/format';
import { applicationService, getServiceErrorMessage } from '../../services/applications';
import '../../components/applications/applications.css';

export function ApplicationDetailsPage() {
  const { id = '' } = useParams();
  const navigate = useNavigate();
  const location = useLocation();
  const [notice, setNotice] = useState<string | undefined>((location.state as { notice?: string } | null)?.notice);
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleteError, setDeleteError] = useState<string>();
  const [deleting, setDeleting] = useState(false);

  const app = useAsyncData(() => applicationService.getApplication(id), [id]);
  const sims = useAsyncData(() => applicationService.listSimulations(id), [id]);
  const issues = useAsyncData(() => applicationService.listIssues(id), [id]);
  const stats = useAsyncData(() => applicationService.getApplicationStats(id), [id]);

  const reloadAll = () => { app.reload(); sims.reload(); issues.reload(); stats.reload(); };

  async function doDelete() {
    setDeleting(true);
    setDeleteError(undefined);
    try {
      await applicationService.deleteApplication(id);
      navigate('/applications', { state: { notice: 'Application deleted .' } });
    } catch (e) {
      setDeleteError(getServiceErrorMessage(e));
      setDeleting(false);
      setConfirmDelete(false);
    }
  }

  if (app.loading && !app.data) return <div className="page"><LoadingState label="Loading application…" /></div>;
  if (app.error != null || !app.data) {
    return (
      <div className="page">
        <BackLink to="/applications">Back to applications</BackLink>
        <ErrorState title="Application not found" message={getServiceErrorMessage(app.error)} />
      </div>
    );
  }

  const a = app.data;
  return (
    <div className="page">
      <BackLink to="/applications">Back to applications</BackLink>
      <div className="page-head">
        <div>
          <h1>{a.application_name}</h1>
          <ApplicationStatusBadge status={a.status} />
        </div>
        <div className="page-head__actions">
          <Button to={`/tests/new?application_id=${a.application_id}`} icon="simulation">Start New Test</Button>
          <Button variant="secondary" onClick={() => setEditing(true)}>Edit</Button>
          <Button variant="danger" onClick={() => setConfirmDelete(true)}>Delete</Button>
        </div>
      </div>
      {notice && <Alert tone="success">{notice}</Alert>}
      {deleteError && <Alert tone="error">{deleteError}</Alert>}
      <div className="details-grid">
        <div className="details-col">
          <Card title="Application information">
            <dl className="info-list">
              <div><dt>Target URL</dt><dd>{a.target_url}</dd></div>
              <div><dt>Description</dt><dd>{a.description || 'No description.'}</dd></div>
              <div><dt>Date added</dt><dd>{formatDate(a.created_at)}</dd></div>
              <div><dt>Last tested</dt><dd>{formatDate(a.last_tested_at)}</dd></div>
              <div><dt>Simulations</dt><dd>{a.simulation_count}</dd></div>
            </dl>
          </Card>
          <Card title="Previous simulations">
            {sims.loading ? <LoadingState /> : sims.data ? <SimulationList simulations={sims.data} /> : <ErrorState message={getServiceErrorMessage(sims.error)} onRetry={reloadAll} />}
          </Card>
          <Card title="Recent issues">
            {issues.loading ? <LoadingState /> : issues.data ? <IssueList issues={issues.data} /> : <ErrorState message={getServiceErrorMessage(issues.error)} onRetry={reloadAll} />}
          </Card>
        </div>
        <div className="details-col">
          {stats.loading ? <LoadingState /> : stats.data ? <StatsPanel stats={stats.data} /> : <ErrorState message={getServiceErrorMessage(stats.error)} onRetry={reloadAll} />}
        </div>
      </div>

      <Modal open={editing} title="Edit application" onClose={() => setEditing(false)}>
        <ApplicationForm
          initial={{ application_name: a.application_name, target_url: a.target_url, description: a.description }}
          submitLabel="Save changes"
          onCancel={() => setEditing(false)}
          onSubmit={async (draft) => {
            await applicationService.updateApplication(id, draft);
            setEditing(false);
            setNotice('Changes saved.');
            app.reload();
          }}
        />
      </Modal>
      <ConfirmModal
        open={confirmDelete}
        title="Delete this application?"
        message={deleting ? 'Deleting…' : `"${a.application_name}" and its simulations and issues will be removed. This cannot be undone.`}
        confirmLabel="Delete application"
        destructive
        onConfirm={doDelete}
        onClose={() => { if (!deleting) setConfirmDelete(false); }}
      />
    </div>
  );
}
