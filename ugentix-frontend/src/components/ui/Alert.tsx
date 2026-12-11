import type { ReactNode } from 'react';
import { Icon, type IconName } from '../../icons';
import './ui.css';

type Tone = 'error' | 'success' | 'info' | 'warning';
const ICONS: Record<Tone, IconName> = { error: 'error', success: 'success', info: 'info', warning: 'warning' };

/** Inline message. Errors use role="alert"; others use role="status". */
export function Alert({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <div className={`ux-alert ux-alert--${tone}`} role={tone === 'error' ? 'alert' : 'status'}>
      <Icon name={ICONS[tone]} size={18} />
      <div>{children}</div>
    </div>
  );
}
