import { useMemo, useState } from 'react';
import { Alert, Badge, Button, EmptyState, ErrorState, LoadingState, Select } from '../../components/ui';
import { useAsyncData } from '../../hooks/useAsyncData';
import { formatDateTime } from '../../lib/format';
import { accountService } from '../../services/account';
import { errorText } from '../../services/simulations';
import type { NotificationType } from '../../types/account';
import '../../components/applications/applications.css';
import '../../components/account/account.css';

const TYPES: { value: NotificationType; label: string }[] = [
  { value: 'simulation_completed', label: 'Simulation completed' },
  { value: 'simulation_failed', label: 'Simulation failed' },
  { value: 'new_report_available', label: 'New report available' },
  { value: 'new_issue_detected', label: 'New issue detected' },
];
const TONE = { simulation_completed: 'success', simulation_failed: 'danger', new_report_available: 'info', new_issue_detected: 'warning' } as const;
const STATE = [{ value: 'unread', label: 'Unread' }, { value: 'read', label: 'Read' }];

export function NotificationsPage() {
  const { data, error, loading, reload } = useAsyncData(() => accountService.listNotifications(), []);
  const [type, setType] = useState('');
  const [state, setState] = useState('');
  const [actionError, setActionError] = useState<string>();

  const visible = useMemo(() => (data ?? []).filter((n) => (!type || n.notification_type === type) && (!state || (state === 'read') === n.is_read)), [data, type, state]);
  const unread = (data ?? []).filter((n) => !n.is_read).length;

  async function run(fn: () => Promise<void>) {
    setActionError(undefined);
    try { await fn(); reload(); } catch (e) { setActionError(errorText(e)); }
  }

  return (
    <div className="page">
      <div className="page-head">
        <div><h1>Notifications</h1><p>{data ? `${unread} unread` : 'Updates about your simulations.'}</p></div>
        <div className="page-head__actions"><Button variant="secondary" disabled={unread === 0} onClick={() => run(() => accountService.markAllNotificationsRead())}>Mark all as read</Button></div>
      </div>
      {loading && !data && <LoadingState label="Loading notifications…" />}
      {error != null && <ErrorState message={errorText(error)} onRetry={reload} />}
      {actionError && <Alert tone="error">{actionError}</Alert>}
      {data && data.length === 0 && <EmptyState title="No notifications" description="You will see updates here when simulations finish, reports are ready or issues are found." />}
      {data && data.length > 0 && (
        <>
          <div className="issue-filters" role="search" style={{ gridTemplateColumns: undefined }}>
            <Select label="Type" placeholder="All types" options={TYPES} value={type} onChange={(e) => setType(e.target.value)} />
            <Select label="Status" placeholder="Read and unread" options={STATE} value={state} onChange={(e) => setState(e.target.value)} />
          </div>
          <p className="filters__count" role="status" style={{ margin: 0 }}>Showing {visible.length} of {data.length} notifications</p>
          {visible.length === 0 ? (
            <EmptyState title="No notifications match" description="Try different filters." action={<Button variant="secondary" onClick={() => { setType(''); setState(''); }}>Clear filters</Button>} />
          ) : (
            <ul className="notif-list">
              {visible.map((n) => (
                <li key={n.notification_id} className={`notif ${n.is_read ? 'is-read' : 'is-unread'}`}>
                  <div className="notif__main">
                    <p className="notif__msg">{n.message}</p>
                    <div className="notif__meta">
                      <Badge tone={TONE[n.notification_type]}>{TYPES.find((t) => t.value === n.notification_type)?.label}</Badge>
                      <span>{formatDateTime(n.created_at)}</span>
                      <Badge tone={n.is_read ? 'neutral' : 'info'}>{n.is_read ? 'Read' : 'Unread'}</Badge>
                    </div>
                  </div>
                  <div className="notif__actions">
                    <Button size="sm" variant="secondary" to={n.link_to}>View</Button>
                    {!n.is_read && <Button size="sm" variant="secondary" onClick={() => run(() => accountService.markNotificationRead(n.notification_id))}>Mark as read</Button>}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
