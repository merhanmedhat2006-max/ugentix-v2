import type { ReactNode } from 'react';
import { AGENT_PROFILES } from '../../config/agents';
import './auth.css';

interface AuthShellProps {
  title: string;
  subtitle?: string;
  children: ReactNode;
  footer?: ReactNode;
}

/** Shared layout for authentication pages: pastel side panel (desktop) and a form card. */
export function AuthShell({ title, subtitle, children, footer }: AuthShellProps) {
  const agent = AGENT_PROFILES.ExplorerAgent;
  return (
    <div className="auth">
      <aside className="auth__panel" aria-hidden="true">
        <img src={agent.image} alt="" />
        <p className="auth__panel-text">Test Smarter, Ship Stronger.</p>
      </aside>
      <div className="auth__main">
        <div className="auth__card">
          <h1 className="auth__title">{title}</h1>
          {subtitle && <p className="auth__subtitle">{subtitle}</p>}
          {children}
          {footer && <div className="auth__footer">{footer}</div>}
        </div>
      </div>
    </div>
  );
}
