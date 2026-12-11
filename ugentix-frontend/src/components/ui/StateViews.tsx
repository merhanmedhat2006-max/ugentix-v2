import type { ReactNode } from 'react';
import { Icon } from '../../icons';
import { Button } from './Button';
import './ui.css';

export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="ux-state" role="status" aria-live="polite">
      <span className="ux-spinner" aria-hidden="true" />
      <p className="ux-state__text">{label}</p>
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  description?: string;
  action?: ReactNode;
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  return (
    <div className="ux-state">
      <div className="ux-state__icon"><Icon name="empty" size={28} /></div>
      <h3>{title}</h3>
      {description && <p className="ux-state__text">{description}</p>}
      {action}
    </div>
  );
}

interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
}

export function ErrorState({ title = 'Something went wrong', message, onRetry }: ErrorStateProps) {
  return (
    <div className="ux-state" role="alert">
      <div className="ux-state__icon ux-state__icon--danger"><Icon name="error" size={28} /></div>
      <h3>{title}</h3>
      {message && <p className="ux-state__text">{message}</p>}
      {onRetry && <Button variant="secondary" onClick={onRetry}>Try again</Button>}
    </div>
  );
}
