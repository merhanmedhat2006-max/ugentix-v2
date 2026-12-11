import { Link } from 'react-router-dom';
import { EmptyState } from '../ui';
import { formatDate } from '../../lib/format';
import type { ActivityItem } from '../../types/application';
import './dashboard.css';

export function ActivityList({ items }: { items: ActivityItem[] }) {
  if (items.length === 0) return <EmptyState title="No activity yet" description="Add an application to get started." />;
  return (
    <ul className="activity">
      {items.map((a) => (
        <li key={a.activity_id}>
          <Link to={`/applications/${a.application_id}`}>{a.message}</Link>
          <span>{formatDate(a.timestamp)}</span>
        </li>
      ))}
    </ul>
  );
}
