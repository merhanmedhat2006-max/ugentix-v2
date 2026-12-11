import { Link } from 'react-router-dom';
import { Badge, Checkbox } from '../ui';
import type { AgentDetails } from '../../config/agentDetails';
import './agents.css';

interface Props {
  agent: AgentDetails;
  selected: boolean;
  onToggle: (slug: string) => void;
}

/** Agent overview card with the supplied character image, kept unaltered, on the agent color. */
export function AgentCard({ agent, selected, onToggle }: Props) {
  return (
    <article className={`agent-tile${selected ? ' is-selected' : ''}`}>
      <Link to={`/agents/${agent.slug}`} className="agent-tile__media" style={{ background: agent.color }} aria-label={`View ${agent.name} details`}>
        <img src={agent.image} alt={`${agent.name} character`} loading="lazy" />
      </Link>
      <div className="agent-tile__body">
        <div className="agent-tile__head">
          <h3 className="agent-tile__name"><Link to={`/agents/${agent.slug}`}>{agent.name}</Link></h3>
          <Badge tone="neutral">Planned</Badge>
        </div>
        <p className="agent-tile__role">{agent.role}</p>
        <p className="agent-tile__desc">{agent.description}</p>
        <ul className="agent-tile__chips" aria-label="Capabilities">
          {agent.capabilities.map((c) => <li key={c} style={{ background: agent.color }}>{c}</li>)}
        </ul>
        <div className="agent-tile__actions">
          <Checkbox label={`Select ${agent.name}`} checked={selected} onChange={() => onToggle(agent.slug)} />
          <Link to={`/agents/${agent.slug}`} className="agent-tile__link">View details →</Link>
        </div>
      </div>
    </article>
  );
}
