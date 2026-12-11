import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { BackLink } from '../../components/applications/DetailLists';
import { SimulationStatusBadge } from '../../components/applications/StatusBadges';
import { JourneyTimeline, RunStatusBadge } from '../../components/simulations/parts';
import { Alert, Button, Card, ConfirmModal, ErrorState, LoadingState } from '../../components/ui';
import { useLanguage } from '../../i18n/LanguageContext';
import { formatDateTime } from '../../lib/format';
import { errorText, simulationLiveService } from '../../services/simulations';
import type { LiveSnapshot } from '../../types/simulation';
import '../../components/applications/applications.css';
import '../../components/simulations/simulations.css';

export function SimulationLivePage() {
  const { id = '' } = useParams();
  const { language } = useLanguage();
  const ar = language === 'ar';
  const [snapshot, setSnapshot] = useState<LiveSnapshot>();
  const [error, setError] = useState<string>();
  const [attempt, setAttempt] = useState(0);
  const [confirmStop, setConfirmStop] = useState(false);
  const [stopError, setStopError] = useState<string>();
  const caps = simulationLiveService.capabilities;

  useEffect(() => {
    setSnapshot(undefined);
    setError(undefined);
    return simulationLiveService.subscribe(id, (event) => {
      if (event.error) setError(event.error);
      if (event.snapshot) setSnapshot(event.snapshot);
    });
  }, [id, attempt]);

  async function stop() {
    setConfirmStop(false);
    try { await simulationLiveService.stopSimulation(id); } catch (e) { setStopError(errorText(e)); }
  }

  if (error && !snapshot) {
    return (
      <div className="page">
        <BackLink to="/simulations">Back to simulations</BackLink>
        <ErrorState title="Live monitoring unavailable" message={error} onRetry={() => setAttempt((n) => n + 1)} />
      </div>
    );
  }
  if (!snapshot) return <div className="page"><LoadingState label="Loading live view…" /></div>;

  const running = snapshot.simulation_status === 'running';
  return (
    <div className="page">
      <BackLink to="/simulations">Back to simulations</BackLink>
      <div className="page-head">
        <div><h1>{ar ? `مراقبة اختبار ${snapshot.application_name}` : `Live test for ${snapshot.application_name}`} <bdi dir="ltr" style={{ unicodeBidi: 'isolate' }}>#{snapshot.simulation_id.slice(-6)}</bdi></h1><SimulationStatusBadge status={snapshot.simulation_status} /></div>
        <div className="page-head__actions">
          <Button to={`/simulations/${snapshot.simulation_id}`} variant="secondary">View details</Button>
          <Button variant="danger" disabled={!caps.stop_simulation || !running} onClick={() => setConfirmStop(true)}>Stop Simulation</Button>
        </div>
      </div>
      {!caps.stop_simulation && <p className="filters__count">Stop Simulation is not supported yet, so the control is disabled.</p>}
      {stopError && <Alert tone="error">{stopError}</Alert>}
      {!caps.live_updates && <Alert tone="warning">
        <strong>Live updates are not connected.</strong> This is a snapshot taken when the page loaded, not a real-time feed. {!running && 'This simulation is not running. '}The page will update live only when a backend provides it.
      </Alert>}
      <dl className="sim-facts">
        <div><dt>{ar ? 'حالة المحاكاة' : 'Status'}</dt><dd>{ar ? ({ queued: 'في الانتظار', running: 'جارٍ', completed: 'مكتملة', failed: 'فشلت' } as const)[snapshot.simulation_status] : snapshot.simulation_status}</dd></div>
        <div className="sim-fact"><dt>{ar ? 'الإجراءات المسجلة' : 'Recorded actions'}</dt><dd><bdi>{snapshot.step_count}</bdi></dd></div>
        <div className="sim-fact"><dt>{ar ? 'المشكلات المكتشفة' : 'Detected issues'}</dt><dd><bdi>{snapshot.issue_count ?? '—'}</bdi></dd></div>
        <div className="sim-fact"><dt>{ar ? 'وقت آخر تحديث' : 'Last updated'}</dt><dd>{formatDateTime(snapshot.updated_at)}</dd></div>
      </dl>
      <Card title="What the visitors are doing">
        {snapshot.agents.length === 0 ? <p>No visitor runs were recorded.</p> : (
          <div className="live-agents">
            {snapshot.agents.map((a, index) => {
              return (
                <section key={a.agent_id} className="live-agent" style={{ background: 'var(--color-sky)' }} aria-label={`Visitor ${index + 1}`}>
                  <div className="live-agent__head"><strong>{`Visitor ${index + 1}`}</strong><RunStatusBadge status={a.status} /></div>
                  <dl>
                    <div><dt>{ar ? 'ما يفعله الآن' : 'Current action'}</dt><dd>{a.current_action ?? (ar ? 'لم يبدأ بعد' : 'Not started yet')}</dd></div>
                    <div><dt>{ar ? 'الصفحة الحالية' : 'Current page'}</dt><dd dir="ltr" style={{ unicodeBidi: 'isolate', overflowWrap: 'anywhere' }}>{a.current_page_url ?? '—'}</dd></div>
                    <div><dt>{ar ? 'الإجراءات المسجلة' : 'Recorded actions'}</dt><dd><bdi>{a.step_count}</bdi></dd></div>
                  </dl>
                </section>
              );
            })}
          </div>
        )}
      </Card>
      <Card title="Journey timeline"><JourneyTimeline steps={snapshot.journey} /></Card>
      <ConfirmModal open={confirmStop} title="Stop this simulation?" message="The simulation will stop and cannot be resumed." confirmLabel="Stop simulation" destructive onConfirm={stop} onClose={() => setConfirmStop(false)} />
    </div>
  );
}
