import type { ReactNode } from 'react';
import './ui.css';

export type BadgeTone = 'neutral' | 'info' | 'success' | 'warning' | 'danger' | 'coral';

interface BadgeProps {
  tone?: BadgeTone;
  /** Overrides tone with a custom background (e.g. an agent color). */
  color?: string;
  children: ReactNode;
}

export function Badge({ tone = 'neutral', color, children }: BadgeProps) {
  return (
    <span className={`ux-badge ux-badge--${tone}`} style={color ? { background: color } : undefined}>
      {children}
    </span>
  );
}
