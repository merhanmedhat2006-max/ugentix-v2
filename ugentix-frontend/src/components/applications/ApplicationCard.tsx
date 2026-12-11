import { Link } from 'react-router-dom';
import { Icon } from '../../icons';
import { formatDate } from '../../lib/format';
import type { Application } from '../../types/application';
import { ApplicationStatusBadge } from './StatusBadges';
import './applications.css';

/** One application in the list. The whole name links to the details page. */
export function ApplicationCard({ application }: { application: Application }) {
  return (
    <article className="app-card">
      <div className="app-card__top">
        <h3 className="app-card__name"><Link to={`/applications/${application.application_id}`}>{application.application_name}</Link></h3>
        <ApplicationStatusBadge status={application.status} />
      </div>
      <p className="app-card__url"><Icon name="globe" size={14} /> <span>{application.target_url}</span></p>
      <dl className="app-card__meta">
        <div><dt>Date added</dt><dd>{formatDate(application.created_at)}</dd></div>
        <div><dt>Last tested</dt><dd>{formatDate(application.last_tested_at)}</dd></div>
        <div><dt>Simulations</dt><dd>{application.simulation_count}</dd></div>
      </dl>
      <Link to={`/applications/${application.application_id}`} className="app-card__link">
        View details <Icon name="arrowRight" size={16} />
      </Link>
    </article>
  );
}
