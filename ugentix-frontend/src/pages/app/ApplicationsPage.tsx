import { useMemo, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Alert, Button, EmptyState, ErrorState, Input, LoadingState, Select } from '../../components/ui';
import { ApplicationCard } from '../../components/applications/ApplicationCard';
import { useAsyncData } from '../../hooks/useAsyncData';
import { applicationService, getServiceErrorMessage } from '../../services/applications';
import '../../components/applications/applications.css';

const STATUS_OPTIONS = [
  { value: 'not_tested', label: 'Not tested' },
  { value: 'testing', label: 'Testing' },
  { value: 'tested', label: 'Tested' },
];
const SORT_OPTIONS = [
  { value: 'newest', label: 'Newest added' },
  { value: 'name', label: 'Name (A to Z)' },
  { value: 'last_tested', label: 'Last tested' },
];

export function ApplicationsPage() {
  const location = useLocation();
  const notice = (location.state as { notice?: string } | null)?.notice;
  const { data, error, loading, reload } = useAsyncData(() => applicationService.listApplications(), []);
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [sort, setSort] = useState('newest');

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = (data ?? []).filter((a) =>
      (!status || a.status === status) &&
      (!q || a.application_name.toLowerCase().includes(q) || a.target_url.toLowerCase().includes(q)));
    return [...list].sort((a, b) => {
      if (sort === 'name') return a.application_name.localeCompare(b.application_name);
      if (sort === 'last_tested') return (b.last_tested_at ?? '').localeCompare(a.last_tested_at ?? '');
      return b.created_at.localeCompare(a.created_at);
    });
  }, [data, query, status, sort]);

  const filtering = query.trim() !== '' || status !== '';
  const clear = () => { setQuery(''); setStatus(''); };

  return (
    <div className="page">
      <div className="page-head">
        <div>
          <h1>Applications</h1>
          <p>The web applications you want to test.</p>
        </div>
        <div className="page-head__actions"><Button to="/applications/new" icon="newTest">Add Application</Button></div>
      </div>
      {notice && <Alert tone="success">{notice}</Alert>}
      {loading && <LoadingState label="Loading applications…" />}
      {error != null && <ErrorState message={getServiceErrorMessage(error)} onRetry={reload} />}
      {data && data.length === 0 && (
        <EmptyState title="No applications yet" description="Add your first application to get started." action={<Button to="/applications/new" icon="newTest">Add Application</Button>} />
      )}
      {data && data.length > 0 && (
        <>
          <div className="filters" role="search">
            <Input label="Search" type="search" name="search" placeholder="Search by name or URL" value={query} onChange={(e) => setQuery(e.target.value)} />
            <Select label="Status" name="status" placeholder="All statuses" options={STATUS_OPTIONS} value={status} onChange={(e) => setStatus(e.target.value)} />
            <Select label="Sort by" name="sort" options={SORT_OPTIONS} value={sort} onChange={(e) => setSort(e.target.value)} />
            <Button variant="secondary" onClick={clear} disabled={!filtering}>Clear filters</Button>
          </div>
          <p className="filters__count" role="status">Showing {visible.length} of {data.length} applications</p>
          {visible.length === 0
            ? <EmptyState title="No applications match" description="Try a different search or clear the filters." action={<Button variant="secondary" onClick={clear}>Clear filters</Button>} />
            : <div className="app-grid">{visible.map((a) => <ApplicationCard key={a.application_id} application={a} />)}</div>}
        </>
      )}
    </div>
  );
}
