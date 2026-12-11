import { useState } from 'react';
import { AgentIdentity } from '../components/agents/AgentIdentity';
import { Badge, Button, Card, ConfirmModal, EmptyState, ErrorState, Input, LoadingState, Modal, Select } from '../components/ui';
import { AGENT_LIST } from '../config/agents';
import { Icon, icons, type IconName } from '../icons';

// Labels only: each swatch reads its value from the token so this page can never show a stale hex.
const SWATCHES = [
  ['Navy', 'var(--color-navy)'], ['Coral', 'var(--color-coral)'],
  ['Sky Blue', 'var(--color-sky)'], ['White', 'var(--color-white)'],
  ['Page Background', 'var(--color-bg)'], ['Soft Blue', 'var(--color-soft-blue)'],
  ['Border', 'var(--color-border)'], ['Secondary Text', 'var(--color-text-secondary)'],
  ['Explorer', 'var(--color-agent-explorer)'], ['GoalOriented', 'var(--color-agent-goal-oriented)'],
  ['Frustrated', 'var(--color-agent-frustrated)'], ['Accessibility', 'var(--color-agent-accessibility)'],
];

function tokenValue(token: string): string {
  if (typeof window === 'undefined') return '';
  return getComputedStyle(document.documentElement).getPropertyValue(token.replace(/^var\(|\)$/g, '')).trim();
}

/** Developer preview of the Group 0 design system. Not part of the product UI. */
export function DesignSystemPage() {
  const [modal, setModal] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [url, setUrl] = useState('');
  const urlError = url && !/^https?:\/\/.+\..+/.test(url) ? 'Enter a valid URL starting with http:// or https://' : undefined;

  return (
    <div className="container" style={{ paddingTop: 'var(--space-6)', paddingBottom: 'var(--space-8)', display: 'grid', gap: 'var(--space-5)' }}>
      <div>
        <Badge tone="info">Developer preview</Badge>
        <h1 style={{ marginTop: 'var(--space-3)' }}>Design System</h1>
        <p>Group 0 foundation components. Replaced by real pages in later groups.</p>
      </div>

      <Card title="Colors">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(140px, 1fr))', gap: 'var(--space-3)' }}>
          {SWATCHES.map(([name, css]) => (
            <div key={name}>
              <div style={{ background: css, height: 56, borderRadius: 'var(--radius-md)', border: '1px solid var(--color-border)' }} />
              <strong style={{ fontSize: 'var(--text-sm)' }}>{name}</strong>
              <div style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>{tokenValue(css)}</div>
            </div>
          ))}
        </div>
      </Card>

      <Card title="Buttons and badges">
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-3)', alignItems: 'center' }}>
          <Button>Primary</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="danger" onClick={() => setConfirm(true)}>Delete (confirm)</Button>
          <Button loading>Loading</Button>
          <Button disabled>Disabled</Button>
          <Button icon="newTest" size="sm">Small</Button>
          <Button size="lg">Large</Button>
        </div>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-2)', marginTop: 'var(--space-4)' }}>
          <Badge>Neutral</Badge><Badge tone="info">Info</Badge><Badge tone="success">Success</Badge>
          <Badge tone="warning">Warning</Badge><Badge tone="danger">Danger</Badge><Badge tone="coral">Coral</Badge>
        </div>
      </Card>

      <Card title="Form controls">
        <div style={{ display: 'grid', gap: 'var(--space-4)', maxWidth: 480 }}>
          <Input label="Application URL" placeholder="https://example.com" value={url} onChange={(e) => setUrl(e.target.value)} error={urlError} hint="The web application to test." />
          <Select label="Goal type" placeholder="Choose…" options={[{ value: 'a', label: 'Option A' }, { value: 'b', label: 'Option B' }]} />
        </div>
      </Card>

      <Card title="Agent identity">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 'var(--space-4)' }}>
          {AGENT_LIST.map((a) => (
            <AgentIdentity key={a.agent_type} image={a.image} name={a.name} role={a.role} color={a.color} status={<Badge color={a.color}>Planned</Badge>} />
          ))}
        </div>
        <div style={{ display: 'flex', gap: 'var(--space-5)', marginTop: 'var(--space-5)', flexWrap: 'wrap' }}>
          {AGENT_LIST.map((a) => (
            <AgentIdentity key={a.agent_type} layout="stacked" size="lg" image={a.image} name={a.name} role={a.role} color={a.color} />
          ))}
        </div>
      </Card>

      <Card title="States">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 'var(--space-4)' }}>
          <LoadingState />
          <EmptyState title="Nothing here yet" description="Empty state description." action={<Button variant="secondary" onClick={() => setModal(true)}>Open modal</Button>} />
          <ErrorState message="Example error message." onRetry={() => undefined} />
        </div>
      </Card>

      <Card title="Icons">
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 'var(--space-4)' }}>
          {(Object.keys(icons) as IconName[]).map((n) => (
            <div key={n} style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4, width: 76, fontSize: 'var(--text-xs)', color: 'var(--color-text-secondary)' }}>
              <Icon name={n} /> {n}
            </div>
          ))}
        </div>
      </Card>

      <Modal open={modal} title="Example modal" onClose={() => setModal(false)} footer={<Button onClick={() => setModal(false)}>Done</Button>}>
        <p>Press Escape or click outside to close.</p>
      </Modal>
      <ConfirmModal open={confirm} title="Delete item?" message="This action cannot be undone." confirmLabel="Delete" destructive onConfirm={() => setConfirm(false)} onClose={() => setConfirm(false)} />
    </div>
  );
}
