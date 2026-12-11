import type { ReactNode } from 'react';
import './agents.css';

interface AgentIdentityProps {
  image: string;
  name: string;
  role: string;
  /** Agent color, e.g. an AgentProfile.color value. */
  color: string;
  size?: 'sm' | 'md' | 'lg';
  /** Optional status badge or text shown under the role. */
  status?: ReactNode;
  layout?: 'inline' | 'stacked';
}

/** Reusable agent identity: character image, name, role and agent color accent. */
export function AgentIdentity({ image, name, role, color, size = 'md', status, layout = 'inline' }: AgentIdentityProps) {
  return (
    <div className={`agent-identity agent-identity--${layout} agent-identity--${size}`}>
      <div className="agent-identity__avatar" style={{ background: color }}>
        <img src={image} alt={`${name} character`} loading="lazy" />
      </div>
      <div className="agent-identity__text">
        <span className="agent-identity__name">{name}</span>
        <span className="agent-identity__role">{role}</span>
        {status && <span className="agent-identity__status">{status}</span>}
      </div>
    </div>
  );
}
