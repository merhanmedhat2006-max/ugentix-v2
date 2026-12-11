import { Card, EmptyState } from '../components/ui';

/** Temporary stand-in used by every route until the real page is built in a later group. */
export function PlaceholderPage({ title }: { title: string }) {
  return (
    <div className="container" style={{ paddingTop: 'var(--space-6)', paddingBottom: 'var(--space-7)' }}>
      <h1>{title}</h1>
      <Card padding="lg">
        <EmptyState title="Page not built yet" description="This page will be implemented in a later development group." />
      </Card>
    </div>
  );
}
