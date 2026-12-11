import { AGENT_PROFILES, type AgentType } from '../../config/agents';
import './sections.css';

/** Row of small agent avatars with names, used to link a capability or use case to agents. */
export function AgentChips({ agents }: { agents: AgentType[] }) {
  return (
    <ul className="agent-chips" aria-label="Related agents">
      {agents.map((type) => {
        const a = AGENT_PROFILES[type];
        return (
          <li key={type} className="agent-chip" style={{ background: a.color }}>
            <span className="agent-chip__avatar"><img src={a.image} alt="" loading="lazy" /></span>
            <span>{a.name}</span>
          </li>
        );
      })}
    </ul>
  );
}
